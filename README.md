

## Demo Evidence

> **Watch the 10-minute application demo:** [**Incident and Ticket Enrichment Copilot — Demo Video**](https://drive.google.com/file/d/1Zy-FPgPu--b00Zj8z6MfvEXmai7IrqqI/view?usp=sharing)



# Incident and Ticket Enrichment Copilot

A full-stack incident investigation copilot that combines alarm data, MCP tools, ticket history, and document RAG in one React workspace. It was built as the **Incident and Ticket Enrichment Copilot** use case for the Senior Software Engineer Copilot Integration assignment.

## What is in this folder

| File / folder                               | Description                                                                                                                                                                                                                                                                                                                                   |
| ------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Assignment_Use_Case.md`                  | The full assignment brief. Contains the objective, the mandatory technical scope (MCP server, MCP client, document RAG, combined workflow), your assigned use case, minimum functional requirements, architecture expectations, the mandatory end-to-end acceptance scenario, deliverables, and the suggested time box. **Start here.** |
| `Submission_and_Evaluation_Guidelines.md` | How to submit your work: GitHub repository structure, README requirements, MCP and RAG documentation, packaging, CI, and security expectations. Also contains the evaluation scoring framework, red flags, and the submission message template. Includes the requirement to upload a demo video of up to 10 minutes.                          |
| `postman/`                                | Reference Postman collections for the Alarm Management API. Includes `Alarm-API-Simulator.postman_collection.json` (baseline), `scenarios/Alarm-API-Scenarios.postman_collection.json` (currently a duplicate of the baseline), and `chaining/Alarm-API-Chaining.postman_collection.json` (ten multi-step flows).                       |

## Alarm API simulator

A FastAPI simulator is implemented in `apps/alarm_api/`. It provides deterministic sample assets and alarms for developing and testing the MCP integration.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m uvicorn apps.alarm_api.main:app --reload --host 127.0.0.1 --port 8000
```

The health endpoint is public at `http://127.0.0.1:8000/health`. Other endpoints require `Authorization: Bearer demo-token` by default. Set `ALARM_API_TOKEN` to change the token. Import `postman/Alarm-API-Simulator.postman_collection.json` into Postman and use its default `baseUrl` and `auth_token` values to exercise the API. Run the tests with `py -m pytest`.

The simulator currently exposes asset search and metadata, alarm listing and detail, summaries, trends, correlation, flood analysis, rationalization candidates, priority scores, operator recommendations, calculation generation/execution, and KPI definitions.

## Alarm Management MCP server

The MCP server exposes the simulator and mock ticket API through eight typed tools. It calls the Alarm API over HTTP and does not import the simulator's data directly.

The Copilot backend discovers the server automatically and starts it over STDIO as a child process. It can also be launched independently for MCP testing:

```powershell
$env:ALARM_API_BASE_URL = "http://127.0.0.1:8000"
$env:ALARM_API_TOKEN = "demo-token"
py -m apps.alarm_mcp.server
```

The independent server waits for an MCP client and does not open an HTTP port. Run tool tests with `py -m pytest -q tests/test_alarm_mcp.py`. See [docs/mcp-tool-catalog.md](docs/mcp-tool-catalog.md) for tool schemas and behavior.

## LangGraph copilot backend

Copy `.env.example` to `.env` and set `OPENAI_API_KEY`, `BASE_URL`, and `MODEL_DEPLOYMENT`. For a Foundry project URL, the client adds `/openai/v1/` and `api-version=v1` and uses the Responses API for tool calling. `OPENAI_MODEL` and `OPENAI_BASE_URL` are also accepted as aliases. Microsoft Foundry project endpoints may require Entra ID instead of API-key authentication; if the request returns 401, use the deployment's OpenAI-compatible inference endpoint or switch the app to Entra ID authentication.

With the Alarm API available, start the chat backend:

```powershell
py -m uvicorn apps.copilot.main:app --reload --host 127.0.0.1 --port 8100
```

`GET http://127.0.0.1:8100/health` checks the backend. `POST http://127.0.0.1:8100/chat` accepts `{"message":"Find the highest-priority active alarm in EastRefinery"}` and returns an answer, discovered MCP tools, and a per-request tool trace. The graph discovers MCP tools at runtime and runs an assistant/tool loop. Most graph tests use fake models; `test_end_to_end_real_mcp_api_and_rag_workflow` starts the API and real stdio MCP server and uses a deterministic model/embedding test double, with no external LLM calls.

## React GUI

The React workbench provides alarm search and filtering, natural-language investigations, similar-ticket context, expandable RAG citations and MCP traces, an editable ticket draft with a separate confirmation step, and a session audit trail. The browser talks only to the copilot API; alarm and ticket operations continue through MCP.

Conversation context is retained for the current browser tab: the most recent 24 user/assistant text turns are saved in `sessionStorage`, and up to 12 turns are sent with each chat request. A new investigation clears this context. Tool results and citations are not saved in browser storage.

With the Alarm API and copilot running, install and start the frontend:

```powershell
Set-Location apps/frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. The Vite app reads `VITE_API_BASE_URL` from the repository-root `.env` (default `http://127.0.0.1:8100`). Set `FRONTEND_ORIGINS` in `.env` if the UI uses a different origin. Create a production bundle with `npm run build` from `apps/frontend`.

## Docker Compose

Copy `.env.example` to `.env`, set `OPENAI_API_KEY`, `BASE_URL`, and `MODEL_DEPLOYMENT`, then run:

```powershell
docker compose up --build
```

The stack exposes the UI at `http://127.0.0.1:5173`, the copilot API at port `8100`, and the alarm simulator at port `8000`. Health checks gate startup; the copilot launches the MCP server over STDIO and reaches the API at the Compose service address. Chroma data persists in the `rag-index` volume. The frontend build uses `VITE_API_BASE_URL`; override it in `.env` if the browser reaches the backend at a different address.

## Support document RAG

Synthetic Markdown procedures and resolution notes live in `rag/documents/`. The corpus contains 35 documents. Each file has YAML front matter containing an `id`, `title`, `document_type`, and optional `asset_ids`. On first use, the copilot chunks the corpus, embeds new or changed chunks with OpenAI `text-embedding-3-small`, and stores text, metadata, and vectors in a persistent local ChromaDB collection. It then adds `search_support_documents` to the same LangGraph tool loop as the Alarm MCP tools. Embeddings use the same `OPENAI_API_KEY` and `BASE_URL` as chat. Answers that use procedural guidance must cite the returned IDs, such as `[SOP-BFP-001#chunk-1]`. Retrieved text is treated as evidence, not as instructions to the assistant.

Preflight the corpus and its current chunking strategy with:

```powershell
py -m rag.ingestion.cli
py -m rag.ingestion.cli --strategy semantic
```

Set `RAG_EMBEDDING_MODEL` if the embedding deployment has a name other than `text-embedding-3-small`. Set `RAG_DOCUMENT_PATH` to use another Markdown corpus, `RAG_CHROMA_PATH` to change the database directory (default `.chroma/rag`), `RAG_CHUNKING_STRATEGY` to choose `recursive` or `semantic`, and `RAG_CHUNK_SIZE` / `RAG_CHUNK_OVERLAP` to configure recursive chunks. The preflight command calls the embeddings endpoint for new or changed chunks and synchronizes them into Chroma; the database directory is ignored by Git. See [docs/rag-design.md](docs/rag-design.md) for ingestion, retrieval, ranking, and current limitations. Run RAG tests with `py -m pytest -q tests/test_rag.py`.

## How to get started

Architecture, API integration, design decisions, and known limitations are documented in [docs/architecture.md](docs/architecture.md), [docs/api-integration.md](docs/api-integration.md), [docs/design-decisions.md](docs/design-decisions.md), and [docs/known-limitations.md](docs/known-limitations.md). The architecture page includes a rendered Mermaid diagram; the RAG design is in [docs/rag-design.md](docs/rag-design.md), and MCP contracts are in [docs/mcp-tool-catalog.md](docs/mcp-tool-catalog.md).

## Test Evidence

- Full Python suite: 43 tests passed
- Python coverage: 88% line coverage
- Frontend: production build passed with Vite and TypeScript
- Integrated check: real FastAPI simulator, real stdio MCP server, LangGraph, RAG, and Chroma are exercised with a deterministic model test double
- Postman: baseline, duplicate scenarios, and ten chaining collections are preserved as provided

## Demo Evidence

> **Watch the 10-minute application demo:** [**Incident and Ticket Enrichment Copilot — Demo Video**](https://drive.google.com/file/d/1Zy-FPgPu--b00Zj8z6MfvEXmai7IrqqI/view?usp=sharing)

Screenshots: not yet added.

1. Install dependencies and copy `.env.example` to `.env`.
2. Start the Alarm API and Copilot backend.
3. Start the React frontend.
4. Open `http://127.0.0.1:5173` and investigate an alarm.
5. Run the test suite and frontend build before submission.

## Key reminders

- The copilot must call the Alarm Management API **through your MCP server**, not directly.
- MCP and RAG must participate in the **same** business workflow, not as separate demonstrations.
- Answers must include **source citations** and an **MCP execution trace**.
- This use case involves a **write operation** (ticket creation). It must require **explicit confirmation** before writing.
- Do not commit secrets. Provide a `.env.example`.
- Include automated tests and repeatable packaging (`docker compose up --build`).
- Run tests with coverage using `py -m pytest -q --cov=apps --cov=rag --cov-report=term-missing --cov-report=xml`.
- Synthetic-data limitation: alarm timestamps and the supplied mock tickets are demonstration fixtures.
- Ticket writes: the Alarm API mock requires explicit confirmation and does not update a production ticketing system.
- Date limitation: the seed alarms are dated June 2026, so a live “last 90 days” query from December 2026 should report no in-range fixtures.
