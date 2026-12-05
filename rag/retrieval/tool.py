import json
import hashlib
import os
from functools import lru_cache
from pathlib import Path
import re
from typing import Any

from langchain_core.tools import StructuredTool

from apps.copilot.config import CopilotSettings
from rag.ingestion.pipeline import load_markdown_documents
from rag.retrieval.chunking import chunk_document
from rag.retrieval.chroma_store import ChromaChunkStore
from rag.retrieval.hybrid_search import HybridRagIndex
from rag.retrieval.openai_embeddings import OpenAIEmbeddingClient


@lru_cache(maxsize=2)
def get_rag_index(
    strategy: str = "recursive",
    settings: CopilotSettings | None = None,
) -> HybridRagIndex:
    project_root = Path(__file__).resolve().parents[2]
    document_path = Path(os.getenv("RAG_DOCUMENT_PATH", project_root / "rag" / "documents"))
    if not document_path.is_absolute():
        document_path = project_root / document_path
    chunk_size = int(os.getenv("RAG_CHUNK_SIZE", "800"))
    chunk_overlap = int(os.getenv("RAG_CHUNK_OVERLAP", "120"))
    documents = load_markdown_documents(document_path)
    chunks = [
        chunk
        for document in documents
        for chunk in chunk_document(document, strategy, chunk_size, chunk_overlap)
    ]
    if not chunks:
        raise ValueError(f"No Markdown documents were ingested from {document_path}.")
    chroma_path = Path(os.getenv("RAG_CHROMA_PATH", project_root / ".chroma" / "rag"))
    if not chroma_path.is_absolute():
        chroma_path = project_root / chroma_path
    config = settings or CopilotSettings.from_env()
    embedding_model = os.getenv("RAG_EMBEDDING_MODEL", "text-embedding-3-small")
    model_slug = re.sub(r"[^a-z0-9_-]+", "-", embedding_model.casefold()).strip("-")[:20]
    model_hash = hashlib.sha256(embedding_model.encode("utf-8")).hexdigest()[:8]
    collection_name = f"support-{strategy}-{model_slug}-{model_hash}"
    embedding_client = create_embedding_client(config, embedding_model)
    store = ChromaChunkStore(
        chunks,
        chroma_path,
        collection_name,
        embedding_client,
        embedding_model,
    )
    return HybridRagIndex(store.load_chunks(), chroma_store=store)


def create_embedding_client(
    settings: CopilotSettings,
    model: str,
) -> OpenAIEmbeddingClient:
    return OpenAIEmbeddingClient.from_settings(settings, model=model)


def create_support_search_tool(
    index: HybridRagIndex | None = None,
    settings: CopilotSettings | None = None,
) -> StructuredTool:
    rag_index = index or get_rag_index(os.getenv("RAG_CHUNKING_STRATEGY", "recursive"), settings)

    def search_support_documents(
        query: str,
        asset_id: str | None = None,
        document_type: str | None = None,
        top_k: int = 3,
    ) -> str:
        """Search troubleshooting procedures and resolution notes; returns cited evidence."""
        filters: dict[str, Any] = {}
        if asset_id:
            filters["asset_ids"] = asset_id
        if document_type:
            filters["document_type"] = document_type
        result = rag_index.search(query, filters=filters, limit=top_k)
        return json.dumps(result, ensure_ascii=True)

    return StructuredTool.from_function(
        func=search_support_documents,
        name="search_support_documents",
        description=(
            "Retrieve relevant synthetic operating procedures and resolution notes. "
            "Pass alarm or asset terms; cite returned citation IDs in the answer."
        ),
    )