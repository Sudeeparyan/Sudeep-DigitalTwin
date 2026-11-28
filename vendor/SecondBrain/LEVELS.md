# 🪜 The 5 Levels — what's built and how

This brain implements all five levels from the *"Every Level of a Claude Second Brain"*
model. Each level is additive. Here's what each one *is*, what file/skill/command powers it,
and how to use it.

---

## Level 1 — File & folder organization ✅
**Idea:** a logical place for everything, so retrieval is trivial.

- **Structure:** PARA — `00-inbox/`, `01-projects/`, `02-areas/`, `03-resources/`,
  `04-archive/`, plus `daily/` and `people/`.
- **Skills:** `capture`, `organize-inbox`, `recall`, `daily-note`.
- **Use it:** `capture: …` → `organize my inbox` → `what do I know about …`.

## Level 2 — Wiki / context index ✅
**Idea:** structure + cross-links so Claude (and you) understand how notes relate.

- **`MEMORY.md`** — auto-generated master index (table of contents).
- **`[[wiki-links]]`** — every note links to related notes; broken links = a backlog.
- **`maps/`** — hand-curated Maps of Content (e.g. `career-moc.md`).
- **Skills:** `new-note` (template + auto-link + reindex), `link-check`.
- **Commands:** `python scripts/brain.py reindex` · `python scripts/brain.py links`.
- **Use it:** `new note: project …` · `check my links`.

## Level 3 — Semantic search ✅
**Idea:** find notes by *meaning*, not keywords.

- **Engine:** `python scripts/brain.py index` builds vector embeddings into `.index/`;
  `python scripts/brain.py search "…"` ranks by cosine similarity.
- **Embeddings:** `sentence-transformers` (`all-MiniLM-L6-v2`, local, offline) if installed
  (`pip install -r requirements.txt`); otherwise a zero-dependency TF-IDF fallback.
- **Skill:** `semantic-search`.
- **Use it:** `find notes conceptually related to edge AI` (matches even with no shared words).

## Level 4 — Knowledge graph ✅
**Idea:** map entities & relationships to reveal patterns and non-obvious connections.

- **Engine:** `python scripts/brain.py graph` → `.index/graph.json` (full graph) +
  `maps/knowledge-graph.md` (Mermaid diagram + hub notes).
- **Nodes:** notes & tags. **Edges:** wiki-links & shared tags.
- **Skill:** `knowledge-graph`.
- **Use it:** `build my knowledge graph` · `what connects to my job search?`.

## Level 5 — Autonomous brain ✅
**Idea:** the brain maintains itself with minimal manual input.

- **Agent:** `.claude/agents/librarian.md` — files the inbox, links notes, rebuilds layers,
  writes a digest.
- **Skill:** `sync-brain` → `python scripts/brain.py sync` (reindex + index + graph + links).
- **Digest:** `python scripts/brain.py digest` (recent notes, open tasks, inbox count).
- **Workflows:** `.claude/workflows/daily-routine.md`, `weekly-review.md`.
- **Scheduling:** see `SCHEDULING.md` (Claude `/schedule`, `/loop`, or Windows Task Scheduler).
- **Use it:** `run the librarian` · schedule it daily.

---

## The engine at a glance (`scripts/brain.py`)
| Command | Level | Does |
|---------|-------|------|
| `reindex` | 2 | Rebuild `MEMORY.md` from all notes |
| `links` | 2/4 | Report broken wiki-links + orphan notes |
| `index` | 3 | Build the search index (embeddings or TF-IDF) |
| `search "q"` | 3 | Rank notes by meaning |
| `graph` | 4 | Build knowledge graph + Mermaid map |
| `digest` | 5 | Recent activity + open tasks |
| `sync` | 5 | reindex + index + graph + links in one pass |

Everything is plain Markdown + one stdlib Python file. No lock-in, fully git-friendly.
