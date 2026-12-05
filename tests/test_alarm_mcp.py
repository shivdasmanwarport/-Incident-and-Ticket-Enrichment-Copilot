import asyncio
import json

import httpx
from mcp.server.fastmcp.exceptions import ToolError

from apps.alarm_api.main import app as alarm_api
from apps.alarm_mcp.alarm_client import AlarmApiClient, AlarmApiError
from apps.alarm_mcp.config import Settings
from apps.alarm_mcp.server import create_server


def make_client(token: str = "demo-token") -> AlarmApiClient:
    settings = Settings(alarm_api_base_url="http://testserver", alarm_api_token=token, max_retries=0)
    transport = httpx.ASGITransport(app=alarm_api)
    return AlarmApiClient(settings, transport=transport)


def result_text(result: object) -> str:
    if isinstance(result, tuple):
        result = result[0]
    if isinstance(result, dict):
        return json.dumps(result)
    content = getattr(result, "content", None)
    if content is not None:
        return " ".join(getattr(item, "text", str(item)) for item in content)
    return str(result)


def test_mcp_tools_are_discoverable_and_typed():
    server = create_server(make_client())
    tools = asyncio.run(server.list_tools())
    names = {tool.name for tool in tools}

    assert {
        "search_assets", "list_alarms", "get_alarm", "get_asset_metadata", "score_alarm",
        "get_recommendations", "search_tickets", "create_ticket",
    } <= names
    search_tool = next(tool for tool in tools if tool.name == "search_assets")
    schema = search_tool.inputSchema
    assert "query" in schema["properties"]
    assert "query" in schema["required"]


def test_mcp_tool_calls_simulator_and_chains_asset_id():
    server = create_server(make_client())
    search_result = asyncio.run(server.call_tool("search_assets", {"query": "Boiler Feed Pump 101"}))
    search_text = result_text(search_result)
    assert "AST-BFP-101" in search_text

    alarms_result = asyncio.run(server.call_tool("list_alarms", {"asset_id": "AST-BFP-101", "page_size": 10}))
    assert "ALM-1001" in result_text(alarms_result)

    tickets_result = asyncio.run(server.call_tool("search_tickets", {"asset_id": "AST-BFP-101"}))
    assert "TKT-2408" in result_text(tickets_result)


def test_ticket_write_requires_explicit_confirmation():
    server = create_server(make_client())
    arguments = {
        "title": "Investigate boiler feed pump seal alarm",
        "description": "Review active seal leakage alarm and related evidence.",
        "asset_id": "AST-BFP-101",
        "alarm_ids": ["ALM-1007"],
        "priority": "P1",
        "recommended_action": "Notify the shift supervisor.",
        "citations": ["[SOP-BFP-002#chunk-1]"],
        "confirmed": False,
    }

    try:
        asyncio.run(server.call_tool("create_ticket", arguments))
    except ToolError as error:
        assert "Explicit confirmation is required" in str(error)
    else:
        raise AssertionError("Expected unconfirmed ticket creation to be rejected.")


def test_api_auth_errors_are_mapped_without_exposing_token():
    client = make_client(token="incorrect-secret")
    try:
        asyncio.run(client.search_assets("pump"))
    except AlarmApiError as error:
        assert error.status_code == 401
        assert "authentication failed" in str(error)
        assert "incorrect-secret" not in str(error)
    else:
        raise AssertionError("Expected the API client to reject an invalid token.")