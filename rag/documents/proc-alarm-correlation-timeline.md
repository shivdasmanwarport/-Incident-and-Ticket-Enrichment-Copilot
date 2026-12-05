---
id: PROC-ALM-005
title: Correlated Alarm Timeline Reconstruction
document_type: alarm_management_procedure
asset_ids: []
asset_names: []
site: EastRefinery
tags: [correlation, timeline, alarms]
revision: 1
---

# Purpose

Use this synthetic procedure to reconstruct the order of related alarms across assets. Correlation is a way to organize evidence, not proof of causation. Similar timestamps may reflect shared process conditions, common instrumentation, or clock differences.

# Build the timeline

Collect alarm IDs, asset IDs, source timestamps, severity, state transitions, and trend references. Normalize time zones and confirm whether source clocks are synchronized. Arrange events by time, then group them by asset and symptom. Mark the first observation, subsequent changes, recovery, and any gaps in data. Compare the sequence with operator notes and approved work records; retain conflicting evidence rather than forcing a single narrative.

# Analysis and handoff

Label each relationship as confirmed, plausible, or unverified. Separate an initiating event from downstream alarms only when timing and independent evidence support that distinction. Escalate a live critical event through operations. Attach the timeline and source references to the incident record so reviewers can reproduce the analysis.