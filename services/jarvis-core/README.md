# jarvis-core

Jarvis, the brain behind Sudeep's Digital World. It is built on the vendored [OpenJarvis](../../vendor/OpenJarvis)
(registered engines plus OpenJarvis's own API server), never a fork of it. Design: [plan 04](../../docs/plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md),
[ADR-006](../../docs/plans/10-ARCHITECTURE-DECISIONS.md), task `SDT-JRV-001`.

## Run it

```powershell
uv sync --all-packages                      # once, from the repository root
uv run python -m app ask "What can you do?" # one answer, as the owner, through the router
uv run python -m app status                 # each tier, its health, quota and today's spend
uv run python -m app serve                  # API on http://127.0.0.1:8040 (this machine only)
uv run python -m app token                  # where the owner token is kept
```

The API needs `Authorization: Bearer <owner token>` on every `/v1` route: `POST /v1/jarvis/ask`
(`{"prompt": "...", "policy": "quick|deep|research|background"}`) and `GET /v1/jarvis/status`.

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
| `JARVIS_HOME` | `%LOCALAPPDATA%\sdt-jarvis` | State: owner token, spend ledger, OpenJarvis traces. Refused if inside the repository |
| `JARVIS_DAILY_CAP_USD` | `0` | Paid API spend per day (Dublin calendar day); `0` keeps Tier 4 off |
| `JARVIS_CLOUD_MODEL` / `JARVIS_CLOUD_PRICE_PER_MTOK` | empty | Tier 4 model; a price (`input,output` USD per million tokens) for models OpenJarvis cannot price |
| `JARVIS_PUBLIC_CLOUD` | `false` | May visitors' requests use Tier 4 |
| `JARVIS_CLAUDE_RESERVE` | `0.8` | Share of a Claude window that jobs running on their own may use |
| `JARVIS_CLAUDE_MODEL_<POLICY>` | quick/research `sonnet`, deep `opus`, background `haiku` | Claude model per policy |
| `JARVIS_CLAUDE_CMD`, `JARVIS_AGY_CMD` | found on PATH (Claude also in the VS Code extension) | CLI paths |
| `JARVIS_LOCAL_MODEL`, `JARVIS_OLLAMA_HOST` | `qwen3.5:2b`, `http://127.0.0.1:11434` | Tier 1 |

## Not yet

Memory and the knowledge vault (`SDT-JRV-002`), persona (`SDT-JRV-003`), passkeys for your phone (`SDT-PRV-001`; until
then only this machine counts as you), the 24/7 daemon (`SDT-JRV-004`), the chat panel in the world (`SDT-UI-001`).

## Tests

`uv run pytest -q` from the repository root: router, daily cap, owner gate, both CLI bridges (Claude against a recorded
real stream; Antigravity against a hand-written one until `SDT-RES-003` records it), settings and the HTTP API.
