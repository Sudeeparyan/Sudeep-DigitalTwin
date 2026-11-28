---
name: capture
description: Frictionless capture. Use when the user says "capture this", "note this down", "remember…", "add to my brain/inbox", or dumps a raw thought/idea/link/quote they want saved without deciding where it goes. Writes a timestamped Markdown note into 00-inbox/.
---

# Capture Skill

## Purpose
Get a thought out of the user's head and into the brain in **one step**, with zero
friction. Do NOT ask where it should be filed — that's the `organize-inbox` skill's job.

## When to use
- "capture this: …", "note this down", "remember that …", "add to my inbox"
- The user pastes a link, quote, idea, or task and wants it saved for later.

## Steps
1. Take the user's raw text as the note body. If they pasted a URL, keep it and add a
   one-line note of why it matters (ask only if totally unclear).
2. Generate a short kebab-case slug from the content (e.g. `rag-notes-search-idea`).
3. Create `00-inbox/YYYY-MM-DD-HHMM-<slug>.md` using the structure below.
4. Confirm in one line: `📥 Captured → 00-inbox/<filename>`. Do not over-explain.

## Note format
```markdown
---
title: <short title>
type: capture
status: active
tags: []
created: <YYYY-MM-DD>
updated: <YYYY-MM-DD>
source: <url or "thought">
---

<the user's raw content, lightly cleaned up>

<!-- triage: leave for `organize-inbox` to file into PARA -->
```

## Rules
- One capture = one file. If the user dumps several distinct items, make several files.
- Never lose the user's words — preserve them; only fix obvious typos.
- Don't classify, don't move to PARA folders, don't update MEMORY.md here.
- Use the real current date/time for the filename and frontmatter.
