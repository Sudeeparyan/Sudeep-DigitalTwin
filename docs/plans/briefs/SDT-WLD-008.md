# Task Brief — `SDT-WLD-008`: Generic machine room that replays machine.events.json (ADR-012) + Code Realm portal from your DSA repo (F-08,

- **Task ID:** `SDT-WLD-008` · **Milestone:** `SDT-M4` · **Agent:** `claude`
- **Depends:** `SDT-RES-006`, `SDT-REPO-002`, `SDT-WLD-001`
- **Touches:** `apps/world/src/world/machines`, `docs/results/SDT-WLD-008.md`
- **Design:** [12-TOP-FEATURES-HARVEST.md](../12-TOP-FEATURES-HARVEST.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Generic 3D Machine Room replaying `sdt.machine-events/1` with interactive switches + captions for `DSW-Local-RAG` & 12 flagships + DSA Code Realm portal (< 100 draw calls).

## Requirements & Implementation Notes

Generic machine room that replays `machine.events.json` (ADR-012) + **Code Realm** portal from your `DSA` repo (F-08, F-09). **Done when:** the RAG machine (`DSW-Local-RAG`) plays every switch combination with matching captions; < 100 draw calls.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-WLD-008.md` records exact commands and real outputs using repo-relative paths only.
