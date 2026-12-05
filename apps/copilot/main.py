import json
import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from apps.copilot.agent import (
    CopilotConfigurationError,
    CopilotConnectionError,
    CopilotExecutionError,
    invoke_mcp_tool,
    run_copilot,
)

load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)

app = FastAPI(title="Incident Enrichment Copilot API", version="1.0.0")
frontend_origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    trace_id: str | None = None
    history: list["ChatHistoryMessage"] = Field(default_factory=list, max_length=12)


class ChatHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    answer: str
    trace_id: str
    discovered_tools: list[str]
    tool_trace: list[dict]


class TicketWriteRequest(BaseModel):
    title: str = Field(min_length=8, max_length=180)
    description: str = Field(min_length=12, max_length=5000)
    asset_id: str = Field(min_length=1)
    alarm_ids: list[str] = Field(default_factory=list, max_length=20)
    priority: Literal["P1", "P2", "P3", "P4"]
    recommended_action: str = Field(min_length=5, max_length=2000)
    citations: list[str] = Field(default_factory=list, max_length=20)
    created_by: str = Field(default="Incident Copilot", min_length=2, max_length=80)
    confirmed: bool


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "incident-enrichment-copilot"}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        result = await run_copilot(
            request.message,
            request.trace_id,
            history=[message.model_dump() for message in request.history],
        )
    except CopilotConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except CopilotConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except CopilotExecutionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ChatResponse(
        answer=result.answer,
        trace_id=result.trace_id,
        discovered_tools=result.discovered_tools,
        tool_trace=result.tool_trace,
    )


@app.get("/workspace/alarms")
async def workspace_alarms(
    site: str = "EastRefinery",
    status: str | None = None,
    severity: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
) -> dict:
    result, trace_id = await _invoke_workspace_tool(
        "list_alarms",
        {"site": site, "status": status, "severity": severity, "page": 1, "page_size": limit},
    )
    return {**result, "trace_id": trace_id}


@app.get("/workspace/tickets")
async def workspace_tickets(
    query: str | None = None,
    asset_id: str | None = None,
    status: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    result, trace_id = await _invoke_workspace_tool(
        "search_tickets",
        {"query": query, "asset_id": asset_id, "status": status, "limit": limit},
    )
    return {**result, "trace_id": trace_id}


@app.post("/workspace/tickets", status_code=201)
async def create_workspace_ticket(request: TicketWriteRequest) -> dict:
    if not request.confirmed:
        raise HTTPException(status_code=409, detail="Explicit confirmation is required before creating a ticket.")
    result, trace_id = await _invoke_workspace_tool("create_ticket", request.model_dump())
    return {**result, "trace_id": trace_id}


async def _invoke_workspace_tool(name: str, arguments: dict) -> tuple[dict, str]:
    try:
        result, trace_id = await invoke_mcp_tool(name, arguments)
    except CopilotConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except CopilotExecutionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if isinstance(result, list):
        text_blocks = [
            item["text"]
            for item in result
            if isinstance(item, dict)
            and item.get("type") == "text"
            and isinstance(item.get("text"), str)
        ]
        if len(text_blocks) == 1:
            result = text_blocks[0]
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except json.JSONDecodeError:
            pass
    if not isinstance(result, dict):
        raise HTTPException(status_code=502, detail=f"MCP tool '{name}' returned an unexpected response.")
    return result, trace_id