---
name: sync-brain
description: Maintenance — keep the whole brain consistent (Level 5). Use when the user says "sync my brain", "update everything", "rebuild the index/graph", "run maintenance", or after a batch of edits. Runs reindex + index + graph + link-check in one pass.
---

# Sync Brain Skill

## Purpose
One command that keeps every layer in sync after you've added or changed notes — the
heartbeat of the autonomous Level 5 system.

## Steps
1. Run the full sync:
   ```bash
   python scripts/brain.py sync
   ```
   This runs, in order:
   - `reindex` → refresh `MEMORY.md` (Level 2 index)
   - `index`   → rebuild the search vectors (Level 3)
   - `graph`   → rebuild the knowledge graph + Mermaid map (Level 4)
   - `links`   → report broken links + orphans (Level 2/4 health)
2. Summarize the output for the user: notes indexed, broken links, orphans.
3. If broken links / orphans appeared, offer to run `link-check` follow-ups.

## When to use
- After `organize-inbox` files a batch of items.
- After writing several new notes.
- As the scheduled job in an autonomous setup (see `SCHEDULING.md`).

## Rules
- Safe to run anytime — it only regenerates derived artifacts, never edits note content.
- Fast on small vaults; on large ones, run after batches rather than every edit.
