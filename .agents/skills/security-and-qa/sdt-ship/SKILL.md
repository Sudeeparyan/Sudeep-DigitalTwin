---
name: sdt-ship
description: "Final gate before a worker branch is reported done or a milestone is tagged. Use when finishing any task: verify, write RESULT.md, commit, and hand over to the lead. This is the SDT version of a ship checklist; it does not push to main."
source: SDT-authored by SDT-RES-004 from the SDT rules (AGENTS.md R6, R7, R11); gstack's own ship skill is tied to its runtime and was not copied
# SDT: only works inside this repo, so the skills CLI hides it from outside discovery.
metadata:
  internal: true
---

# SDT Ship

1. **Re-read the brief's "Done when"** and run every check in this session. Real output only (R19).
2. **Touches:** `git status` shows only paths in the task's `touches`. Nothing under `private_*`, `.env`, or `example_code/` is staged.
3. **Licences:** every copied file has a `CREDITS.md` entry (R19, R24).
4. **Visible work:** screenshots at `1440x900`, `390x844`, `844x390` inspected (R6); draw calls under 100 (R14); `npm run privacy:scan` clean (R21).
5. **`RESULT.md`:** what changed, the commands you ran with their real output, what you left out and why.
6. **Commit** on your lane branch as `<ID>: <summary>` (R2, R4). Never work on `main`, never force-push (R11).
7. **Two-strike rule (R7):** if the same check fails twice the same way, stop and use `board.py block` instead of retrying.
8. **Hand over:** `python _board\board.py done <ID> --as <name>`; the lead reviews and merges with `--no-ff`. Do not merge or tag yourself.
