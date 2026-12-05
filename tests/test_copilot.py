import asyncio
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
import httpx
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool

from apps.copilot.agent import (
    CopilotConfigurationError,
    _build_tool_trace,
    _openai_endpoint,
    create_chat_model,
    run_copilot,
    run_with_tools,
)
from apps.copilot.config import CopilotSettings
from rag.retrieval.tool import get_rag_index


class FakeEmbeddingClient:
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0, float(len(text) + 1)]


class FakeChatModel:
    def bind_tools(self, tools):
        self.tools = tools
        return self

    async def ainvoke(self, messages):
        if any(isinstance(message, ToolMessage) for message in messages):
            return AIMessage(content="Boiler Feed Pump 101 has active alarm ALM-1001.")
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "search_assets",
                    "args": {"query": "Boiler Feed Pump 101"},
                    "id": "call-search-1",
                    "type": "tool_call",
                }
            ],
        )


def test_langgraph_executes_mcp_tool_and_records_trace_id():
    observed_trace_ids = []

    async def search_assets(query: str, trace_id: str | None = None) -> str:
        observed_trace_ids.append(trace_id)
        return "AST-BFP-101"

    tool = StructuredTool.from_function(
        coroutine=search_assets,
        name="search_assets",
        description="Search refinery assets.",
    )
    result = asyncio.run(
        run_with_tools(
            "Prepare an incident for Boiler Feed Pump 101.",
            FakeChatModel(),
            [tool],
            trace_id="trace-test-001",
        )
    )

    assert result.answer == "Boiler Feed Pump 101 has active alarm ALM-1001."
    assert result.discovered_tools == ["search_assets"]
    assert observed_trace_ids == ["trace-test-001"]
    assert result.tool_trace[0]["status"] == "success"
    assert result.tool_trace[0]["result"] == "AST-BFP-101"


def test_langgraph_includes_previous_session_turns():
    captured = {}

    class HistoryModel:
        def bind_tools(self, tools):
            return self

        async def ainvoke(self, messages):
            captured["messages"] = messages
            return AIMessage(content="The alarm ID was ALM-1001.")

    async def unused_tool(query: str) -> str:
        return query

    tool = StructuredTool.from_function(
        coroutine=unused_tool,
        name="unused_tool",
        description="A tool for graph setup.",
    )
    history = [
        {"role": "user", "content": "Which pump alarm was critical?"},
        {"role": "assistant", "content": "ALM-1001 was critical."},
    ]

    result = asyncio.run(
        run_with_tools(
            "What was its ID?",
            HistoryModel(),
            [tool],
            history=history,
        )
    )

    messages = captured["messages"]
    assert [message.content for message in messages[1:]] == [
        "Which pump alarm was critical?",
        "ALM-1001 was critical.",
        "What was its ID?",
    ]
    assert result.answer == "The alarm ID was ALM-1001."


def test_rag_tool_trace_retains_parseable_citations():
    rag_payload = json.dumps({
        "results": [{
            "citation": "[SOP-BFP-002#chunk-1]",
            "document_id": "SOP-BFP-002",
            "title": "Boiler Feed Pump Seal Leakage Response",
            "score": 0.9,
            "text": "evidence " * 400,
        }],
    })
    messages = [
        AIMessage(
            content="",
            tool_calls=[{
                "name": "search_support_documents",
                "args": {"query": "pump seal"},
                "id": "call-rag-1",
                "type": "tool_call",
            }],
        ),
        ToolMessage(content=rag_payload, tool_call_id="call-rag-1"),
    ]

    trace = _build_tool_trace(messages)

    assert json.loads(trace[0]["result"])["results"][0]["citation"] == "[SOP-BFP-002#chunk-1]"


def test_run_copilot_chains_alarm_tool_with_cited_rag_tool(monkeypatch, tmp_path):
    class CombinedModel:
        def bind_tools(self, tools):
            self.tools = tools
            return self

        async def ainvoke(self, messages):
            tool_messages = [message for message in messages if isinstance(message, ToolMessage)]
            if not tool_messages:
                return AIMessage(
                    content="",
                    tool_calls=[{
                        "name": "list_alarms",
                        "args": {"site": "EastRefinery", "status": "active"},
                        "id": "call-alarm-1",
                        "type": "tool_call",
                    }],
                )
            if len(tool_messages) == 1:
                return AIMessage(
                    content="",
                    tool_calls=[{
                        "name": "search_support_documents",
                        "args": {
                            "query": "Boiler Feed Pump seal leakage response",
                            "asset_id": "AST-BFP-101",
                        },
                        "id": "call-rag-1",
                        "type": "tool_call",
                    }],
                )
            rag_result = json.loads(tool_messages[-1].content)
            citation = rag_result["citations"][0]
            return AIMessage(content=f"Follow the procedure. See {citation}.")

    async def list_alarms(site: str | None = None, status: str | None = None) -> str:
        return "Active alarm ALM-1001 for Boiler Feed Pump 101, AST-BFP-101."

    alarm_tool = StructuredTool.from_function(
        coroutine=list_alarms,
        name="list_alarms",
        description="List alarms for a site.",
    )

    class FakeMCPClient:
        def __init__(self, connections):
            self.connections = connections

        async def get_tools(self):
            return [alarm_tool]

    monkeypatch.setattr("apps.copilot.agent.MultiServerMCPClient", FakeMCPClient)
    monkeypatch.setenv("RAG_CHROMA_PATH", str(tmp_path / "chroma"))
    monkeypatch.setattr("rag.retrieval.tool.create_embedding_client", lambda settings, model: FakeEmbeddingClient())
    get_rag_index.cache_clear()
    settings = CopilotSettings(
        openai_api_key="test-key",
        base_url="https://foundry.example/api/projects/demo",
        model_deployment="gpt-6-luna",
        alarm_api_base_url="http://127.0.0.1:8000",
        alarm_api_token="demo-token",
        alarm_api_timeout_seconds=5,
        alarm_api_max_retries=2,
    )

    result = asyncio.run(
        run_copilot(
            "Investigate the active pump alarm and find its procedure.",
            settings=settings,
            model=CombinedModel(),
        )
    )

    assert result.discovered_tools == ["list_alarms", "search_support_documents"]
    assert [entry["tool"] for entry in result.tool_trace] == [
        "list_alarms",
        "search_support_documents",
    ]
    assert result.tool_trace[-1]["status"] == "success"
    assert "[SOP-BFP-002#chunk-" in result.answer
    get_rag_index.cache_clear()


def test_end_to_end_real_mcp_api_and_rag_workflow(monkeypatch, tmp_path):
    class EndToEndModel:
        def bind_tools(self, tools):
            self.tools = tools
            return self

        async def ainvoke(self, messages):
            tool_messages = [message for message in messages if isinstance(message, ToolMessage)]
            if not tool_messages:
                return AIMessage(
                    content="",
                    tool_calls=[{
                        "name": "search_assets",
                        "args": {"query": "Boiler Feed Pump 101"},
                        "id": "e2e-search-asset",
                        "type": "tool_call",
                    }],
                )

            def payload(message):
                content = message.content
                if isinstance(content, list):
                    content = "".join(
                        block.get("text", "") if isinstance(block, dict) else str(block)
                        for block in content
                    )
                return json.loads(content)

            if len(tool_messages) == 1:
                asset = payload(tool_messages[-1])["results"][0]
                return AIMessage(
                    content="",
                    tool_calls=[{
                        "name": "list_alarms",
                        "args": {"asset_id": asset["asset_id"], "status": "active"},
                        "id": "e2e-list-alarms",
                        "type": "tool_call",
                    }],
                )
            if len(tool_messages) == 2:
                alarms = payload(tool_messages[-1])["data"]
                alarm = next(row for row in alarms if row["alarm_id"] == "ALM-1007")
                return AIMessage(
                    content="",
                    tool_calls=[{
                        "name": "search_support_documents",
                        "args": {
                            "query": "Boiler Feed Pump seal leakage response",
                            "asset_id": alarm["asset_id"],
                        },
                        "id": "e2e-rag-search",
                        "type": "tool_call",
                    }],
                )

            retrieval = payload(tool_messages[-1])
            citation = retrieval["citations"][0]
            return AIMessage(content=f"ALM-1007 is active. Follow the cited procedure: {citation}.")

    project_root = Path(__file__).resolve().parents[1]
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]

    api_process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "apps.alarm_api.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "error",
        ],
        cwd=project_root,
        env={**os.environ, "ALARM_API_TOKEN": "demo-token"},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 10
        while True:
            if api_process.poll() is not None:
                raise AssertionError("Alarm API process exited before becoming healthy.")
            try:
                response = httpx.get(f"http://127.0.0.1:{port}/health", timeout=0.25)
                if response.status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            if time.monotonic() >= deadline:
                raise AssertionError("Alarm API did not become healthy within 10 seconds.")
            time.sleep(0.1)

        monkeypatch.setenv("RAG_CHROMA_PATH", str(tmp_path / "e2e-chroma"))
        monkeypatch.setattr(
            "rag.retrieval.tool.create_embedding_client",
            lambda settings, model: FakeEmbeddingClient(),
        )
        get_rag_index.cache_clear()
        settings = CopilotSettings(
            openai_api_key="test-key",
            base_url="https://foundry.example/api/projects/demo",
            model_deployment="test-model",
            alarm_api_base_url=f"http://127.0.0.1:{port}",
            alarm_api_token="demo-token",
            alarm_api_timeout_seconds=5,
            alarm_api_max_retries=0,
        )

        result = asyncio.run(
            run_copilot(
                "Investigate the active seal alarm on Boiler Feed Pump 101 and find the procedure.",
                trace_id="trace-e2e-001",
                settings=settings,
                model=EndToEndModel(),
            )
        )

        assert {"search_assets", "list_alarms", "search_tickets", "create_ticket"} <= set(result.discovered_tools)
        assert [entry["tool"] for entry in result.tool_trace] == [
            "search_assets",
            "list_alarms",
            "search_support_documents",
        ]
        assert all(entry["status"] == "success" for entry in result.tool_trace)
        assert "ALM-1007" in result.answer
        assert "[SOP-BFP-002#chunk-" in result.answer
        assert result.trace_id == "trace-e2e-001"
    finally:
        get_rag_index.cache_clear()
        api_process.terminate()
        try:
            api_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            api_process.kill()
            api_process.wait(timeout=5)


def test_final_answer_ignores_reasoning_and_metadata_blocks():
    class ResponsesModel:
        def bind_tools(self, tools):
            return self

        async def ainvoke(self, messages):
            return AIMessage(
                content=[
                    {"type": "reasoning", "encrypted_content": "do-not-return"},
                    {"type": "text", "text": "There are three P1 alarms."},
                ]
            )

    async def unused_tool(query: str) -> str:
        return query

    tool = StructuredTool.from_function(
        coroutine=unused_tool,
        name="unused_tool",
        description="A tool for graph setup.",
    )
    result = asyncio.run(run_with_tools("Summarize alarms.", ResponsesModel(), [tool]))

    assert result.answer == "There are three P1 alarms."
    assert "do-not-return" not in result.answer
    assert "reasoning" not in result.answer


def test_openai_key_is_required_for_real_model():
    settings = CopilotSettings(
        openai_api_key=None,
        base_url="https://foundry.example/api/projects/demo",
        model_deployment="gpt-6-luna",
        alarm_api_base_url="http://127.0.0.1:8000",
        alarm_api_token="demo-token",
        alarm_api_timeout_seconds=5,
        alarm_api_max_retries=2,
    )

    with pytest.raises(CopilotConfigurationError, match="OPENAI_API_KEY"):
        asyncio.run(run_copilot("Find the highest priority alarm.", settings=settings))


def test_base_url_and_model_deployment_are_supported(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("BASE_URL", "https://foundry.example/api/projects/demo")
    monkeypatch.setenv("MODEL_DEPLOYMENT", "gpt-6-luna")

    settings = CopilotSettings.from_env()

    assert settings.base_url == "https://foundry.example/api/projects/demo"
    assert settings.model_deployment == "gpt-6-luna"


def test_foundry_project_url_uses_openai_responses_path():
    endpoint, query = _openai_endpoint("https://foundry.example/api/projects/demo")

    assert endpoint == "https://foundry.example/api/projects/demo/openai/v1/"
    assert query == {"api-version": "v1"}


def test_mcp_child_environment_does_not_receive_openai_key():
    settings = CopilotSettings(
        openai_api_key="test-key",
        base_url="https://foundry.example/api/projects/test-project",
        model_deployment="gpt-6-luna",
        alarm_api_base_url="http://127.0.0.1:8000",
        alarm_api_token="demo-token",
        alarm_api_timeout_seconds=5,
        alarm_api_max_retries=2,
    )

    connection = settings.mcp_connections()["alarm"]
    assert connection["transport"] == "stdio"
    assert connection["env"]["ALARM_API_TOKEN"] == "demo-token"
    assert "OPENAI_API_KEY" not in connection["env"]


def test_chat_model_receives_key_base_url_and_deployment(monkeypatch):
    captured = {}

    def fake_chat_openai(**kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr("apps.copilot.agent.ChatOpenAI", fake_chat_openai)
    settings = CopilotSettings(
        openai_api_key="test-key",
        base_url="https://foundry.example/api/projects/demo",
        model_deployment="gpt-6-luna",
        alarm_api_base_url="http://127.0.0.1:8000",
        alarm_api_token="demo-token",
        alarm_api_timeout_seconds=5,
        alarm_api_max_retries=2,
    )

    create_chat_model(settings)

    assert captured["api_key"] == "test-key"
    assert captured["base_url"] == "https://foundry.example/api/projects/demo/openai/v1/"
    assert captured["model"] == "gpt-6-luna"
    assert captured["default_query"] == {"api-version": "v1"}
    assert captured["use_responses_api"] is True