# Lessons for `claude` (Opus Lead)

Read this file before claiming or resuming any task (`SDT-OPS-007`, `docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md` §5.3).

## Windows & Tooling Traps
- **Capital drive letter for Vite & Playwright (R17):** Always run Vite builds and Playwright scripts from uppercase `C:\...` (never lowercase `c:\...`) to avoid Windows HTML proxy casing bugs.
- **PowerShell shims:** Always use `npm.cmd` and `npx.cmd` instead of bare `npm` / `npx` on Windows PowerShell.
- **Atomic board reads on Windows (`SDT-OPS-010`):** Never hand-edit `_board/state.json`; always mutate through `_board/board.py` so OS locks and `read_text_retry` prevent transient `PermissionError` during concurrent swaps.

## Architecture, Security & Budget Traps
- **Draw-call ceiling (R14):** Every 3D zone must stay strictly under **100 draw calls** on Standard and Mobile tiers (`InstancedMesh`, merged static geometry, baked atlases).
- **Owner-only CLIs (R22, ADR-006):** Never expose Claude CLI or Antigravity CLI tiers to public/visitor requests, and never pass `--bare` to `claude -p` (it skips subscription auth).
- **Zero leakage (R16, R21):** Run `node scripts/privacy-scan.mjs` on every deliverable and never commit local absolute user paths, emails, phone numbers, or credentials.
- **Two-strike stop (R7):** If the exact same verification command fails twice with the same error, stop immediately, log a lesson in `_board/lessons/entries.jsonl`, and escalate via `board.py block`.
- **Revertable history (R11):** Never work directly on `main`; merge verified branches with `git merge --no-ff`.
