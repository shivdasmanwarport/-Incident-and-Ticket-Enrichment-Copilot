import json
import hashlib
from pathlib import Path
from typing import Any

import chromadb

from rag.models import RagChunk

class ChromaChunkStore:
    def __init__(
        self,
        chunks: list[RagChunk],
        persist_directory: str | Path,
        collection_name: str,
        embedding_client: Any,
        embedding_model: str,
    ):
        self.embedding_client = embedding_client
        self.client = chromadb.PersistentClient(path=str(persist_directory))
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            embedding_function=None,
            metadata={"hnsw:space": "cosine", "embedding_model": embedding_model},
        )
        self._sync_chunks(chunks)

    def _sync_chunks(self, chunks: list[RagChunk]) -> None:
        ids = [self._chunk_id(chunk) for chunk in chunks]
        current_ids = set(ids)
        existing = self.collection.get(include=["metadatas"])
        existing_metadata = dict(zip(existing["ids"], existing["metadatas"]))
        existing_ids = set(existing["ids"])
        stale_ids = existing_ids - current_ids
        if stale_ids:
            self.collection.delete(ids=sorted(stale_ids))

        changed_chunks = [
            chunk
            for chunk in chunks
            if existing_metadata.get(self._chunk_id(chunk), {}).get("content_hash") != self._content_hash(chunk)
        ]
        if not changed_chunks:
            return

        self.collection.upsert(
            ids=[self._chunk_id(chunk) for chunk in changed_chunks],
            documents=[chunk.text for chunk in changed_chunks],
            metadatas=[self._metadata(chunk) for chunk in changed_chunks],
            embeddings=self.embedding_client.embed_documents(
                [f"{chunk.title}\n{chunk.text}" for chunk in changed_chunks]
            ),
        )

    def load_chunks(self) -> list[RagChunk]:
        stored = self.collection.get(include=["documents", "metadatas"])
        rows = []
        for chunk_id, text, metadata in zip(stored["ids"], stored["documents"], stored["metadatas"]):
            if text is None or metadata is None:
                continue
            rows.append(
                RagChunk(
                    document_id=str(metadata["document_id"]),
                    title=str(metadata["title"]),
                    text=text,
                    source_path=str(metadata["source_path"]),
                    chunk_index=int(metadata["chunk_index"]),
                    metadata=json.loads(metadata["rag_metadata_json"]),
                )
            )
        rows.sort(key=lambda chunk: (chunk.document_id, chunk.chunk_index))
        return rows

    def rank(self, query: str) -> list[str]:
        count = self.collection.count()
        if not count:
            return []
        result = self.collection.query(
            query_embeddings=[self.embedding_client.embed_query(query)],
            n_results=count,
            include=[],
        )
        return result["ids"][0]

    @property
    def count(self) -> int:
        return self.collection.count()

    @staticmethod
    def _chunk_id(chunk: RagChunk) -> str:
        return f"{chunk.document_id}#chunk-{chunk.chunk_index}"

    @staticmethod
    def _metadata(chunk: RagChunk) -> dict[str, Any]:
        return {
            "document_id": chunk.document_id,
            "title": chunk.title,
            "source_path": chunk.source_path,
            "chunk_index": chunk.chunk_index,
            "content_hash": ChromaChunkStore._content_hash(chunk),
            "rag_metadata_json": json.dumps(chunk.metadata, ensure_ascii=True, sort_keys=True),
        }

    @staticmethod
    def _content_hash(chunk: RagChunk) -> str:
        content = json.dumps(
            {
                "title": chunk.title,
                "text": chunk.text,
                "source_path": chunk.source_path,
                "metadata": chunk.metadata,
            },
            ensure_ascii=True,
            sort_keys=True,
        )
        return hashlib.sha256(content.encode("utf-8")).hexdigest()