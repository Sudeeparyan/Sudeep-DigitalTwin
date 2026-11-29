# Task Brief — `SDT-JRV-002`: Knowledge Vault (capture, search, graph links, public/owner index)

- **Task ID:** `SDT-JRV-002` · **Milestone:** `SDT-M1` · **Agent:** `claude` (high tier)
- **Depends:** `SDT-JRV-001` (merged), `SDT-DATA-001` (merged)
- **Touches:** `services/jarvis-core/app/memory/`, `services/jarvis-core/app/ingest/`, the ask/status routes and the
  launcher in `services/jarvis-core/app/core/` (Jarvis answers from memory), `services/jarvis-core/tests/`,
  `services/jarvis-core/README.md`, `docs/results/SDT-JRV-002.md`
- **Design:** [04 §1, §8](../04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md), [RES-001 §2.B](../../research/RES-001-openjarvis-map.md)
  (B-02, B-03, B-05, B-06, B-12), [12 F-01](../12-TOP-FEATURES-HARVEST.md); rules R16, R18, R22, R25
- **Owner decisions in force:** Q15 unanswered, so no Rust toolchain: OpenJarvis's pure-Python `KnowledgeStore` and
  `HybridSearch`. Ollama is not installed (the owner will free disk space first, 2026-11-29), so search is keyword
  (BM25) only for now; the vector half switches on by itself once an Ollama embedding model answers.

## Goal

Jarvis remembers. The owner captures a thought (text, or a voice note) and finds it again within a minute; Jarvis's
answers cite the owner's own notes. Visitors can only ever reach notes the owner has explicitly made public.

## Steps

1. **Vault** (`app/memory/vault.py`): the owner's SecondBrain vault (default: the git-ignored vault folder in this
   repo; refuse a vault inside the repo that git does not ignore). Read notes with the vendored SecondBrain parser
   (`vendor/SecondBrain/scripts/brain.py`: front matter, `[[wiki-links]]`, tags), never editing vendor code.
   Capture writes a dated note into the inbox, atomically.
2. **Visibility rule (R16, R25):** a note is public only if its front matter says `visibility: public` **and** it is not
   in the inbox, `daily/` or `people/`. Everything else, including watch notes, is owner-only.
3. **Two physical indexes** in the Jarvis home (outside the repo): `owner_index.sqlite3` (every note) and
   `public_index.sqlite3` (public notes only). The visitor path holds only the public index. Removing a note from the
   public index leaves none of its text in the file (secure delete, FTS optimize, vacuum).
4. **Search:** OpenJarvis `chunk_markdown` + `KnowledgeStore` + `HybridSearch`, grouped by note, with each hit's graph
   links (wiki-links out, backlinks in, shared tags) from the same index.
5. **Capture API and CLI:** `POST /v1/jarvis/memory/capture`, `POST /v1/jarvis/memory/voice` (audio transcribed on this
   machine with faster-whisper through `uv run --with`, the same pins as `SDT-OPS-008`; if it cannot run, the audio is
   kept and the note says the transcript is pending), `GET /v1/jarvis/memory/search`, `POST /v1/jarvis/memory/sync`;
   CLI `capture`, `search`, `sync`. Capture, voice and sync are owner-only.
6. **Memory in answers:** `/ask` and the CLI `ask` retrieve from the caller's index and cite note paths.
7. **Watcher:** `serve` re-scans the vault every 20 s, so notes written by other tools (the `/watch` skill, a phone
   sync) are searchable within a minute.

## Done when

- A capture is searchable in **< 60 s** (API capture, and a file dropped into the vault while `serve` runs).
- A **30-question recall eval** on a fictional fixture vault scores **≥ 90%** (expected note in the top 5). The
  questions are written by a separate agent that never sees the search code.
- The **public index cannot return owner chunks:** canary notes in the inbox, `daily/`, `people/` and unmarked folders
  never appear in public search or in the public index file's bytes, including after a note is made private again.
- `uv run pytest -q` and CI are green; a live run on the owner's real vault is recorded in `docs/results/SDT-JRV-002.md`.

## Not in this task

Encrypted backups (`SDT-OPS-004`), converters for PDFs and other files (`SDT-JRV-006`), the persona (`SDT-JRV-003`),
passkeys for the phone (`SDT-PRV-001`: until then capture works from this machine only), the librarian that files the
inbox (Level 5, later).
