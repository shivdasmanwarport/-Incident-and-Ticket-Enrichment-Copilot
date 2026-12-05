import asyncio

import httpx

from apps.alarm_api.main import app

class ApiTestClient:
    def get(self, path: str, **kwargs) -> httpx.Response:
        return self._request("GET", path, **kwargs)

    def post(self, path: str, **kwargs) -> httpx.Response:
        return self._request("POST", path, **kwargs)

    @staticmethod
    def _request(method: str, path: str, **kwargs) -> httpx.Response:
        async def send_request() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://testserver",
            ) as client:
                return await client.request(method, path, **kwargs)

        return asyncio.run(send_request())


client = ApiTestClient()
AUTH = {"Authorization": "Bearer demo-token"}


def test_health_is_public():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_alarm_routes_require_bearer_token():
    response = client.get("/assets/search", params={"query": "pump"})
    assert response.status_code == 401


def test_postman_asset_to_alarm_chain():
    asset_response = client.get("/assets/search", params={"query": "Boiler Feed Pump 101", "limit": 10}, headers=AUTH)
    assert asset_response.status_code == 200
    asset_id = asset_response.json()["results"][0]["asset_id"]
    assert asset_id == "AST-BFP-101"

    alarm_response = client.get(
        "/alarms",
        params={"asset_id": asset_id, "page": 1, "page_size": 50, "sort_by": "start_time", "sort_order": "desc"},
        headers=AUTH,
    )
    assert alarm_response.status_code == 200
    assert alarm_response.json()["data"]
    assert alarm_response.json()["data"][0]["asset_id"] == asset_id


def test_alarm_list_filters_and_paginates():
    response = client.get("/alarms", params={"site": "EastRefinery", "status": "active", "page": 1, "page_size": 2}, headers=AUTH)
    body = response.json()
    assert response.status_code == 200
    assert len(body["data"]) == 2
    assert body["total"] >= 2
    assert all(row["status"] == "active" for row in body["data"])


def test_trace_headers_are_propagated():
    trace = {**AUTH, "trace_id": "test-trace-123", "x-client-id": "pytest", "x-metadata-tag": "integration"}
    response = client.post("/alarms/priority-score", json={"alarm_id": "ALM-1001"}, headers=trace)
    assert response.status_code == 200
    assert response.headers["trace_id"] == "test-trace-123"
    assert response.headers["x-client-id"] == "pytest"
    assert response.headers["x-metadata-tag"] == "integration"


def test_summary_and_recommendations():
    summary = client.post(
        "/alarms/summary",
        json={"asset_ids": ["AST-BFP-101"], "group_by": ["alarm_name"], "kpis": ["alarm_count", "recurring_rate"]},
        headers=AUTH,
    )
    assert summary.status_code == 200
    assert summary.json()["total_alarms"] > 0
    assert any(group["alarm_name"] == "Discharge Pressure High" for group in summary.json()["groups"])

    recommendations = client.post("/recommendations/operator-actions", json={"alarm_id": "ALM-1001"}, headers=AUTH)
    assert recommendations.status_code == 200
    assert recommendations.json()["recommended_actions"]


def test_summary_computes_postman_kpis():
    response = client.post(
        "/alarms/summary",
        json={
            "asset_ids": ["AST-BFP-101"],
            "group_by": ["alarm_name"],
            "kpis": ["critical_count", "suppression_candidate_rate"],
        },
        headers=AUTH,
    )

    assert response.status_code == 200
    assert response.json()["requested_kpis"] == ["critical_count", "suppression_candidate_rate"]
    discharge_group = next(
        group for group in response.json()["groups"] if group["alarm_name"] == "Discharge Pressure High"
    )
    assert discharge_group["metrics"]["critical_count"] == 1
    assert discharge_group["metrics"]["suppression_candidate_rate"] == 1.0


def test_remaining_postman_api_endpoints():
    metadata = client.get("/assets/AST-BFP-101/metadata", headers=AUTH)
    assert metadata.status_code == 200
    assert metadata.json()["metadata"]["criticality"] == "critical"

    detail = client.get("/alarms/ALM-1001", headers=AUTH)
    assert detail.status_code == 200
    assert detail.json()["alarm_id"] == "ALM-1001"

    time_range = {"start_time": "2026-05-01T00:00:00Z", "end_time": "2026-07-01T00:00:00Z"}
    trends = client.post(
        "/alarms/trends",
        json={"asset_ids": ["AST-BFP-101"], "time_range": time_range, "bucket": "daily", "metrics": ["alarm_count", "avg_ack_delay"]},
        headers=AUTH,
    )
    assert trends.status_code == 200
    assert trends.json()["trends"]

    correlation = client.post(
        "/alarms/correlation",
        json={"asset_ids": ["AST-BFP-101", "AST-BFP-102"], "time_range": time_range, "lag_window_minutes": 15, "severity_threshold": "medium", "min_support": 1},
        headers=AUTH,
    )
    assert correlation.status_code == 200
    assert correlation.json()["correlations"]

    flood = client.post(
        "/alarms/flood-analysis",
        json={"unit": "Unit 2", "time_range": time_range, "threshold_count": 10, "rolling_window_minutes": 10},
        headers=AUTH,
    )
    assert flood.status_code == 200
    assert "flood_windows" in flood.json()

    candidates = client.post(
        "/alarms/rationalization-candidates",
        json={"asset_ids": ["AST-BFP-101"], "time_range": time_range, "recurrence_threshold": 3, "stale_minutes_threshold": 180},
        headers=AUTH,
    )
    assert candidates.status_code == 200
    assert candidates.json()["candidates"]

    definitions = client.get("/analytics/kpi-definitions", headers=AUTH)
    assert definitions.status_code == 200
    assert any(item["name"] == "alarm_count" for item in definitions.json()["definitions"])


def test_unknown_alarm_returns_not_found():
    response = client.get("/alarms/ALM-DOES-NOT-EXIST", headers=AUTH)
    assert response.status_code == 404


def test_ticket_search_and_confirmed_creation():
    similar = client.get("/tickets", params={"asset_id": "AST-BFP-101"}, headers=AUTH)
    assert similar.status_code == 200
    assert any(ticket["ticket_id"] == "TKT-2408" for ticket in similar.json()["tickets"])

    payload = {
        "title": "Investigate new boiler feed pump seal alarm",
        "description": "Review active seal leakage alarm ALM-1007 and related equipment history.",
        "asset_id": "AST-BFP-101",
        "alarm_ids": ["ALM-1007"],
        "priority": "P1",
        "recommended_action": "Notify the shift supervisor and follow the approved procedure.",
        "citations": ["[SOP-BFP-002#chunk-1]"],
        "confirmed": False,
    }
    blocked = client.post("/tickets", json=payload, headers=AUTH)
    assert blocked.status_code == 409

    payload["confirmed"] = True
    created = client.post("/tickets", json=payload, headers=AUTH)
    assert created.status_code == 201
    assert created.json()["ticket"]["ticket_id"].startswith("TKT-")
    assert created.json()["ticket"]["citations"] == ["[SOP-BFP-002#chunk-1]"]


def test_calculation_can_be_generated_then_executed():
    generated = client.post(
        "/calculation-code/generate",
        json={"calculation_type": "alarm_flood_index", "filters": {"unit": "Unit 2"}},
        headers=AUTH,
    )
    assert generated.status_code == 200
    calculation_id = generated.json()["calculation_id"]
    executed = client.post("/calculation-code/execute", json={"calculation_id": calculation_id}, headers=AUTH)
    assert executed.status_code == 200
    assert executed.json()["result"]["alarm_count"] > 0
    assert "alarm_flood_index" in executed.json()["result"]


def test_postman_calculation_types_return_their_named_metrics():
    cases = [
        (
            "alarm_flood_index",
            {"unit": "Unit 2", "rolling_window_minutes": 15, "threshold_count": 2},
            "alarm_flood_index",
            2,
        ),
        (
            "critical_alarm_density",
            {"unit": "Unit 3"},
            "critical_alarm_density",
            1.0,
        ),
        (
            "nuisance_alarm_score",
            {"unit": "Unit 2"},
            "nuisance_alarm_score",
            0.5,
        ),
        (
            "operator_response_efficiency",
            {"unit": "Unit 2"},
            "operator_response_efficiency",
            0.75,
        ),
    ]

    for calculation_type, filters, metric, expected in cases:
        generated = client.post(
            "/calculation-code/generate",
            json={"calculation_type": calculation_type, "filters": filters},
            headers=AUTH,
        )
        assert generated.status_code == 200
        executed = client.post(
            "/calculation-code/execute",
            json={"calculation_id": generated.json()["calculation_id"]},
            headers=AUTH,
        )
        assert executed.status_code == 200
        assert executed.json()["result"][metric] == expected


def test_unknown_calculation_type_is_rejected():
    response = client.post(
        "/calculation-code/generate",
        json={"calculation_type": "unsupported_metric"},
        headers=AUTH,
    )

    assert response.status_code == 422


