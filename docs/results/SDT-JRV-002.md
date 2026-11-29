# Result — `SDT-JRV-002`: Knowledge Vault (capture, search, graph links, public/owner index)

- **Agent:** `claude` (lead, Opus 5.5; high tier) · **Date:** 2026-11-29 · **Branch:** `task/SDT-JRV-002`
- **Brief:** [SDT-JRV-002](../plans/briefs/SDT-JRV-002.md) · design [04 §1, §8](../plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md),
  [RES-001 §2.B](../research/RES-001-openjarvis-map.md) · rules R16, R18, R22, R25
- **Owner decision in force:** no Ollama for now (the owner is freeing disk space first, 2026-11-29), so search is
  keyword-only; the vector half switches on by itself once an Ollama embedding model answers. No new dependencies.

## Done-when, measured

| Criterion | Result |
|---|---|
| Capture searchable in < 60 s | **0.18 s** live (API capture → found first in search). A file dropped into the vault by another tool was found by the watcher after **13.8 s** (re-scan every 20 s). |
| 30-question recall eval ≥ 90% | **28/30 = 93%** recall@5, 25/30 at rank 1, MRR 0.883: the **first run**, before any tuning. The questions were written by a separate agent (Sonnet) that read only the fictional fixture vault, never the search code; 23 of 30 deliberately use other words than the note. |
| Public index cannot return owner chunks | Canary notes in the inbox, a watch-note folder, `daily/`, `people/`, unmarked, marked `private`, with `visibility: public` written in the body, and with broken front matter: none comes back from a public search, and none of their words (raw or stemmed) is in the public index file, its write-ahead log or its shared-memory file. A note made private again, or deleted, leaves no trace in the public file. Positive controls show the byte check does see public text. |

The two recall misses are paraphrases with no shared word: "master's dissertation … hand in" for a note titled "MSc
thesis" with a "submission deadline", and "job title am I aiming for" for "Target role". That is the gap meaning-based
search closes; it comes with an Ollama embedding model.

## What changed

| Path | What |
|---|---|
| `services/jarvis-core/app/memory/notes.py` | Reads notes with the vendored SecondBrain engine (`vendor/SecondBrain/scripts/brain.py`, loaded as a module, not edited); the visibility rule |
| `app/memory/vault.py` | Vault location check (inside the repo only if git ignores it); note listing; capture in the SecondBrain capture-skill format, written atomically, never overwriting |
| `app/memory/index.py` | One SQLite file per scope: OpenJarvis `chunk_markdown` + `KnowledgeStore` + `HybridSearch`, plus notes, wiki-links and tags tables for graph links; `secure_delete`, FTS optimize and vacuum on removal |
| `app/memory/service.py` | `Memory` (owner: vault + both indexes, sync, capture, voice, watcher) and `PublicMemory` (visitors: the public index only); embedder re-probed every 10 minutes |
| `app/memory/routes.py` | `/v1/jarvis/memory/capture`, `/voice`, `/search`, `/sync` |
| `app/ingest/voice.py`, `whisper_worker.py` | Recording kept in the vault inbox; local faster-whisper through `uv run --no-project --with` (same pins as `SDT-OPS-008`), GPU then CPU |
| `app/core/api.py`, `launcher.py`, `settings.py` | Answers retrieve from the caller's index and cite `[n]` with `sources`; CLI `capture`, `search`, `sync`; `JARVIS_VAULT`, `JARVIS_EMBED_MODEL`, `JARVIS_MEMORY_SYNC_S`, `JARVIS_WHISPER_MODEL` |
| `services/jarvis-core/tests/` | 54 new tests (123 in all); fictional fixture vault (34 notes) and the 30-question eval |

## Live run on the owner's machine (2026-11-29)

```text
$ python -m app sync              -> indexed 1 (the existing watch note), 21.7 ms
$ python -m app search "elephants trunks zoo"                -> 00-inbox/watched/.../me-at-the-zoo-2026-11-28.md
$ python -m app search "elephants trunks zoo" --as-visitor   -> no hits

serve (127.0.0.1:8040), then over HTTP with the owner token:
capture 201, indexed in 21.7 ms; found first by search; capture-to-found 0.177 s; visitor search: not found
voice 201 in 15.0 s: a Windows text-to-speech WAV, transcribed by local faster-whisper "base", word for word:
  "This is a live test of the Jarvis voice note. Remember to water the lemon tree on Thursday."
file dropped into the vault inbox: found by the watcher after 13.8 s
ask (quick): local down -> claude_cli, claude-sonnet-5-5, 5.5 s, 1275 tokens:
  "The code word in your live memory test note (SDT-JRV-002) is **aurora-lantern** [1].
   On Thursday, water the **lemon tree** [2]."   sources: [1] the capture, [2] the voice note
ask as_visitor: 503; local down, Claude and Antigravity owner only, cloud not open to visitors (no notes used)
```

The four test files were deleted from the vault afterwards and the indexes re-synced; the vault holds only the watch
note it had before. The server log had no errors; the server was stopped (port 8040 closed).

## Verification

- `uv run pytest -q`: **123 passed** (69 from `SDT-JRV-001`, 54 new).
- **Mutation controls, 10/10 caught:** inbox/daily/people allowed public; unmarked notes public; removal without
  compaction; the visitor object holding the owner index; visitor answers drawing on owner notes; visitor search
  reading the owner index; visitors allowed to capture; a vault anywhere in the repo; HybridSearch's recency fallback
  returned as hits; capture overwriting an existing file.
- `uv lock --check`: unchanged (no new dependencies).
- `node scripts/privacy-scan.mjs services/jarvis-core`: 38 findings, all of the `private-path` family: the vault folder
  names that the memory code and the fictional fixture vault use by design. No other rule fired (no keys, emails,
  phone numbers, local paths or canaries). CI scans the world build, which this task does not touch.

## Limits and follow-ups

- Keyword search only until Ollama is installed; then `nomic-embed-text` (about 270 MB) makes it hybrid with no code
  change. Each CLI call also pays about 2 s probing Ollama on Windows while it is absent.
- Capture and voice work from this PC only until passkeys (`SDT-PRV-001`).
- A pending voice transcript is not retried automatically yet; the recording is kept beside the note.
- The OpenJarvis upload routes (`/v1/connectors/upload/*`) still write to OpenJarvis's own `knowledge.db` in the Jarvis
  home; they are behind the owner token and not used by Jarvis.
- Encrypted backups of the vault and indexes are `SDT-OPS-004`.
