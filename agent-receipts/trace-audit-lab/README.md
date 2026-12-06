# Agent Receipts — Trace Audit Lab

**Version:** Agent Receipts Video 06 v9, dated 6 December 2026. The Python harness and captured output below are the exact reference artifacts embedded in SCRIPT_06_v9.md.

## Purpose

This deterministic local lab demonstrates three ticket paths—draft only, unapproved close and approved close—then removes one recorded span from a filtered in-memory copy. The ticket state remains CLOSED while the custom five-span presence check changes from PASS to INCONCLUSIVE.

## Reproduce

Use Python 3.13.3. Install the exact dependencies:

```powershell
python -m pip install opentelemetry-api==1.39.1 opentelemetry-sdk==1.39.1
python agent_receipts_lab.py
```

The expected invariants are:
- A_draft_only: PASS, ticket OPEN, version 1
- B_unapproved_close: PASS, ticket OPEN, version 1
- C_approved_close: PASS, ticket CLOSED, version 2
- total_spans: 15
- custom_five_receipt_check: original=PASS, filtered_copy=INCONCLUSIVE, missing_span=tool.ticket.update
- fixture_network_clients: none; model_calls: 0; n8n_runs: 0

Trace IDs, span IDs and timestamps are generated at runtime and will differ on a new run. Compare the deterministic case outcomes, span count and original/filtered-copy verdicts rather than expecting the captured IDs or timestamps to repeat.

## Exact execution boundary

This is a self-contained reference fixture:
- Each case creates a fresh SQLite :memory: database.
- Finished spans are held by OpenTelemetry's InMemorySpanExporter in process memory.
- Approval uses a fixed fixture clock of 2026-12-05T23:19:00Z and an expiry of 2026-12-06T00:00:00Z; this is not a real-time expiry check.
- The custom check expects five span names. The filtered copy removes only tool.ticket.update; it does not alter the original exporter result or the SQLite database.
- The fixture uses hardcoded reviewer-01. It does not authenticate a person, prove a real approval or create a signed approval record.
- It has no model call, n8n run, HTTP client, network client, remote collector, persistent database or external ticket system.
- Empty tool responses and failed tool calls are not implemented.

This is not a production observability system, not a live agent test and not proof of an external ticket update.

## Files

- agent_receipts_lab.py — exact Python harness
- expected_output.txt — latest captured local console output from 6 December 2026

## References

- OpenTelemetry traces: https://opentelemetry.io/docs/concepts/signals/traces/
- OpenTelemetry trace data model: https://opentelemetry.io/docs/specs/otel/trace/data-model/
- OpenTelemetry InMemorySpanExporter: https://github.com/open-telemetry/opentelemetry-python/blob/main/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/in_memory_span_exporter.py
- Python sqlite3 and :memory:: https://docs.python.org/3/library/sqlite3.html
- n8n human-in-the-loop for tools: https://docs.n8n.io/build/integrate-ai/ai-examples/human-in-the-loop-for-tools/
