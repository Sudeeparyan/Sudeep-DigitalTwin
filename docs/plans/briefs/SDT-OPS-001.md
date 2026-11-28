# Task Brief — `SDT-OPS-001`: Initialize Shared Board, Git Guards & Agent Desks

- **Task ID:** `SDT-OPS-001`
- **Milestone:** `SDT-M0`
- **Assigned Agent:** `claude`
- **Prerequisite:** Owner sets `IMPLEMENTATION: ON` in [../../../TASKS.md](../../../TASKS.md)
- **Allowed `touches`:** `_board/`, `.gitignore`, `.githooks/`

---

## Goal
Set up the atomic multi-agent coordination board (`_board/board.py`) ported from `C:\Users\sudee\Desktop\ai_world\_board\`, enforce strict git-ignore and pre-commit secret/privacy guards so `private_vault/` and `private_inputs/` can never be committed, and prepare isolated git worktree desks (`_desks/gemini/`, `_desks/sonnet/`).

## Steps
1. Verify `TASKS.md` line 7 reads `IMPLEMENTATION: ON`.
2. Apply board decision `Q7` / [ADR-007](../10-ARCHITECTURE-DECISIONS.md): either initialize standalone `_board/` in this repo or register `SDT` as App 4 on the shared `ai_world` board with absolute desk paths.
3. Create `.gitignore` blocking `private_vault/`, `private_inputs/`, `_desks/`, `_backup/`, `.env*`, `*.pem`, `*.key`, `node_modules/`, `dist/`, `__pycache__/`, `.venv/`, and `verification-shots/`.
4. Port `_board/board.py` configured for app prefix `SDT` and areas `OPS`, `WLD`, `AVT`, `MOB`, `JRV`, `SIM`, `PRV`, `DOC`, `RES`, `REPO`, `BLD`, `IMG`, `GEN`, `QA`, `UI`, `DATA`, `OWN`.
5. Seed `_board/state.json` with all tasks from `TASKS.md` and questions `Q1`–`Q10`.
6. Add `.githooks/pre-commit` blocking commits containing `private_vault/` paths, API keys, or unauthorized main-folder worker commits.

## Verification ("Done when")
- `python _board/board.py check` exits `0` (including disjoint `touches` validation and multi-agent lock race test).
- Attempting to stage a dummy file inside `private_vault/` is rejected by `.gitignore` and `.githooks/pre-commit`.
- `RESULT.md` records exact command outputs.
