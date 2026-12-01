# Result — `SDT-RES-003`: Verify Claude & Antigravity CLI Bridges and SDKs

- **Agent:** `gemini` · **Date:** `2026-12-01` · **Branch:** `lane/gemini/SDT-RES-003`
- **Brief:** [SDT-RES-003](../plans/briefs/SDT-RES-003.md) · **Research Report:** [RES-003](../research/RES-003-cli-bridges.md)
- **Design & Rules:** [04](../plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md), [ADR-006](../plans/10-ARCHITECTURE-DECISIONS.md), R16, R18, R19, R21, R22

---

## Summary of Findings

1. **Tier 1 (Local Ollama — Live Verified):**
   - Ollama `0.40.19` is running at `http://127.0.0.1:11434` with `qwen2.5:1.5b` (`1.5B`, `Q4_K_M`, `986 MB`) and `nomic-embed-text:latest` (`137M`, `F16`, `274 MB`).
   - Live generation smoke (`qwen2.5:1.5b` via `/api/generate` and OpenJarvis `OllamaEngine.generate()`) returned `"ok"` (`stop`), `usage.total_tokens=36`, `eval_duration=52.7 ms` (`10,393.2 ms` wall on reload after embed).
   - Live embedding smoke (`nomic-embed-text` via `/api/embed`) returned `768`-dim vectors (`5,808.6 ms` initial load, `151.3 ms` warm).
   - **Config gap noted:** `services/jarvis-core/app/core/settings.py` defaults `local_model` to `qwen3.5:2b`, so running locally today requires `JARVIS_LOCAL_MODEL=qwen2.5:1.5b` or pulling `qwen3.5:2b`.

2. **Tier 2 (Claude CLI & Claude Agent SDK — Live Verified):**
   - `shutil.which("claude")` is `None`; `find_claude()` locates `claude.exe` (`2.1.332 (Claude Code)`) inside `~/.vscode/extensions/anthropic.claude-code-2.1.332-win32-x64/resources/native-binary/claude.exe`.
   - Verified headless non-secret flags via `claude.exe --help`: `-p`, `--output-format stream-json`, `--verbose`, `--restricted`, `--tools ""`, `--strict-mcp-config`, `--disable-slash-commands`, `--no-session-persistence`, `--model`, `--system-prompt`, `--json-schema` (`--bare` excluded because it skips subscription login).
   - **Captured live quota-rejection stream** (`exit 1` in `2338.1 ms`, empty `stderr`): `rate_limit_event` emitted *before* `assistant` and `result` with `rate_limit_info.status == "rejected"`, `rateLimitType == "five_hour"`, `resetsAt == 1796128200`, `unifiedWindows.five_hour.utilization == 1.02`, synthetic `assistant` text, and `result` (`subtype="success"`, `is_error=true`, `api_error_status=429`, `terminal_reason="api_error"`, `total_cost_usd=0`).
   - Verified `app.providers.claude_cli.parse_stream()` raises `TierQuotaExhausted('Claude subscription limit reached (five_hour)', resets_at=1796128200, window='five_hour')` on the live rejected shape.
   - Python `claude-agent-sdk` / `claude-code-sdk` are `NOT_INSTALLED` in `.venv`; OpenJarvis's `ClaudeCodeAgent` wraps Node `@anthropic-ai/claude-agent-sdk@0.3.237` using `ANTHROPIC_API_KEY` (paid API billing), so Tier 2 remains on `ClaudeCLIEngine`.

3. **Tier 3 (Antigravity CLI `agy` & `google-antigravity` SDK — Absent / Blocked on `SDT-OWN-001`):**
   - `shutil.which("agy")` is `None`; `shutil.which("antigravity")` is `None`; `google-antigravity` is `NOT_INSTALLED` in `.venv`. Only the desktop GUI (`Antigravity.exe` + `language_server.exe`) is installed under `%LOCALAPPDATA%/Programs/Antigravity`.
   - `AntigravityCLIEngine.health()` returns `False` (`agy_cmd == ()`), failing over cleanly with `TierUnavailable`.
   - Documented ADR-006 target (`google-antigravity` SDK `Agent` + `LocalAgentConfig`, read-only) and fallback CLI flags (`agy -p --output-format stream-json --json-schema`), explicitly marking live stream shapes and SDK quota exceptions as **NOT VERIFIED LIVE** until `SDT-OWN-001`.

4. **Failover State Machine & R22 / ADR-006 Boundaries:**
   - Documented `HybridRouterEngine` policies (`quick`, `deep`, `research`, `background`), `Breaker` rest windows (`resets_at` or `900s` on quota; `60s * 2**min(failures-3, 4)` up to `16 min` on 3+ faults; `TierRefused` non-fault), `claude_reserve=0.80` for automated callers, `OWNER_ONLY` visitor denial, `clean_env()` API-key stripping, and `DailyLedger` `BEGIN IMMEDIATE` cap enforcement.

---

## Verification Output

```text
$ uv run pytest services/jarvis-core/tests/test_claude_cli.py services/jarvis-core/tests/test_agy_cli.py services/jarvis-core/tests/test_router.py -q
37 passed in 2.56s

$ node scripts/privacy-scan.mjs docs/research/RES-003-cli-bridges.md docs/results/SDT-RES-003.md
privacy-scan: PASS, 2 file(s) scanned in docs/research/RES-003-cli-bridges.md, docs/results/SDT-RES-003.md, 0 findings, 0 allowlisted.
```
