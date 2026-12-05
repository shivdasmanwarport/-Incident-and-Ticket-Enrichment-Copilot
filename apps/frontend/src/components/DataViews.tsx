import { Activity, ArrowDownRight, ArrowRight, Clock3, History, LoaderCircle, Search, Siren, Ticket as TicketIcon } from "lucide-react";
import React from "react";
import type { ActivityEntry, Alarm, Ticket } from "../types";

export function AlarmFeedView(props: {
  alarms: Alarm[];
  loading: boolean;
  search: string;
  status: string;
  onSearch: (value: string) => void;
  onStatus: (value: string) => void;
  onInvestigate: (alarm: Alarm) => void;
}) {
  const rows = props.alarms.filter((alarm) => {
    const text = `${alarm.alarm_id} ${alarm.alarm_name} ${alarm.asset_name} ${alarm.asset_id}`.toLowerCase();
    return text.includes(props.search.toLowerCase()) && (props.status === "all" || alarm.status.toLowerCase() === props.status);
  });
  return <section className="data-view">
    <div className="view-toolbar"><div className="view-toolbar-copy"><h2>Alarm feed</h2><span>Source: Alarm Management API via MCP</span></div><div className="filters-row"><label className="search-control"><Search size={16} /><input value={props.search} onChange={(event) => props.onSearch(event.target.value)} placeholder="Search alarm or asset" /></label><label className="select-control"><span className="sr-only">Alarm status</span><select value={props.status} onChange={(event) => props.onStatus(event.target.value)}><option value="active">Active only</option><option value="cleared">Cleared only</option><option value="all">All states</option></select><span className="select-chevron">⌄</span></label></div></div>
    {props.loading ? <LoadingLine label="Loading alarm feed through MCP…" /> : rows.length ? <div className="table-wrap"><table className="data-table"><thead><tr><th>ALARM</th><th>ASSET</th><th>SEVERITY</th><th>STATUS</th><th>STARTED</th><th /></tr></thead><tbody>{rows.map((alarm) => <tr key={alarm.alarm_id}><td><div className="table-primary">{alarm.alarm_name}</div><div className="table-secondary mono">{alarm.alarm_id}</div></td><td><div className="table-primary">{alarm.asset_name}</div><div className="table-secondary mono">{alarm.asset_id}</div></td><td><span className={`severity severity-${alarm.severity.toLowerCase()}`}><span />{alarm.severity}</span></td><td><span className={`status-label status-${alarm.status}`}>{alarm.status}</span></td><td className="table-time">{formatTime(alarm.start_time)}</td><td><button className="row-action" onClick={() => props.onInvestigate(alarm)}>Investigate <ArrowRight size={14} /></button></td></tr>)}</tbody></table></div> : <EmptyState icon={<Siren size={20} />} title="No alarms match these filters" detail="Try another status or search term." />}
  </section>;
}

export function TicketQueueView(props: {
  tickets: Ticket[];
  selected: Ticket | null;
  loading: boolean;
  search: string;
  onSearch: (value: string) => void;
  onSubmitSearch: () => void;
  onRefresh: () => void;
  onSelect: (ticket: Ticket | null) => void;
}) {
  return <section className="data-view">
    <div className="view-toolbar"><div className="view-toolbar-copy"><h2>Ticket queue</h2><span>Mock ticketing source · searchable by asset and symptoms</span></div><div className="filters-row"><form className="search-control" onSubmit={(event) => { event.preventDefault(); props.onSubmitSearch(); }}><Search size={16} /><input value={props.search} onChange={(event) => props.onSearch(event.target.value)} placeholder="Find ticket, alarm, or asset" /></form><button className="outline-button" onClick={props.onRefresh}><ArrowDownRight size={15} /> Refresh</button></div></div>
    {props.loading ? <LoadingLine label="Searching ticket records…" /> : props.tickets.length ? <div className="ticket-table-wrap"><table className="data-table ticket-table"><thead><tr><th>TICKET</th><th>ASSET</th><th>PRIORITY</th><th>STATUS</th><th>CREATED</th><th /></tr></thead><tbody>{props.tickets.map((ticket) => <tr key={ticket.ticket_id} className={props.selected?.ticket_id === ticket.ticket_id ? "row-selected" : ""} onClick={() => props.onSelect(ticket)}><td><div className="table-primary">{ticket.title}</div><div className="table-secondary mono">{ticket.ticket_id}</div></td><td><div className="table-primary">{ticket.asset_name}</div><div className="table-secondary mono">{ticket.asset_id}</div></td><td><span className={`priority-mark ${ticket.priority.toLowerCase()}`}>{ticket.priority}</span></td><td><span className="ticket-status">{ticket.status}</span></td><td className="table-time">{formatTime(ticket.created_at)}</td><td><button className="icon-button small" aria-label={`View ${ticket.ticket_id}`} onClick={(event) => { event.stopPropagation(); props.onSelect(ticket); }}><ArrowRight size={15} /></button></td></tr>)}</tbody></table>
      {props.selected && <div className="ticket-detail"><div className="ticket-detail-heading"><div><span className="section-kicker">SELECTED TICKET</span><h3>{props.selected.ticket_id} · {props.selected.title}</h3></div><button className="icon-button" aria-label="Close ticket details" onClick={() => props.onSelect(null)}>×</button></div><p>{props.selected.description}</p><div className="ticket-detail-grid"><div><span>ALARM IDS</span><strong>{props.selected.alarm_ids.join(", ") || "—"}</strong></div><div><span>RECOMMENDED ACTION</span><strong>{props.selected.recommended_action}</strong></div><div><span>SOURCE CITATIONS</span><strong>{props.selected.citations.join(" · ") || "No citations attached"}</strong></div></div></div>}
    </div> : <EmptyState icon={<TicketIcon size={20} />} title="No tickets found" detail="Change the search or investigate an alarm to prepare a new ticket." />}
  </section>;
}

export function AuditView({ entries }: { entries: ActivityEntry[] }) {
  return <section className="data-view activity-view">
    <div className="view-toolbar"><div className="view-toolbar-copy"><h2>Audit trail</h2><span>Tool calls, investigations, and ticket writes from this session</span></div><span className="session-label"><Clock3 size={14} /> SESSION ONLY</span></div>
    {entries.length ? <div className="activity-list">{entries.map((entry) => <article key={entry.id} className="activity-row"><div className={`activity-icon activity-${entry.type}`}>{entry.type === "tool" ? <Activity size={16} /> : entry.type === "ticket" ? <TicketIcon size={16} /> : <History size={16} />}</div><div className="activity-main"><div className="activity-title-row"><strong>{entry.title}</strong><span className={`activity-status ${entry.status}`}>{entry.status}</span></div><p>{entry.detail}</p></div><time>{formatTime(entry.time)}</time></article>)}</div> : <EmptyState icon={<History size={20} />} title="No activity yet" detail="Completed investigations and ticket actions will appear here." />}
  </section>;
}

function EmptyState(props: { icon: React.ReactNode; title: string; detail: string }) {
  return <div className="empty-state"><span className="empty-icon">{props.icon}</span><strong>{props.title}</strong><p>{props.detail}</p></div>;
}

function LoadingLine({ label }: { label: string }) {
  return <div className="loading-line"><LoaderCircle size={18} className="spin" /><span>{label}</span></div>;
}

function formatTime(value: string): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}