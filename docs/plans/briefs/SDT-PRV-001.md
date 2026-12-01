# Task Brief — `SDT-PRV-001`: WebAuthn passkeys + AES-256-GCM vault service

- **Task ID:** `SDT-PRV-001` · **Milestone:** `SDT-M6` · **Agent:** `claude`
- **Depends:** `SDT-JRV-002`
- **Touches:** `services/jarvis-core/app/privacy`, `docs/results/SDT-PRV-001.md`
- **Design:** [05-PRIVACY-WORLD-AND-VAULT-SECURITY.md](../05-PRIVACY-WORLD-AND-VAULT-SECURITY.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement WebAuthn ES256 passkey assertion verification + AES-256-GCM vault service (`/v1/jarvis/privacy/*`), rejecting unauthenticated, expired, wrong-origin, and replayed assertions.

## Requirements & Implementation Notes

WebAuthn passkeys + AES-256-GCM vault service. **Done when:** unauthenticated, expired and replayed assertions all rejected.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-PRV-001.md` records exact commands and real outputs using repo-relative paths only.
