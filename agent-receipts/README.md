**Version:** This README accompanies Agent Receipts Video 03 v10, dated 6 December 2026. The Python fixture itself is unchanged and matches the reference harness embedded in SCRIPT_03_v10.md.

**Purpose:** demonstrate that a one-use approval record can reject a changed message payload before an external send.

**Run boundary:** this is a self-contained, in-memory Python reference fixture. It makes no Gmail API call, uses no OAuth credentials, opens no approval UI, authenticates no human, sends no email and writes no persistent record. It has no external package dependencies.

**Important limitations:** reviewer-01 is an unauthenticated string, not a person or identity-provider assertion. The attachment marker is a synthetic placeholder, not a hash of actual file bytes. Serialization uses Python json.dumps with sorted keys and compact separators; it is not RFC 8785 JCS. The used flag is an in-memory Boolean, not an atomic database consume operation. This is demonstration code, not production authorization software.

**Expected output:** one simulated acceptance and nine denials. Every address uses the reserved example.invalid domain. Do not connect this fixture to a real mailbox or treat its output as evidence of a live send.

## Run

Requires Python 3 and only the standard library. Run `python approval_gate_fixture.py`. Compare the printed output with `expected_output.txt`.
