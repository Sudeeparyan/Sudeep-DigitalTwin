# Task Brief — `SDT-JRV-006`: Converters

- **Task ID:** `SDT-JRV-006` · **Milestone:** `SDT-M2` · **Agent:** `claude`
- **Depends:** `SDT-JRV-002`
- **Touches:** `services/jarvis-core/app/ingest/converters`, `services/jarvis-core/app/ingest/wiki`, `docs/results/SDT-JRV-006.md`
- **Design:** [04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md](../04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement local document converters (.md, .txt, .html, .json, .csv, .py/.ts, .ipynb, PDF/DOCX/image hooks) with confidence scoring + review tray + ingest-time Wiki compiler generating `03-resources/wiki/` links.

## Requirements & Implementation Notes

Converters: `markitdown` → your Knowledge Hub converter (confidence score) → OCR fallback; ingest-time wiki compile (F-02, F-03, F-40, F-41). **Done when:** 10 fixture files of 8 types convert with scores; low-confidence files land in the review tray; wiki pages link back to sources.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-JRV-006.md` records exact commands and real outputs using repo-relative paths only.
