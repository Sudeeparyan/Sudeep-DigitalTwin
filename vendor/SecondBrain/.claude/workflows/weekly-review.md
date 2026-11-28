# 📆 Weekly Review (Level 5 autonomous)

A 15-minute Friday/Sunday pass to keep the brain healthy and surface insight.

## Steps
1. **Clear the inbox** — run the `librarian` (or `organize-inbox`) until `00-inbox/` is empty.
2. **Graph health** — `python scripts/brain.py links`:
   - Write the most valuable "broken link" notes with `new-note`.
   - Connect orphans into a MOC (`maps/`).
3. **Rebuild + explore** — `python scripts/brain.py graph`, open `maps/knowledge-graph.md`,
   and look at the hub notes. Ask: *"what connects to my top hub this week?"*
4. **Project check** — review `01-projects/`: any done → move to `04-archive/`; any stalled
   → add a next action.
5. **Reflect** — append a short weekly note to `daily/` (or a `03-resources/weekly-YYYY-WW.md`):
   wins, what I learned, what to focus on next week.

> Automate the boring parts: schedule `python scripts/brain.py sync` weekly (see `SCHEDULING.md`).
