---
name: recall
description: Search the second brain and answer from it. Use when the user asks "what do I know about X", "find my notes on…", "recall…", "have I written anything about…", "what did I save about…", or any question that should be answered from their own notes before general knowledge. Searches all folders, cites sources, synthesizes.
---

# Recall Skill

## Purpose
Answer the user's question **from their own brain first**, with citations — not from your
own training knowledge alone.

## Steps
1. Read `MEMORY.md` to get the lay of the land (the index/wiki).
2. Grep across the whole vault for the topic and its synonyms:
   - Search `00-inbox/ 01-projects/ 02-areas/ 03-resources/ 04-archive/ daily/ people/`.
   - Try a few query variations (e.g. "RAG" → "retrieval", "vector", "embedding").
3. Open the most relevant matches and read enough to answer accurately.
4. Synthesize a concise answer. **Cite every source** as a clickable path, e.g.
   `[rag-notes-search.md](03-resources/rag-notes-search.md)`.
5. Follow the `[[wiki-links]]` in those notes to surface related material the user forgot.

## Output format
```
**Answer:** <2–6 sentence synthesis>

**From your notes:**
- [note-title](path/to/note.md) — what it says that's relevant
- [other-note](path) — …

**Related (linked notes):** [[slug-a]], [[slug-b]]
```

## Rules
- If nothing is found, say so plainly and offer: "Want me to `capture` this so it's in the
  brain next time?"
- Distinguish clearly between what's **in the brain** (cite it) and what you're adding from
  **general knowledge** (label it).
- Never fabricate a note or a path. Only cite files that exist.
- Keep it tight — this is recall, not an essay.
