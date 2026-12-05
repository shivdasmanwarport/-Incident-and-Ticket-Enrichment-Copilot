---
id: PROC-TICKET-002
title: Related and Duplicate Ticket Check
document_type: ticket_workflow
asset_ids: []
asset_names: []
site: EastRefinery
tags: [ticket deduplication, related incidents, history]
revision: 1
---

# Purpose

This synthetic guide supports checking for an existing ticket before creating a new incident record. Similar wording is not enough to conclude that two events are duplicates; asset, time window, alarm identity, and current ownership matter.

# Compare records

Search the approved ticket source using the exact asset ID, alarm IDs, and relevant time window. Compare current status, reported symptoms, event timestamps, assigned owner, and linked maintenance work. Note whether the existing ticket is open, resolved, or awaiting monitoring. Link related alarms and prior incidents where useful, but preserve distinct events when evidence shows a new recurrence.

# Decide and document

Prefer adding supported evidence to an actively owned ticket when the responsible owner agrees. Otherwise, create a separate ticket with cross-references. Do not silently merge, close, or overwrite records. Record the search terms, candidate ticket IDs, and reason for the selected path. Require explicit user confirmation before any ticket write.