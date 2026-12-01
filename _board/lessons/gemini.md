# Lessons for `gemini` (Antigravity Worker)

Read this file before claiming or resuming any task (`SDT-OPS-007`, `docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md` §5.3).

## Windows & Tooling Traps
- **Capital drive letter (R17):** Keep working directories in uppercase `C:\...` on Windows and use `npm.cmd` / `npx.cmd` in PowerShell.
- **Board lock discipline:** Update task state only via `_board/board.py` (`next`, `note`, `done`, `block`, `pause`); checkpoint every 30 minutes with a `resume here:` note (R4).

## Assets, Research & Licensing Traps
- **Protagonist vs. robot rule (R15):** Sudeep is the only human avatar. Every AI agent model must be a stylized robot/drone/mech built to the Robot Factory budgets (<= 4,000 tris per robot on Mobile, shared skeleton/atlas).
- **Facts and licences only (R19, R24):** Never fabricate metrics, counts, or live checks. Mark unverified live paths explicitly as `NOT VERIFIED LIVE`, and log every asset licence (CC0, MIT, Apache-2.0, or owner-authored) in `licences.json` and `CREDITS.md`.
- **Privacy scan before handoff (R16, R21):** Use repo-relative POSIX paths in all research reports, JSON datasets, and `.glb` metadata; run `node scripts/privacy-scan.mjs` before calling `board.py done`.
- **Two-strike stop (R7):** After two identical failures of the same check, stop, record the lesson, and call `board.py block`.
