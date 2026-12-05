from __future__ import annotations

import os
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from itertools import combinations
from typing import Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from dotenv import load_dotenv

from apps.alarm_api.data import ALARMS, ASSETS, KPI_DEFINITIONS, TICKETS

load_dotenv()

app = FastAPI(title="Alarm Management API Simulator", version="1.0.0")
security = HTTPBearer(auto_error=False)
_calculation_jobs: dict[str, dict[str, Any]] = {}
_next_ticket_number = 2501
_severity_order = {"low": 1, "medium": 2, "high": 3, "critical": 4}


class TimeRange(BaseModel):
    start_time: datetime | None = None
    end_time: datetime | None = None


class AlarmSummaryRequest(BaseModel):
    asset_ids: list[str] | None = None
    site: str | None = None
    unit: str | None = None
    time_range: TimeRange | None = None
    severity: list[str] | None = None
    alarm_types: list[str] | None = None
    group_by: list[str] = Field(default_factory=list)
    kpis: list[str] = Field(default_factory=lambda: ["alarm_count"])


class AlarmTrendsRequest(BaseModel):
    asset_ids: list[str] | None = None
    site: str | None = None
    unit: str | None = None
    time_range: TimeRange | None = None
    bucket: str = "daily"
    metrics: list[str] = Field(default_factory=lambda: ["alarm_count"])


class AlarmCorrelationRequest(BaseModel):
    asset_ids: list[str] = Field(min_length=1)
    time_range: TimeRange | None = None
    correlation_method: str = "cooccurrence"
    lag_window_minutes: int = Field(default=15, ge=1, le=1440)
    severity_threshold: str = "low"
    min_support: int = Field(default=1, ge=1)


class FloodAnalysisRequest(BaseModel):
    unit: str
    time_range: TimeRange | None = None
    threshold_count: int = Field(default=10, ge=1)
    rolling_window_minutes: int = Field(default=10, ge=1, le=1440)


class RationalizationRequest(BaseModel):
    asset_ids: list[str] | None = None
    site: str | None = None
    unit: str | None = None
    time_range: TimeRange | None = None
    recurrence_threshold: int = Field(default=5, ge=1)
    stale_minutes_threshold: int = Field(default=180, ge=1)


class AlarmIdRequest(BaseModel):
    alarm_id: str


class RecommendationsRequest(AlarmIdRequest):
    include_related: bool = True
    include_asset_context: bool = True
    include_historical_pattern: bool = True


class CalculationGenerateRequest(BaseModel):
    calculation_type: Literal[
        "alarm_flood_index",
        "critical_alarm_density",
        "nuisance_alarm_score",
        "operator_response_efficiency",
    ]
    filters: dict[str, Any] = Field(default_factory=dict)


class CalculationExecuteRequest(BaseModel):
    calculation_id: str
    filters: dict[str, Any] = Field(default_factory=dict)


class TicketCreateRequest(BaseModel):
    title: str = Field(min_length=8, max_length=180)
    description: str = Field(min_length=12, max_length=5000)
    asset_id: str = Field(min_length=1)
    alarm_ids: list[str] = Field(default_factory=list, max_length=20)
    priority: Literal["P1", "P2", "P3", "P4"]
    recommended_action: str = Field(min_length=5, max_length=2000)
    citations: list[str] = Field(default_factory=list, max_length=20)
    created_by: str = Field(default="Incident Copilot", min_length=2, max_length=80)
    confirmed: bool


def require_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> None:
    expected_token = os.getenv("ALARM_API_TOKEN", "demo-token")
    if credentials is None or credentials.credentials != expected_token:
        raise HTTPException(status_code=401, detail="A valid bearer token is required.")


@app.middleware("http")
async def propagate_trace_headers(request: Request, call_next):
    response = await call_next(request)
    for header_name in ("trace_id", "x-client-id", "x-metadata-tag"):
        header_value = request.headers.get(header_name)
        if header_value:
            response.headers[header_name] = header_value
    return response


def _parse_datetime(value: str | datetime | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        parsed = value
    else:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _matches_time(alarm: dict[str, Any], time_range: TimeRange | None) -> bool:
    if time_range is None:
        return True
    alarm_time = _parse_datetime(alarm["start_time"])
    start = _parse_datetime(time_range.start_time)
    end = _parse_datetime(time_range.end_time)
    return not ((start and alarm_time < start) or (end and alarm_time > end))


def _filter_alarms(
    *,
    asset_ids: list[str] | None = None,
    site: str | None = None,
    unit: str | None = None,
    status: str | None = None,
    severity: list[str] | None = None,
    alarm_types: list[str] | None = None,
    time_range: TimeRange | None = None,
) -> list[dict[str, Any]]:
    rows = ALARMS
    if asset_ids:
        rows = [row for row in rows if row["asset_id"] in asset_ids]
    if site:
        rows = [row for row in rows if row["site"].casefold() == site.casefold()]
    if unit:
        rows = [row for row in rows if row["unit"].casefold() == unit.casefold()]
    if status:
        rows = [row for row in rows if row["status"].casefold() == status.casefold()]
    if severity:
        allowed = {value.casefold() for value in severity}
        rows = [row for row in rows if row["severity"].casefold() in allowed]
    if alarm_types:
        allowed_types = {value.casefold() for value in alarm_types}
        rows = [row for row in rows if row["alarm_type"].casefold() in allowed_types]
    return [row for row in rows if _matches_time(row, time_range)]


def _asset_or_404(asset_id: str) -> dict[str, Any]:
    asset = next((row for row in ASSETS if row["asset_id"] == asset_id), None)
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset '{asset_id}' was not found.")
    return asset


def _alarm_or_404(alarm_id: str) -> dict[str, Any]:
    alarm = next((row for row in ALARMS if row["alarm_id"] == alarm_id), None)
    if alarm is None:
        raise HTTPException(status_code=404, detail=f"Alarm '{alarm_id}' was not found.")
    return alarm


def _paginate(rows: list[dict[str, Any]], page: int, page_size: int) -> dict[str, Any]:
    start = (page - 1) * page_size
    return {
        "data": rows[start : start + page_size],
        "page": page,
        "page_size": page_size,
        "total": len(rows),
        "total_pages": (len(rows) + page_size - 1) // page_size,
    }


def _summary_metrics(rows: list[dict[str, Any]]) -> dict[str, float | int]:
    names = Counter(row["alarm_name"] for row in rows)
    recurring = sum(count > 1 for count in names.values())
    recurring_alarm_count = sum(count for count in names.values() if count > 1)
    return {
        "alarm_count": len(rows),
        "critical_count": sum(row["severity"] == "critical" for row in rows),
        "recurring_rate": round(recurring / len(names), 4) if names else 0.0,
        "suppression_candidate_rate": round(recurring_alarm_count / len(rows), 4) if rows else 0.0,
        "avg_ack_delay": round(sum(row["ack_delay_minutes"] for row in rows) / len(rows), 2) if rows else 0.0,
    }


def _peak_alarm_count(rows: list[dict[str, Any]], window_minutes: int) -> int:
    ordered = sorted(rows, key=lambda row: _parse_datetime(row["start_time"]))
    window = timedelta(minutes=window_minutes)
    peak = 0
    for index, first in enumerate(ordered):
        first_time = _parse_datetime(first["start_time"])
        count = sum(
            _parse_datetime(row["start_time"]) <= first_time + window
            for row in ordered[index:]
        )
        peak = max(peak, count)
    return peak


def _group_rows(rows: list[dict[str, Any]], group_by: list[str]) -> list[dict[str, Any]]:
    allowed_fields = {"asset_id", "asset_name", "alarm_name", "severity", "status", "unit", "site", "alarm_type"}
    invalid = sorted(set(group_by) - allowed_fields)
    if invalid:
        raise HTTPException(status_code=422, detail=f"Unsupported group_by field(s): {', '.join(invalid)}")
    if not group_by:
        return [{"metrics": _summary_metrics(rows)}]
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[tuple(row[field] for field in group_by)].append(row)
    result = []
    for values, group in sorted(groups.items(), key=lambda item: tuple(str(v) for v in item[0])):
        result.append({**dict(zip(group_by, values)), "metrics": _summary_metrics(group)})
    return result


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "alarm-management-api-simulator"}


@app.get("/assets/search", dependencies=[Depends(require_auth)])
def search_assets(
    query: str = Query(min_length=1),
    limit: int = Query(default=10, ge=1, le=100),
    unit: str | None = None,
    site: str | None = None,
) -> dict[str, Any]:
    needle = query.casefold()
    matches = []
    for asset in ASSETS:
        searchable = " ".join([asset["asset_name"], asset["asset_id"], *asset["tags"]]).casefold()
        if needle in searchable and (not unit or asset["unit"].casefold() == unit.casefold()) and (not site or asset["site"].casefold() == site.casefold()):
            matches.append({key: value for key, value in asset.items() if key != "tags"})
    return {"results": matches[:limit], "total": len(matches), "query": query}


@app.get("/assets/{asset_id}/metadata", dependencies=[Depends(require_auth)])
def get_asset_metadata(asset_id: str) -> dict[str, Any]:
    asset = _asset_or_404(asset_id)
    return {"asset_id": asset_id, "asset_name": asset["asset_name"], "metadata": asset}


@app.get("/alarms", dependencies=[Depends(require_auth)])
def list_alarms(
    asset_id: str | None = None,
    site: str | None = None,
    unit: str | None = None,
    status: str | None = None,
    severity: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    sort_by: str = "start_time",
    sort_order: str = "desc",
) -> dict[str, Any]:
    rows = _filter_alarms(
        asset_ids=[asset_id] if asset_id else None,
        site=site,
        unit=unit,
        status=status,
        severity=[severity] if severity else None,
        time_range=TimeRange(start_time=start_time, end_time=end_time),
    )
    allowed_sort_fields = {"start_time", "severity", "status", "alarm_name", "asset_name"}
    if sort_by not in allowed_sort_fields:
        raise HTTPException(status_code=422, detail=f"Unsupported sort_by field: {sort_by}")
    if sort_order not in {"asc", "desc"}:
        raise HTTPException(status_code=422, detail="sort_order must be 'asc' or 'desc'.")
    if sort_by == "start_time":
        key = lambda row: _parse_datetime(row[sort_by])
    elif sort_by == "severity":
        key = lambda row: _severity_order[row[sort_by]]
    else:
        key = lambda row: row[sort_by].casefold()
    rows = sorted(rows, key=key, reverse=sort_order == "desc")
    return _paginate(rows, page, page_size)


@app.get("/alarms/{alarm_id}", dependencies=[Depends(require_auth)])
def get_alarm(alarm_id: str) -> dict[str, Any]:
    return _alarm_or_404(alarm_id)


@app.post("/alarms/summary", dependencies=[Depends(require_auth)])
def alarm_summary(payload: AlarmSummaryRequest) -> dict[str, Any]:
    rows = _filter_alarms(
        asset_ids=payload.asset_ids,
        site=payload.site,
        unit=payload.unit,
        severity=payload.severity,
        alarm_types=payload.alarm_types,
        time_range=payload.time_range,
    )
    return {"groups": _group_rows(rows, payload.group_by), "total_alarms": len(rows), "requested_kpis": payload.kpis}


@app.post("/alarms/trends", dependencies=[Depends(require_auth)])
def alarm_trends(payload: AlarmTrendsRequest) -> dict[str, Any]:
    if payload.bucket not in {"hourly", "daily", "weekly", "monthly"}:
        raise HTTPException(status_code=422, detail="bucket must be hourly, daily, weekly, or monthly.")
    rows = _filter_alarms(
        asset_ids=payload.asset_ids,
        site=payload.site,
        unit=payload.unit,
        time_range=payload.time_range,
    )
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        moment = _parse_datetime(row["start_time"])
        if payload.bucket == "hourly":
            start = moment.replace(minute=0, second=0, microsecond=0)
        elif payload.bucket == "daily":
            start = moment.replace(hour=0, minute=0, second=0, microsecond=0)
        elif payload.bucket == "weekly":
            start = (moment - timedelta(days=moment.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            start = moment.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        buckets[start.isoformat()].append(row)
    trends = []
    for bucket_start, bucket_rows in sorted(buckets.items()):
        metrics = _summary_metrics(bucket_rows)
        trends.append({"bucket_start": bucket_start, **{key: metrics[key] for key in payload.metrics if key in metrics}})
    return {"bucket": payload.bucket, "metrics": payload.metrics, "trends": trends}


@app.post("/alarms/correlation", dependencies=[Depends(require_auth)])
def alarm_correlation(payload: AlarmCorrelationRequest) -> dict[str, Any]:
    if payload.correlation_method not in {"cooccurrence", "same_alarm_name"}:
        raise HTTPException(status_code=422, detail="correlation_method must be cooccurrence or same_alarm_name.")
    rows = _filter_alarms(asset_ids=payload.asset_ids, time_range=payload.time_range)
    threshold = _severity_order.get(payload.severity_threshold.casefold())
    if threshold is None:
        raise HTTPException(status_code=422, detail="severity_threshold must be low, medium, high, or critical.")
    rows = [row for row in rows if _severity_order[row["severity"]] >= threshold]
    pairs: dict[tuple[str, str, str], list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    for left, right in combinations(rows, 2):
        if left["asset_id"] == right["asset_id"] or left["alarm_name"] != right["alarm_name"]:
            continue
        lag = abs((_parse_datetime(left["start_time"]) - _parse_datetime(right["start_time"])).total_seconds()) / 60
        if lag <= payload.lag_window_minutes:
            asset_pair = tuple(sorted((left["asset_id"], right["asset_id"])))
            pairs[(left["alarm_name"], asset_pair[0], asset_pair[1])].append((left, right))
    correlations = [
        {"alarm_name": name, "asset_ids": [asset_a, asset_b], "support": len(events), "alarm_pairs": [[left["alarm_id"], right["alarm_id"]] for left, right in events]}
        for (name, asset_a, asset_b), events in pairs.items()
        if len(events) >= payload.min_support
    ]
    return {"correlation_method": payload.correlation_method, "correlations": correlations}


@app.post("/alarms/flood-analysis", dependencies=[Depends(require_auth)])
def flood_analysis(payload: FloodAnalysisRequest) -> dict[str, Any]:
    rows = _filter_alarms(unit=payload.unit, time_range=payload.time_range)
    rows.sort(key=lambda row: _parse_datetime(row["start_time"]))
    window = timedelta(minutes=payload.rolling_window_minutes)
    flood_windows = []
    for index, first in enumerate(rows):
        first_time = _parse_datetime(first["start_time"])
        window_rows = [row for row in rows[index:] if _parse_datetime(row["start_time"]) <= first_time + window]
        if len(window_rows) >= payload.threshold_count:
            flood_windows.append({
                "start": first["start_time"],
                "end": window_rows[-1]["start_time"],
                "alarm_count": len(window_rows),
                "alarm_ids": [row["alarm_id"] for row in window_rows],
            })
            break
    return {"unit": payload.unit, "threshold_count": payload.threshold_count, "rolling_window_minutes": payload.rolling_window_minutes, "flood_windows": flood_windows}


@app.post("/alarms/rationalization-candidates", dependencies=[Depends(require_auth)])
def rationalization_candidates(payload: RationalizationRequest) -> dict[str, Any]:
    rows = _filter_alarms(
        asset_ids=payload.asset_ids,
        site=payload.site,
        unit=payload.unit,
        time_range=payload.time_range,
    )
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[(row["asset_id"], row["alarm_name"])].append(row)
    now = datetime.now(timezone.utc)
    candidates = []
    for (asset_id, alarm_name), group in grouped.items():
        latest = max(group, key=lambda row: _parse_datetime(row["start_time"]))
        stale_minutes = int((now - _parse_datetime(latest["start_time"])).total_seconds() / 60)
        reasons = []
        if len(group) >= payload.recurrence_threshold:
            reasons.append("recurrence_threshold_met")
        if latest["status"] == "active" and stale_minutes >= payload.stale_minutes_threshold:
            reasons.append("active_alarm_stale")
        if reasons:
            candidates.append({
                "asset_id": asset_id,
                "asset_name": latest["asset_name"],
                "alarm_name": alarm_name,
                "occurrence_count": len(group),
                "latest_status": latest["status"],
                "stale_minutes": stale_minutes,
                "reasons": reasons,
            })
    return {"candidates": candidates, "total": len(candidates)}


@app.post("/alarms/priority-score", dependencies=[Depends(require_auth)])
def priority_score(payload: AlarmIdRequest) -> dict[str, Any]:
    alarm = _alarm_or_404(payload.alarm_id)
    severity_score = {"low": 15, "medium": 35, "high": 60, "critical": 80}[alarm["severity"]]
    score = min(100, severity_score + (20 if alarm["status"] == "active" else 0))
    priority = "P1" if score >= 80 else "P2" if score >= 60 else "P3" if score >= 35 else "P4"
    return {"alarm_id": alarm["alarm_id"], "priority_score": score, "priority": priority, "factors": {"severity": alarm["severity"], "status": alarm["status"], "asset_criticality": _asset_or_404(alarm["asset_id"])["criticality"]}}


@app.post("/recommendations/operator-actions", dependencies=[Depends(require_auth)])
def operator_recommendations(payload: RecommendationsRequest) -> dict[str, Any]:
    alarm = _alarm_or_404(payload.alarm_id)
    asset = _asset_or_404(alarm["asset_id"])
    actions = [
        "Acknowledge the alarm and verify the current operating condition.",
        f"Inspect {asset['asset_name']} using the approved site procedure.",
    ]
    if alarm["severity"] in {"high", "critical"}:
        actions.append("Notify the shift supervisor and assess whether operating limits are affected.")
    related = [row for row in ALARMS if row["asset_id"] == alarm["asset_id"] and row["alarm_name"] == alarm["alarm_name"] and row["alarm_id"] != alarm["alarm_id"]]
    return {
        "alarm_id": alarm["alarm_id"],
        "recommended_actions": actions,
        "asset_context": {"asset_id": asset["asset_id"], "asset_name": asset["asset_name"], "site": asset["site"], "unit": asset["unit"]} if payload.include_asset_context else None,
        "related_alarms": [row["alarm_id"] for row in related] if payload.include_related else [],
        "historical_pattern": {"matching_alarm_count": len(related) + 1, "recurring": bool(related)} if payload.include_historical_pattern else None,
    }


@app.post("/calculation-code/generate", dependencies=[Depends(require_auth)])
def generate_calculation(payload: CalculationGenerateRequest) -> dict[str, Any]:
    calculation_id = f"CALC-{uuid.uuid4().hex[:12].upper()}"
    _calculation_jobs[calculation_id] = {"calculation_type": payload.calculation_type, "filters": payload.filters}
    return {"calculation_id": calculation_id, "calculation_type": payload.calculation_type, "status": "ready"}


@app.post("/calculation-code/execute", dependencies=[Depends(require_auth)])
def execute_calculation(payload: CalculationExecuteRequest) -> dict[str, Any]:
    job = _calculation_jobs.get(payload.calculation_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Calculation '{payload.calculation_id}' was not found.")
    filters = {**job["filters"], **payload.filters}
    time_range = TimeRange(start_time=filters.get("start_time"), end_time=filters.get("end_time"))
    rows = _filter_alarms(unit=filters.get("unit"), site=filters.get("site"), time_range=time_range)
    calculation_type = job["calculation_type"]
    if calculation_type == "critical_alarm_density":
        critical_count = sum(row["severity"] == "critical" for row in rows)
        asset_count = len({row["asset_id"] for row in rows})
        result = {"critical_alarm_count": critical_count, "asset_count": asset_count, "critical_alarm_density": round(critical_count / asset_count, 2) if asset_count else 0.0}
    elif calculation_type == "nuisance_alarm_score":
        repeated = sum(count - 1 for count in Counter(row["alarm_name"] for row in rows).values() if count > 1)
        result = {"alarm_count": len(rows), "repeated_alarm_count": repeated, "nuisance_alarm_score": round(repeated / len(rows), 4) if rows else 0.0}
    elif calculation_type == "alarm_flood_index":
        window_minutes = max(1, int(filters.get("rolling_window_minutes", 10)))
        threshold_count = max(1, int(filters.get("threshold_count", 10)))
        peak = _peak_alarm_count(rows, window_minutes)
        result = {
            **_summary_metrics(rows),
            "alarm_flood_index": peak,
            "peak_alarm_count_in_window": peak,
            "rolling_window_minutes": window_minutes,
            "threshold_count": threshold_count,
            "threshold_met": peak >= threshold_count,
        }
    elif calculation_type == "operator_response_efficiency":
        target_minutes = max(1, int(filters.get("target_ack_delay_minutes", 10)))
        within_target = sum(row["ack_delay_minutes"] <= target_minutes for row in rows)
        result = {
            **_summary_metrics(rows),
            "operator_response_efficiency": round(within_target / len(rows), 4) if rows else 0.0,
            "within_target_count": within_target,
            "target_ack_delay_minutes": target_minutes,
        }
    else:
        result = _summary_metrics(rows)
    return {"calculation_id": payload.calculation_id, "calculation_type": calculation_type, "result": result}


@app.get("/analytics/kpi-definitions", dependencies=[Depends(require_auth)])
def kpi_definitions() -> dict[str, Any]:
    return {"definitions": KPI_DEFINITIONS}


@app.get("/tickets", dependencies=[Depends(require_auth)])
def search_tickets(
    query: str | None = None,
    asset_id: str | None = None,
    status: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    rows = TICKETS
    if asset_id:
        rows = [ticket for ticket in rows if ticket["asset_id"].casefold() == asset_id.casefold()]
    if status:
        rows = [ticket for ticket in rows if ticket["status"].casefold() == status.casefold()]
    if query:
        needle = query.casefold()
        rows = [
            ticket
            for ticket in rows
            if needle in " ".join(
                [ticket["title"], ticket["description"], ticket["asset_id"], *ticket["alarm_ids"]]
            ).casefold()
        ]
    rows = sorted(rows, key=lambda ticket: ticket["created_at"], reverse=True)
    return {"tickets": rows[:limit], "total": len(rows)}


@app.post("/tickets", status_code=201, dependencies=[Depends(require_auth)])
def create_ticket(payload: TicketCreateRequest) -> dict[str, Any]:
    global _next_ticket_number
    if not payload.confirmed:
        raise HTTPException(status_code=409, detail="Explicit confirmation is required before creating a ticket.")
    asset = _asset_or_404(payload.asset_id)
    ticket = payload.model_dump(exclude={"confirmed"})
    ticket.update(
        {
            "ticket_id": f"TKT-{_next_ticket_number}",
            "asset_name": asset["asset_name"],
            "status": "open",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    _next_ticket_number += 1
    TICKETS.append(ticket)
    return {"ticket": ticket}