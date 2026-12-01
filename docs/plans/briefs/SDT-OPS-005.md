# Task Brief — `SDT-OPS-005`: Preview deploy per ADR-003 (Q8/Q9 gated)

- **Task ID:** `SDT-OPS-005` · **Milestone:** `SDT-M4` · **Agent:** `claude`
- **Depends:** `SDT-WLD-002`
- **Touches:** `.github/workflows/deploy-preview.yml`, `docs/runbooks/deploy.md`, `docs/results/SDT-OPS-005.md`
- **Design:** [10-ARCHITECTURE-DECISIONS.md](../10-ARCHITECTURE-DECISIONS.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Create owner-gated Preview Deploy workflow (`workflow_dispatch` + preview environment + privacy-scan gate) + `docs/runbooks/deploy.md`, proving planted canary aborts deploy.

## Requirements & Implementation Notes

Preview deploy per ADR-003 (Q8/Q9 gated). **Done when:** preview reachable; deploy blocked on a planted leak.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-OPS-005.md` records exact commands and real outputs using repo-relative paths only.
