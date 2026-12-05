export type WorkspaceView = "investigate" | "alarms" | "tickets" | "activity";
export type TicketPriority = "P1" | "P2" | "P3" | "P4";

export interface Alarm {
  alarm_id: string;
  asset_id: string;
  asset_name: string;
  site: string;
  unit: string;
  alarm_name: string;
  severity: string;
  status: string;
  start_time: string;
  description: string;
}

export interface Ticket {
  ticket_id: string;
  title: string;
  description: string;
  asset_id: string;
  asset_name: string;
  alarm_ids: string[];
  priority: TicketPriority;
  status: string;
  recommended_action: string;
  citations: string[];
  created_at: string;
  created_by: string;
}

export interface ToolTraceEntry {
  tool: string;
  arguments: Record<string, unknown>;
  status: string;
  result: string;
}

export interface ChatResponse {
  answer: string;
  trace_id: string;
  discovered_tools: string[];
  tool_trace: ToolTraceEntry[];
}

export interface ChatHistoryMessage {
  role: "user" | "assistant";
  content: string;
}

export interface Citation {
  citation: string;
  document_id: string;
  title: string;
  score: number;
  text: string;
}

export interface ActivityEntry {
  id: string;
  time: string;
  type: "investigation" | "tool" | "ticket";
  title: string;
  detail: string;
  status: string;
}

export interface TicketDraft {
  title: string;
  description: string;
  asset_id: string;
  alarm_ids: string[];
  priority: TicketPriority;
  recommended_action: string;
  citations: string[];
  created_by: string;
}