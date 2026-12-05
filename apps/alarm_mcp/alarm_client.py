import asyncio
from typing import Any
from urllib.parse import quote

import httpx

from apps.alarm_mcp.config import Settings


class AlarmApiError(RuntimeError):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class AlarmApiClient:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.transport = transport

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.settings.alarm_api_token}",
            "x-client-id": self.settings.client_id,
            "x-metadata-tag": self.settings.metadata_tag,
        }
        if trace_id:
            headers["trace_id"] = trace_id

        query = {key: value for key, value in (params or {}).items() if value is not None}
        async with httpx.AsyncClient(
            base_url=self.settings.alarm_api_base_url,
            timeout=self.settings.timeout_seconds,
            transport=self.transport,
        ) as client:
            for attempt in range(self.settings.max_retries + 1):
                try:
                    response = await client.request(method, path, params=query, json=json_body, headers=headers)
                except httpx.TransportError as exc:
                    if attempt < self.settings.max_retries:
                        await asyncio.sleep(0.1 * (2**attempt))
                        continue
                    raise AlarmApiError(
                        f"Could not reach the Alarm API ({type(exc).__name__})."
                    ) from exc

                if response.status_code >= 500 and attempt < self.settings.max_retries:
                    await asyncio.sleep(0.1 * (2**attempt))
                    continue
                if response.is_error:
                    raise self._map_error(response)
                try:
                    payload = response.json()
                except ValueError as exc:
                    raise AlarmApiError("The Alarm API returned invalid JSON.", response.status_code) from exc
                if not isinstance(payload, dict):
                    raise AlarmApiError("The Alarm API returned an unexpected response shape.", response.status_code)
                return payload

        raise AlarmApiError("The Alarm API request failed after retries.")

    @staticmethod
    def _map_error(response: httpx.Response) -> AlarmApiError:
        try:
            body = response.json()
        except ValueError:
            body = {}
        detail = body.get("detail") if isinstance(body, dict) else None
        if response.status_code == 401:
            message = "Alarm API authentication failed; check ALARM_API_TOKEN."
        elif response.status_code == 404:
            message = str(detail or "The requested Alarm API resource was not found.")
        elif response.status_code == 422:
            message = str(detail or "The Alarm API rejected the request parameters.")
        elif response.status_code >= 500:
            message = "The Alarm API is temporarily unavailable."
        else:
            message = str(detail or f"Alarm API request failed with status {response.status_code}.")
        return AlarmApiError(message, response.status_code)

    async def search_assets(
        self,
        query: str,
        limit: int = 10,
        unit: str | None = None,
        site: str | None = None,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/assets/search",
            params={"query": query, "limit": limit, "unit": unit, "site": site},
            trace_id=trace_id,
        )

    async def list_alarms(
        self,
        asset_id: str | None = None,
        site: str | None = None,
        unit: str | None = None,
        status: str | None = None,
        severity: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        page: int = 1,
        page_size: int = 50,
        sort_by: str = "start_time",
        sort_order: str = "desc",
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/alarms",
            params={
                "asset_id": asset_id,
                "site": site,
                "unit": unit,
                "status": status,
                "severity": severity,
                "start_time": start_time,
                "end_time": end_time,
                "page": page,
                "page_size": page_size,
                "sort_by": sort_by,
                "sort_order": sort_order,
            },
            trace_id=trace_id,
        )

    async def get_alarm(self, alarm_id: str, trace_id: str | None = None) -> dict[str, Any]:
        return await self._request_json(
            "GET", f"/alarms/{quote(alarm_id, safe='')}", trace_id=trace_id
        )

    async def get_asset_metadata(self, asset_id: str, trace_id: str | None = None) -> dict[str, Any]:
        return await self._request_json(
            "GET", f"/assets/{quote(asset_id, safe='')}/metadata", trace_id=trace_id
        )

    async def score_alarm(self, alarm_id: str, trace_id: str | None = None) -> dict[str, Any]:
        return await self._request_json(
            "POST", "/alarms/priority-score", json_body={"alarm_id": alarm_id}, trace_id=trace_id
        )

    async def get_recommendations(
        self,
        alarm_id: str,
        include_related: bool = True,
        include_asset_context: bool = True,
        include_historical_pattern: bool = True,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        return await self._request_json(
            "POST",
            "/recommendations/operator-actions",
            json_body={
                "alarm_id": alarm_id,
                "include_related": include_related,
                "include_asset_context": include_asset_context,
                "include_historical_pattern": include_historical_pattern,
            },
            trace_id=trace_id,
        )

    async def search_tickets(
        self,
        query: str | None = None,
        asset_id: str | None = None,
        status: str | None = None,
        limit: int = 20,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/tickets",
            params={"query": query, "asset_id": asset_id, "status": status, "limit": limit},
            trace_id=trace_id,
        )

    async def create_ticket(self, ticket: dict[str, Any], trace_id: str | None = None) -> dict[str, Any]:
        return await self._request_json("POST", "/tickets", json_body=ticket, trace_id=trace_id)