# Design Decisions

## MCP is the source-system boundary

The copilot discovers and invokes Alarm API capabilities through the locally developed MCP server. Keeping HTTP details, bearer credentials, retries, and error mapping in the MCP connector prevents the model and browser from coupling directly to the simulator. The server uses STDIO because it is launched as a child process by the MCP client and does not need a public network listener.

## One orchestration loop for tools and RAG

LangGraph binds discovered MCP tools and `search_support_documents` in the same assistant/tool loop. This allows structured alarm context to guide document retrieval and makes the tool trace reflect both sources. A deterministic end-to-end test exercises the real API and MCP processes without requiring a paid model endpoint.

## Hybrid retrieval

ChromaDB stores chunk vectors and metadata. BM25 and TF-IDF provide lexical ranking; Chroma supplies vector ranking. Reciprocal Rank Fusion combines the rankings, followed by a transparent lexical/title-aware reranker. The embedding model defaults to `text-embedding-3-small`. This keeps retrieval usable for exact equipment terminology while still supporting semantic matches; ranking weights remain a baseline pending labeled evaluation.

## Synthetic source systems

The simulator and ticket store use deterministic in-memory records to make the assignment repeatable. This is not a production ticketing integration and changes are lost on process restart. The UI requires explicit user confirmation before creating a ticket, and both copilot/API and MCP layers enforce the confirmation flag.

## Configuration and secrets

Settings are supplied through environment variables and `.env` for local work. `.env` is ignored by Git and Docker build context. The MCP child receives only the Alarm API settings it needs; the model credential stays in the copilot process.
