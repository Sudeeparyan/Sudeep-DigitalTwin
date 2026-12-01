# Task Brief — `SDT-GEN-004`: Brag Studio runner: public non-fork repos, headless brag-slim, gates 1-4 (14 §5)

- **Task ID:** `SDT-GEN-004` · **Milestone:** `SDT-M4` · **Agent:** `sonnet`
- **Depends:** `SDT-OPS-008`, `SDT-RES-010`, `SDT-REPO-001`, `SDT-DATA-004`
- **Touches:** `tools/brag-studio`, `docs/results/SDT-GEN-004.md`
- **Design:** [14-VIDEO-MEMORY-AND-BRAG-STUDIO.md](../14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement Brag Studio Runner (`tools/brag-studio/`): non-fork public guard, headless brag-slim/ffmpeg+Playwright 20s 1080p MP4 + 640x360 WebP poster, Gates 1-4, release uploader.

## Requirements & Implementation Notes

**Brag Studio runner** ([14 §5](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)): picks public non-fork repos, fresh clone in `_desks/studio/`, headless `/brag-slim` on the Claude CLI, gates 1–4 (privacy scan, self-watch, file checks, licences), WebP poster, owner-run release upload script. **Done when:** a fixture public repo yields `brag.mp4` + poster + `share-copy.txt` passing all gates; a fork and a private repo are refused.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-GEN-004.md` records exact commands and real outputs using repo-relative paths only.
