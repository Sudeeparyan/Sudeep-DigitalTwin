# RES-003 — CLI Bridges, SDKs & Local Tier-1 Verification Spike

- **Task:** `SDT-RES-003` (milestone `SDT-M0`), executed on branch `lane/gemini/SDT-RES-003` (`2026-12-01`).
- **Scope:** Verify Tier 1 (local Ollama), Tier 2 (Claude CLI + Claude Agent SDK), Tier 3 (Antigravity CLI `agy` + `google-antigravity` Python SDK), and the Tier 1–4 failover state machine + R22 / ADR-006 security boundaries in `services/jarvis-core`.
- **Rules applied:** R3 (read before writing), R16/R21 (privacy scan clean; no local user paths or secrets), R18 (CLI-first token economy), R19 (facts only; unverified live paths explicitly marked **NOT VERIFIED LIVE**), R22 & ADR-006 (subscription CLIs owner-only, personal use).

---

## 0. Executive Summary (2026-12-01 Live Machine State)

| Tier | Provider / Adapter | Machine Presence (Live Check) | Live Smoke Result | Blocker / Follow-up |
|---|---|---|---|---|
| **Tier 1 (Local)** | `OllamaEngine` (`http://127.0.0.1:11434`) | **Running** (`Ollama 0.40.19`): `qwen2.5:1.5b` (986 MB, `Q4_K_M`) + `nomic-embed-text:latest` (274 MB, `F16`) | **PASS** — `qwen2.5:1.5b` generation (`"ok"`, `10.4 s` cold-reload / `52.7 ms` eval) & `nomic-embed-text` embed (`768` dims, `151.3 ms` warm) | `settings.py` defaults `local_model` to `qwen3.5:2b`; set `JARVIS_LOCAL_MODEL=qwen2.5:1.5b` or pull `qwen3.5:2b` |
| **Tier 2 (Claude CLI)** | `ClaudeCLIEngine` (`claude -p --output-format stream-json ...`) | **Present** via `find_claude()` fallback: `claude.exe` `2.1.332 (Claude Code)` in `~/.vscode/extensions/anthropic.claude-code-2.1.332-win32-x64/resources/native-binary/claude.exe` (`shutil.which("claude")` is `None`) | **PASS (live quota rejection captured)** — Exit `1` in `2338.1 ms`, emitted live `rate_limit_event` (`status="rejected"`, `rateLimitType="five_hour"`, `resetsAt=1796128200`) + `result` (`api_error_status=429`); `parse_stream()` raised `TierQuotaExhausted` | `allowed` stream also verified earlier in `SDT-JRV-001` (`exit 0`, `3333 ms`, `apiKeySource="none"`) |
| **Tier 2 (Claude Agent SDK)** | Python `claude-agent-sdk` / Node `@anthropic-ai/claude-agent-sdk` | Python `claude-agent-sdk` / `claude-code-sdk`: **NOT_INSTALLED** in `.venv`; OpenJarvis bundles Node runner `@anthropic-ai/claude-agent-sdk@0.3.237` | **Not used for Tier 2** — `ClaudeCodeAgent` reads `ANTHROPIC_API_KEY` (paid API billing) and requires Node runner install | Keep `ClaudeCLIEngine` for subscription quota; `ClaudeCodeAgent` stays unused for Tier 2 |
| **Tier 3 (Antigravity CLI / SDK)** | `google-antigravity` Python SDK (`Agent` + `LocalAgentConfig`) / `AntigravityCLIEngine` (`agy -p`) | `shutil.which("agy")` is `None`; `google-antigravity` is **NOT_INSTALLED** in `.venv`; only GUI `Antigravity.exe` + `language_server.exe` exist under `%LOCALAPPDATA%/Programs/Antigravity` | **NOT VERIFIED LIVE** — `AntigravityCLIEngine.health()` returns `False` (`agy_cmd == ()`) | Blocked on `SDT-OWN-001`: owner installs `agy` CLI and/or `google-antigravity` SDK and logs in |
| **Tier 4 (Cloud API)** | `BudgetedCloudEngine` (OpenJarvis `CloudEngine` + `DailyLedger`) | `anthropic`, `google-genai` **NOT_INSTALLED** in `.venv`; `JARVIS_DAILY_CAP_USD=0.0`, `JARVIS_CLOUD_MODEL=""` | **Refuses safely** (`TierRefused`) when cap is `0` or model unset | Pre-call `BEGIN IMMEDIATE` reservation enforced before any cloud call |

---

## 1. Tier 1 — Local Ollama & Embeddings (`http://127.0.0.1:11434`)

### 1.1 Live Inventory (`GET /api/tags`, `GET /api/version`)

Probed `http://127.0.0.1:11434` on `2026-12-01`:
- **Server version:** `0.40.19`
- **Installed models:**

| Model Name | Size (bytes) | Format / Family | Parameters | Quantization | Context Length | Embedding Length | Capabilities |
|---|---:|---|---|---|---|---:|---|
| `qwen2.5:1.5b` | `986,061,892` | `gguf` / `qwen2` | `1.5B` | `Q4_K_M` | `32768` | `1536` | `completion`, `tools` |
| `nomic-embed-text:latest` | `274,302,450` | `gguf` / `nomic-bert` | `137M` | `F16` | `2048` | `768` | `embedding` |

### 1.2 Live Generation & Embedding Smoke Checks

1. **Raw `/api/generate` (`qwen2.5:1.5b`, `stream: false`, `temperature: 0.0`, `num_predict: 16`):**
   - Cold queue / initial client timeout observed at `60 s` during first model load; subsequent call succeeded:
   - `latency_ms: 77868.3` (`total_duration: 77824338900 ns`, `load_duration: 95606400 ns`, `prompt_eval_count: 34`, `prompt_eval_cached_count: 33`, `prompt_eval_duration: 31722132000 ns`, `eval_count: 2`, `eval_duration: 20241000 ns`).
   - Response: `"ok"`, `done: true`, `done_reason: "stop"`.
2. **OpenJarvis `OllamaEngine.generate()` (`qwen2.5:1.5b`, `think=False`, `timeout=30.0`):**
   - `OllamaEngine.health()` → `True`
   - `OllamaEngine.list_models()` → `['qwen2.5:1.5b', 'nomic-embed-text:latest']`
   - Warm-ish reload (after `nomic-embed-text` ran) latency: `10393.2 ms` (`load_duration: 10036775900 ns`, `prompt_eval_duration: 295946000 ns`, `eval_duration: 52688000 ns`, `ttft: 0.295946 s`).
   - Output: `{"content": "ok", "usage": {"prompt_tokens": 34, "prompt_tokens_evaluated": 34, "completion_tokens": 2, "total_tokens": 36}, "model": "qwen2.5:1.5b", "finish_reason": "stop"}`.
3. **Raw `/api/embed` (`nomic-embed-text`):**
   - Initial load: `latency_ms: 5808.6` (`load_duration: 72098600 ns`, `total_duration: 5805452200 ns`, `prompt_eval_count: 12`), `count: 1`, `dims: 768`.
   - Warm call: `latency_ms: 151.3`, `dims: 768`.
4. **Ollama `/api/ps` VRAM footprint observed:**
   - `qwen2.5:1.5b`: `size_vram = 1,169,382,440` bytes (`context_length = 4096`, `runner = llamacpp`).
   - `nomic-embed-text:latest`: `size_vram = 335,743,549` bytes (`context_length = 2048`, `runner = llamacpp`).

### 1.3 Operational Findings for Tier 1

- **Default model mismatch in `settings.py`:** `services/jarvis-core/app/core/settings.py:85` sets `local_model: str = "qwen3.5:2b"`, whereas this workstation currently has `qwen2.5:1.5b` pulled. Running `jarvis-core` locally today requires `JARVIS_LOCAL_MODEL=qwen2.5:1.5b` (or pulling `qwen3.5:2b`).
- **4 GB VRAM contention:** Loading `nomic-embed-text` (~336 MB VRAM) alongside `qwen2.5:1.5b` (~1.17 GB VRAM) triggered a ~10 s reload on the next chat turn (`load_duration: 10.04 s`) and a single-runner queue delay under concurrent HTTP requests. Keep `cli_timeout_s` generous (default `180.0 s` is safe; `< 30 s` risks false `EngineConnectionError` on cold load).
- **Failover signal from `OllamaEngine`:** Connection failures and timeouts raise `openjarvis.engine._base.EngineConnectionError`; non-2xx HTTP status (after the 400 tools-less retry) raises `RuntimeError`. `HybridRouterEngine` catches any non-`TierQuotaExhausted` / non-`TierRefused` exception as a tier failure, increments `Breaker.failures`, and fails over immediately.

---

## 2. Tier 2 — Claude CLI & Claude Agent SDK

### 2.1 Binary Discovery (`find_claude()`)

Verified in `services/jarvis-core/app/core/settings.py:32-44`:
1. `shutil.which("claude")` → `None` (not on `PATH`).
2. Fallback glob `~/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude.exe` (sorted by semver tuple) → **Found 1 binary**:
   - Extension folder: `anthropic.claude-code-2.1.332-win32-x64`
   - Executable: `claude.exe` (`2.1.332 (Claude Code)`).
   - Because it resolves directly to the native `.exe` (not an npm `.cmd` shim, checked by `cli_common.is_shell_shim()`), `--system-prompt` is safe on argv while the user prompt travels exclusively on `stdin`.

### 2.2 Non-Secret Headless Flags (`claude --help` Verified)

`ClaudeCLIEngine` (`services/jarvis-core/app/providers/claude_cli.py:129-137`) invokes:

```text
claude.exe -p --output-format stream-json --verbose --restricted --tools "" \
           --strict-mcp-config --disable-slash-commands --no-session-persistence \
           --model <alias> [--system-prompt <text>]   < stdin_prompt
```

Verified from `claude.exe --help`:
- `-p, --print`: non-interactive print response and exit.
- `--output-format stream-json` + `--verbose`: emits NDJSON events (`system/init`, `assistant`, `rate_limit_event`, `result`).
- `--restricted`: removes built-in tools and WebFetch unless explicitly listed.
- `--tools ""`: passes empty tool list (`tools: []` confirmed in live `init` event).
- `--strict-mcp-config`: ignores user/project MCP servers (`mcp_servers: []` confirmed in live `init` event).
- `--disable-slash-commands`: disables all skills and slash commands (`slash_commands: []`, `skills: []`).
- `--no-session-persistence`: does not write session transcripts to disk.
- `--model <alias>`: validated against `^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$` (`MODEL_NAME`). Policy aliases in `settings.py`: `quick -> sonnet`, `deep -> opus`, `research -> sonnet`, `background -> haiku`.
- `--json-schema <schema>`: present in `claude.exe --help` for structured output when needed.
- **`--bare` MUST NOT be used:** `--bare` skips reading the owner's subscription login and expects an API key (confirmed in `claude --help` and `SDT-JRV-001`).
- **Environment isolation (`cli_common.clean_env()`):** strips all `CLAUDE*` and `ANTHROPIC_*` variables plus `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `GOOGLE_GENAI_API_KEY`, `GOOGLE_APPLICATION_CREDENTIALS`, `OPENAI_API_KEY`, `OPENROUTER_API_KEY`, while retaining `USERPROFILE`/`HOME`/`APPDATA` so subscription auth works without ever billing an API key. Working directory is isolated to `<JARVIS_HOME>/cli-workdir`.

### 2.3 Live `stream-json` Schema — Success & Quota Rejection

Both sides of the live protocol have now been observed on this machine (`Claude Code 2.1.332`):

#### (a) Live `allowed` Run (Recorded in `SDT-JRV-001` / `tests/fixtures/claude_stream_ok.jsonl`)
- **Exit code:** `0` (`3333 ms`), `4` NDJSON events:
  1. `{"type": "system", "subtype": "init", "apiKeySource": "none", "tools": [], "mcp_servers": [], "model": "claude-haiku-5-5", ...}`
  2. `{"type": "assistant", "message": {"model": "claude-haiku-5-5", "content": [{"type": "text", "text": "ok"}], ...}}`
  3. `{"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "resetsAt": 1795959000, "rateLimitType": "five_hour", "unifiedWindows": {"five_hour": {"utilization": 0.11, "resetsAt": 1795959000, "status": "allowed"}, "seven_day": {"utilization": 0.26, "resetsAt": 1796011200, "status": "allowed"}}}}`
  4. `{"type": "result", "subtype": "success", "is_error": false, "result": "ok", "stop_reason": "end_turn", "api_error_status": null, "total_cost_usd": 0.0001598, "usage": {"input_tokens": 2, "cache_creation_input_tokens": 788, "cache_read_input_tokens": 0, "output_tokens": 4}}`

#### (b) Live `rejected` / Quota-Exhausted Run (Captured Live `2026-12-01`)
Command: `claude.exe -p --output-format stream-json --verbose --restricted --tools "" --strict-mcp-config --disable-slash-commands --no-session-persistence --model haiku --system-prompt "Be terse."` (stdin: `"Reply with exactly: ok"`, empty tempdir `cwd`, `clean_env()`).
- **Exit code:** `1` · **Latency:** `2338.1 ms` · **stderr:** `""` (empty — all quota telemetry arrives on stdout NDJSON).
- **4 NDJSON events (redacted `session_id`/`uuid`/`cwd`):**
  1. `system/init`: `model="claude-haiku-5-5"`, `apiKeySource="none"`, `tools=[]`, `mcp_servers=[]`, `claude_code_version="2.1.332"`.
  2. `rate_limit_event` (emitted **before** `assistant` and `result` on rejection):
     ```json
     {
       "type": "rate_limit_event",
       "rate_limit_info": {
         "status": "rejected",
         "resetsAt": 1796128200,
         "rateLimitType": "five_hour",
         "overageStatus": "rejected",
         "overageDisabledReason": "org_level_disabled",
         "isUsingOverage": false,
         "unifiedWindows": {
           "five_hour": {"utilization": 1.02, "resetsAt": 1796128200, "status": "rejected", "surpassedThreshold": 1},
           "seven_day": {"utilization": 0.13, "resetsAt": 1796677200, "status": "allowed"}
         }
       }
     }
     ```
  3. `assistant` (synthetic error message):
     - Keys include `api_error`, `api_error_origin`, `api_error_params`, `api_error_status`, `api_error_type`, `error`, `is_api_error_message`, `message`.
     - `message.model = "<synthetic>"`, `message.content = [{"type": "text", "text": "You've hit your 5-hour limit · resets 12:30pm (Europe/Dublin)"}]`, zero token usage.
  4. `result`:
     - `subtype = "success"` (important: `subtype` is `"success"`, NOT `"error_*"`!), `is_error = true`, `api_error_status = 429`, `terminal_reason = "api_error"`, `stop_reason = "stop_sequence"`, `total_cost_usd = 0`, `duration_ms = 642`, `duration_api_ms = 0`, `result = "You've hit your 5-hour limit · resets 12:30pm (Europe/Dublin)"`.

#### (c) Parser Verification Against Live Rejected Payload
Running `app.providers.claude_cli.parse_stream()` on the exact live rejected event sequence raises:
- `TierQuotaExhausted('Claude subscription limit reached (five_hour)', resets_at=1796128200, window='five_hour')`.
- Notice that `parse_stream()` handles **all three** quota markers observed or modeled:
  1. `rate_limit_event.rate_limit_info.status == "rejected"` (checked first, extracts exact `resetsAt` epoch seconds and `rateLimitType`),
  2. `result.is_error == True` and `result.api_error_status == 429`,
  3. `result.is_error == True` and `LIMIT_WORDS` regex (`usage limit|rate limit|limit reached|hit your limit|out of (extra )?usage|quota`, case-insensitive) matching `result.result`.

### 2.4 Claude Agent SDK Assessment

- **Python packages (`claude-agent-sdk`, `claude-code-sdk`, `anthropic`):** all **NOT_INSTALLED** in `.venv`.
- **Bundled Node SDK in OpenJarvis:** `vendor/OpenJarvis/src/openjarvis/agents/claude_code.py` (`ClaudeCodeAgent`) wraps `@anthropic-ai/claude-agent-sdk@0.3.237` (`claude_code_runner/package.json`) via a Node.js subprocess (`index.mjs` calling `query({ prompt, options })`).
- **Why Tier 2 does NOT use `ClaudeCodeAgent`:**
  1. `ClaudeCodeAgent` is an OpenJarvis `BaseAgent` (not an `InferenceEngine`), reads `ANTHROPIC_API_KEY` (paid API billing), and tries to copy/npm-install into `~/.openjarvis/claude_code_runner/` using Node >= 22.
  2. Under R18 and ADR-006, Tier 2 exists specifically to consume the owner's Claude subscription via `ClaudeCLIEngine` (`claude -p --output-format stream-json ...`) with `apiKeySource == "none"` and zero API key exposure.

---

## 3. Tier 3 — Antigravity CLI (`agy`) & `google-antigravity` Python SDK

### 3.1 Live Machine Verification

Checked on `2026-12-01` (read-only):
- `shutil.which("agy")` → `None` (`settings.find_agy()` returns `()`).
- `shutil.which("antigravity")` → `None`.
- Python `.venv`: `google-antigravity` → **NOT_INSTALLED**; `google-genai` → **NOT_INSTALLED**.
- Desktop installation check: `%LOCALAPPDATA%/Programs/Antigravity` exists and contains `Antigravity.exe` (IDE/desktop app) and `resources/bin/language_server.exe`, plus bundled `chrome-devtools-mcp` JS files — **no `agy` CLI binary is present**.
- `AntigravityCLIEngine.health()` (`services/jarvis-core/app/providers/antigravity_cli.py:72-73`) returns `False` (`agy_cmd == ()`), and `generate()` raises `TierUnavailable("Antigravity CLI (agy) not found on PATH")`.

### 3.2 Documented Interfaces (NOT VERIFIED LIVE — Blocked on `SDT-OWN-001`)

Per `docs/plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md`, `09-PLAN-AUDIT-AND-IMPROVEMENTS.md`, and `10-ARCHITECTURE-DECISIONS.md` (ADR-006), two integration paths are documented for Tier 3 once the owner completes `SDT-OWN-001`:

1. **Preferred Path (ADR-006): `google-antigravity` Python SDK**
   - Install target: `google-antigravity` Python package (`Agent` + `LocalAgentConfig`, read-only by default).
   - Status: **NOT VERIFIED LIVE** (package not installed in `.venv`; exact package import path, auth discovery on Windows, and rate-limit exception classes remain to be captured after `SDT-OWN-001`).
2. **Fallback CLI Path: `agy` Headless Subprocess**
   - Documented flags from CLI reference (`09 §1`, `ADR-006`):
     - `agy -p` / `--print`
     - `--output-format text|json|stream-json`
     - `--json-schema` (structured output)
     - `--print-timeout`
     - `--model <alias>` (passed by `AntigravityCLIEngine` only when `agy_model` is non-empty and not `"default"`, validated by `MODEL_NAME`).
   - Current bridge (`services/jarvis-core/app/providers/antigravity_cli.py:88-96`):
     ```text
     agy -p --output-format stream-json [--model <alias>]   < stdin_prompt
     ```
     Uses `cli_common.clean_env()` (strips `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `GOOGLE_GENAI_API_KEY`, `GOOGLE_APPLICATION_CREDENTIALS`, etc.) and neutral `cwd = <JARVIS_HOME>/cli-workdir`. Because no `--system-prompt` flag is verified for `agy`, system instructions are prepended to `stdin` (`Instructions:\n{system}\n\nRequest:\n{prompt}`).
   - **Provisional parser (`parse_output()`, NOT VERIFIED LIVE):**
     - Parses NDJSON lines looking for `{"type": "result", ...}` (content in `result`, `response`, or `text`, or plain-text stdout if no JSON events) and `{"type": "error", "error": ...}`.
     - Quota/rate-limit regex (`QUOTA_WORDS`): `r"RESOURCE_EXHAUSTED|quota|rate limit|limit reached|\b429\b"` (case-insensitive) across error JSON + `stderr` + `result`, raising `TierQuotaExhausted`.
     - **Gap to close after `SDT-OWN-001`:** Replace hand-written test stream in `services/jarvis-core/tests/test_agy_cli.py` with a live `agy` recording (and/or wire `google-antigravity` `Agent` + `LocalAgentConfig`), verify whether `agy` emits a structured `resetsAt` timestamp, and confirm whether `--tools ""` / read-only flags exist on `agy` CLI.

---

## 4. Tier 1 ↔ Tier 2 ↔ Tier 3 ↔ Tier 4 Failover State Machine

Implemented in `services/jarvis-core/app/providers/hybrid_router.py` (`HybridRouterEngine`) and `services/jarvis-core/app/providers/cloud.py` (`BudgetedCloudEngine`).

### 4.1 Policy Ordering

| Policy (`model="sdt/<policy>"`) | Tier Sequence | Intended Use |
|---|---|---|
| `quick` (also fallback for unprefixed models) | `local` → `claude_cli` → `antigravity_cli` → `cloud` | Cheap/fast local first |
| `deep` | `claude_cli` → `antigravity_cli` → `local` → `cloud` | Deep reasoning; strongest subscription first |
| `research` | `antigravity_cli` → `claude_cli` → `local` → `cloud` | Long-context / web synthesis first |
| `background` | `local` → `cloud` | 24/7 autonomous jobs; **never** touches Tier 2 or Tier 3 |

### 4.2 Pre-Call Skip Gates (`_skip_reason`) & Post-Call Transitions

```mermaid
stateDiagram-v2
    [*] --> CheckGate: Try next tier in POLICY
    CheckGate --> SkipTier: Not owner & tier in OWNER_ONLY (R22)
    CheckGate --> SkipTier: Tier=cloud, visitor, public_cloud=False
    CheckGate --> SkipTier: Breaker.resting(now) == True
    CheckGate --> SkipTier: Tier=claude_cli & automated & utilization >= 0.80 & now < resets_at
    CheckGate --> InvokeEngine: Gate passed
    SkipTier --> CheckGate: Record reason in attempts[]

    InvokeEngine --> Success: Returns response + optional quota
    Success --> [*]: Breaker.success() (failures=0, open_until=0)

    InvokeEngine --> QuotaRest: TierQuotaExhausted (status=rejected / 429 / RESOURCE_EXHAUSTED)
    QuotaRest --> CheckGate: open_until = resets_at (if > now) else now + 900s

    InvokeEngine --> FailureBackoff: TierUnavailable or unexpected Exception (e.g. Ollama down)
    FailureBackoff --> CheckGate: failures += 1; if >= 3 -> open_until = now + 60 * 2^min(failures-3, 4)

    InvokeEngine --> RefusedNoFault: TierRefused (cap=0, unpriced model, BudgetExceeded)
    RefusedNoFault --> CheckGate: Record reason; Breaker unchanged
```

### 4.3 Exact Failover Signal Matrix

| Tier | Condition | Signal / Exception | Router Action & Rest Window |
|---|---|---|---|
| **Tier 1 (`local`)** | Ollama offline / timeout | `EngineConnectionError` (from `OllamaEngine`) | Treated as fault (`Breaker.failure`); 3 consecutive faults open breaker for `60s → 120s → 240s → 480s → 960s` (`16 min` max). |
| **Tier 1 (`local`)** | HTTP 4xx/5xx (e.g. missing model `qwen3.5:2b`) | `RuntimeError("Ollama returned 404: ...")` | Caught by `except Exception`, increments `Breaker.failures`, fails over to next tier. |
| **Tier 2 (`claude_cli`)** | `rate_limit_event` with `rate_limit_info.status == "rejected"` | `TierQuotaExhausted(resets_at=resetsAt, window=rateLimitType)` | Immediate failover; breaker rests until `resets_at` (verified live: `1796128200` for `five_hour`). |
| **Tier 2 (`claude_cli`)** | `result.is_error == True` with `api_error_status == 429` or `LIMIT_WORDS` match | `TierQuotaExhausted(resets_at=quota.resets_at if present)` | Immediate failover; rests until `resets_at` if present, else `QUOTA_REST_S = 900s` (15 min). |
| **Tier 2 (`claude_cli`)** | Automated job when `five_hour` `utilization >= claude_reserve` (`0.80`) and `resets_at > now` | Pre-call skip in `_skip_reason` | Skipped for `Caller(automated=True)` only; interactive owner keeps remaining 20% window. |
| **Tier 2 (`claude_cli`)** | Missing binary / timeout (`180s`) / non-quota error / missing `result` | `TierUnavailable` | Increments `Breaker.failures`; fails over. |
| **Tier 3 (`antigravity_cli`)** | `agy` missing (`agy_cmd == ()`) | `TierUnavailable("Antigravity CLI (agy) not found on PATH")` | Increments `Breaker.failures`; fails over cleanly to Tier 1/2/4. |
| **Tier 3 (`antigravity_cli`)** | Error event / `stderr` / error `result` matching `QUOTA_WORDS` (`RESOURCE_EXHAUSTED`, `quota`, `rate limit`, `limit reached`, `429`) **[PROVISIONAL]** | `TierQuotaExhausted` | Immediate failover; rests `900s` unless a reset timestamp parser is added after live capture. |
| **Tier 4 (`cloud`)** | `cloud_model == ""` or `daily_cap_usd <= 0` or unpriced model or `BudgetExceeded` | `TierRefused` | Immediate skip; **does not** trip breaker (`failures` stays 0). |
| **All tiers exhausted** | Every tier in policy skipped or failed | `NoTierAvailable(policy, attempts)` | HTTP API exception handler returns `503` with ordered `(tier, reason)` list. |

---

## 5. R22 & ADR-006 Security Boundaries

1. **Owner-Only Subscription Gate (R22, ADR-006):**
   - `OWNER_ONLY = frozenset({"claude_cli", "antigravity_cli"})`.
   - `Caller` defaults to `VISITOR` (`owner=False`, `via="unidentified"`) whenever a caller is omitted (including all built-in OpenJarvis `/v1/*` routes).
   - `api.caller_for()` grants `owner=True` **only** when `not as_visitor`, `is_loopback(request.client.host)` is `True`, and `Authorization: Bearer <owner-token>` matches `<JARVIS_HOME>/owner-token` via `secrets.compare_digest`.
   - Any visitor request hitting `deep` or `research` receives `attempts` containing `("claude_cli", "owner only (R22)")` and `("antigravity_cli", "owner only (R22)")` without ever spawning a subprocess or importing an SDK.
2. **Zero Secret / Key Leakage Across Child Processes (R18):**
   - `cli_common.clean_env()` deletes `CLAUDE*`, `ANTHROPIC_*`, `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `GOOGLE_GENAI_API_KEY`, `GOOGLE_APPLICATION_CREDENTIALS`, `OPENAI_API_KEY`, and `OPENROUTER_API_KEY` before spawning Tier 2 or Tier 3, guaranteeing subscription CLIs can never silently bill an API key outside `DailyLedger`.
3. **Tool & Workspace Sandboxing:**
   - Tier 2 forces `--restricted --tools "" --strict-mcp-config --disable-slash-commands --no-session-persistence`, runs with `cwd=<JARVIS_HOME>/cli-workdir` (never inside the repo), and sends prompts on `stdin` (never argv).
   - Tier 3 `google-antigravity` SDK integration (when implemented after `SDT-OWN-001`) must enforce `LocalAgentConfig` read-only mode (no shell/write tools) and the same `clean_env()` + `<JARVIS_HOME>/cli-workdir` isolation.
4. **Tier 4 Daily Spend Cap (`DailyLedger`):**
   - `JARVIS_DAILY_CAP_USD` defaults to `0.0` (Tier 4 off) and `JARVIS_PUBLIC_CLOUD` defaults to `False` (visitors blocked).
   - When enabled, `BudgetedCloudEngine` prices `(input_chars // 3 + 16 * msgs, max_tokens)` conservatively, reserves inside a SQLite `BEGIN IMMEDIATE` transaction (Dublin calendar day), and settles/releases post-call. CLI notional costs are recorded with `kind='notional'` and never count against the cap.
5. **Runtime Verification:**
   - Existing unit test suite `uv run pytest services/jarvis-core/tests/test_claude_cli.py services/jarvis-core/tests/test_agy_cli.py services/jarvis-core/tests/test_router.py -q` passed (`37 passed in 2.56s`), covering owner gating, env stripping, breaker backoff, `rate_limit_event` rejection, and `DailyLedger` cap enforcement.
