---
name: semantic-search
description: Meaning-based search over the whole brain (Level 3). Use when keyword recall isn't enough — "find notes related to X conceptually", "what's similar to…", "search by meaning", or when the user's words won't literally appear in the note. Uses vector embeddings (falls back to TF-IDF if not installed).
---

# Semantic Search Skill

## Purpose
Retrieve notes by **meaning**, not exact keywords — the Level 3 upgrade over `recall`.
"Notes about shipping AI to edge devices" should find a note titled "TinyML on Raspberry
Pi" even with no shared words.

## How it works
- `python scripts/brain.py index` embeds every note into a vector index (`.index/`).
- `python scripts/brain.py search "query"` returns the closest notes by cosine similarity.
- **Engine auto-detects:** if `sentence-transformers` is installed → real semantic
  embeddings (`all-MiniLM-L6-v2`); otherwise → a zero-dependency TF-IDF keyword engine.
  Install with `pip install -r requirements.txt`.

## Steps
1. Ensure the index is fresh (rebuild if notes changed):
   ```bash
   python scripts/brain.py index
   ```
2. Run the query:
   ```bash
   python scripts/brain.py search "your conceptual question"
   ```
3. Open the top hits, read them, and synthesize an answer **citing the file paths** (same
   citation discipline as `recall`).
4. Follow `[[wiki-links]]` from the hits to surface related notes.

## When to use which
- `recall` → fast, exact-keyword lookup + answer.
- `semantic-search` → fuzzy/conceptual queries, "find things like this", discovery.

## Rules
- Reindex after adding/editing many notes, or results go stale.
- Always cite real paths from the results — never invent.
- Note which engine ran (embeddings vs tfidf) if results look weak — suggest installing
  requirements.txt for true semantic search.
