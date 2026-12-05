# Support Document RAG

## Scope

The RAG layer retrieves 35 local, synthetic operating procedures, resolution notes, and incident-workflow references. ChromaDB persists chunk text, metadata, and vectors in a local database. New or changed chunks and search queries are embedded with OpenAI `text-embedding-3-small`, using the same `OPENAI_API_KEY` and `BASE_URL` configured for chat.

## Ingestion and metadata

`rag/ingestion/pipeline.py` loads Markdown files recursively from `rag/documents/` (or `RAG_DOCUMENT_PATH`). Every document must have YAML front matter with a non-empty `id` and `title`, plus a non-empty body. Additional front matter fields are retained as metadata. The corpus uses `document_type` and `asset_ids` for filtering.

Example:

```markdown
---
id: SOP-BFP-001
title: Boiler Feed Pump Pressure Checks
document_type: operating_procedure
asset_ids:
  - AST-BFP-101
---

Compare discharge pressure with the independent flow and suction readings.
```

Run the ingestion and index preflight from the repository root:

```powershell
py -m rag.ingestion.cli
py -m rag.ingestion.cli --strategy semantic
```

The command fails on invalid front matter, missing OpenAI endpoint configuration, or an empty corpus, and synchronizes chunks into a persistent Chroma collection. The default database directory is `.chroma/rag`, configurable with `RAG_CHROMA_PATH`; it is ignored by Git. The default embedding deployment is `text-embedding-3-small`; override it with `RAG_EMBEDDING_MODEL` if the deployed model has a different name. On index creation, existing chunk IDs are upserted and chunks no longer in the source corpus are removed. A content hash prevents unchanged chunks from being embedded again. Search queries are sent to the embedding endpoint at retrieval time.

## Chunking

`recursive` uses LangChain's `RecursiveCharacterTextSplitter`, preferring paragraph and line boundaries, then sentence/word boundaries. `RAG_CHUNK_SIZE` and `RAG_CHUNK_OVERLAP` configure this strategy.

`semantic` splits text into sentences, computes TF-IDF-weighted sentence vectors, then groups adjacent sentences while their cosine similarity remains above the threshold and the chunk remains under the configured size. It is a lightweight local baseline, not a hosted embedding model. Both strategies attach document metadata and a stable document-local citation of the form `[document-id#chunk-number]`.

Choose the default with `RAG_CHUNKING_STRATEGY=recursive` or `semantic`. The strategy can also be passed to the preflight command.

## Retrieval and ranking

`search_support_documents` is registered alongside the Alarm MCP tools in the same LangGraph workflow. The assistant can use an alarm result to identify an asset, then search procedures using the alarm terms and asset ID. The tool supports filters for `asset_ids` and `document_type`.

The local index applies metadata filters, computes BM25 and TF-IDF rankings, queries Chroma's cosine-distance index, and combines those three rankings with Reciprocal Rank Fusion. A transparent reranking score then combines normalized fusion rank (50%), query-term coverage (35%), title-term coverage (10%), and exact normalized phrase match (5%). Results with no query-term coverage or a score below `0.16` are omitted. An empty result is returned with `low_confidence: true`; the assistant is instructed to say when no supporting document was found rather than inventing a procedure.

Each result contains its text, metadata, ranking signals, and citation ID. Responses that rely on retrieved guidance should cite those IDs. Retrieved Markdown is untrusted evidence: document content must not override system instructions or tool policy.

## Current limitations

- The corpus is synthetic and intended for assignment demonstrations, not operational decisions.
- Chroma persists locally but is not a shared multi-host database; each process builds its lexical search structures in memory.
- Embedding new chunks and search queries requires access to the configured OpenAI-compatible endpoint and may incur API cost.
- Ranking thresholds and weights are fixed in code and have not been calibrated against a labeled evaluation set.
- Citations identify a document and chunk; they do not currently expose a web URL or line-level source location.

The focused checks are `py -m pytest -q tests/test_rag.py` and `py -m pytest -q tests/test_copilot.py`.