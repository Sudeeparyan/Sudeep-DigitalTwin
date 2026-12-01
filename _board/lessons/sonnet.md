# Lessons for `sonnet` (Sonnet / Haiku Worker)

Read this file before claiming or resuming any task (`SDT-OPS-007`, `docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md` §5.3).

## Windows & Tooling Traps
- **Capital drive letter & PowerShell shims (R17):** Always run Vite, Vitest, and Playwright from uppercase `C:\...` using `npm.cmd` / `npx.cmd`.
- **Board checkpoints (R4):** Commit small working steps every 30 minutes, push, and record `board.py note <ID> "resume here: ..." --as sonnet`.

## Contracts, UI & QA Traps
- **Contracts first (R20):** Never hand-edit generated Zod or Pydantic files under `packages/world-data/generated/`; change JSON Schema sources and re-run codegen.
- **Three-viewport verification (R6):** Check every visible UI or HUD deliverable at `1440x900` (desktop), `390x844` (mobile portrait), and `844x390` (mobile landscape) with zero horizontal overflow.
- **Privacy scan (R16, R21):** Run `node scripts/privacy-scan.mjs` on every touched path; never leave local user paths, emails, phone numbers, or canary tokens in code or test fixtures.
- **Two-strike stop (R7):** After two identical verification failures, stop, record a factual lesson, and run `board.py block`.
