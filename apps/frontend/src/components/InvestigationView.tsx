import {
  Activity,
  ArrowRight,
  BookOpen,
  Check,
  ChevronDown,
  CircleDot,
  FileText,
  LoaderCircle,
  PanelRightClose,
  PanelRightOpen,
  Send,
  ShieldCheck,
  Sparkles,
  Ticket as TicketIcon,
} from "lucide-react";
import { useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import type { Alarm, ChatResponse, Citation, Ticket, ToolTraceEntry } from "../types";

export interface ConversationTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  response?: ChatResponse;
}

interface InvestigationViewProps {
  turns: ConversationTurn[];
  response: ChatResponse | null;
  selectedAlarm: Alarm | null;
  similarTickets: Ticket[];
  citations: Citation[];
  evidenceCollapsed: boolean;
  onToggleEvidence: () => void;
  loading: boolean;
  composer: string;
  onComposerChange: (value: string) => void;
  onSubmit: () => void;
  onNavigateAlarms: () => void;
  onNavigateTickets: () => void;
  onSelectTicket: (ticket: Ticket) => void;
  onPrepareTicket: () => void;
}

const suggestedPrompts = [
  "Investigate the highest-priority active alarm in EastRefinery.",
  "Review recurring pressure alarms for Boiler Feed Pump 101 and find the procedure.",
  "Summarize the open compressor alarms with recommended actions.",
];

export default function InvestigationView(props: InvestigationViewProps) {
  const conversationEnd = useRef<HTMLDivElement>(null);
  useEffect(() => {
    conversationEnd.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [props.turns, props.loading]);

  return (
    <div className={`workbench-grid ${props.evidenceCollapsed ? "evidence-collapsed" : ""}`}>
      <section className="primary-workspace" aria-label="Investigation workspace">
        <div className="section-toolbar">
          <div className="section-title-wrap"><span className="section-kicker">01</span><h2>Investigation</h2><span className="live-tag"><span /> WORKSPACE</span></div>
          {props.response && <span className="trace-chip"><span>TRACE</span>{props.response.trace_id.slice(0, 8).toUpperCase()}</span>}
        </div>
        <div className={`conversation ${props.turns.length ? "conversation-active" : "conversation-empty"}`}>
          {props.turns.length === 0 ? <div className="welcome-state">
            <div className="welcome-icon"><Sparkles size={18} /></div>
            <div className="welcome-kicker">INCIDENT INTELLIGENCE</div>
            <h2>Build the picture.<br /><span>Ground every decision.</span></h2>
            <p>Investigate an alarm across live source data, similar tickets, and approved support documents.</p>
            <div className="suggestion-list">{suggestedPrompts.map((suggestion, index) => <button key={suggestion} className="suggestion" onClick={() => props.onComposerChange(suggestion)}><span className="suggestion-index">0{index + 1}</span><span>{suggestion}</span><ArrowRight size={15} /></button>)}</div>
          </div> : <div className="turn-list">
            {props.turns.map((turn) => <article key={turn.id} className={`turn turn-${turn.role}`}>
              <div className={`turn-avatar ${turn.role === "assistant" ? "turn-avatar-ai" : ""}`}>{turn.role === "assistant" ? <Activity size={16} /> : "OP"}</div>
              <div className="turn-body">
                <div className="turn-meta"><strong>{turn.role === "assistant" ? "Incident Copilot" : "You"}</strong><span>{turn.role === "assistant" ? "EVIDENCE-BASED RESPONSE" : "REQUEST"}</span></div>
                <div className="markdown-content"><ReactMarkdown>{turn.content}</ReactMarkdown></div>
                {turn.response && <div className="answer-foot"><span><ShieldCheck size={14} /> GROUNDED RESPONSE</span><span>{turn.response.tool_trace.length} tool calls · {turn.response.tool_trace.filter((entry) => entry.tool === "search_support_documents").length} RAG searches</span></div>}
              </div>
            </article>)}
            {props.loading && <div className="thinking-state"><LoaderCircle size={16} className="spin" /><span>Checking alarm data and support evidence…</span></div>}
            <div ref={conversationEnd} />
          </div>}
        </div>
        <form className="composer" onSubmit={(event) => { event.preventDefault(); props.onSubmit(); }}>
          <textarea aria-label="Describe the incident to investigate" placeholder="Ask about an alarm, asset, or incident…" value={props.composer} onChange={(event) => props.onComposerChange(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); props.onSubmit(); } }} rows={2} maxLength={4000} />
          <div className="composer-footer"><span><span className="composer-lock"><ShieldCheck size={13} /></span> Alarm data via MCP · Documents via RAG</span><div><span className="char-count">{props.composer.length}/4000</span><button className="send-button" type="submit" disabled={!props.composer.trim() || props.loading} aria-label="Send investigation request">{props.loading ? <LoaderCircle size={17} className="spin" /> : <Send size={16} />}</button></div></div>
        </form>
        <div className="composer-disclaimer">Responses summarize source data and support documents. Follow current approved site procedures.</div>
      </section>

      <aside className={`evidence-rail ${props.evidenceCollapsed ? "evidence-rail-collapsed" : ""}`} aria-label="Incident evidence and activity">
        <div className="rail-heading">{!props.evidenceCollapsed && <div><span className="section-kicker">02</span><h2>Evidence desk</h2><span className="rail-dot" /></div>}<button className="icon-button evidence-toggle" aria-label={props.evidenceCollapsed ? "Expand evidence desk" : "Collapse evidence desk"} title={props.evidenceCollapsed ? "Expand evidence desk" : "Collapse evidence desk"} aria-expanded={!props.evidenceCollapsed} onClick={props.onToggleEvidence}>{props.evidenceCollapsed ? <PanelRightOpen size={16} /> : <PanelRightClose size={16} />}</button></div>
        {!props.evidenceCollapsed && <>
        <section className="rail-section incident-summary">
          <div className="rail-section-head"><span>SELECTED INCIDENT</span><button className="text-action" onClick={props.onNavigateAlarms}>Browse <ArrowRight size={13} /></button></div>
          {props.selectedAlarm ? <>
            <div className="incident-name-row"><span className={`severity severity-${props.selectedAlarm.severity.toLowerCase()}`}><span /></span><strong>{props.selectedAlarm.alarm_name}</strong></div>
            <div className="incident-id">{props.selectedAlarm.alarm_id}<span>·</span>{props.selectedAlarm.asset_id}</div>
            <p className="incident-description">{props.selectedAlarm.description}</p>
            <div className="incident-meta-grid"><div><span>ASSET</span><strong>{props.selectedAlarm.asset_name}</strong></div><div><span>UNIT</span><strong>{props.selectedAlarm.unit}</strong></div><div><span>STARTED</span><strong>{formatTime(props.selectedAlarm.start_time)}</strong></div><div><span>STATE</span><strong className="state-active">{props.selectedAlarm.status}</strong></div></div>
            {props.response && <button className="prepare-ticket-button" onClick={props.onPrepareTicket}><TicketIcon size={16} /> Prepare incident ticket <ArrowRight size={15} /></button>}
          </> : <div className="rail-empty"><CircleDot size={17} /><p>Select an alarm or start an investigation to build the incident context.</p></div>}
        </section>
        <section className="rail-section">
          <div className="rail-section-head"><span>SIMILAR TICKETS</span><button className="icon-button small" aria-label="Open ticket queue" onClick={props.onNavigateTickets}><ArrowRight size={15} /></button></div>
          {!props.selectedAlarm ? <p className="muted-copy">Ticket matches appear after an asset is identified.</p> : props.similarTickets.length ? <div className="similar-list">{props.similarTickets.slice(0, 3).map((ticket) => <button key={ticket.ticket_id} className="similar-ticket" onClick={() => props.onSelectTicket(ticket)}><span className="similar-ticket-id">{ticket.ticket_id}<span className={`priority-mark ${ticket.priority.toLowerCase()}`}>{ticket.priority}</span></span><strong>{ticket.title}</strong><span className="similar-ticket-meta">{ticket.status} · {formatTime(ticket.created_at)}</span></button>)}</div> : <div className="rail-empty compact"><TicketIcon size={16} /><p>No matching tickets found for this asset.</p></div>}
        </section>
        <section className="rail-section sources-section">
          <div className="rail-section-head"><span>DOCUMENT SOURCES</span><span className="source-count">{props.citations.length.toString().padStart(2, "0")}</span></div>
          {props.citations.length ? <div className="citation-list">{props.citations.slice(0, 4).map((citation) => <CitationRow key={citation.citation} citation={citation} />)}</div> : <div className="rail-empty compact"><BookOpen size={16} /><p>Procedure citations will appear with the investigation response.</p></div>}
        </section>
        <section className="rail-section trace-section">
          <details open={Boolean(props.response)}><summary className="rail-section-head"><span>MCP EXECUTION TRACE</span><ChevronDown size={15} /></summary>
            {props.response ? <>
              <div className="discovered-tool-block">
                <div className="trace-detail-label">AVAILABLE TOOLS · {props.response.discovered_tools.length.toString().padStart(2, "0")}</div>
                <ul className="discovered-tool-list">{props.response.discovered_tools.map((tool) => <li key={tool}>{tool}</li>)}</ul>
              </div>
              <div className="trace-detail-label">INVOKED THIS REQUEST · {props.response.tool_trace.length.toString().padStart(2, "0")}</div>
              <div className="trace-list">{props.response.tool_trace.map((entry, index) => <TraceRow key={`${entry.tool}-${index}`} entry={entry} />)}</div>
            </> : <div className="rail-empty compact"><Activity size={16} /><p>Tool discovery and execution details will appear here.</p></div>}
          </details>
        </section>
        </>}
      </aside>
    </div>
  );
}

function CitationRow({ citation }: { citation: Citation }) {
  return <details className="citation-item"><summary><span className="citation-icon"><FileText size={15} /></span><span className="citation-copy"><strong>{citation.title}</strong><small>{citation.citation}<span> · </span>{Math.round(citation.score * 100)}% match</small></span><ChevronDown size={14} className="citation-chevron" /></summary><p>{citation.text}</p></details>;
}

function TraceRow({ entry }: { entry: ToolTraceEntry }) {
  return <details className="trace-item"><summary><span className={`trace-state ${entry.status}`}><Check size={11} /></span><span>{entry.tool}</span><ChevronDown size={13} className="trace-chevron" /></summary><div className="trace-detail"><div className="trace-detail-label">INPUT</div><pre>{JSON.stringify(entry.arguments, null, 2)}</pre><div className="trace-detail-label">RESULT</div><pre>{entry.result || "No result body"}</pre></div></details>;
}

function formatTime(value: string): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}