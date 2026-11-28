---
name: link-check
description: Audit the wiki graph (Level 2/4). Use when the user says "check my links", "find broken links", "what notes are unlinked/orphaned", "find missing notes", or "tidy up the wiki". Reports [[links]] that point to notes that don't exist yet, and orphan notes with no connections.
---

# Link Check Skill

## Purpose
Keep the wiki graph healthy: surface **broken links** (a `[[note]]` referenced but never
written — a deliberate TODO) and **orphans** (notes nobody links to). A connected graph is
what makes Levels 3-4 (semantic search + knowledge graph) powerful.

## Steps
1. Run the engine:
   ```bash
   python scripts/brain.py links
   ```
2. Read the report. For each **broken link**, decide with the user:
   - Write the missing note (use `new-note`), OR
   - Fix the typo'd link, OR
   - Leave it as an intentional placeholder.
3. For each **orphan**, suggest 1-2 existing notes it could link to, and add the
   `[[wiki-links]]` if the user agrees.
4. After edits, run `python scripts/brain.py reindex` to refresh the index.

## Rules
- Don't auto-create or auto-delete notes — propose, then act on confirmation.
- Broken links are not errors by default; they're a backlog of notes worth writing.
- Prefer linking orphans into existing Maps of Content (`maps/`) over leaving them stranded.
