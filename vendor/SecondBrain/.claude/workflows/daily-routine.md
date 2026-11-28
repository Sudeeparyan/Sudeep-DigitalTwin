# 🌅 Daily Routine (Level 5 autonomous)

A morning + evening loop you can run by hand or schedule. Invoke the `librarian` agent, or
follow these steps.

## Morning (2 min)
1. `python scripts/brain.py digest` — see inbox count, recent notes, open tasks.
2. `start my day` → creates `daily/YYYY-MM-DD.md`; carry over unfinished `- [ ]` tasks.
3. Skim the digest's open tasks; pick today's top 3 into the daily note.

## Evening (3 min)
1. Capture loose ends → `00-inbox/` (`capture: …`).
2. Run the **librarian** to file the day's captures and link them.
3. `python scripts/brain.py sync` — refresh index + graph.
4. Log wins/notes in today's daily note.

> Automate it: see `SCHEDULING.md` to run the librarian every morning.
