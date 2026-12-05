---
id: SOP-INS-002
title: Bad Quality or Stale Alarm Signal Review
document_type: troubleshooting_guide
asset_ids: []
asset_names: []
site: EastRefinery
tags: [bad quality, stale data, communications, instrument]
revision: 1
---

# Purpose

This synthetic reference helps triage an alarm whose source signal is flagged bad, stale, or unavailable. A missing value is not evidence that the underlying process condition is normal. Signal quality and process condition must remain separate questions in the incident record.

# Evidence collection

Record the tag, alarm state, quality status, last update time, and when the data first became unavailable. Check whether other signals from the same asset or control-system area changed at the same time. Review system notifications and maintenance records for instrument, network, or power work. Preserve the last known valid readings and their timestamps; do not replace them with a guessed current value.

# Escalation

Notify operations and the relevant instrumentation or control-system support owner when a critical signal is unavailable or the alarm response depends on it. Follow the site's degraded-instrument response and emergency procedures. Do not suppress or bypass the alarm based on this guide. Document the restoration time, quality status, and owner-confirmed verification when service returns.