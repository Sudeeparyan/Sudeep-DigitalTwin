# 🧠 Second Brain

A personal, AI-operated knowledge vault — plain Markdown, organized with **PARA**, and
driven by **Claude Code skills**. **All 5 levels are built** — file/folder organization →
wiki index → semantic search → knowledge graph → autonomous librarian. See [LEVELS.md](LEVELS.md).

> Based on Nate Herk's *"Every Level of a Claude Second Brain Explained"* and the
> `coleam00/second-brain-skills` model. This is your own version, in your own style.

## 📁 Folder Structure

```
SecondBrain/
├── CLAUDE.md            🤖 Operating manual — how Claude runs this brain (auto-loaded)
├── README.md           📖 You are here
├── MEMORY.md           🗂️  Master index / wiki seed (the "table of contents" of your brain)
│
├── 00-inbox/           📥 Capture everything here first (frictionless)
├── 01-projects/        🎯 Active efforts with a goal + deadline
├── 02-areas/           🔄 Ongoing responsibilities (no end date)
├── 03-resources/       📚 Topics & reference material you care about
├── 04-archive/         📦 Inactive / done — nothing deleted, just archived
│
├── daily/              📅 One note per day (log, tasks, captures)
├── people/             👥 CRM-lite — one note per person
├── maps/               🗺️  Maps of Content + generated knowledge-graph (L2/L4)
├── templates/          📋 Note templates the skills copy from
│
├── scripts/brain.py    🛠️  The engine (L2-L5): reindex, search, graph, digest, sync
├── LEVELS.md           🪜 What each of the 5 levels is and how to use it
├── SCHEDULING.md       ⚙️  How to make the brain autonomous (L5)
│
└── .claude/
    ├── skills/         🧩 capture · organize-inbox · recall · daily-note (L1)
    │                      new-note · link-check (L2) · semantic-search (L3)
    │                      knowledge-graph (L4) · sync-brain (L5)
    ├── agents/         🤖 librarian — autonomous brain keeper (L5)
    └── workflows/      🔁 daily-routine · weekly-review (L5)
```

## 🧭 The PARA method (how things are sorted)

| Bucket | Question it answers | Examples |
|--------|---------------------|----------|
| **Projects** | What am I actively working to finish? | "Land an AI/ML job", "Finish MSc thesis", "Ship Unimind v1" |
| **Areas** | What do I maintain over time? | Career, Health, Finances, MSc, Job Search |
| **Resources** | What topics interest me? | LLMs, RAG, Python, Dublin life, recipes |
| **Archive** | What's done or dormant? | Completed projects, old job applications |

## 🛠️ The skills

| Skill | Trigger phrases | Level |
|-------|----------------|-------|
| **capture** | "capture this", "note this", "remember…" | 1 |
| **organize-inbox** | "organize my inbox", "process my notes" | 1 |
| **recall** | "what do I know about X", "find my notes on…" | 1 |
| **daily-note** | "start my day", "daily note", "log this" | 1 |
| **new-note** | "new note", "create a project/resource note" | 2 |
| **link-check** | "check my links", "find broken/orphan notes" | 2/4 |
| **semantic-search** | "find notes related to X", "search by meaning" | 3 |
| **knowledge-graph** | "build my graph", "what connects to X" | 4 |
| **sync-brain** | "sync my brain", "run maintenance" | 5 |
| **librarian** (agent) | "tend my brain", "run the librarian" | 5 |

## 🚀 Quick Start

1. **Capture** — `capture: idea — build a RAG-based notes search for my brain`
2. **Review** — open `00-inbox/` to see what you dumped
3. **Organize** — `organize my inbox` → Claude files each item into Projects/Areas/Resources
4. **Recall** — `what do I know about RAG?` → Claude searches and answers with sources
5. **Daily** — `start my day` → creates today's note with tasks + log

Everything is Markdown — open it in VS Code, Obsidian, or any editor. Git-friendly.

## 🪜 The 5 Levels — all built ✅

Each level is additive. Full detail in [LEVELS.md](LEVELS.md).

| Level | Name | What it adds | Status |
|-------|------|--------------|--------|
| **1** | **File & folder organization** | PARA vault + capture/organize/recall/daily skills | ✅ |
| **2** | **Wiki / context index** | Auto `MEMORY.md` index, `[[wiki-links]]`, `maps/` MOCs, `new-note` + `link-check` | ✅ |
| **3** | **Semantic search** | Vector embeddings + `search` (real `sentence-transformers`, TF-IDF fallback) | ✅ |
| **4** | **Knowledge graph** | `graph.json` + Mermaid map of notes/links/tags, hub detection | ✅ |
| **5** | **Autonomous brain** | `librarian` agent + `sync` + `digest` + scheduling (`SCHEDULING.md`) | ✅ |

### Run the engine
```bash
python scripts/brain.py sync      # reindex + embed + graph + link-check
python scripts/brain.py search "edge AI deployment"
python scripts/brain.py digest
```
Optional: `pip install -r requirements.txt` upgrades search to true semantic embeddings.

### Where to grow next (your call)
- **Auto-capture sources (L5+):** wire MCP (Gmail/Calendar/Drive) so notes arrive on their own.
- **Bigger vault (L3+):** swap TF-IDF/MiniLM for a dedicated vector store (Chroma/sqlite-vec).
- **Richer graph (L4+):** add `networkx` analytics (communities, centrality).
