# Task Brief — `SDT-OPS-004`: Encrypted vault backups to an owner-chosen private remote, restore drill, crypto-erase procedure (R12a)

- **Task ID:** `SDT-OPS-004` · **Milestone:** `SDT-M1` · **Agent:** `claude`
- **Depends:** `SDT-JRV-002`
- **Touches:** `scripts/vault-backup`, `docs/runbooks/vault-backup.md`, `docs/results/SDT-OPS-004.md`
- **Design:** [05-PRIVACY-WORLD-AND-VAULT-SECURITY.md](../05-PRIVACY-WORLD-AND-VAULT-SECURITY.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement AES-256-GCM encrypted vault backup (`backup.py`), byte-identical restore (`restore.py`), and `R12a` crypto-erase (`crypto_erase.py`) with manifest verification and scratch-vault tests.

## Requirements & Implementation Notes

Encrypted vault backups to an owner-chosen private remote, restore drill, crypto-erase procedure (R12a). **Done when:** restore drill on a scratch vault is byte-identical.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-OPS-004.md` records exact commands and real outputs using repo-relative paths only.
