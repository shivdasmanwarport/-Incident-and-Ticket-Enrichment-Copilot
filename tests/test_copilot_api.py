import asyncio

import httpx

from apps.copilot.main import app


def request(method: str, path: str, **kwargs) -> httpx.Response:
    async def send() -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def test_vite_origin_is_allowed_by_cors():
    response = request(
        "OPTIONS",
        "/workspace/alarms",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_chat_endpoint_passes_session_history_to_copilot(monkeypatch):
    received = {}

    async def fake_run_copilot(message, trace_id=None, *, history=None):
        received.update(message=message, trace_id=trace_id, history=history)
        return type(
            "Result",
            (),
            {
                "answer": "The earlier alarm was ALM-1001.",
                "trace_id": trace_id or "trace-history",
                "discovered_tools": [],
                "tool_trace": [],
            },
        )()

    monkeypatch.setattr("apps.copilot.main.run_copilot", fake_run_copilot)
    history = [
        {"role": "user", "content": "Which pump alarm was critical?"},
        {"role": "assistant", "content": "ALM-1001 was critical."},
    ]

    response = request(
        "POST",
        "/chat",
        json={"message": "What was its ID?", "trace_id": "trace-history", "history": history},
    )

    assert response.status_code == 200
    assert received == {
        "message": "What was its ID?",
        "trace_id": "trace-history",
        "history": history,
    }


def test_chat_endpoint_limits_history_length():
    response = request(
        "POST",
        "/chat",
        json={
            "message": "Continue",
            "history": [{"role": "user", "content": f"turn {index}"} for index in range(13)],
        },
    )

    assert response.status_code == 422


def test_workspace_alarm_and_ticket_reads_use_mcp(monkeypatch):
    calls = []

    async def fake_invoke(tool_name, arguments, trace_id=None):
        calls.append((tool_name, arguments))
        if tool_name == "list_alarms":
            return {"data": [{"alarm_id": "ALM-1001"}], "total": 1}, "trace-alarm"
        return {"tickets": [{"ticket_id": "TKT-2408"}], "total": 1}, "trace-ticket"

    monkeypatch.setattr("apps.copilot.main.invoke_mcp_tool", fake_invoke)

    alarms = request("GET", "/workspace/alarms")
    tickets = request("GET", "/workspace/tickets", params={"asset_id": "AST-BFP-101"})

    assert alarms.status_code == 200
    assert alarms.json()["data"][0]["alarm_id"] == "ALM-1001"
    assert tickets.status_code == 200
    assert tickets.json()["tickets"][0]["ticket_id"] == "TKT-2408"
    assert [call[0] for call in calls] == ["list_alarms", "search_tickets"]
    assert calls[1][1]["asset_id"] == "AST-BFP-101"


def test_workspace_ticket_read_accepts_json_text_from_mcp(monkeypatch):
    async def fake_invoke(tool_name, arguments, trace_id=None):
        return [
            {
                "type": "text",
                "text": '{"tickets":[{"ticket_id":"TKT-2408"}],"total":1}',
            }
        ], "trace-ticket"

    monkeypatch.setattr("apps.copilot.main.invoke_mcp_tool", fake_invoke)

    response = request("GET", "/workspace/tickets")

    assert response.status_code == 200
    assert response.json()["tickets"][0]["ticket_id"] == "TKT-2408"


def test_workspace_ticket_write_requires_and_passes_confirmation(monkeypatch):
    calls = []

    async def fake_invoke(tool_name, arguments, trace_id=None):
        calls.append((tool_name, arguments))
        return {"ticket": {"ticket_id": "TKT-2501"}}, "trace-create"

    monkeypatch.setattr("apps.copilot.main.invoke_mcp_tool", fake_invoke)
    payload = {
        "title": "Investigate boiler feed pump seal alarm",
        "description": "Review active seal leakage alarm ALM-1007 and relevant evidence.",
        "asset_id": "AST-BFP-101",
        "alarm_ids": ["ALM-1007"],
        "priority": "P1",
        "recommended_action": "Notify the shift supervisor and follow approved procedure.",
        "citations": ["[SOP-BFP-002#chunk-1]"],
        "confirmed": False,
    }

    blocked = request("POST", "/workspace/tickets", json=payload)
    assert blocked.status_code == 409
    assert calls == []

    payload["confirmed"] = True
    created = request("POST", "/workspace/tickets", json=payload)
    assert created.status_code == 201
    assert created.json()["ticket"]["ticket_id"] == "TKT-2501"
    assert calls[0][0] == "create_ticket"
    assert calls[0][1]["confirmed"] is True