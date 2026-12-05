import math
import re
from collections import Counter
from typing import Any

from rag.models import RagChunk

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "how", "i", "in", "is", "it",
    "of", "on", "or", "the", "to", "what", "when", "where", "which", "with", "you", "your",
}


def tokenize(text: str) -> list[str]:
    return [token for token in _TOKEN_PATTERN.findall(text.casefold()) if token not in _STOP_WORDS]


class HybridRagIndex:
    def __init__(self, chunks: list[RagChunk], chroma_store: Any | None = None):
        self.chunks = chunks
        self.chroma_store = chroma_store
        self.chunk_indices = {f"{chunk.document_id}#chunk-{chunk.chunk_index}": index for index, chunk in enumerate(chunks)}
        self.tokens = [tokenize(f"{chunk.title} {chunk.text}") for chunk in chunks]
        self.document_frequency = Counter(token for row in self.tokens for token in set(row))
        self.average_length = sum(map(len, self.tokens)) / len(self.tokens) if self.tokens else 0.0

    def search(
        self,
        query: str,
        *,
        filters: dict[str, Any] | None = None,
        limit: int = 3,
        min_score: float = 0.16,
    ) -> dict[str, Any]:
        query_tokens = tokenize(query)
        if not query_tokens or not self.chunks:
            return self._empty_result(query)

        eligible = [index for index, chunk in enumerate(self.chunks) if self._matches_filters(chunk, filters or {})]
        if not eligible:
            return self._empty_result(query)

        bm25_scores = self._bm25_scores(query_tokens, eligible)
        tfidf_scores = self._tfidf_scores(query_tokens, eligible)
        bm25_ranked = sorted(eligible, key=lambda index: bm25_scores[index], reverse=True)
        tfidf_ranked = sorted(eligible, key=lambda index: tfidf_scores[index], reverse=True)

        fused_scores: dict[int, float] = Counter()
        rankings = [bm25_ranked, tfidf_ranked]
        if self.chroma_store is not None:
            chroma_ranked = [
                self.chunk_indices[chunk_id]
                for chunk_id in self.chroma_store.rank(query)
                if chunk_id in self.chunk_indices and self.chunk_indices[chunk_id] in eligible
            ]
            if chroma_ranked:
                rankings.append(chroma_ranked)
        for ranking in rankings:
            for rank, index in enumerate(ranking, start=1):
                fused_scores[index] += 1 / (60 + rank)
        candidates = sorted(eligible, key=lambda index: fused_scores[index], reverse=True)[: max(limit * 5, 10)]
        maximum_fusion = max((fused_scores[index] for index in candidates), default=1.0)
        reranked = []
        query_set = set(query_tokens)
        normalized_query = " ".join(query_tokens)
        for index in candidates:
            chunk = self.chunks[index]
            chunk_tokens = set(self.tokens[index])
            coverage = len(query_set & chunk_tokens) / len(query_set)
            title_tokens = set(tokenize(chunk.title))
            title_match = len(query_set & title_tokens) / len(query_set)
            exact_phrase = float(bool(normalized_query) and normalized_query in " ".join(self.tokens[index]))
            fusion_score = fused_scores[index] / maximum_fusion if maximum_fusion else 0.0
            rerank_score = (0.50 * fusion_score) + (0.35 * coverage) + (0.10 * title_match) + (0.05 * exact_phrase)
            reranked.append((rerank_score, index, fusion_score, coverage))

        reranked.sort(reverse=True)
        results = []
        for score, index, fusion_score, coverage in reranked[:limit]:
            if score < min_score or coverage == 0:
                continue
            chunk = self.chunks[index]
            results.append(
                {
                    "citation": chunk.citation,
                    "document_id": chunk.document_id,
                    "title": chunk.title,
                    "chunk_index": chunk.chunk_index,
                    "score": round(score, 4),
                    "hybrid_score": round(fusion_score, 4),
                    "term_coverage": round(coverage, 4),
                    "metadata": chunk.metadata,
                    "text": chunk.text,
                }
            )
        return {
            "query": query,
            "results": results,
            "citations": [item["citation"] for item in results],
            "low_confidence": not results,
        }

    def _matches_filters(self, chunk: RagChunk, filters: dict[str, Any]) -> bool:
        for key, expected in filters.items():
            if expected is None:
                continue
            actual = chunk.metadata.get(key)
            if isinstance(actual, list):
                if key == "asset_ids" and not actual:
                    continue
                if str(expected).casefold() not in {str(value).casefold() for value in actual}:
                    return False
            elif str(actual).casefold() != str(expected).casefold():
                return False
        return True

    def _bm25_scores(self, query_tokens: list[str], eligible: list[int]) -> dict[int, float]:
        total = len(self.tokens)
        average_length = self.average_length or 1.0
        scores = {index: 0.0 for index in eligible}
        for index in eligible:
            counts = Counter(self.tokens[index])
            length = len(self.tokens[index])
            for token in query_tokens:
                frequency = counts[token]
                if not frequency:
                    continue
                df = self.document_frequency[token]
                idf = math.log(1 + (total - df + 0.5) / (df + 0.5))
                denominator = frequency + 1.5 * (1 - 0.75 + 0.75 * length / average_length)
                scores[index] += idf * frequency * 2.5 / denominator
        return scores

    def _tfidf_scores(self, query_tokens: list[str], eligible: list[int]) -> dict[int, float]:
        query_counts = Counter(query_tokens)
        query_vector = self._tfidf_vector(query_counts, len(query_tokens))
        scores = {}
        for index in eligible:
            document_counts = Counter(self.tokens[index])
            document_vector = self._tfidf_vector(document_counts, len(self.tokens[index]))
            dot = sum(value * document_vector.get(token, 0.0) for token, value in query_vector.items())
            query_norm = math.sqrt(sum(value * value for value in query_vector.values()))
            document_norm = math.sqrt(sum(value * value for value in document_vector.values()))
            scores[index] = dot / (query_norm * document_norm) if query_norm and document_norm else 0.0
        return scores

    def _tfidf_vector(self, counts: Counter, length: int) -> dict[str, float]:
        if not length:
            return {}
        total = len(self.tokens)
        return {
            token: (count / length) * (math.log((total + 1) / (self.document_frequency[token] + 1)) + 1)
            for token, count in counts.items()
        }

    @staticmethod
    def _empty_result(query: str) -> dict[str, Any]:
        return {"query": query, "results": [], "citations": [], "low_confidence": True}