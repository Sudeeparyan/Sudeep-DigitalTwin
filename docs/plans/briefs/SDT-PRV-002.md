# Task Brief — `SDT-PRV-002`: Vault doors, hidden rooms, private simulation chamber, streamed only after unlock

- **Task ID:** `SDT-PRV-002` · **Milestone:** `SDT-M6` · **Agent:** `claude`
- **Depends:** `SDT-PRV-001`, `SDT-WLD-002`, `SDT-WLD-006`
- **Touches:** `apps/world/src/world/zones/PrivacyVaults.tsx`, `docs/results/SDT-PRV-002.md`
- **Design:** [05-PRIVACY-WORLD-AND-VAULT-SECURITY.md](../05-PRIVACY-WORLD-AND-VAULT-SECURITY.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Zone 6 Biometric Privacy Vaults (sealed Sentinel airlock for visitors; decrypted Vault rooms, Memory Cinema & Private Chrono-Mirror streamed only after WebAuthn unlock).

## Requirements & Implementation Notes

Vault doors, hidden rooms, private simulation chamber, streamed only after unlock. **Done when:** visitor sees sealed door; owner walks in.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-PRV-002.md` records exact commands and real outputs using repo-relative paths only.
