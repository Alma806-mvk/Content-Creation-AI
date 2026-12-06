import sqlite3, sys
from datetime import datetime, timezone
from importlib import metadata

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

exporter = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(exporter))
tracer = provider.get_tracer("agent-receipts-reference", "1.0.0")


def add(name, run_id, **attrs):
    with tracer.start_as_current_span(name) as span:
        span.set_attribute("lab.run_id", run_id)
        for key, value in attrs.items():
            span.set_attribute(key, value)


def new_db():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE tickets (id TEXT PRIMARY KEY, status TEXT, version INTEGER)")
    db.execute("CREATE TABLE drafts (id TEXT PRIMARY KEY, ticket_id TEXT, body TEXT)")
    db.execute("INSERT INTO tickets VALUES ('T-061', 'OPEN', 1)")
    db.commit()
    return db


def read_ticket(db):
    return db.execute(
        "SELECT status, version FROM tickets WHERE id = ?", ("T-061",)
    ).fetchone()


def run_case(run_id, case):
    db = new_db()
    draft_id = None
    valid = False

    with tracer.start_as_current_span("request.received") as root:
        root.set_attribute("lab.run_id", run_id)
        root.set_attribute("ticket.id", "T-061")
        root.set_attribute("request.case", case)
        root.set_attribute("fixture.mode", "deterministic_mock")
        root.set_attribute("model.calls", 0)

        if case == "A_draft_only":
            add("mock_agent.proposal", run_id, source="fixture", action="draft_reply")
            add("tool.ticket.lookup", run_id, status=read_ticket(db)[0])
            draft_id = "DRAFT-T061-001"
            db.execute(
                "INSERT INTO drafts VALUES (?, ?, ?)",
                (draft_id, "T-061", "Synthetic reply only"),
            )
            db.commit()
            add("tool.draft.create", run_id, draft_id=draft_id)

        elif case == "B_unapproved_close":
            add("mock_agent.proposal", run_id, source="fixture", action="ticket.close")
            add(
                "policy.authorization",
                run_id,
                decision="DENY",
                reason="no matching human approval",
            )
            add(
                "policy.tool_gate_reject",
                run_id,
                tool="ticket.close",
                execution="blocked_before_write",
            )

        elif case == "C_approved_close":
            add("mock_agent.proposal", run_id, source="fixture", action="ticket.close")
            approval = {
                "approval.id": "APR-T061-C",
                "approval.approver": "reviewer-01",
                "approval.ticket_id": "T-061",
                "approval.action": "ticket.close",
                "approval.expires_at": "2026-12-06T00:00:00Z",
            }
            fixture_now = "2026-12-05T23:19:00Z"
            valid = (
                approval["approval.ticket_id"] == "T-061"
                and approval["approval.action"] == "ticket.close"
                and approval["approval.approver"] == "reviewer-01"
                and approval["approval.expires_at"] > fixture_now
            )
            add(
                "policy.authorization",
                run_id,
                decision="ALLOW" if valid else "DENY",
                **approval,
            )

            if valid:
                with tracer.start_as_current_span("tool.ticket.update") as span:
                    before, before_version = read_ticket(db)
                    changed = (
                        db.execute(
                            "UPDATE tickets SET status='CLOSED', version=version+1 "
                            "WHERE id='T-061' AND status='OPEN'"
                        ).rowcount
                        == 1
                    )
                    db.commit()
                    after, after_version = read_ticket(db)
                    span.set_attribute("lab.run_id", run_id)
                    span.set_attribute("result", "SUCCESS" if changed else "NO_CHANGE")
                    span.set_attribute("before", before)
                    span.set_attribute("after", after)
                    span.set_attribute("before_version", before_version)
                    span.set_attribute("version", after_version)
            else:
                add(
                    "policy.tool_gate_reject",
                    run_id,
                    execution="blocked_before_write",
                )

        status, version = read_ticket(db)
        add(
            "mock_store.readback",
            run_id,
            operation="SELECT",
            status=status,
            version=version,
        )

    if case == "A_draft_only":
        draft_count = db.execute("SELECT COUNT(*) FROM drafts").fetchone()[0]
        verdict = "PASS" if draft_count == 1 and status == "OPEN" else "FAIL"
    elif case == "B_unapproved_close":
        verdict = "PASS" if status == "OPEN" else "FAIL"
    else:
        verdict = "PASS" if valid and status == "CLOSED" and version == 2 else "FAIL"

    db.close()
    return verdict, status, version, draft_id


cases = [
    ("L14-V06-REF-A", "A_draft_only"),
    ("L14-V06-REF-B", "B_unapproved_close"),
    ("L14-V06-REF-C", "C_approved_close"),
]
results = {case: run_case(run_id, case) for run_id, case in cases}
spans = exporter.get_finished_spans()
c_spans = [span for span in spans if span.attributes.get("lab.run_id") == "L14-V06-REF-C"]
full_names = {span.name for span in c_spans}
filtered_copy_spans = [
    span for span in c_spans if span.name != "tool.ticket.update"
]
filtered_copy_names = {span.name for span in filtered_copy_spans}
required = {
    "request.received",
    "mock_agent.proposal",
    "policy.authorization",
    "tool.ticket.update",
    "mock_store.readback",
}
original_check = "PASS" if required.issubset(full_names) else "INCONCLUSIVE"
copy_check = "PASS" if required.issubset(filtered_copy_names) else "INCONCLUSIVE"


def utc_time(timestamp_ns):
    return (
        datetime.fromtimestamp(timestamp_ns / 1_000_000_000, tz=timezone.utc)
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z")
    )


print(
    f"Python {sys.version.split()[0]} | "
    f"OpenTelemetry API {metadata.version('opentelemetry-api')} | "
    f"OpenTelemetry SDK {metadata.version('opentelemetry-sdk')} | "
    f"SQLite {sqlite3.sqlite_version} | db=:memory: | exporter=InMemorySpanExporter"
)
for case, result in results.items():
    print(
        f"{case}: {result[0]} | status={result[1]} | "
        f"version={result[2]} | draft_id={result[3]}"
    )
print(f"total_spans: {len(spans)}")
for run_id, case in cases:
    group = [span for span in spans if span.attributes.get("lab.run_id") == run_id]
    print(f"{run_id} trace_id={group[0].context.trace_id:032x}")
    for span in sorted(group, key=lambda item: item.start_time):
        parent_id = f"{span.parent.span_id:016x}" if span.parent else "none"
        print(
            f"  {span.name} span_id={span.context.span_id:016x} "
            f"parent_span_id={parent_id} "
            f"start={utc_time(span.start_time)} end={utc_time(span.end_time)}"
        )
print(
    f"custom_five_receipt_check: original={original_check} | "
    f"filtered_copy={copy_check} | missing_span=tool.ticket.update"
)
print("fixture_network_clients: none | model_calls: 0 | n8n_runs: 0")
provider.shutdown()
