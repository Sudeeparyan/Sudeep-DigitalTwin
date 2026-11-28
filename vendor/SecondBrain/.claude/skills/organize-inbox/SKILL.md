---
name: organize-inbox
description: Process and file the inbox. Use when the user says "organize my inbox", "process my notes", "sort my captures", "clean up the inbox", or "file these". Reads every note in 00-inbox/, classifies each with the PARA method, moves it to the right folder, links it, and updates MEMORY.md.
---

# Organize Inbox Skill

## Purpose
Turn raw captures in `00-inbox/` into well-filed, linked notes using **PARA**.

## PARA decision rule (apply per item)
Ask, in order:
1. Is it tied to a goal with a deadline I'm actively working toward? → **`01-projects/`**
2. Is it an ongoing responsibility with no end date (career, health, MSc, finances)? → **`02-areas/`**
3. Is it reference material on a topic I care about? → **`03-resources/`**
4. Is it done / no longer relevant? → **`04-archive/`**
5. Is it about a specific person? → **`people/`**
6. Is it a task/event for a specific day? → fold into the relevant `daily/` note.

When genuinely ambiguous, default to `03-resources/` and tag it for review rather than
guessing a project.

## Steps
1. List every file in `00-inbox/`. If empty, say so and stop.
2. **Show a triage table first** and get a quick OK before moving (one bulk confirm is fine):

   | Inbox item | → Destination | New slug | Why |
   |-----------|---------------|----------|-----|
   | 2026-06-20-1430-rag-idea.md | 03-resources/ | rag-notes-search.md | reference topic |

3. For each item the user approves:
   - Move it to the destination folder with a clean kebab-case filename.
   - Update its frontmatter: set `type`, `status`, `updated`, and meaningful `tags`.
   - Add `[[wiki-links]]` to any related existing notes you find (Grep the vault).
   - Add a one-line pointer under the right section of `MEMORY.md`.
4. Report a summary: how many filed, where, and any items you left in the inbox with a reason.

## Rules
- Move (don't copy) — the inbox should end nearly empty.
- Never delete an item; if it's junk, move to `04-archive/` and note why.
- Preserve the original capture content; you may improve titles/tags, not the substance.
- Keep `MEMORY.md` in sync — every significant filed note gets an index line.
- Confirm before moving more than a few files at once.
