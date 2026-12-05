from typing import Any

from mcp.server.fastmcp import FastMCP

from apps.alarm_mcp.alarm_client import AlarmApiClient
from apps.alarm_mcp.config import Settings


def create_server(api_client: AlarmApiClient | None = None) -> FastMCP:
    client = api_client or AlarmApiClient(Settings.from_env())
    server = FastMCP("alarm-management")

    @server.tool()
    async def search_assets(
        query: str,
        limit: int = 10,
        unit: str | None = None,
        site: str | None = None,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        """Search refinery assets by name, ID, or tags."""
        return await client.search_assets(query, limit, unit, site, trace_id)

    @server.tool()
    async def list_alarms(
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
        """List alarms with optional asset, site, unit, status, severity, and time filters."""
        return await client.list_alarms(
            asset_id=asset_id,
            site=site,
            unit=unit,
            status=status,
            severity=severity,
            start_time=start_time,
            end_time=end_time,
            page=page,
            page_size=page_size,
            sort_by=sort_by,
            sort_order=sort_order,
            trace_id=trace_id,
        )

    @server.tool()
    async def get_alarm(alarm_id: str, trace_id: str | None = None) -> dict[str, Any]:
        """Retrieve one alarm by its alarm ID."""
        return await client.get_alarm(alarm_id, trace_id)

    @server.tool()
    async def get_asset_metadata(asset_id: str, trace_id: str | None = None) -> dict[str, Any]:
        """Retrieve metadata for one asset by its asset ID."""
        return await client.get_asset_metadata(asset_id, trace_id)

    @server.tool()
    async def score_alarm(alarm_id: str, trace_id: str | None = None) -> dict[str, Any]:
        """Calculate the simulator's priority score for an alarm."""
        return await client.score_alarm(alarm_id, trace_id)

    @server.tool()
    async def get_recommendations(
        alarm_id: str,
        include_related: bool = True,
        include_asset_context: bool = True,
        include_historical_pattern: bool = True,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        """Get operator actions and optional context for an alarm."""
        return await client.get_recommendations(
            alarm_id=alarm_id,
            include_related=include_related,
            include_asset_context=include_asset_context,
            include_historical_pattern=include_historical_pattern,
            trace_id=trace_id,
        )

    @server.tool()
    async def search_tickets(
        query: str | None = None,
        asset_id: str | None = None,
        status: str | None = None,
        limit: int = 20,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        """Search similar support tickets by symptom, asset, or status."""
        return await client.search_tickets(query, asset_id, status, limit, trace_id)

    @server.tool()
    async def create_ticket(
        title: str,
        description: str,
        asset_id: str,
        alarm_ids: list[str],
        priority: str,
        recommended_action: str,
        citations: list[str],
        confirmed: bool,
        created_by: str = "Incident Copilot",
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a support ticket only after explicit user confirmation."""
        if not confirmed:
            raise ValueError("Explicit confirmation is required before creating a ticket.")
        ticket = {
            "title": title,
            "description": description,
            "asset_id": asset_id,
            "alarm_ids": alarm_ids,
            "priority": priority,
            "recommended_action": recommended_action,
            "citations": citations,
            "confirmed": confirmed,
            "created_by": created_by,
        }
        return await client.create_ticket(ticket, trace_id)

    return server


mcp = create_server()


if __name__ == "__main__":
    mcp.run(transport="stdio")