import math
import re
from collections import Counter

from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.models import RagChunk, RagDocument

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
_SENTENCE_PATTERN = re.compile(r"(?<=[.!?])\s+|\n+")


def chunk_document(
    document: RagDocument,
    strategy: str = "recursive",
    chunk_size: int = 800,
    chunk_overlap: int = 120,
    semantic_threshold: float = 0.12,
) -> list[RagChunk]:
    if strategy == "recursive":
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        texts = splitter.split_text(document.text)
    elif strategy == "semantic":
        texts = semantic_chunks(document.text, chunk_size, semantic_threshold)
    else:
        raise ValueError("strategy must be 'recursive' or 'semantic'.")

    return [
        RagChunk(
            document_id=document.document_id,
            title=document.title,
            text=text,
            source_path=document.source_path,
            chunk_index=index,
            metadata=dict(document.metadata),
        )
        for index, text in enumerate(texts, start=1)
        if text.strip()
    ]


def semantic_chunks(text: str, chunk_size: int, threshold: float) -> list[str]:
    sentences = [sentence.strip() for sentence in _SENTENCE_PATTERN.split(text) if sentence.strip()]
    if not sentences:
        return []

    token_rows = [_TOKEN_PATTERN.findall(sentence.lower()) for sentence in sentences]
    document_frequency = Counter(token for row in token_rows for token in set(row))
    sentence_vectors = []
    for row in token_rows:
        counts = Counter(row)
        sentence_vectors.append(
            {
                token: (count / max(len(row), 1)) * (math.log((len(sentences) + 1) / (document_frequency[token] + 1)) + 1)
                for token, count in counts.items()
            }
        )

    chunks: list[str] = []
    current: list[str] = []
    current_vector: dict[str, float] = {}
    current_length = 0
    for sentence, vector in zip(sentences, sentence_vectors):
        similarity = _cosine(current_vector, vector) if current else 1.0
        exceeds_size = current and current_length + len(sentence) + 1 > chunk_size
        if current and (similarity < threshold or exceeds_size):
            chunks.append(" ".join(current))
            current = []
            current_vector = {}
            current_length = 0

        current.append(sentence)
        current_length += len(sentence) + 1
        for token, value in vector.items():
            current_vector[token] = current_vector.get(token, 0.0) + value

    if current:
        chunks.append(" ".join(current))
    return chunks


def _cosine(left: dict[str, float], right: dict[str, float]) -> float:
    if not left or not right:
        return 0.0
    dot = sum(value * right.get(token, 0.0) for token, value in left.items())
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    return dot / (left_norm * right_norm) if left_norm and right_norm else 0.0