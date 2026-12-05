# API Integration

## Alarm simulator

The FastAPI simulator in `apps/alarm_api/` is the MCP server's only alarm/ticket source. All routes except `GET /health` require `Authorization: Bearer <ALARM_API_TOKEN>`; the local default is `demo-token`. The Postman baseline, focused scenarios, and ten chaining flows are in `postman/`.

| Operation | Method and path | Behavior |
| --- | --- | --- |
| Health | `GET /health` | Public liveness response. |
| Asset search | `GET /assets/search` | Name/ID/tag substring search; optional `unit`, `site`, and bounded `limit`. |
| Asset metadata | `GET /assets/{asset_id}/metadata` | Returns the selected asset and its metadata. |
| Alarm list | `GET /alarms` | Filters by asset/site/unit/status/severity/time; pagination and allow-listed sorting. |
| Alarm detail | `GET /alarms/{alarm_id}` | Returns one alarm or 404. |
| Summary | `POST /alarms/summary` | Optional asset/site/unit/time/severity/type filters and grouped metrics. |
| Trends | `POST /alarms/trends` | Hourly, daily, weekly, or monthly buckets. |
| Correlation | `POST /alarms/correlation` | Correlates matching alarm names across assets within a bounded lag window. |
| Flood analysis | `POST /alarms/flood-analysis` | Finds the first window meeting its count threshold. |
| Rationalization | `POST /alarms/rationalization-candidates` | Flags recurring or stale active alarm groups. |
| Priority | `POST /alarms/priority-score` | Scores one alarm using severity and active status. |
| Recommendations | `POST /recommendations/operator-actions` | Returns suggested operator actions and optional context. |
| Calculation generation/execution | `POST /calculation-code/generate`, `POST /calculation-code/execute` | Generates an in-memory calculation ID then executes one supported KPI. |
| KPI definitions | `GET /analytics/kpi-definitions` | Lists supported KPI names and definitions. |
| Ticket search/create | `GET /tickets`, `POST /tickets` | Mock ticket system; writes require `confirmed: true`. |

## KPI semantics

- `alarm_count`: number of matching alarms.
- `critical_count`: matching alarms whose severity is `critical`.
- `recurring_rate`: distinct alarm names seen more than once divided by distinct alarm names.
- `suppression_candidate_rate`: matching alarm rows belonging to an alarm-name group with more than one matching row, divided by all matching rows. It is a synthetic screening signal, not an instruction to suppress an alarm.
- `avg_ack_delay`: mean seeded acknowledgement delay in minutes.
- `critical_alarm_density`: critical alarm count divided by the number of assets represented by matching alarms.
- `alarm_flood_index`: peak number of matching alarms in any configured rolling window; defaults are 10 minutes and a threshold of 10. The response includes `threshold_met`.
- `operator_response_efficiency`: share of matching alarms with acknowledgement delay at or below `target_ack_delay_minutes` (10 minutes by default).
- `nuisance_alarm_score`: repeated occurrences beyond the first per alarm name divided by matching alarm count.

Time bounds are inclusive. Unsupported calculation types, sort fields, and sort orders return 422. Unknown asset/alarm/calculation IDs return 404. Missing or invalid bearer credentials return 401. Trace headers are echoed on responses when supplied.

## MCP connector

`apps/alarm_mcp/alarm_client.py` applies bearer authentication, client/metadata headers, optional trace IDs, timeouts, retries for transport/server failures, and readable error mapping. The server exposes eight tools: six alarm tools plus `search_tickets` and confirmation-gated `create_ticket`. Schemas and examples are in [mcp-tool-catalog.md](mcp-tool-catalog.md).

The copilot connects to the server through STDIO using `python -m apps.alarm_mcp.server`. The MCP server makes HTTP calls to the simulator; neither the model nor the browser calls the simulator directly.

## Postman validation

- `Alarm-API-Simulator.postman_collection.json` is the endpoint baseline.
- `scenarios/Alarm-API-Scenarios.postman_collection.json` is preserved as provided and currently duplicates the baseline collection; it is not a separate scenario suite.
- `chaining/Alarm-API-Chaining.postman_collection.json` contains ten multi-step flows. Some filters use NorthPlant/SouthPlant or thresholds that do not match the current seed data, so valid responses may contain no findings.

Use the default local URL and token for development. Set `baseUrl` and `auth_token` to environment-specific values outside source control for other environments.
