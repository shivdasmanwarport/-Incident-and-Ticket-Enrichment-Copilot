---
id: PROC-OPS-008
title: Time-Aligned Process Trend Review
document_type: incident_procedure
asset_ids: []
asset_names: []
site: EastRefinery
tags: [trend analysis, timestamps, evidence]
revision: 1
---

# Purpose

This synthetic guide establishes a repeatable way to review trends during an alarm investigation. Trends can support or challenge a hypothesis, but correlation alone does not establish cause. Preserve source context so another reviewer can reproduce the comparison.

# Review method

Select a window that includes the period before onset, the alarm interval, and recovery when available. Record time zone, sampling interval, units, asset/tag identity, and quality status. Align related process, equipment, and alarm-event traces on a common time axis. Mark missing or stale data and avoid interpolating values as if they were measured. Compare with a baseline period chosen for similar operating context.

# Reporting

State what changed, when it changed, and which signals moved together. Identify contradictory indicators and uncertainty. Save the original trend reference or export in the approved record system. Do not recommend an operating adjustment based solely on a plotted pattern; route decisions to the authorized operator or technical owner.