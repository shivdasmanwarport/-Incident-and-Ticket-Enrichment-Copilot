import type { Alarm, ChatHistoryMessage, ChatResponse, Ticket, TicketDraft } from "./types";

const apiBase = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8100").replace(/\/$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${apiBase}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: string } | null;
    throw new Error(body?.detail || `Request failed (${response.status}).`);
  }
  return response.json() as Promise<T>;
}

export function getAlarms(params: { status?: string; severity?: string; limit?: number } = {}) {
  const query = new URLSearchParams();
  if (params.status) query.set("status", params.status);
  if (params.severity) query.set("severity", params.severity);
  if (params.limit) query.set("limit", String(params.limit));
  return request<{ data: Alarm[]; total: number; trace_id: string }>(`/workspace/alarms?${query}`);
}

export function getTickets(params: { query?: string; asset_id?: string; status?: string; limit?: number } = {}) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value) query.set(key, String(value));
  });
  return request<{ tickets: Ticket[]; total: number; trace_id: string }>(`/workspace/tickets?${query}`);
}

export function investigate(message: string, history: ChatHistoryMessage[] = []) {
  return request<ChatResponse>("/chat", { method: "POST", body: JSON.stringify({ message, history }) });
}

export function createTicket(draft: TicketDraft) {
  return request<{ ticket: Ticket; trace_id: string }>("/workspace/tickets", {
    method: "POST",
    body: JSON.stringify({ ...draft, confirmed: true }),
  });
}