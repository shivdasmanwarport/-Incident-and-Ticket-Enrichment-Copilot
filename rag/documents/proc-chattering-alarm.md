---
id: PROC-ALM-002
title: Intermittent and Chattering Alarm Investigation
document_type: alarm_management_procedure
asset_ids: []
asset_names: []
site: EastRefinery
tags: [chattering alarm, intermittent, alarm history]
revision: 1
---

# Purpose

This synthetic guide supports review of an alarm that repeatedly changes state around a threshold. Frequent transitions can distract operators and complicate event reconstruction, but they do not prove that the underlying condition is harmless.

# Evidence to preserve

Capture every on/off transition, timestamp, deadband or delay configuration available to the authorized reviewer, and the corresponding analog trend. Include signal quality, sampling interval, units, and any related alarms. Determine whether the process value oscillates, the measurement appears noisy, or the alarm state changes without a matching value change. Check for recent configuration or instrument work and compare with a longer historical window.

# Review and disposition

Keep the alarm active in the operational record while the condition is evaluated. Refer proposed alarm-configuration changes through the site's formal management-of-change and rationalization process. Do not widen limits, add delays, or disable the alarm based on this note. Record the technical rationale, approvals, and post-change validation if an authorized change is made.