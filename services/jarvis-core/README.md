# jarvis-core

Jarvis, the brain behind Sudeep's Digital World. It is built on the vendored [OpenJarvis](../../vendor/OpenJarvis)
(registered engines plus OpenJarvis's own API server), never a fork of it. Design: [plan 04](../../docs/plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md),
[ADR-006](../../docs/plans/10-ARCHITECTURE-DECISIONS.md).

## Run it

```powershell
uv sync --all-packages                      # once, from the repository root
uv run python -m app ask "What can you do?" # one answer, as the owner, using your notes
uv run python -m app capture "a thought"    # into your vault inbox, searchable at once (--title, --tag)
uv run python -m app search "words"         # your notes; --as-visitor shows what a visitor could find
uv run python -m app sync                   # re-scan the vault (serve does this every 20 s)
uv run python -m app status                 # each tier, its health, quota, today's spend, the memory indexes
uv run python -m app serve                  # API on http://127.0.0.1:8040 (this machine only)
uv run python -m app token                  # where the owner token is kept
```

The API needs `Authorization: Bearer <owner token>` on every `/v1` route:

| Route | Who | What |
|---|---|---|
| `POST /v1/jarvis/ask` | everyone | `{"prompt", "policy", "use_memory": true}`; the answer cites notes as `[1]`, listed in `sources` |
| `GET /v1/jarvis/status` | owner | tiers, spend, memory |
| `POST /v1/jarvis/memory/capture` | owner | `{"text", "title"?, "tags"?}` → a note in the vault inbox |
| `POST /v1/jarvis/memory/voice` | owner | the recording as the body (`audio/webm`, `ogg`, `mp3`, `m4a`, `wav`, `flac`; up to 25 MB) |
| `GET /v1/jarvis/memory/search?q=` | everyone | the owner searches every note; anyone else only public notes |
| `POST /v1/jarvis/memory/sync` | owner | re-scan the vault now |
| `POST /v1/jarvis/persona/ask`, `GET /v1/jarvis/persona/profile` | everyone / owner | Digital Twin persona Q&A and profile (`SDT-JRV-003`) |
| `/v1/jarvis/ledger/*` | owner | Decision Ledger entries, import, and pre-mortem reports (`SDT-SIM-001`) |
| `/v1/jarvis/simulation/*` | owner | Self-simulation runs, receipts, calibration, and Agent Council (`SDT-SIM-002`, `SDT-SIM-003`) |
| `/v1/jarvis/video/*` | owner | Video memory capture, queue, watch notes, takeout import, and timestamped recall (`SDT-JRV-011`) |
| `/v1/jarvis/privacy/*` | public `/doors` / owner | WebAuthn ES256 passkeys, AES-256-GCM vault rooms, lock, and crypto-erase (`SDT-PRV-001`) |
| `/v1/jarvis/daemon/*` | owner | 24/7 Goal GPS daemon status, goals, check-ins, tick, briefings, and drift (`SDT-JRV-004`) |
| `GET /v1/jarvis/ws/health`, `WS /v1/jarvis/ws` | everyone / owner | Live voice WebSocket bridge (`SDT-JRV-005`) |
| `/v1/jarvis/agents/*` | public `/telemetry` / owner | Operator robot roster, runs, budgets, and shared Approval Tray (`SDT-JRV-009`) |
| `/v1/jarvis/reel-scout/*`, `/v1/jarvis/studio/*` | public `/hooks/stats` / owner | Reel-Scout nightly skim & HookLibrary; Studio-Cam trailer pipeline & gated publish (`SDT-JRV-012`) |
| `/v1/jarvis/improve/*` | public `/public-summary` / owner | Bounded self-improvement proposals, eval gate, canary, rollback, and Friday report (`SDT-JRV-010`) |

## Memory (the Knowledge Vault)

- **Where:** your SecondBrain vault (default: the git-ignored vault folder in this repository; a vault inside the
  repository that git does not ignore is refused). Notes are read with the vendored SecondBrain engine.
- **Who sees what:** a note is public only if its front matter says `visibility: public` **and** it is not in the
  inbox, `daily/` or `people/`. Everything else, captures and watch notes included, is yours alone.
- **Two index files** in the Jarvis home: `owner_index.sqlite3` (every note) and `public_index.sqlite3` (public notes
  only). A visitor's request only ever holds the public one. When a note stops being public, its text is wiped from the
  public file, not just hidden.
- **Search:** keyword search (BM25 with stemming) through OpenJarvis's `KnowledgeStore` and `HybridSearch`. When an
  Ollama embedding model answers (`nomic-embed-text` by default), every note is re-embedded and search becomes hybrid
  (keywords + meaning) on its own.
- **Voice notes** are kept in the vault inbox and transcribed on this machine with faster-whisper (pinned, run through
  `uv`, nothing installed). If that cannot run, the recording is kept and the note says the transcript is pending.
- **Graph links:** each search hit lists the notes it links to, the notes linking to it, and notes sharing a tag.

## Which model answers

| Tier | What | Who may use it | On this PC today |
|---|---|---|---|
| 1 local | Ollama via OpenJarvis (`qwen3.5:2b`) | everyone | not installed |
| 2 Claude CLI | your Claude subscription (`claude -p`, no tools, no settings, no API key) | **owner only** | works |
| 3 Antigravity CLI | your Antigravity subscription (`agy -p`) | **owner only** | not installed |
| 4 cloud API | paid API, priced before sending, inside a daily cap | owner; visitors only if you allow it | off (cap 0) |

Policies set the order: `quick` 1→2→3→4, `deep` 2→3→1→4, `research` 3→2→1→4, `background` 1→4 (jobs that run on their
own never spend your subscriptions). A tier that reports its limit rests until the reset time it gave; one that fails
three times rests a minute, doubling up to 16. Jobs that run on their own leave the last 20% of a Claude window to you.

## Settings (environment variables, all optional)

| Variable | Default | Meaning |
|---|---|---|
| `JARVIS_HOME` | `%LOCALAPPDATA%\sdt-jarvis` | State: owner token, spend ledger, memory indexes, OpenJarvis traces. Refused if inside the repository |
| `JARVIS_VAULT` | the git-ignored vault folder | Your SecondBrain vault |
| `JARVIS_EMBED_MODEL` | `nomic-embed-text` | Ollama embedding model, used once it answers; empty turns vectors off |
| `JARVIS_MEMORY_SYNC_S` | `20` | How often `serve` re-scans the vault; `0` turns the watcher off |
| `JARVIS_WHISPER_MODEL` | `base` | Voice-note transcription model: `tiny`, `base` or `small` |
| `JARVIS_DAILY_CAP_USD` | `0` | Paid API spend per day (Dublin calendar day); `0` keeps Tier 4 off |
| `JARVIS_CLOUD_MODEL` / `JARVIS_CLOUD_PRICE_PER_MTOK` | empty | Tier 4 model; a price (`input,output` USD per million tokens) for models OpenJarvis cannot price |
| `JARVIS_PUBLIC_CLOUD` | `false` | May visitors' requests use Tier 4 |
| `JARVIS_CLAUDE_RESERVE` | `0.8` | Share of a Claude window that jobs running on their own may use |
| `JARVIS_CLAUDE_MODEL_<POLICY>` | quick/research `sonnet`, deep `opus`, background `haiku` | Claude model per policy |
| `JARVIS_CLAUDE_CMD`, `JARVIS_AGY_CMD` | found on PATH (Claude also in the VS Code extension) | CLI paths |
| `JARVIS_LOCAL_MODEL`, `JARVIS_OLLAMA_HOST` | `qwen3.5:2b`, `http://127.0.0.1:11434` | Tier 1 |

## Not yet

- Recording a live Antigravity CLI stream fixture for `test_agy_cli.py` once `agy` is installed on this PC (`SDT-RES-003`).
- Optional cloud Whisper opt-in and live external publishing backends beyond dry-run manifests (require explicit owner flags).

## Tests

`uv run pytest -q` from the repository root: router, daily cap, owner gate, both CLI bridges (Claude against a recorded
real stream; Antigravity against a hand-written one until `SDT-RES-003` records it), settings, the HTTP API, and the
Knowledge Vault: parsing and capture, indexing and graph links, the public/owner boundary (canary notes, file bytes),
voice notes, and the 30-question recall eval on a fictional vault (`tests/fixtures/vault`).
