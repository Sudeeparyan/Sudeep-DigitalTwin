# ⚙️ Scheduling — make the brain autonomous (Level 5)

Level 5 = the brain maintains itself. There are three ways to automate it, from simplest to
most hands-off. Pick one; you can change later.

## Option A — Claude Code scheduled agents (recommended)
Use the **`/schedule`** skill in Claude Code to run the librarian on a cron schedule in the
cloud. Example asks:
- *"Schedule the librarian agent to run every weekday at 8am"*
- *"Schedule `python scripts/brain.py sync` every Sunday at 6pm"*

This creates a routine that opens this folder, runs the job, and reports back — no machine
needed on your end.

## Option B — `/loop` for a working session
While you're actively dumping notes, run a self-pacing loop so the brain organizes itself in
the background:
- *"/loop run the librarian to keep my inbox empty"*

Good for a heavy capture day; stops when you stop.

## Option C — OS scheduler (fully local, no Claude)
Run the deterministic maintenance (no LLM) on a timer. This keeps the index/graph fresh even
when you're not in Claude:

**Windows Task Scheduler** (PowerShell, one-time setup):
```powershell
$action  = New-ScheduledTaskAction -Execute "python" `
  -Argument "scripts\brain.py sync" -WorkingDirectory "$HOME\OneDrive\Desktop\SecondBrain"
$trigger = New-ScheduledTaskTrigger -Daily -At 8am
Register-ScheduledTask -TaskName "SecondBrainSync" -Action $action -Trigger $trigger
```

> Note: Option C runs the *deterministic* parts (reindex, embed, graph, link report).
> The *intelligent* parts (filing the inbox, writing missing notes, connecting orphans)
> need the `librarian` agent — use Option A or B for those.

## What "fully autonomous" looks like (the goal)
1. Captures arrive automatically (later upgrade: pull from email/calendar/browser via MCP).
2. A scheduled **librarian** files + links them every morning (Option A).
3. `brain.py sync` keeps index + graph current.
4. A daily digest lands in `daily/` so you wake up to an organized brain.

Start with Option A scheduling the librarian once a day — that alone gets you 80% of Level 5.
