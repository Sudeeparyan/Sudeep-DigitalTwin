---
name: new-note
description: Create a properly structured note from a template (Level 2 wiki layer). Use when the user says "new note", "create a project/area/resource/person note", "add a note about…", or wants a permanent note (not a quick capture). Fills frontmatter, places it in the right PARA folder, adds [[wiki-links]], and updates the index.
---

# New Note Skill

## Purpose
Create a well-formed, *linked* note directly in the right place (skipping the inbox) — the
building block of the Level 2 wiki. Unlike `capture` (frictionless dump), this produces a
structured, cross-linked note.

## Steps
1. Decide the type from the request: project / area / resource / person / meeting.
2. Copy the matching template from `templates/<type>.md`.
3. Generate a kebab-case slug and place the file:
   - project → `01-projects/<slug>.md`
   - area → `02-areas/<slug>.md`
   - resource → `03-resources/<slug>.md`
   - person → `people/<slug>.md`
   - meeting → `03-resources/<slug>.md` (tag `meeting`)
4. Fill the frontmatter (real dates, sensible `tags`) and the body from what the user gave.
5. **Link it in:** Grep the vault for related notes and add `[[wiki-links]]` both ways where
   it makes sense (the new note links out; optionally add a backlink in the related note).
6. Run `python scripts/brain.py reindex` so `MEMORY.md` picks it up.
7. Confirm with the path and which notes you linked it to.

## Rules
- Always use a template — don't hand-roll structure.
- Every new note should connect to at least one existing note via `[[wiki-links]]` when a
  sensible relationship exists (this is what grows the graph for Levels 3-4).
- One concept per note; short slug; real dates.
- After creating, reindex so the wiki index stays current.
