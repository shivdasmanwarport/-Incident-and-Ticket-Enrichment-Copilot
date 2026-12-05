from pathlib import Path

import pytest

from apps.copilot.config import CopilotSettings
from rag.ingestion.pipeline import DocumentIngestionError, load_markdown_documents
from rag.retrieval.chunking import chunk_document
from rag.retrieval.chroma_store import ChromaChunkStore
from rag.retrieval.hybrid_search import HybridRagIndex
from rag.retrieval.openai_embeddings import OpenAIEmbeddingClient
from rag.retrieval.tool import get_rag_index


class FakeEmbeddingClient:
    def __init__(self):
        self.document_batches = 0

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.document_batches += 1
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0, float(len(text) + 1)]


def write_document(path: Path, document_id: str, title: str, body: str, extra_metadata: str = "") -> None:
    path.write_text(
        f"---\nid: {document_id}\ntitle: {title}\ndocument_type: operating_procedure\nasset_ids: [AST-BFP-101]\n{extra_metadata}---\n\n{body}",
        encoding="utf-8",
    )


def test_ingestion_captures_front_matter_and_source(tmp_path):
    path = tmp_path / "pump-guide.md"
    write_document(path, "SOP-1", "Pump Pressure Checks", "Check pressure trend and suction indication.")

    documents = load_markdown_documents(tmp_path)

    assert len(documents) == 1
    assert documents[0].document_id == "SOP-1"
    assert documents[0].metadata["asset_ids"] == ["AST-BFP-101"]
    assert documents[0].source_path.endswith("pump-guide.md")


def test_ingestion_rejects_missing_metadata(tmp_path):
    (tmp_path / "broken.md").write_text("# Missing metadata\nbody", encoding="utf-8")

    with pytest.raises(DocumentIngestionError, match="front matter"):
        load_markdown_documents(tmp_path)


def test_openai_embedding_client_uses_shared_endpoint_and_embedding_deployment(monkeypatch):
    captured = {}

    class FakeEmbeddingsEndpoint:
        def create(self, *, model, input):
            captured["request_model"] = model
            captured["request_input"] = input
            return type(
                "Response",
                (),
                {"data": [type("Embedding", (), {"index": i, "embedding": [float(i), 1.0]}) for i, _ in enumerate(input)]},
            )()

    class FakeOpenAI:
        def __init__(self, **kwargs):
            captured["client"] = kwargs
            self.embeddings = FakeEmbeddingsEndpoint()

    monkeypatch.setattr("rag.retrieval.openai_embeddings.OpenAI", FakeOpenAI)
    settings = CopilotSettings(
        openai_api_key="test-key",
        base_url="https://foundry.example/api/projects/demo",
        model_deployment="gpt-6-luna",
        alarm_api_base_url="http://127.0.0.1:8000",
        alarm_api_token="demo-token",
        alarm_api_timeout_seconds=5,
        alarm_api_max_retries=2,
    )

    embeddings = OpenAIEmbeddingClient.from_settings(settings)
    document_vectors = embeddings.embed_documents(["first document", "second document"])
    query_vector = embeddings.embed_query("search query")

    assert captured["client"]["api_key"] == "test-key"
    assert captured["client"]["base_url"] == "https://foundry.example/api/projects/demo/openai/v1/"
    assert captured["client"]["default_query"] == {"api-version": "v1"}
    assert captured["request_model"] == "text-embedding-3-small"
    assert captured["request_input"] == ["search query"]
    assert document_vectors == [[0.0, 1.0], [1.0, 1.0]]
    assert query_vector == [0.0, 1.0]


def test_recursive_and_semantic_chunkers_return_cited_chunks(tmp_path):
    path = tmp_path / "multi-section.md"
    write_document(
        path,
        "SOP-2",
        "Pump Checks",
        "Check pump discharge pressure and suction pressure. Review the flow trend and motor current. "
        "Compressor bearing temperature is a separate equipment concern. Compare vibration readings with the baseline.",
    )
    document = load_markdown_documents(tmp_path)[0]

    recursive = chunk_document(document, "recursive", chunk_size=55, chunk_overlap=8)
    semantic = chunk_document(document, "semantic", chunk_size=100, semantic_threshold=0.25)

    assert len(recursive) > 1
    assert len(semantic) > 1
    assert all(chunk.citation.startswith("[SOP-2#chunk-") for chunk in recursive + semantic)
    assert all(chunk.metadata["document_type"] == "operating_procedure" for chunk in recursive)


def test_hybrid_retrieval_reranks_relevant_evidence_and_cites_source(tmp_path):
    write_document(
        tmp_path / "pump.md",
        "SOP-PUMP",
        "Boiler Feed Pump Discharge Pressure Checks",
        "For recurring discharge pressure alarms, compare suction pressure, flow, motor current, and pump lineup. "
        "If the indicated pressure disagrees with independent readings, request instrumentation inspection.",
    )
    write_document(
        tmp_path / "compressor.md",
        "SOP-COMPRESSOR",
        "Compressor Bearing Temperature Checks",
        "Compare bearing temperature and vibration trends with lubrication records and compressor load.",
    )
    docs = load_markdown_documents(tmp_path)
    chunks = [chunk for document in docs for chunk in chunk_document(document, "recursive")]
    index = HybridRagIndex(chunks)

    result = index.search("recurring Boiler Feed Pump discharge pressure suction flow", limit=2)

    assert result["results"]
    assert result["results"][0]["document_id"] == "SOP-PUMP"
    assert result["citations"][0].startswith("[SOP-PUMP#chunk-")
    assert result["results"][0]["score"] > 0
    assert result["low_confidence"] is False


def test_retrieval_filters_and_low_confidence(tmp_path):
    write_document(
        tmp_path / "pump.md",
        "SOP-PUMP",
        "Pump Pressure Procedure",
        "Review pump pressure, suction pressure, and flow trends.",
    )
    document = load_markdown_documents(tmp_path)[0]
    index = HybridRagIndex(chunk_document(document))

    filtered = index.search("pump pressure", filters={"asset_ids": "AST-OTHER"})
    unrelated = index.search("interstellar lunar telescope spectroscopy")

    assert filtered["results"] == []
    assert filtered["low_confidence"] is True
    assert unrelated["results"] == []
    assert unrelated["low_confidence"] is True


def test_asset_filter_keeps_general_procedures(tmp_path):
    (tmp_path / "general.md").write_text(
        "---\nid: PROC-GENERAL\ntitle: Incident Handover\ndocument_type: escalation_procedure\nasset_ids: []\n---\n\n"
        "For incident handover, preserve unresolved questions and assign the shift supervisor a review owner.",
        encoding="utf-8",
    )
    write_document(
        tmp_path / "pump.md",
        "SOP-PUMP",
        "Pump Pressure Checks",
        "Compare pump pressure and flow trends with the recent operating baseline.",
    )
    documents = load_markdown_documents(tmp_path)
    index = HybridRagIndex([chunk for document in documents for chunk in chunk_document(document)])

    result = index.search(
        "incident handover unresolved questions supervisor review owner",
        filters={"asset_ids": "AST-BFP-101"},
    )

    assert "PROC-GENERAL" in {item["document_id"] for item in result["results"]}


def test_chroma_persists_chunks_and_ranks_them(tmp_path):
    write_document(
        tmp_path / "pump.md",
        "SOP-PERSIST",
        "Pump Pressure Checks",
        "Compare pump discharge pressure, suction pressure, flow, and recent operating changes.",
    )
    document = load_markdown_documents(tmp_path)[0]
    chunks = chunk_document(document)

    first_embeddings = FakeEmbeddingClient()
    second_embeddings = FakeEmbeddingClient()
    first_store = ChromaChunkStore(chunks, tmp_path / "chroma", "rag-test", first_embeddings, "test-model")
    second_store = ChromaChunkStore(chunks, tmp_path / "chroma", "rag-test", second_embeddings, "test-model")

    assert first_store.count == len(chunks)
    assert second_store.load_chunks() == chunks
    assert second_store.rank("pump discharge pressure") == ["SOP-PERSIST#chunk-1"]
    assert first_embeddings.document_batches == 1
    assert second_embeddings.document_batches == 0


def test_default_index_loads_synthetic_corpus(tmp_path, monkeypatch):
    monkeypatch.setenv("RAG_CHROMA_PATH", str(tmp_path / "chroma"))
    monkeypatch.setattr("rag.retrieval.tool.create_embedding_client", lambda settings, model: FakeEmbeddingClient())
    get_rag_index.cache_clear()
    index = get_rag_index("recursive")
    result = index.search("Boiler Feed Pump seal leakage response")

    assert len({chunk.document_id for chunk in index.chunks}) == 35
    assert index.chroma_store.count == len(index.chunks)
    assert result["results"]
    assert result["results"][0]["document_id"] == "SOP-BFP-002"
    get_rag_index.cache_clear()