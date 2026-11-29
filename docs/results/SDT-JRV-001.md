# Result — `SDT-JRV-001`: `jarvis-core` on OpenJarvis + 4-Tier Router, Owner Gate, Daily Cap

- **Agent:** `claude` (lead, Opus 5.5; high tier) · **Date:** 2026-11-29 · **Branch:** `task/SDT-JRV-001`
- **Brief:** [SDT-JRV-001](../plans/briefs/SDT-JRV-001.md) · design [04](../plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md),
  ADR-006, [RES-001](../research/RES-001-openjarvis-map.md) · rules R16, R18, R22, R23

## What changed

| Path | What |
|---|---|
| `services/jarvis-core/app/core/settings.py` | `JARVIS_*` settings; Jarvis home outside the repo (refused inside it); finds `claude` on PATH or in the Claude Code VS Code extension |
| `app/core/budget.py` | Daily spend ledger (SQLite, Dublin day): `reserve` inside `BEGIN IMMEDIATE` before a call, `settle` / `release` after; CLI calls noted at notional value, never counted |
| `app/core/owner.py`, `app/core/api.py` | Owner = owner token **and** loopback client; no caller = visitor. `POST /v1/jarvis/ask`, `GET /v1/jarvis/status` |
| `app/core/launcher.py`, `app/__main__.py` | Registers our engines, then OpenJarvis `create_app(engine=router, api_key=token)`; `python -m app serve / ask / status / token`; `NoTierAvailable` becomes a 503 with reasons on every route |
| `app/providers/claude_cli.py` | Tier 2 bridge, built on a live capture (below) |
| `app/providers/antigravity_cli.py` | Tier 3 bridge on the documented flags; **not verified live** (`agy` not installed) |
| `app/providers/cloud.py` | Tier 4 inside the cap; unpriced models refused (OpenJarvis prices them at 0); owner price override |
| `app/providers/hybrid_router.py` | Policies, failover, per-tier breaker with the provider's reset time, owner gate, the owner's Claude reserve |
| `services/jarvis-core/tests/` | 69 tests; the Claude fixture is the real capture with session IDs, paths and credential expiry replaced |
| root `pyproject.toml`, `uv.lock` | Workspace member, pytest limited to `services/` |

## The Claude CLI half of `SDT-RES-003` (live, Claude Code 2.1.332, 2026-11-29)

```text
$ claude -p --output-format stream-json --verbose --restricted --tools "" --strict-mcp-config \
         --disable-slash-commands --no-session-persistence --model haiku --system-prompt "..."  < prompt
exit 0 in 3333 ms; 4 events: system/init, assistant, rate_limit_event, result/success
init:   tools=[]  mcp_servers=[]  apiKeySource=none  model=claude-haiku-5-5
rate_limit_info: {"status": "allowed", "resetsAt": 1795959000, "rateLimitType": "five_hour",
                  "unifiedWindows": {"five_hour": {"utilization": 0.11, ...}, "seven_day": {"utilization": 0.26, ...}}, ...}
result: is_error=false  result="ok"  stop_reason=end_turn  total_cost_usd=0.0001598 (notional on a subscription)
```

- `apiKeySource: none` = the subscription login, not an API key. `--bare` cannot be used: it never reads that login.
- The bridge removes every `CLAUDE*` and `ANTHROPIC_*` variable from the child (a Claude Code session sets ~17,
  including a messaging socket and token) and any API key, so the call can never bill a key behind the cap.
- Quota signal used: `rate_limit_event.status == "rejected"` (+ `resetsAt`), or a result error with HTTP 429 or limit
  wording. **The rejected shape was not seen live**; those tests change the recorded stream.
- `--system-prompt-file` does not exist in this version; the system prompt goes on the command line only for a native
  `claude.exe`, and on stdin for an npm `.cmd` shim (which `cmd.exe` would parse).

## Checks (real output)

```text
$ uv run pytest -q                                   -> 69 passed in 8.17s
$ positive controls (break one guard, run its tests):
  caught  owner gate removed: 2 failed          caught  API keys passed to the CLI: 1 failed
  caught  loopback check removed: 1 failed      caught  cap check removed: 2 failed
  caught  reserve ignored: 1 failed             caught  tools left on: 1 failed
$ uv lock --check                                    -> Resolved 73 packages
$ privacy-scan on all new files                      -> PASS, 27 file(s), 0 findings
```

## Live smoke per tier (real server, `python -m app serve`, 127.0.0.1:8040)

```text
1. no token -> 401          2. wrong token -> 401
3. visitor preview, deep -> 503 (no CLI called)
   claude_cli -> owner only (R22)
   antigravity_cli -> owner only (R22)
   local -> EngineConnectionError: Ollama not reachable at http://127.0.0.1:11434
   cloud -> paid API is not open to visitors (owner setting JARVIS_PUBLIC_CLOUD)
4. owner, background -> 503 (subscriptions never tried)
   local -> EngineConnectionError: Ollama not reachable at http://127.0.0.1:11434
   cloud -> Tier 4 is off: no cloud model chosen (owner setting JARVIS_CLOUD_MODEL)
5. owner, research -> 200 in 3042 ms: answer 'ok', tier claude_cli, model claude-sonnet-5-5, 689 tokens
   skipped antigravity_cli -> Antigravity CLI (agy) not found on PATH
6. python -m app ask "In one short sentence: what can you do right now?" --policy quick
   [claude_cli · claude-sonnet-5-5 · 4.5 s · 729 tokens · skipped: local: EngineConnectionError: Ollama not reachable ...]
   I can answer questions and help you think, write or plan in this chat, but as Jarvis I have no memory, files or tools yet.
status after: claude_cli quota {"status": "allowed", "window": "five_hour", "utilization": 0.22}; budget spent 0.0 USD,
              claude_cli notional 1 call 0.002776 USD; server log: startup lines only, no errors
```

| Tier | Result on this PC |
|---|---|
| 1 local | Real refusal: Ollama not installed (installing it plus a model needs ~7 GB; 14 GB free on `C:`: owner's call) |
| 2 Claude CLI | **Works** (both live answers above) |
| 3 Antigravity | Real refusal: `agy` not on PATH (`SDT-RES-003` after the owner installs it) |
| 4 cloud | Real refusal: cap 0 and no model (owner setting) |

## Limits and follow-ups

- Breaker state lives in memory: a new `python -m app ask` process pays the local tier's failed connect again (about
  2 s on Windows, which retries a refused localhost connect). The long-running server keeps it.
- OpenJarvis keeps traces (`traces.db`, `digest.db`) with raw text in `<JARVIS_HOME>\openjarvis`, outside the repo
  (RES-001 §5 risk 11).
- The owner token is a stopgap until passkeys (`SDT-PRV-001`); Windows does not enforce file modes, so the token's
  safety is the user profile's own access rules.
- The ask/status shapes become a schema in `packages/world-data` (R20) when the HUD consumes them (`SDT-UI-001`).
- Model ids `claude-cli/*` and `agy-cli/*` avoid OpenJarvis's prefix routing that would send `claude-*` names to its
  cloud engine (RES-001 §3.1).
