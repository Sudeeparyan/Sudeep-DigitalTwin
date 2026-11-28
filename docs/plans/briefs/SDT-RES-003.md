# Task Brief — `SDT-RES-003`: Verify Claude & Antigravity CLI Bridges and SDKs

- **Task ID:** `SDT-RES-003`
- **Milestone:** `SDT-M0`
- **Assigned Agent:** `gemini`
- **Prerequisite:** `SDT-OWN-001` (CLIs installed & logged in)
- **Allowed `touches`:** `docs/research/RES-003-cli-bridges.md`

---

## Goal
Verify headless invocation, structured streaming output, rate-limit/quota failover signals, and terms-of-use boundaries for Claude CLI / Agent SDK and Antigravity CLI (`agy`) / `google-antigravity` Python SDK.

## Steps
1. Run read-only smoke checks against `claude -p --output-format stream-json`, Claude Agent SDK, `google-antigravity` Python SDK (`Agent` + `LocalAgentConfig`), and `agy -p --output-format stream-json --json-schema`.
2. Record exact exit codes, stderr/JSON quota-limit markers, and latency.
3. Confirm owner-only boundary per [ADR-006](../10-ARCHITECTURE-DECISIONS.md).

## Verification ("Done when")
- `docs/research/RES-003-cli-bridges.md` contains real captured outputs and unambiguous Tier 2 ↔ Tier 3 ↔ Tier 4 failover signals.
