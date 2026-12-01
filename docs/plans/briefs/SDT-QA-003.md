# Task Brief — `SDT-QA-003`: Full privacy boundary tests + STRIDE / OWASP LLM Top 10 review

- **Task ID:** `SDT-QA-003` · **Milestone:** `SDT-M6` · **Agent:** `sonnet`
- **Depends:** `SDT-PRV-002`
- **Touches:** `services/jarvis-core/tests/test_privacy_boundary.py`, `docs/security/threat-model.md`, `docs/results/SDT-QA-003.md`
- **Design:** [05-PRIVACY-WORLD-AND-VAULT-SECURITY.md](../05-PRIVACY-WORLD-AND-VAULT-SECURITY.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Write `services/jarvis-core/tests/test_privacy_boundary.py` + `docs/security/threat-model.md` covering STRIDE & OWASP LLM Top 10 across HTTP/WS/vault/indexes/dist.

## Requirements & Implementation Notes

Full privacy boundary tests + STRIDE / OWASP LLM Top 10 review. **Done when:** all findings fixed or accepted by the owner.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-QA-003.md` records exact commands and real outputs using repo-relative paths only.
