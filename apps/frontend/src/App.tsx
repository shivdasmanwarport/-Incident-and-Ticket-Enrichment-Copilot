import { AlertCircle, CheckCircle2, ChevronRight, Menu, PanelLeftClose, PanelLeftOpen, Plus, X } from "lucide-react";
import { useEffect, useState } from "react";
import { createTicket, getAlarms, getTickets, investigate } from "./api";
import { AlarmFeedView, AuditView, TicketQueueView } from "./components/DataViews";
import InvestigationView, { type ConversationTurn } from "./components/InvestigationView";
import TicketDialog from "./components/TicketDialog";
import WorkspaceSidebar from "./components/WorkspaceSidebar";
import type { ActivityEntry, Alarm, ChatHistoryMessage, ChatResponse, Citation, Ticket, TicketDraft, TicketPriority, ToolTraceEntry, WorkspaceView } from "./types";

const conversationStorageKey = "incident-enrichment-chat";

function readSessionTurns(): ConversationTurn[] {
  if (typeof window === "undefined") return [];
  try {
    const stored: unknown = JSON.parse(window.sessionStorage.getItem(conversationStorageKey) || "[]");
    if (!Array.isArray(stored)) return [];
    return stored
      .filter((turn): turn is ChatHistoryMessage =>
        Boolean(turn && typeof turn === "object")
        && ((turn as ChatHistoryMessage).role === "user" || (turn as ChatHistoryMessage).role === "assistant")
        && typeof (turn as ChatHistoryMessage).content === "string",
      )
      .slice(-24)
      .map((turn, index) => ({ id: `restored-${index}`, ...turn }));
  } catch {
    return [];
  }
}

function parseResult(entry: ToolTraceEntry | undefined): Record<string, unknown> | null {
  if (!entry?.result) return null;
  try {
    const result: unknown = JSON.parse(entry.result);
    return result && typeof result === "object" ? result as Record<string, unknown> : null;
  } catch {
    return null;
  }
}

function getAlarmFromResponse(response: ChatResponse): Alarm | null {
  for (const entry of [...response.tool_trace].reverse()) {
    const result = parseResult(entry);
    if (!result) continue;
    if (entry.tool === "get_alarm" && typeof result.alarm_id === "string") return result as unknown as Alarm;
    if (entry.tool === "list_alarms" && Array.isArray(result.data) && result.data.length) return result.data[0] as Alarm;
  }
  return null;
}

function getCitations(response: ChatResponse | null): Citation[] {
  const results = parseResult(response?.tool_trace.find((entry) => entry.tool === "search_support_documents"))?.results;
  return Array.isArray(results) ? results.filter((item): item is Citation => Boolean(item && typeof item === "object" && "citation" in item)) : [];
}

function getRecommendations(response: ChatResponse): string[] {
  const actions = parseResult(response.tool_trace.find((entry) => entry.tool === "get_recommendations"))?.recommended_actions;
  return Array.isArray(actions) ? actions.filter((action): action is string => typeof action === "string") : [];
}

function getPriority(response: ChatResponse): TicketPriority {
  const priority = parseResult(response.tool_trace.find((entry) => entry.tool === "score_alarm"))?.priority;
  return priority === "P1" || priority === "P2" || priority === "P3" || priority === "P4" ? priority : "P2";
}

function App() {
  const [view, setView] = useState<WorkspaceView>("investigate");
  const [alarms, setAlarms] = useState<Alarm[]>([]);
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [turns, setTurns] = useState<ConversationTurn[]>(readSessionTurns);
  const [activeResponse, setActiveResponse] = useState<ChatResponse | null>(null);
  const [selectedAlarm, setSelectedAlarm] = useState<Alarm | null>(null);
  const [selectedTicket, setSelectedTicket] = useState<Ticket | null>(null);
  const [similarTickets, setSimilarTickets] = useState<Ticket[]>([]);
  const [draft, setDraft] = useState<TicketDraft | null>(null);
  const [dialogStep, setDialogStep] = useState<"edit" | "confirm">("edit");
  const [activity, setActivity] = useState<ActivityEntry[]>([]);
  const [composer, setComposer] = useState("");
  const [alarmSearch, setAlarmSearch] = useState("");
  const [alarmStatus, setAlarmStatus] = useState("active");
  const [ticketSearch, setTicketSearch] = useState("");
  const [loadingWorkspace, setLoadingWorkspace] = useState(true);
  const [loadingChat, setLoadingChat] = useState(false);
  const [loadingTickets, setLoadingTickets] = useState(false);
  const [creatingTicket, setCreatingTicket] = useState(false);
  const [apiOnline, setApiOnline] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [evidenceCollapsed, setEvidenceCollapsed] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    try {
      const history = turns.slice(-24).map(({ role, content }) => ({ role, content }));
      window.sessionStorage.setItem(conversationStorageKey, JSON.stringify(history));
    } catch {
      // Session storage is optional; the in-memory conversation remains available.
    }
  }, [turns]);

  useEffect(() => {
    let active = true;
    Promise.all([getAlarms({ limit: 50 }), getTickets({ limit: 20 })])
      .then(([alarmResult, ticketResult]) => {
        if (!active) return;
        setAlarms(alarmResult.data);
        setTickets(ticketResult.tickets);
        setApiOnline(true);
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "Could not connect to the copilot API.");
      })
      .finally(() => { if (active) setLoadingWorkspace(false); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!selectedAlarm) { setSimilarTickets([]); return; }
    let active = true;
    getTickets({ asset_id: selectedAlarm.asset_id, limit: 6 })
      .then((result) => { if (active) setSimilarTickets(result.tickets); })
      .catch(() => { if (active) setSimilarTickets([]); });
    return () => { active = false; };
  }, [selectedAlarm?.asset_id]);

  const activeAlarms = alarms.filter((alarm) => alarm.status.toLowerCase() === "active");
  const criticalCount = activeAlarms.filter((alarm) => alarm.severity.toLowerCase() === "critical").length;
  const citations = getCitations(activeResponse);

  async function submitInvestigation(message: string) {
    const prompt = message.trim();
    if (!prompt || loadingChat) return;
    const history = turns.slice(-12).map(({ role, content }) => ({ role, content } satisfies ChatHistoryMessage));
    setError(""); setNotice(""); setComposer(""); setLoadingChat(true);
    setTurns((current) => [...current, { id: crypto.randomUUID(), role: "user", content: prompt }]);
    try {
      const response = await investigate(prompt, history);
      setActiveResponse(response);
      setTurns((current) => [...current, { id: response.trace_id, role: "assistant", content: response.answer, response }]);
      const alarm = getAlarmFromResponse(response);
      if (alarm) setSelectedAlarm(alarm);
      const now = new Date().toISOString();
      const toolEntries = response.tool_trace.map((tool, index) => ({
        id: `${response.trace_id}-${index}`,
        time: now,
        type: "tool" as const,
        title: tool.tool,
        detail: `${tool.status} · ${response.trace_id}`,
        status: tool.status,
      }));
      setActivity((current) => [{
        id: `${response.trace_id}-investigation`, time: now, type: "investigation", title: "Investigation completed", detail: prompt, status: "success",
      }, ...toolEntries, ...current]);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The investigation failed. Try again.");
    } finally { setLoadingChat(false); }
  }

  async function refreshTickets(query = ticketSearch) {
    setLoadingTickets(true); setError("");
    try {
      const result = await getTickets({ query: query.trim() || undefined, limit: 50 });
      setTickets(result.tickets);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not load tickets.");
    } finally { setLoadingTickets(false); }
  }

  function navigate(next: WorkspaceView) {
    setView(next); setMobileNavOpen(false); setError("");
    if (next === "tickets") void refreshTickets("");
  }

  function investigateAlarm(alarm: Alarm) {
    setSelectedAlarm(alarm); navigate("investigate");
    void submitInvestigation(`Investigate alarm ${alarm.alarm_id} for ${alarm.asset_name} (${alarm.asset_id}). Retrieve the relevant procedure, similar tickets, and recommended actions with citations.`);
  }

  function prepareTicket() {
    if (!selectedAlarm || !activeResponse) return;
    const assetResult = parseResult(activeResponse.tool_trace.find((entry) => entry.tool === "search_assets"));
    const assetRows = Array.isArray(assetResult?.results) ? assetResult.results : [];
    const asset = assetRows.find((row) => row && typeof row === "object" && (row as Record<string, unknown>).asset_id === selectedAlarm.asset_id) as Record<string, unknown> | undefined;
    const recommendations = getRecommendations(activeResponse);
    setDraft({
      title: `${selectedAlarm.alarm_name} — ${selectedAlarm.asset_name}`,
      description: `${activeResponse.answer}\n\nAsset: ${selectedAlarm.asset_name} (${selectedAlarm.asset_id})\nSite: ${selectedAlarm.site} · ${selectedAlarm.unit}`,
      asset_id: String(asset?.asset_id || selectedAlarm.asset_id),
      alarm_ids: [selectedAlarm.alarm_id],
      priority: getPriority(activeResponse),
      recommended_action: recommendations[0] || "Review the alarm evidence with the responsible shift supervisor.",
      citations: citations.map((citation) => citation.citation),
      created_by: "Incident Copilot",
    });
    setDialogStep("edit");
  }

  async function confirmTicket() {
    if (!draft) return;
    setCreatingTicket(true); setError("");
    try {
      const result = await createTicket(draft);
      setTickets((current) => [result.ticket, ...current.filter((ticket) => ticket.ticket_id !== result.ticket.ticket_id)]);
      setSelectedTicket(result.ticket);
      setActivity((current) => [{
        id: `${result.ticket.ticket_id}-${Date.now()}`, time: result.ticket.created_at, type: "ticket", title: `Created ${result.ticket.ticket_id}`, detail: result.ticket.title, status: "success",
      }, ...current]);
      setDraft(null); setNotice(`Ticket ${result.ticket.ticket_id} created and added to the queue.`); setView("tickets");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Ticket creation failed.");
    } finally { setCreatingTicket(false); }
  }

  const viewTitle = ({ investigate: "Incident desk", alarms: "Alarm feed", tickets: "Ticket queue", activity: "Audit trail" } as const)[view];
  const viewCopy = ({
    investigate: "Investigate live signals with grounded operational evidence.",
    alarms: "Review active alarms and start a traceable investigation.",
    tickets: "Search related support cases and review ticket evidence.",
    activity: "Follow investigation tool calls and confirmed ticket actions.",
  } as const)[view];

  return <div className={`app-shell ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
    <WorkspaceSidebar view={view} onNavigate={navigate} alarmCount={activeAlarms.length} ticketCount={tickets.length} online={apiOnline} loading={loadingWorkspace} open={mobileNavOpen} collapsed={sidebarCollapsed} onClose={() => setMobileNavOpen(false)} />
    <div className="main-shell">
      <header className="topbar">
        <button className="icon-button desktop-sidebar-toggle" aria-label={sidebarCollapsed ? "Expand navigation" : "Collapse navigation"} title={sidebarCollapsed ? "Expand navigation" : "Collapse navigation"} onClick={() => setSidebarCollapsed((current) => !current)}>{sidebarCollapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}</button>
        <button className="icon-button mobile-menu" aria-label="Open navigation" onClick={() => setMobileNavOpen(true)}><Menu size={19} /></button>
        <div className="breadcrumb"><span>East Refinery</span><ChevronRight size={14} /><strong>{viewTitle}</strong></div>
        <div className="topbar-actions"><div className="shift-pill"><span className="shift-dot" /> SHIFT A <span className="pill-divider" /> LIVE</div><button className="new-investigation" onClick={() => { navigate("investigate"); setTurns([]); setActiveResponse(null); setSelectedAlarm(null); setNotice(""); }}><Plus size={16} /><span>New investigation</span></button></div>
      </header>
      <main className="content-area">
        <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-mark" /> INCIDENT RESPONSE <span className="eyebrow-separator">/</span> EAST REFINERY</div><h1>{viewTitle}</h1><p>{viewCopy}</p></div><div className="heading-metrics"><Metric value={loadingWorkspace ? "—" : String(activeAlarms.length).padStart(2, "0")} label="ACTIVE ALARMS" /><Metric value={loadingWorkspace ? "—" : String(criticalCount).padStart(2, "0")} label="CRITICAL" critical /><Metric value={String(tickets.length).padStart(2, "0")} label="OPEN TICKETS" /></div></div>
        {notice && <div className="notice-banner"><CheckCircle2 size={17} /><span>{notice}</span><button aria-label="Dismiss" onClick={() => setNotice("")}><X size={16} /></button></div>}
        {error && <div className="error-banner"><AlertCircle size={17} /><span>{error}</span><button aria-label="Dismiss error" onClick={() => setError("")}><X size={16} /></button></div>}
        {view === "investigate" && <InvestigationView turns={turns} response={activeResponse} selectedAlarm={selectedAlarm} similarTickets={similarTickets} citations={citations} loading={loadingChat} composer={composer} evidenceCollapsed={evidenceCollapsed} onToggleEvidence={() => setEvidenceCollapsed((current) => !current)} onComposerChange={setComposer} onSubmit={() => void submitInvestigation(composer)} onNavigateAlarms={() => navigate("alarms")} onNavigateTickets={() => navigate("tickets")} onSelectTicket={(ticket) => { setSelectedTicket(ticket); navigate("tickets"); }} onPrepareTicket={prepareTicket} />}
        {view === "alarms" && <AlarmFeedView alarms={alarms} loading={loadingWorkspace} search={alarmSearch} status={alarmStatus} onSearch={setAlarmSearch} onStatus={setAlarmStatus} onInvestigate={investigateAlarm} />}
        {view === "tickets" && <TicketQueueView tickets={tickets} selected={selectedTicket} loading={loadingTickets} search={ticketSearch} onSearch={setTicketSearch} onSubmitSearch={() => void refreshTickets()} onRefresh={() => void refreshTickets("")} onSelect={setSelectedTicket} />}
        {view === "activity" && <AuditView entries={activity} />}
        <footer className="page-footer"><span>INCIDENT ENRICHMENT COPILOT</span><span>Alarm data via MCP · Support evidence via RAG · Ticket writes require confirmation</span></footer>
      </main>
    </div>
    {draft && <TicketDialog draft={draft} setDraft={setDraft} step={dialogStep} setStep={setDialogStep} busy={creatingTicket} onClose={() => setDraft(null)} onConfirm={() => void confirmTicket()} />}
  </div>;
}

function Metric({ value, label, critical = false }: { value: string; label: string; critical?: boolean }) {
  return <div className={`metric ${critical ? "metric-critical" : ""}`}><span className="metric-value">{value}</span><span className="metric-label">{label}</span></div>;
}

export default App;