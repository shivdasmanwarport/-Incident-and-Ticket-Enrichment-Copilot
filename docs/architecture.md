# Architecture

This application uses a single vertical workflow for alarm investigation and ticket enrichment. The browser talks only to the copilot HTTP API; alarm and ticket operations are performed through the candidate-built MCP server. The copilot adds document retrieval to the same LangGraph tool loop.

```mermaid
flowchart LR
    User[Support engineer] --> UI[React incident desk]
    UI -->|HTTP chat and workspace requests| API[FastAPI copilot API]
    API --> Graph[LangGraph orchestration]
    Graph --> Model[OpenAI-compatible chat endpoint]
    Graph --> Client[MCP client and tool discovery]
    Client -->|STDIO| MCP[Alarm and ticket MCP server]
    MCP -->|Bearer-authenticated HTTP| AlarmAPI[FastAPI alarm simulator and mock ticket API]
    AlarmAPI --> Data[(In-memory seed data)]
    Graph --> RAGTool[Support document search tool]
    RAGTool --> Hybrid[Hybrid retrieval and reranking]
    Hybrid --> Chroma[(Persistent ChromaDB index)]
    Hybrid --> Lexical[BM25 and TF-IDF rankings]
    Docs[35 Markdown support documents] --> Ingest[Ingestion, metadata, chunking, embeddings]
    Ingest --> Chroma
    Ingest --> Embed[OpenAI-compatible embedding endpoint]
    Hybrid --> Embed
    Graph --> Trace[Per-request MCP and source trace]
    Trace --> API
    API --> UI
```

## Request flow

1. The UI sends a natural-language request and optional trace ID to the copilot API.
2. The orchestration layer discovers MCP tools at runtime and adds the RAG search tool.
3. The model selects a sequence. The MCP client invokes tools over STDIO; the MCP server makes authenticated HTTP calls to the alarm simulator.
4. Alarm and ticket results are passed back into the model. For procedural guidance, the graph invokes the RAG tool, which filters by asset/document metadata and returns ranked chunks with citations.
5. The final response and per-tool trace are returned to the UI. Ticket creation is a separate write action and requires explicit confirmation.

The frontend retains up to 24 plain-text user/assistant turns in tab-scoped `sessionStorage` and sends the latest 12 as bounded chat history. Starting a new investigation clears it. Tool results and citation payloads are not persisted in browser storage.

## Boundaries and configuration

- Browser code has no Alarm API or ticket API credentials and does not call those services directly.
- `ALARM_API_TOKEN` is given to the MCP server process, not to the model endpoint. The OpenAI key remains in the copilot process and is not included in the MCP child environment.
- The simulator and mock ticket service are intentionally in-memory. Chroma persists its local index separately.
- Local development uses `.env`; Compose passes environment variables to services. `.env` is ignored by Git and Docker build context.
- `trace_id`, `x-client-id`, and `x-metadata-tag` are propagated through the MCP API client. The copilot response records discovered tools, arguments, outcomes, and bounded result excerpts.

See [API integration](api-integration.md), [RAG design](rag-design.md), [MCP tool catalog](mcp-tool-catalog.md), [design decisions](design-decisions.md), and [known limitations](known-limitations.md).
