import { Activity, ChevronDown, History, MessageSquareText, Siren, Ticket as TicketIcon, X } from "lucide-react";
import type { WorkspaceView } from "../types";

interface WorkspaceSidebarProps {
  view: WorkspaceView;
  onNavigate: (view: WorkspaceView) => void;
  alarmCount: number;
  ticketCount: number;
  online: boolean;
  loading: boolean;
  open: boolean;
  collapsed: boolean;
  onClose: () => void;
}

const navigationItems: { view: WorkspaceView; label: string; icon: typeof Activity }[] = [
  { view: "investigate", label: "Investigate", icon: MessageSquareText },
  { view: "alarms", label: "Alarm feed", icon: Siren },
  { view: "tickets", label: "Ticket queue", icon: TicketIcon },
  { view: "activity", label: "Audit trail", icon: History },
];

export default function WorkspaceSidebar(props: WorkspaceSidebarProps) {
  return (
    <>
      <aside className={`sidebar ${props.open ? "sidebar-open" : ""} ${props.collapsed ? "sidebar-compact" : ""}`}>
        <div className="brand-lockup">
          <div className="brand-mark"><Activity size={17} strokeWidth={2.2} /></div>
          <div><div className="brand-name">NORTHSTAR</div><div className="brand-caption">OPERATIONS</div></div>
          <button className="icon-button mobile-close" aria-label="Close navigation" onClick={props.onClose}><X size={18} /></button>
        </div>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="primary-nav" aria-label="Main navigation">
          {navigationItems.map(({ view, label, icon: Icon }) => {
            const count = view === "alarms" ? props.alarmCount : view === "tickets" ? props.ticketCount : undefined;
            return <button key={view} className={`nav-item ${props.view === view ? "nav-item-active" : ""}`} aria-label={label} title={props.collapsed ? label : undefined} onClick={() => props.onNavigate(view)}>
              <span className="nav-icon"><Icon size={17} /></span><span>{label}</span>{count !== undefined && <span className="nav-count">{count}</span>}
            </button>;
          })}
        </nav>
        <div className="sidebar-divider" />
        <div className="workspace-label">CONNECTED SOURCES</div>
        <div className="source-status"><span className={`status-led ${props.online ? "led-online" : props.loading ? "led-wait" : "led-offline"}`} /><span>Copilot API</span><span className="source-state">{props.loading ? "CONNECTING" : props.online ? "READY" : "OFFLINE"}</span></div>
        <div className="source-status"><span className={`status-led ${props.online ? "led-online" : props.loading ? "led-wait" : "led-offline"}`} /><span>MCP · RAG</span><span className="source-state">{props.online ? "LINKED" : "—"}</span></div>
        <div className="sidebar-spacer" />
        <button className="operator-card" onClick={() => undefined} aria-label="Current operator: Operations desk, Shift A">
          <div className="operator-avatar">OP</div><div className="operator-copy"><strong>Operations desk</strong><span>East Refinery · Shift A</span></div><ChevronDown size={15} className="operator-chevron" />
        </button>
      </aside>
      {props.open && <button className="nav-scrim" aria-label="Close navigation" onClick={props.onClose} />}
    </>
  );
}