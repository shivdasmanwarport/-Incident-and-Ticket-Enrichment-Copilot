import { AlertCircle, ArrowLeft, ArrowRight, CheckCircle2, LoaderCircle, ShieldCheck, X } from "lucide-react";
import type { Dispatch, SetStateAction } from "react";
import type { TicketDraft, TicketPriority } from "../types";

interface TicketDialogProps {
  draft: TicketDraft;
  setDraft: Dispatch<SetStateAction<TicketDraft | null>>;
  step: "edit" | "confirm";
  setStep: (step: "edit" | "confirm") => void;
  busy: boolean;
  onClose: () => void;
  onConfirm: () => void;
}

export default function TicketDialog(props: TicketDialogProps) {
  const { draft } = props;
  function update<K extends keyof TicketDraft>(key: K, value: TicketDraft[K]) {
    props.setDraft((current) => current ? { ...current, [key]: value } : current);
  }

  return <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !props.busy) props.onClose(); }}>
    <section className="ticket-dialog" role="dialog" aria-modal="true" aria-labelledby="ticket-dialog-title">
      <header className="dialog-header"><div><div className="eyebrow"><span className="eyebrow-mark" /> TICKET WORKFLOW <span className="eyebrow-separator">/</span> {props.step === "edit" ? "DRAFT" : "CONFIRM"}</div><h2 id="ticket-dialog-title">{props.step === "edit" ? "Review incident draft" : "Confirm ticket creation"}</h2><p>{props.step === "edit" ? "Edit the fields before sending this draft to the ticket queue." : "This action writes a new ticket to the mock ticketing system."}</p></div><button className="icon-button" aria-label="Close dialog" onClick={props.onClose} disabled={props.busy}><X size={18} /></button></header>
      {props.step === "edit" ? <>
        <div className="draft-form">
          <label className="field-label">TITLE<input value={draft.title} onChange={(event) => update("title", event.target.value)} maxLength={180} /></label>
          <div className="field-grid"><label className="field-label">ASSET ID<input value={draft.asset_id} onChange={(event) => update("asset_id", event.target.value)} /></label><label className="field-label">PRIORITY<select value={draft.priority} onChange={(event) => update("priority", event.target.value as TicketPriority)}><option>P1</option><option>P2</option><option>P3</option><option>P4</option></select></label></div>
          <label className="field-label">ALARM IDS<input value={draft.alarm_ids.join(", ")} onChange={(event) => update("alarm_ids", event.target.value.split(/[\s,;]+/).map((part) => part.trim()).filter(Boolean))} placeholder="ALM-1001, ALM-1002" /></label>
          <label className="field-label">INCIDENT SUMMARY<textarea value={draft.description} onChange={(event) => update("description", event.target.value)} rows={5} maxLength={5000} /></label>
          <label className="field-label">RECOMMENDED ACTION<textarea value={draft.recommended_action} onChange={(event) => update("recommended_action", event.target.value)} rows={3} maxLength={2000} /></label>
          <label className="field-label">SOURCE CITATIONS<input value={draft.citations.join(" ")} onChange={(event) => update("citations", event.target.value.split(/\s+/).filter(Boolean))} placeholder="[SOP-BFP-001#chunk-1]" /></label>
        </div>
        <footer className="dialog-footer"><span><ShieldCheck size={15} /> No ticket is written until you confirm.</span><div><button className="outline-button" onClick={props.onClose}>Cancel</button><button className="primary-button" disabled={!draft.title.trim() || !draft.description.trim() || !draft.asset_id.trim() || !draft.recommended_action.trim()} onClick={() => props.setStep("confirm")}>Review and continue <ArrowRight size={15} /></button></div></footer>
      </> : <>
        <div className="confirm-summary"><div className="confirm-icon"><ShieldCheck size={22} /></div><div><strong>{draft.title}</strong><span>{draft.asset_id} · {draft.alarm_ids.join(", ") || "No alarm linked"} · {draft.priority}</span></div></div>
        <div className="confirm-description"><span>SUMMARY</span><p>{draft.description.slice(0, 460)}{draft.description.length > 460 ? "…" : ""}</p></div>
        <div className="confirm-warning"><AlertCircle size={16} /><span>Confirming creates a ticket in the shared simulator. This action cannot be undone from this screen.</span></div>
        <footer className="dialog-footer"><button className="text-action" onClick={() => props.setStep("edit")}><ArrowLeft size={14} /> Back to edit</button><div><button className="outline-button" onClick={props.onClose} disabled={props.busy}>Cancel</button><button className="primary-button confirm-button" onClick={props.onConfirm} disabled={props.busy}>{props.busy ? <LoaderCircle size={15} className="spin" /> : <CheckCircle2 size={15} />} Confirm and create</button></div></footer>
      </>}
    </section>
  </div>;
}