# Task Brief — `SDT-WLD-010`: Island trailer holo-screens: poster atlas + one shared VideoTexture (14 §5.6)

- **Task ID:** `SDT-WLD-010` · **Milestone:** `SDT-M4` · **Agent:** `claude`
- **Depends:** `SDT-WLD-004`, `SDT-DATA-004`
- **Touches:** `apps/world/src/world/trailers`, `docs/results/SDT-WLD-010.md`
- **Design:** [14-VIDEO-MEMORY-AND-BRAG-STUDIO.md](../14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement Island Trailer Holo-Screens (`apps/world/src/world/trailers/`): instanced poster billboards + 1 shared `VideoTexture` on nearest island, drawCalls <= baseline + 1.

## Requirements & Implementation Notes

Island holo-screens ([14 §5.6](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)): poster atlas on existing billboards, one shared `VideoTexture` for the nearest island, mobile autoplay rules, low-power posters only. **Done when:** shots show posters with draw calls ≤ baseline + 1; nearest island plays at 390×844.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-WLD-010.md` records exact commands and real outputs using repo-relative paths only.
