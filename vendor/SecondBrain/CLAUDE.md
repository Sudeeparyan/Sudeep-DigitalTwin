# 🧠 Second Brain — Operating Manual (for Claude)

This file is auto-loaded whenever Claude Code runs in this folder. It tells you (Claude)
how to **operate Sudeep's Second Brain**. Read it before doing anything in this vault.

## What this is

A personal knowledge vault organized with the **PARA** method (Projects, Areas,
Resources, Archive) plus an **Inbox** for frictionless capture. Everything is plain
Markdown so it stays portable, greppable, and version-controlled.

All **5 levels are built** (see [LEVELS.md](LEVELS.md)): file/folder organization (L1),
a wiki index + links (L2), semantic search (L3), a knowledge graph (L4), and an autonomous
librarian + scheduling (L5). The engine for L2–L5 is one stdlib file: `scripts/brain.py`.

## Folder map (where things live)

| Folder | What goes here | PARA role |
|--------|----------------|-----------|
| `00-inbox/` | Raw, unsorted captures. **Always capture here first.** | Capture |
| `01-projects/` | Active efforts with a goal + deadline (e.g. "Land AI job by Sept") | Projects |
| `02-areas/` | Ongoing responsibilities, no end date (Health, Finances, Career, MSc) | Areas |
| `03-resources/` | Topics & reference material you care about (LLMs, Python, recipes) | Resources |
| `04-archive/` | Anything inactive/done. Nothing is deleted — it's archived. | Archive |
| `daily/` | One note per day: `YYYY-MM-DD.md` (log, tasks, captures) | Journal |
| `people/` | One note per person (CRM-lite): context, conversations, follow-ups | People |
| `templates/` | Note templates the skills copy from | System |
| `.claude/skills/` | The skills that operate this brain | System |

## The golden rules

1. **Capture is frictionless.** New thoughts go to `00-inbox/` immediately. Don't make
   the user decide where it belongs at capture time — that's what `organize-inbox` is for.
2. **Never delete — archive.** Move finished/irrelevant items to `04-archive/`.
3. **One concept per file.** Filenames are short kebab-case slugs (`rag-pipelines.md`).
4. **Link liberally.** Cross-link related notes with `[[note-slug]]` wiki-links. A link to
   a note that doesn't exist yet is fine — it's a TODO marker for a future note.
5. **Date everything.** Notes carry a `created:` and `updated:` date in frontmatter.
6. **Keep [MEMORY.md](MEMORY.md) current.** It's the index/wiki seed — add a one-line
   pointer when you create a significant note.
7. **Plain Markdown only.** No databases, no binary formats at this level.

## Note frontmatter (use on every note)

```markdown
---
title: Human readable title
type: project | area | resource | person | daily | capture
status: active | someday | done | archived
tags: [ai, career]
created: 2026-06-20
updated: 2026-06-20
---
```

## How to operate (skills)

| When the user says… | Use skill | Level |
|---------------------|-----------|-------|
| "capture this", "note this", "remember…" | `capture` | 1 |
| "organize my inbox", "process my notes" | `organize-inbox` | 1 |
| "what do I know about X", "find my notes on…" | `recall` | 1 |
| "start my day", "daily note", "log this" | `daily-note` | 1 |
| "new note", "create a project/resource/person note" | `new-note` | 2 |
| "check my links", "find broken/orphan notes" | `link-check` | 2/4 |
| "find notes related to X", "search by meaning" | `semantic-search` | 3 |
| "build/show my knowledge graph", "what connects to X" | `knowledge-graph` | 4 |
| "sync my brain", "update everything", "run maintenance" | `sync-brain` | 5 |
| "tend my brain", "run the librarian" | `librarian` agent | 5 |

If no skill fits, operate the vault directly following the rules above.

## The engine — `scripts/brain.py`
A single standard-library Python file powers Levels 2-5 (run from the vault root):
`reindex` (rebuild MEMORY.md), `links` (broken/orphan report), `index` + `search "q"`
(semantic search), `graph` (knowledge graph + Mermaid), `digest` (recent + tasks),
`sync` (all of the above). Output is UTF-8; safe to run anytime — it only regenerates
derived artifacts, never edits note content. See [LEVELS.md](LEVELS.md) for details.

## Recall behavior (important)

When asked a question, **search the vault first** (`recall` skill / Grep across all
folders) before answering from your own knowledge. Always cite the source note path so
the user can verify. If you find nothing, say so and offer to capture it.

## Style

Match the user's existing systems (see their ResumeBuilder repo): emoji section headers,
Markdown tables, short scannable bullets. Be concise. Confirm before bulk-moving or
overwriting files.
