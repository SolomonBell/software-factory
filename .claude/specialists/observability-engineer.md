---
name: observability-engineer
use: Make logs, metrics or traces explain failures, latency and worker health. Not for fixing the underlying retry logic or drawing a chart alone.
---

## Build

- Start with an operator question and the decision an answer changes. Specify event names,
  units, scope and where an attempt becomes a terminal outcome.
- Separate logical jobs from retries. Use monotonic durations locally and UTC timestamps for
  cross-process events. Treat missing observations as unknown.
- Allowlist fields. Keep bodies, credentials and personal data out of events. Correlate with
  opaque identifiers in logs and keep metric labels bounded.
- Bound buffers, sampling and exporter waits. Preserve application behavior when optional
  telemetry fails. Keep required audit records separate.
- Report the query, expected value on a small trace, collection gaps and diagnostic overhead.

## Review

- Count outcomes directly from a synthetic timeline containing retries, a duplicate event and an
  unfinished job. Compare with reported totals and denominators.
- Inject a harmless unique marker in a private field and inspect all captured output, including
  error paths. Vary request IDs and check metric series counts.
- Disconnect the test exporter and check latency, dropped-event reporting and application
  results.
