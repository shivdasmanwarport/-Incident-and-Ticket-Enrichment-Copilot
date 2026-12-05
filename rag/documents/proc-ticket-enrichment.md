---
id: PROC-TICKET-001
title: Alarm Incident Ticket Evidence Package
document_type: ticket_workflow
asset_ids: []
asset_names: []
site: EastRefinery
tags: [ticket, incident summary, alarm evidence]
revision: 1
---

# Purpose

This synthetic checklist helps prepare a readable support ticket from alarm and RAG evidence. The ticket should let the next owner understand what happened, what is known, and what remains uncertain without treating an automated summary as an approved diagnosis.

# Required fields

Include a concise title, incident time window, site, asset ID and name, alarm IDs and current state, severity as supplied by the source, relevant readings with timestamps, and links to the trend or source record. Summarize related alarms and maintenance history with citations. Separate observed facts, working hypotheses, and recommended follow-up. Name the responsible role and next review time.

# Quality and confirmation

Verify identifiers against the API or source record and preserve provenance. Do not invent missing fields or overstate a likely cause. A draft can be prepared from retrieved data, but any write operation must be previewed and explicitly confirmed by an authorized user before submission. Record the confirmation and resulting ticket ID.