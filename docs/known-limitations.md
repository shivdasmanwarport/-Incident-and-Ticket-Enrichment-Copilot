# Known Limitations

- Alarm, asset, and ticket records are synthetic in-memory fixtures. Ticket writes disappear when the simulator restarts; this is not connected to Jira, ServiceNow, Azure DevOps, or another production system.
- KPI definitions are deterministic demonstration semantics. `suppression_candidate_rate`, flood index, and response efficiency are screening/measurement examples and are not validated operational metrics.
- The RAG corpus is synthetic. Retrieval thresholds and ranking weights have not been calibrated against a labeled relevance set, and embeddings require a reachable OpenAI-compatible endpoint.
- The automated integrated test uses a deterministic chat model and fake embeddings while exercising the real FastAPI simulator, real stdio MCP server, LangGraph orchestration, Chroma persistence, and the support corpus. It does not evaluate answer quality from a live LLM or the remote embedding service.
- Chroma is a local persistent index, not a shared or horizontally scalable service. Each application process constructs lexical ranking structures in memory.
- The simulator's bearer token defaults to `demo-token` for local demonstrations. Replace it and use managed secret storage outside local development.
- There is no authentication/authorization layer for end users of the copilot API; the ticket confirmation field is a workflow safeguard, not identity-based approval.
- The provided Postman scenarios file duplicates the baseline, and several original chaining flows do not match the simulator's EastRefinery fixtures. The source collections have been left unchanged.
- The architecture has CI and local Compose packaging, but deployment to a cloud platform, production observability, database migrations, and operational SLOs are outside this assignment implementation.
