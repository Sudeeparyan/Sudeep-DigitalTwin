# Task Brief — `SDT-GEN-002`: YouTube launch script, hooks, Shorts storyboard, made with F-90–F-92 (claude-code-video-toolkit, video-editing

- **Task ID:** `SDT-GEN-002` · **Milestone:** `SDT-M7` · **Agent:** `gemini`
- **Depends:** `SDT-QA-004`
- **Touches:** `docs/showcase`, `docs/results/SDT-GEN-002.md`
- **Design:** [14-VIDEO-MEMORY-AND-BRAG-STUDIO.md](../14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Author complete YouTube launch showcase script, 5 hooks, Shorts storyboard, shot list, and metadata in `docs/showcase/` using `youtube-showcase` skills.

## Requirements & Implementation Notes

YouTube launch script, hooks, Shorts storyboard, made with F-90–F-92 (`claude-code-video-toolkit`, `video-editing-skill`, `youtube-agent-skill`). **Done when:** package delivered.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-GEN-002.md` records exact commands and real outputs using repo-relative paths only.
