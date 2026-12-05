# Alarm Management MCP Tool Catalog

The `alarm-management` MCP server uses STDIO and forwards requests to the FastAPI Alarm Management API. Each tool publishes an input schema and structured output schema through MCP tool discovery.

## Shared behavior

- **Authentication:** Sends `Authorization: Bearer <ALARM_API_TOKEN>`. The local simulator defaults to `demo-token`; configure a non-default secret outside source control for other environments.
- **Trace metadata:** Every API request includes `x-client-id` and `x-metadata-tag`. A caller may also pass `trace_id` to a tool; it is forwarded unchanged to the API.
- **Timeout:** Configured by `ALARM_API_TIMEOUT_SECONDS` (default: 5 seconds).
- **Retries:** Configured by `ALARM_API_MAX_RETRIES` (default: 2). Retries transport failures and server errors with a short exponential delay. Client errors are not retried.
- **Errors:** HTTP 401, 404, and 422 become readable tool errors. Server/network failures are reported without including tokens. Secrets are not logged.
- **Base URL:** Configured by `ALARM_API_BASE_URL` (default: `http://127.0.0.1:8000`).

## Tools

### `search_assets`

- **Purpose:** Find assets by name, ID, or tags.
- **Inputs:** `query` (required string), `limit` (integer, default 10), optional `unit`, `site`, and `trace_id`.
- **Output:** Object containing `results` (asset objects), `total`, and `query`.
- **Source operation:** `GET /assets/search`.
- **Example input:** `{"query":"Boiler Feed Pump 101","limit":5}`
- **Example output:** `{"results":[{"asset_id":"AST-BFP-101","asset_name":"Boiler Feed Pump 101"}],"total":1,"query":"Boiler Feed Pump 101"}`

### `list_alarms`

- **Purpose:** Retrieve alarms with optional asset, site, unit, status, severity, and time filters.
- **Inputs:** Optional `asset_id`, `site`, `unit`, `status`, `severity`, `start_time`, `end_time`; `page` (default 1), `page_size` (default 50), `sort_by` (default `start_time`), `sort_order` (default `desc`), and `trace_id`.
- **Output:** Paginated object containing `data`, `page`, `page_size`, `total`, and `total_pages`.
- **Source operation:** `GET /alarms`.
- **Example input:** `{"asset_id":"AST-BFP-101","page":1,"page_size":10}`
- **Example output:** `{"data":[{"alarm_id":"ALM-1001","asset_id":"AST-BFP-101","severity":"critical","status":"active"}],"page":1,"page_size":10,"total":7,"total_pages":1}`

### `get_alarm`

- **Purpose:** Retrieve one alarm by ID.
- **Inputs:** `alarm_id` (required string) and optional `trace_id`.
- **Output:** Alarm object including ID, asset, severity, status, timestamps, type, and description.
- **Source operation:** `GET /alarms/{alarm_id}`.
- **Example input:** `{"alarm_id":"ALM-1001"}`
- **Example output:** `{"alarm_id":"ALM-1001","asset_id":"AST-BFP-101","severity":"critical","status":"active"}`

### `get_asset_metadata`

- **Purpose:** Retrieve asset context for an asset ID.
- **Inputs:** `asset_id` (required string) and optional `trace_id`.
- **Output:** Object containing `asset_id`, `asset_name`, and a `metadata` object.
- **Source operation:** `GET /assets/{asset_id}/metadata`.
- **Example input:** `{"asset_id":"AST-BFP-101"}`
- **Example output:** `{"asset_id":"AST-BFP-101","asset_name":"Boiler Feed Pump 101","metadata":{"unit":"Unit 2","criticality":"critical"}}`

### `score_alarm`

- **Purpose:** Obtain the simulator's priority score for an alarm.
- **Inputs:** `alarm_id` (required string) and optional `trace_id`.
- **Output:** Object containing `alarm_id`, `priority_score`, `priority`, and scoring `factors`.
- **Source operation:** `POST /alarms/priority-score`.
- **Example input:** `{"alarm_id":"ALM-1001"}`
- **Example output:** `{"alarm_id":"ALM-1001","priority_score":100,"priority":"P1","factors":{"severity":"critical","status":"active","asset_criticality":"critical"}}`

### `get_recommendations`

- **Purpose:** Retrieve suggested operator actions with optional related alarms, asset context, and historical pattern.
- **Inputs:** `alarm_id` (required string), `include_related`, `include_asset_context`, and `include_historical_pattern` (booleans, default true), plus optional `trace_id`.
- **Output:** Object containing `alarm_id`, `recommended_actions`, `asset_context`, `related_alarms`, and `historical_pattern`.
- **Source operation:** `POST /recommendations/operator-actions`.
- **Example input:** `{"alarm_id":"ALM-1001","include_related":true}`
- **Example output:** `{"alarm_id":"ALM-1001","recommended_actions":["Acknowledge the alarm and verify the current operating condition."],"related_alarms":["ALM-1002"]}`

### `search_tickets`

- **Purpose:** Find similar support tickets by text, asset, or status.
- **Inputs:** Optional `query`, `asset_id`, and `status`; `limit` (integer, default 20); optional `trace_id`.
- **Output:** Object containing `tickets` and the unpaginated match `total`.
- **Source operation:** `GET /tickets`.
- **Authentication and errors:** Uses the shared bearer token and error mapping above; invalid limits return a readable 422 tool error.
- **Timeout:** Uses `ALARM_API_TIMEOUT_SECONDS`.
- **Example input:** `{"asset_id":"AST-BFP-101","status":"investigating","limit":5}`
- **Example response:** `{"tickets":[{"ticket_id":"TKT-2408","asset_id":"AST-BFP-101","status":"investigating"}],"total":1}`

### `create_ticket`

- **Purpose:** Create a simulator ticket from an approved incident draft.
- **Inputs:** Required `title`, `description`, `asset_id`, `alarm_ids`, `priority` (`P1`-`P4`), `recommended_action`, `citations`, and `confirmed`; optional `created_by` and `trace_id`.
- **Output:** Object containing the created `ticket` with its generated ID, status, and timestamp.
- **Source operation:** `POST /tickets`.
- **Authentication and errors:** Uses the shared bearer token. The MCP tool rejects `confirmed=false`; the API also returns 409 unless confirmation is true. Invalid fields return a readable 422 tool error.
- **Timeout:** Uses `ALARM_API_TIMEOUT_SECONDS`; transient server/network failures follow the shared retry policy.
- **Example input:** `{"title":"Investigate BFP seal alarm","description":"Review the active seal leakage alarm and evidence.","asset_id":"AST-BFP-101","alarm_ids":["ALM-1007"],"priority":"P1","recommended_action":"Follow the approved procedure.","citations":["[SOP-BFP-002#chunk-1]"],"confirmed":true}`
- **Example response:** `{"ticket":{"ticket_id":"TKT-2501","asset_id":"AST-BFP-101","alarm_ids":["ALM-1007"],"status":"open"}}`