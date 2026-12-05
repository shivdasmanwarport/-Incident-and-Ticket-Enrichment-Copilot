---
id: SOP-BFP-005
title: Boiler Feed Pump Motor Current and Load Correlation
document_type: troubleshooting_guide
asset_ids: [AST-BFP-101, AST-BFP-102]
asset_names: [Boiler Feed Pump 101, Boiler Feed Pump 102]
site: EastRefinery
tags: [motor current, load, feedwater]
revision: 1
---

# Purpose

This synthetic reference helps investigate an unusual motor-current alarm or an apparent change in pump load. Current is a supporting signal and should be interpreted with flow, pressure, pump lineup, and unit demand. It is not a standalone diagnosis of an electrical or hydraulic fault.

# Evidence collection

Record the alarm ID and timestamp, then align motor current with suction and discharge pressure, flow, bearing temperature, and vibration. Compare the interval with the recent operating baseline and note any demand or lineup changes documented by operations. Check whether the motor measurement has a bad-quality flag or recent maintenance history. Identify whether the signal change preceded, followed, or coincided with the process alarm; this sequence can help separate a likely trigger from a secondary indication.

# Response and handoff

Share a concise evidence package with the shift supervisor and electrical or rotating-equipment specialist when the alarm is critical or repeats. Do not infer motor overload limits or recommend a load change from this document. Include trend timestamps, asset identity, related alarm IDs, work history, and unanswered questions in the maintenance or incident record.