# Task Brief — `SDT-OPS-006`: Production deploy after owner sign-off (Q9)

- **Task ID:** `SDT-OPS-006` · **Milestone:** `SDT-M7` · **Agent:** `claude`
- **Depends:** `SDT-QA-004`
- **Touches:** `.github/workflows/deploy-prod.yml`, `docs/results/SDT-OPS-006.md`
- **Design:** [10-ARCHITECTURE-DECISIONS.md](../10-ARCHITECTURE-DECISIONS.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Author gated Production Deploy workflow (`.github/workflows/deploy-prod.yml`), update `README.md`, reconcile milestones and tags.

## Requirements & Implementation Notes

Production deploy after owner sign-off (Q9). **Done when:** live URL passes privacy scan and smoke test.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-OPS-006.md` records exact commands and real outputs using repo-relative paths only.
