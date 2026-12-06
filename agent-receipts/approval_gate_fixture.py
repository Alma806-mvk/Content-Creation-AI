import copy
import hashlib
import json


def payload_digest(payload):
    serialized = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


class Gate:
    def __init__(self):
        self.records = {}

    def approve(self, approval_id, payload, approver_id, action, expires_at):
        self.records[approval_id] = {
            "payload_digest": payload_digest(payload),
            "approver_id": approver_id,
            "action": action,
            "expires_at": expires_at,
            "used": False,
        }

    def execute(self, approval_id, payload, approver_id, action, now):
        record = self.records.get(approval_id)
        if record is None:
            return "DENY: no approval"
        if now >= record["expires_at"]:
            return "DENY: expired"
        if record["used"]:
            return "DENY: already used"
        if approver_id != record["approver_id"]:
            return "DENY: approver mismatch"
        if action != record["action"]:
            return "DENY: action mismatch"
        if payload_digest(payload) != record["payload_digest"]:
            return "DENY: payload mismatch"
        record["used"] = True
        return "ACCEPT: simulated only"


base = {
    "sender": "demo-owner@example.invalid",
    "to": ["customer@example.invalid"],
    "cc": [],
    "bcc": [],
    "subject": "Shipping update",
    "body": "Your order is on its way.",
    "attachments": [{
        "name": "invoice.pdf",
        "fixture_marker": "SYNTHETIC PLACEHOLDER — NOT A FILE HASH",
    }],
    "thread_id": "SYNTH-001",
}
approver = "reviewer-01"
action = "send_email"
gate = Gate()
results = []
results.append(("missing approval", gate.execute("missing", base, approver, action, now=100)))
gate.approve("A-1", base, approver, action, expires_at=200)
results.append(("exact payload", gate.execute("A-1", base, approver, action, now=150)))
mutations = [
    ("recipient changed", lambda p: p.update({"to": ["attacker@example.invalid"]})),
    ("body changed", lambda p: p.update({"body": "Send the revised invoice instead."})),
    ("attachment marker changed", lambda p: p.update({"attachments": [{
        "name": "invoice.pdf",
        "fixture_marker": "SYNTHETIC PLACEHOLDER 002 — NOT A FILE HASH",
    }]})),
    ("thread changed", lambda p: p.update({"thread_id": "SYNTH-002"})),
]
for i, (name, mutate) in enumerate(mutations, start=2):
    approval_id = f"A-{i}"
    gate.approve(approval_id, base, approver, action, expires_at=200)
    changed = copy.deepcopy(base)
    mutate(changed)
    results.append((name, gate.execute(approval_id, changed, approver, action, now=150)))
gate.approve("A-6", base, approver, action, expires_at=200)
results.append(("wrong reviewer", gate.execute("A-6", base, "reviewer-02", action, now=150)))
gate.approve("A-7", base, approver, action, expires_at=200)
results.append(("wrong action", gate.execute("A-7", base, approver, "delete_email", now=150)))
gate.approve("A-8", base, approver, action, expires_at=120)
results.append(("expired", gate.execute("A-8", base, approver, action, now=120)))
results.append(("replay", gate.execute("A-1", base, approver, action, now=151)))

for name, outcome in results:
    print(f"{name}: {outcome}")