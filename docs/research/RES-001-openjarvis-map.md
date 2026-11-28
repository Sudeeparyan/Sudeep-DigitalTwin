# RES-001 — OpenJarvis Module Map, Extension Points, and Windows Setup

- **Task:** `SDT-RES-001` (milestone `SDT-M0`), done by the `sonnet` worker on branch `lane/sonnet/SDT-RES-001`.
- **Source read:** `example_code/core/OpenJarvis` at commit `9c03f6c9a37f0131f2c11272e48a68aed8840bc3` (2026-11-28). This is the commit `SDT-OPS-002` will vendor to `vendor/OpenJarvis`. Licence: Apache-2.0 (`LICENSE`); verdict **Vendor** in [11 §4](../plans/11-GITHUB-REPO-INVENTORY.md) (line 212), so copying is allowed under R24.
- **Method:** static reading of `src/openjarvis/` (32 packages), `pyproject.toml`, `deploy/windows/`, `docs/`, plus read-only probes of this machine. **Nothing was installed or run from the OpenJarvis tree** (it is untrusted code). Statements marked *(unsure)* or *(unverified)* were not proven by reading or by a command.
- **Rules applied:** R3 (read before writing), R16 (no private data in artefacts), R19 (facts only, cite paths), R24 (licence verdicts). Paths below are relative to `src/openjarvis/` unless they start with `docs/`, `deploy/`, `configs/`, `rust/` or `pyproject.toml` (relative to the OpenJarvis repo root).
- **Legend for coverage:** **FULL** = use OpenJarvis as is. **PARTIAL** = use it and extend in `services/jarvis-core`. **GAP** = nothing usable; `jarvis-core` must build it.

---

## 0. Findings that change the plan (read this first)

1. **The default retrieval backend needs a compiled Rust extension, and this PC cannot build it today.** `tools/storage/sqlite.py:45-56` (`SQLiteMemory`) and `tools/storage/bm25.py:8-13` (`BM25Memory`) call `openjarvis._rust_bridge.get_rust_module()` and have no Python fallback. The extension (`openjarvis_rust`) is built from `rust/crates/openjarvis-python` with maturin, needs Rust 1.89 (`rust/rust-toolchain.toml`) and the MSVC linker (`deploy/windows/install.ps1:312-376`). This machine has no `cargo`, no `rustc`, and no `C:\Program Files (x86)\Microsoft Visual Studio`. Everything else I traced has a Python fallback (calculator, think, file_read/write, security scanners, file policy). **Recommendation:** for Sprint 0–2 use the pure-Python path (`connectors/store.py` `KnowledgeStore` + `connectors/hybrid_search.py` `HybridSearch`, registered as memory backend `"knowledge"`), and treat the Rust build as an optional later step (multi-GB; only 17.6 GB free on `C:`).
2. **There is no plugin or entry-point system.** Grep finds no `importlib.metadata.entry_points` plugin loading. Every extension is a decorator or `register_value` call on a registry (`core/registry.py`) that must run **before** the thing that looks it up. So `services/jarvis-core` must own the launcher: import our registrations first, then call OpenJarvis (`SystemBuilder` / `create_app`). Running plain `jarvis serve` would never import our code.
3. **No CLI bridge exists.** Nothing in `src/` mentions Antigravity or `agy`. The nearest thing is `agents/claude_code.py` (an *agent*, not an engine) that shells out to Node and `@anthropic-ai/claude-agent-sdk@0.3.237` (`agents/claude_code_runner/package.json`) and reads `ANTHROPIC_API_KEY`. Both Tier 2 and Tier 3 are new `InferenceEngine` subclasses (section 3.1).
4. **Scheduling: use "managed agents", not `TaskScheduler`.** `jarvis serve` starts only `AgentScheduler` (`cli/serve.py:701-713`), which is bound to the system (`system/builder.py:366-367`, `agent_executor.set_system`) and supports cron plus an IANA `timezone` (`agents/scheduler.py:94`). `TaskScheduler` (`scheduler/scheduler.py`) is never started by `serve`, and **no constructor call in the tree passes `system=`**, so its tasks only log `[dry-run] Would execute: …` (`scheduler/scheduler.py:221-243`). Its cron is evaluated in UTC unless `metadata["timezone"]` is set (`:303-305`), and `OperatorManager.activate` never sets it (`operators/manager.py:90-103`). `docs/user-guide/scheduler.md` still says "09:00 UTC", which matches that default. (Static reading; not executed.)
5. **Budgets are per agent lifetime, not per day.** `agents/executor.py:861-885` checks `max_cost` / `max_total_tokens` after each tick and sets status `budget_exceeded`. The `/v1/budget` routes (`server/api_routes.py:631-660`) hold two in-memory dicts that nothing increments. A **daily** USD/token cap (plan 13 §6, Tier 4 "€0/day") is a GAP.
6. **Auth is one static Bearer key, applied only to some paths.** `server/auth_middleware.py` protects `/v1/*`, `/api/*`, `/metrics`, `/openapi.json`, `/docs`, `/redoc` and nothing else, and only when `OPENJARVIS_API_KEY` is set. WebAuthn owner mode is a GAP. A custom route mounted at, say, `/jarvis/...` would be **unauthenticated**; mount ours under `/v1/jarvis/` or `/api/jarvis/`, or add our own dependency.
7. **The improvement loop already exists in rough form.** `learning/spec_search/` is Diagnose → Plan → Execute (per-edit gate) → Record, with git-backed rollback (`checkpoint/store.py`) and a review queue (`pending_queue.py`). It lines up with [13 §5](../plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) but differs in four ways listed in section 2.E (tier table, teacher engine defaults to a paid API, tracked paths, no 24 h watch).
8. **MCP hosting is missing; MCP client is complete.** `mcp/server.py` is a transport-agnostic JSON-RPC handler used only through `InProcessTransport`; no stdio or HTTP listener exists. `mcp/client.py`, `mcp/transport.py` (stdio and streamable HTTP) and `mcp/loader.py` (per-server `include_tools` / `exclude_tools`) cover the allowlisted tool belt (F-44).
9. **Ingestion has a good frame and thin converters.** `connectors/` (`BaseConnector` → `Document` → `IngestionPipeline` → `KnowledgeStore`, `SyncEngine` checkpoints, `SyncScheduler`) fits our sources. Missing: AST chunking, markitdown-style conversion, OCR, confidence scores, wiki compile, a GitHub-repo connector (only `github_notifications.py` exists), and an ANN index (`connectors/hybrid_search.py` docstring: brute-force scan "fine at ~5k chunks").
10. **Privacy defaults to watch (R16).** Usage analytics are off by default (`core/config.py:1224`, `analytics/identity.py:47`) but `posthog` is a hard dependency; a PyPI update check runs for interactive commands including `serve` (but not `daemon`/`host`) unless `OPENJARVIS_NO_UPDATE_CHECK=1` (`cli/_version_check.py`); traces, sessions, knowledge and fact stores keep raw text in `OPENJARVIS_HOME`; `security.allowed_dirs` empty means file tools are unrestricted (`core/config.py:1454`); `os.chmod(…, 0o600)` in `security/file_utils.py` is not enforced on Windows (Python documents that only the read-only flag is honoured).

---

## 1. Architecture overview

### 1.1 The 32 packages (`src/openjarvis/`)

Counts are `.py` files / lines, measured with `find … | wc` (see Verification).

| Package | Files / lines | What it is | Key files |
|---|---|---|---|
| `core` | 9 / 3,979 | Registries, config dataclasses, event bus, shared types, home-dir resolution, credentials | `registry.py`, `config.py`, `events.py`, `types.py`, `paths.py`, `credentials.py` |
| `engine` | 18 / 5,802 | Inference engines: Ollama, OpenAI-compatible family (vLLM, SGLang, llama.cpp, MLX, LM Studio, …), cloud SDK engine, LiteLLM, MultiEngine | `_stubs.py`, `_discovery.py`, `ollama.py`, `openai_compat_engines.py`, `cloud.py`, `multi.py` |
| `intelligence` | 2 / 1,250 | Model catalog (`BUILTIN_MODELS`) | `model_catalog.py` |
| `agents` | 54 / 24,335 | `BaseAgent`, built-in agents, **managed-agent runtime** (manager, executor, scheduler), loop guard, morning digest, claude_code, proactive agent | `_stubs.py`, `manager.py`, `executor.py`, `scheduler.py`, `operative.py`, `monitor_operative.py`, `morning_digest.py`, `claude_code.py`, `proactive_agent.py` |
| `tools` | 58 / 14,575 | Tool ABC + executor, ~60 tools, **retrieval backends in `tools/storage/`**, TOML tool templates | `_stubs.py`, `storage/*.py`, `approval_store.py`, `proactive_tools.py`, `knowledge_tools.py`, `mcp_adapter.py` |
| `memory` | 4 / 978 | **Auto fact memory** only (extract durable facts from chats into JSONL). Not the retrieval layer | `service.py`, `extractor.py`, `store.py` |
| `connectors` | 41 / 13,681 | Data-source connectors plus the ingestion stack: chunker, `KnowledgeStore`, `HybridSearch`, `SyncEngine`, `SyncScheduler` | `_stubs.py`, `store.py`, `pipeline.py`, `hybrid_search.py`, `sync_engine.py`, `obsidian.py` |
| `sessions` | 3 / 470 | Cross-channel session store; compression strategies | `session.py`, `compression.py` |
| `scheduler` | 4 / 864 | `TaskScheduler` (once / interval / cron prompts, SQLite) and its MCP-style tools | `scheduler.py`, `store.py`, `tools.py` |
| `daemon` | 4 / 130 | systemd/launchd unit text; `GatewayDaemon` is a stub (`start`/`stop` set a flag) | `service.py`, `gateway.py` |
| `operators` | 4 / 431 | TOML operator manifests plus lifecycle that creates a `TaskScheduler` task | `types.py`, `loader.py`, `manager.py`, `data/*.toml` |
| `skills` | 18 / 2,908 | SKILL.md and TOML skills, import from Hermes/OpenClaw/GitHub, trust tiers, optimisation overlays | `loader.py`, `parser.py`, `manager.py`, `overlay.py`, `security.py`, `sources/` |
| `learning` | 81 / 14,521 | Routing policies, `optimize/` (LLM optimizer, trials), `agents/` (DSPy, GEPA, ACE, skill optimizer), **`spec_search/`**, training (LoRA/SFT/GRPO) | `spec_search/orchestrator.py`, `learning/agents/skill_optimizer.py` |
| `traces` | 4 / 1,016 | `TraceStore` (SQLite), `TraceCollector`, `TraceAnalyzer` | `store.py`, `collector.py`, `analyzer.py` |
| `evals` | 147 / 37,366 | Benchmark runner, datasets, scorers, backends, `openjarvis-eval` CLI | `core/runner.py`, `core/dataset.py`, `core/scorer.py`, `cli.py` |
| `bench` | 6 / 596 | Latency/throughput benchmarks | `bench/` |
| `server` | 27 / 12,034 | FastAPI app factory, OpenAI-compatible chat routes, ~80 other routes, auth/CORS/security middleware, WebSocket bridge | `app.py`, `routes.py`, `api_routes.py`, `agent_manager_routes.py`, `auth_middleware.py` |
| `cli` | 59 / 18,309 | Click CLI (`jarvis`) | `__init__.py`, `serve.py`, `daemon_cmd.py`, `scheduler_cmd.py` |
| `system` | 7 / 1,788 | `SystemBuilder` → `JarvisSystem` (composition root), `QueryOrchestrator` | `builder.py`, `core.py`, `orchestrator.py` |
| `mcp` | 6 / 1,231 | MCP client, stdio/HTTP transports, in-process server, config loader | `client.py`, `transport.py`, `loader.py`, `server.py` |
| `speech` | 13 / 1,565 | STT (faster-whisper, OpenAI, Deepgram) and TTS (Kokoro, OpenAI, Cartesia, ElevenLabs) | `_discovery.py`, `faster_whisper.py`, `kokoro_tts.py`, `voice_io.py` |
| `security` | 20 / 5,017 | Secret/PII/injection scanners, `GuardrailsEngine`, RBAC capabilities, rate limiter, SSRF, audit log, taint, signing, file policy | `__init__.py` (`setup_security`), `guardrails.py`, `capabilities.py`, `file_policy.py` |
| `sandbox` | 4 / 733 | Docker/Podman `ContainerRunner`, WASM runner | `runner.py`, `wasm_runner.py` |
| `prompt` | 3 / 398 | `SystemPromptBuilder` (SOUL/MEMORY/USER persona files, time context) | `builder.py` |
| `telemetry` | 19 / 4,293 | Local SQLite inference/energy metrics | `store.py`, `aggregator.py` |
| `analytics` | 7 / 1,149 | Opt-in PostHog usage analytics | `client.py`, `identity.py` |
| `channels` | 34 / 6,321 | Messaging channels (Telegram, Discord, Slack, WhatsApp, e-mail, …) | `_stubs.py` |
| `workflow` | 6 / 796 | DAG workflow engine | `graph.py`, `engine.py` |
| `a2a` | 5 / 496 | Agent-to-Agent protocol; **not mounted by `jarvis serve`** (`core/config.py:1597-1608` docstring) | `server.py`, `client.py` |
| `recipes`, `templates` | 3 / 499, 2 / 117 | Preset composition and agent-template TOMLs (read only in passing) | `recipes/composer.py`, `templates/agent_templates.py` |
| `mining` | 16 / 2,483 | Pearl crypto-mining integration. Irrelevant to this project | — |

Outside `src/`: `rust/` (17 crates, 1.3 MB, the PyO3 extension), `frontend/` (React UI, 6.5 MB), `desktop/` (Tauri, 74 MB), `deploy/` (docker, systemd, launchd, **windows**), `configs/openjarvis/examples/` (preset TOMLs), `tests/` (6.8 MB). Whole tree is 107 MB without `.git`; `SDT-OPS-002`'s `git subtree --squash` will carry `desktop/` (74 MB) too, and `rust/` must stay (the `[tool.uv.sources]` entry at `pyproject.toml:248-249` points at it).

### 1.2 Entry points

| Entry | Where | Notes |
|---|---|---|
| `jarvis` | `pyproject.toml:221` → `openjarvis.cli:main` (`cli/__init__.py`) | ~35 commands registered at `cli/__init__.py:98-202`: `serve`, `start/stop/restart/status` (daemon), `ask`, `chat`, `memory`, `scheduler`, `agents`, `skill`, `operators`, `optimize`, `bench`, `eval`, `vault`, `doctor`, `connect`, `digest`, `config`, `registry`, `tool`, `tunnel` (Cloudflare), … |
| `openjarvis-eval` | `pyproject.toml:222` → `openjarvis.evals.cli:main` | Eval CLI; benchmark/scorer lookup is a hard-coded if/elif (`evals/cli.py:264`, `:433`), not a registry |
| Python SDK | `sdk.py` (`Jarvis`, `MemoryHandle`), `system/builder.py` (`SystemBuilder`), `system/core.py:138` (`JarvisSystem.ask`) | Lazy exports in `__init__.py`. `SystemBuilder` is the composition root |
| HTTP | `server/app.py:159` `create_app(engine, model, *, agent, bus, config, memory_backend, memory_service, speech_backend, agent_manager, agent_scheduler, mcp_tools, mcp_clients, capability_policy, rate_limiter, audit_logger, api_key, webhook_config, cors_origins) -> FastAPI` | Returns a plain FastAPI app we can add routers to |
| Daemon | `cli/daemon_cmd.py` (`jarvis start/stop/restart/status`) | Spawns `serve` detached; Windows branch uses `CREATE_NO_WINDOW \| CREATE_NEW_PROCESS_GROUP` (`:427-430`); state file with PID/host/port; log file |
| Windows service | `deploy/windows/jarvis-service.ps1 install` | Per-user **Scheduled Task**, `AtLogOn` trigger, `LogonType=Interactive`, restarts up to 3× at 1-minute gaps (`deploy/windows/README.md`). Not a Windows service; does not run while logged off |

### 1.3 Configuration and state

- **Home dir:** `$OPENJARVIS_HOME` → `$XDG_DATA_HOME/openjarvis` → `~/.openjarvis` (`core/paths.py:82-99`). It is refused if it falls **inside** the OpenJarvis source tree (`:64-79`), so keep it outside `vendor/OpenJarvis` (and, for R16, outside the git repo). The Windows installer uses the same variable as its *install root* (`install.ps1:271-276`), a different meaning; we will not use that installer.
- **Config file:** `<home>/config.toml`, or `$OPENJARVIS_CONFIG`. `load_config()` (`core/config.py:2080`) builds a `JarvisConfig` dataclass tree (`:1776-1809`) and overlays TOML. **Unknown TOML sections and keys are silently dropped** (`_apply_toml_section` only sets attributes that exist, `:1957-1958`), so `jarvis-core` needs its own config file for its own settings (tiers, caps, schedules). `[memory]` is an alias of `[tools.storage]` (`:1834-1842`, `:2147-2149`).
- **State files under home** (names from the config defaults): `config.toml`, `memory.db`, `memory_facts.jsonl`, `knowledge.db`, `knowledge_graph.db`, `traces.db`, `telemetry.db`, `sessions.db`, `scheduler.db`, `agents.db`, `audit.db`, `optimize.db`, `credentials.toml`, `vault.enc` + `.vault_key`, `SOUL.md` / `MEMORY.md` / `USER.md`, `personas/<name>/`, `skills/`, `learning/`, `operators/`, `agents/<name>/system_prompt.md`, `claude_code_runner/`.

### 1.4 How the pieces fit

```text
jarvis-core launcher (ours)
  └─ import our registrations (engines, agents, tools, compressors, connectors)
  └─ SystemBuilder(config).engine_instance(HybridRouterEngine).build()      system/builder.py
        ├─ engine  = Guardrails(Instrumented(<our router engine>))           security/__init__.py, telemetry/
        ├─ memory  = MemoryRegistry.create("knowledge", db_path=…)           builder.py:435
        ├─ tools   = ToolRegistry + MCP tools (mcp/loader.py)                tools/, mcp/
        ├─ agents  = AgentRegistry; AgentManager + AgentExecutor + AgentScheduler   agents/
        ├─ traces  = TraceStore/TraceCollector; telemetry; audit             traces/, telemetry/, security/audit.py
        └─ skills  = SkillManager.discover([…]) + overlays                   skills/
  └─ app = create_app(...)  →  app.include_router(<our routes>)             server/app.py:159
  └─ uvicorn.run(app)

Query path:  HTTP/CLI → JarvisSystem.ask → QueryOrchestrator (system/orchestrator.py)
             → inject_context (tools/storage/context.py: facts + retrieved chunks)
             → agent.run → engine.generate/stream → ToolExecutor (capabilities, rate limit, confirmation)
             → TraceCollector.save(Trace) → EventBus → telemetry / analytics
Schedule path: AgentScheduler tick → AgentExecutor.execute_tick → AgentRegistry.get(agent_type).run
Learning path: TraceStore → SpecSearchOrchestrator / SkillOptimizer → CheckpointStore (git) → config/prompts/overlays
```

Engine wrapping order is stated in `server/agent_manager_routes.py:288` (`MultiEngine -> InstrumentedEngine -> GuardrailsEngine`).

### 1.5 Where the docs and the code disagree (trust the code)

| Docs | Code |
|---|---|
| `docs/architecture/overview.md` lists `memory/sqlite.py`, `faiss_backend.py`, … | Retrieval backends live in `tools/storage/`; `memory/` is now the fact service |
| `tools/storage/bm25.py` docstring says `rank_bm25` | It calls the Rust `BM25Memory` (`:13`, `:33`) |
| `docs/user-guide/scheduler.md`: cron needs optional `croniter`, runs UTC | `croniter` is a core dependency (`pyproject.toml:33`); `metadata.timezone` is honoured |
| `sessions/compression.py` registers 4 strategies; `[compression]` config exists | `ModelSummarization` just calls `SessionConsolidation` (`:62-69`); I found **no call site** that reads `config.compression` or `CompressionRegistry.get` (grep; *unsure* about dynamic use) |
| `daemon/gateway.py` `GatewayDaemon` "composes channels, sessions, agents, scheduler" | `start()`/`stop()` only toggle a flag |

---

## 2. Requirement map

Sources: plan 04 (§ numbers), plan 12 rows F-01, F-06, F-40, F-44, F-70, F-71, plan 13 §4.2 and §5–6, and the `SDT-JRV-*` task lines in `TASKS.md`. The "must add" column is what `services/jarvis-core` owns.

### 2.A Providers, router, access (04 §2, §4, §6; ADR-006)

| ID | Requirement | OpenJarvis module and files | Status | `jarvis-core` must add |
|---|---|---|---|---|
| A-01 | "Extend OpenJarvis, don't wrap it" (04 §1) | Importable library: `system/builder.py`, `server/app.py:create_app`, `sdk.py` | FULL | Package under `services/jarvis-core/app/` depending on an editable install of `vendor/OpenJarvis`; own launcher that registers components before building (§3) |
| A-02 | Tier 1 local inference, Ollama / vLLM, $0 | `engine/ollama.py` (`@EngineRegistry.register("ollama")`, host from `engine.ollama.host` > `OLLAMA_HOST` > `http://localhost:11434`, `num_ctx` default 16384 via `JARVIS_NUM_CTX`); `engine/openai_compat_engines.py` (vllm, sglang, llamacpp, lmstudio, mlx, …); `engine/_discovery.py` | FULL | Config only. Running vLLM itself on native Windows is out of scope here *(unverified)* |
| A-03 | Tier 2 `ClaudeCLIBridge` (`claude -p --output-format stream-json`, or Agent SDK) | **None as an engine.** Related: `agents/claude_code.py` (agent, Node subprocess, needs Node >= 22 and npm, installs the SDK into `<home>/claude_code_runner/`, reads `ANTHROPIC_API_KEY`) | GAP | `InferenceEngine` subclass, registered `@EngineRegistry.register("claude_cli")` (§3.1). Whether the Agent SDK runs on the logged-in subscription with no API key is `SDT-RES-003`'s question *(unverified here)* |
| A-04 | Tier 3 `AntigravityCLIBridge` (`google-antigravity` SDK, or `agy -p …`) | **None** (no mention in `src/`, `docs/`, `scripts/`) | GAP | Same pattern as A-03 |
| A-05 | Tier 4 cloud API: circuit breaker, **daily USD cap**, semantic cache, Flash→Pro | `engine/cloud.py` `CloudEngine` (key `"cloud"`, `is_cloud=True`): OpenAI, Anthropic, Google, OpenRouter, DeepSeek, MiniMax, AtlasCloud, Codex; keys from env (`:432-515`); model-prefix routing and `can_serve` (`:2023-2065`); `estimate_cost` (`:274`) | PARTIAL | Daily spend ledger (persistent), circuit breaker, response cache, `Flash`→`Pro` ladder. `/v1/budget` is inert (§0.5) |
| A-06 | Policy-driven router, failover on rate limit or 5 h reset (04 §2) | `engine/multi.py` `MultiEngine` routes by model-name ownership; `engine/_discovery.py:get_engine` falls back local↔cloud; `learning/routing/` picks a *model* (`RouterPolicyRegistry`); `agents/errors.py` (`RetryableError`, `FatalError`, `EscalateError`) | PARTIAL | `HybridRouterEngine(InferenceEngine)` that picks a tier by policy, parses CLI limit signals, keeps breaker state with reset time, and falls over 2→3→1/4. **Pin it** with `SystemBuilder.engine_instance()` (never substituted, `builder.py:370-385`). Default-path fallback can cross the local/cloud boundary silently (`_discovery.py:231-262`, logs a warning only) |
| A-07 | Owner-only gate for Tiers 2–3; text-only (`--tools ""`) | `server/auth_middleware.py` (static Bearer key); `security/capabilities.py` RBAC (`CapabilityPolicy`, open by default, `default_deny` flag); `security/rate_limiter.py` (default 60 rpm, burst 10) | GAP | WebAuthn session middleware; "owner" flag in request context; the router refuses Tiers 2–3 without it; public app built **without** the CLI engines registered. Bridge flags (`--tools ""`) live in our bridge |
| A-08 | Dual persona: Twin (first person) vs Jarvis (co-pilot); public read-only vs owner (04 §4) | `prompt/builder.py` `SystemPromptBuilder`; `[memory_files] persona_name` → `<home>/personas/<name>/{SOUL,MEMORY,USER}.md` (`:286-313`); `[system_prompt]`; `JarvisSystem.ask(system_prompt=…)` (`system/core.py:138`) | PARTIAL | Persona is process config, not per request. Build two prompt builders (or pass `system_prompt` per call) and route by auth context; separate corpora (B-12) |
| A-09 | Always-on host: Windows PC + Tailscale (04 §6, ADR-003) | `cli/daemon_cmd.py`, `deploy/windows/jarvis-service.ps1`, `server/auth_middleware.py:check_bind_safety` (non-loopback bind refused without API key) | PARTIAL | Run as Scheduled Task at logon (or NSSM-style wrapper *(unverified)*); bind `127.0.0.1` and publish through Tailscale, or bind the tailnet address with a key. A Windows Scheduled Task does not run while logged off |

### 2.B Memory and ingestion (04 §1, §5, §8; `SDT-JRV-002`; F-01, F-02, F-03, F-40, F-41)

| ID | Requirement | OpenJarvis module and files | Status | `jarvis-core` must add |
|---|---|---|---|---|
| B-01 | Continuous ingestion of 219+ GitHub repos (trees, READMEs, commits, issues) | `connectors/_stubs.py` (`BaseConnector`: `sync(since, cursor)` → `Document`), `connectors/sync_engine.py` (checkpoint/resume, `get_checkpoint`, `reset_checkpoint`), `connectors/scheduler.py` (`SyncScheduler`, thread, fixed interval); only GitHub connector is `github_notifications.py` (notifications API) | GAP (framework FULL) | `@ConnectorRegistry.register("github_repos")` connector (REST or `gh`), cursor = last pushed SHA/time; reads the gemini-produced `repos-230.json`/AST metadata |
| B-02 | SecondBrain PARA vault ingestion | `connectors/obsidian.py` (`.md/.markdown/.txt`, skips dot-dirs and `node_modules`, simple YAML front-matter, `doc_id = obsidian:<rel path>`) | PARTIAL | PARA-aware path filter. **Exclude `00-inbox`, `daily`, `people` from anything public (R16)**; stamp each `Document.metadata` with `visibility`; route to the right store (B-12). Reuse SecondBrain `brain.py` for the vendored 5-level engine (F-01) |
| B-03 | Capture voice notes, raw dumps, sprint logs | STT `POST /v1/speech/transcribe` (`server/api_routes.py:1001`); text capture `POST /v1/connectors/upload/ingest` and `/ingest/files` (`server/upload_router.py:130,155`) writing to `<home>/knowledge.db` (hard-coded path in `_get_store`, `:103-106`) | PARTIAL | Our capture route (phone → text/audio → vault inbox file → index). The upload router's fixed DB path means public/owner split needs our own route |
| B-04 | AST + semantic chunker | `connectors/chunker.py` `SemanticChunker` (by `doc_type`; paragraph → sentence → force split; token and char caps); `tools/storage/chunking.py` `chunk_text`; `tools/storage/dense.py` `chunk_markdown` (fence-aware) and `dedupe_chunks` | PARTIAL | **No AST chunking** (`ingest.py` treats code as text; no tree-sitter anywhere). Add Python `ast` / tree-sitter chunker for code files; `SDT-REPO-*` may supply AST metadata |
| B-05 | Hybrid vector + BM25 + reranker (04 §1 diagram) | `connectors/store.py` `KnowledgeStore` (**pure Python** SQLite, FTS5 `porter unicode61`, `embedding` BLOB, filters by source/doc_type/author/time; registered `"knowledge"`, `:149`); `connectors/hybrid_search.py` `HybridSearch` (metadata filter + BM25 + brute-force cosine + RRF, weights 0.5/0.5, thread context); `connectors/embeddings.py` `OllamaEmbedder` (default `nomic-embed-text`, 768-dim); `connectors/retriever.py` `TwoStageRetriever` + `ColBERTReranker` (needs `colbert-ai` + `torch`); `tools/storage/hybrid.py` (RRF of two backends) | PARTIAL | ANN index when the corpus passes a few thousand chunks (no pgvector, sqlite-vec or FAISS-on-disk in tree; `faiss`/`dense`/`colbert` backends are **in-memory only**, e.g. `dense.py:10`). Reranker choice. `source`-filter push-down to enforce public/owner |
| B-06 | Temporal entity-relation graph (Projects ↔ Skills ↔ People ↔ Goals) | `tools/storage/knowledge_graph.py` `KnowledgeGraphMemory` (SQLite `entities`/`relations`, `neighbors()` one hop, `query_pattern()`, only `created_at` time); agent tools in `tools/knowledge_tools.py`; sample operator `operators/data/knowledge_curator.toml` | PARTIAL | Not temporal (no valid-from/to), no multi-hop traversal, `LIKE` search, and **not a `MemoryBackend` subclass** (`store(key, content, …)`/`retrieve(key)` differ from the ABC). Use SecondBrain's level-4 graph or extend; add extraction and edge validity |
| B-07 | 5-level memory: PARA → index → semantic → graph → librarian (F-01) | L1 files: `connectors/obsidian.py`; L2 index: `KnowledgeStore`; L3 semantic: `HybridSearch`; L4 graph: `KnowledgeGraphMemory`; L5 librarian: custom agent (pattern: `operators/data/knowledge_curator.toml`) | PARTIAL | Vendored SecondBrain provides the real five levels; OpenJarvis supplies storage/search primitives and the agent runtime for the Librarian-L5 |
| B-08 | `billion-context` compression, infinite thread, `MESSAGE-IDENTITY` pointers (04 §3) | `sessions/compression.py` (`CompressionRegistry`: `session_consolidation`, `rule_based_precompression`, `model_summarization` (stub), `tiered_summaries`); `[compression] enabled/threshold/strategy` (`core/config.py:1695`); `agents/loop_guard.py` (4-stage overflow recovery) | GAP | Registered compressor that calls the `bili-proxy` sidecar (pattern from `SDT-RES-002`). Confirm the call site that applies it (I found none, §1.5) |
| B-09 | Lifetime conversation thread | `sessions/session.py` `SessionStore` (SQLite `sessions.db`; identity across channels; `max_age_hours` 24, `consolidation_threshold` 100); `daemon/session_expiry.py` `SessionExpiryHook` | PARTIAL | Retention policy (24 h default expiry is wrong for a lifetime thread); compression hook (B-08) |
| B-10 | Durable "facts about Sudeep" for the Twin | `memory/service.py` `MemoryService` (background extractor on `CHAT_EXCHANGE_COMPLETED`), `memory/store.py` `LocalFactStore` (JSONL, dedupe, cap, **trust tiers** `auto`/`trusted`/`untrusted`, injection-scanner quarantine); `[memory] enabled=false` by default | FULL | Enable; keep `facts_path` outside the repo; owner review tray can use `FactStore.promote_reviewed` |
| B-11 | Ingestion pipeline: markitdown → converter + confidence → OCR → chunk/embed/graph → wiki compile (04 §8; F-02, F-03, F-40, F-41) | `tools/storage/ingest.py` `read_document` (text, markdown, PDF via `pdfplumber`, DOCX via zip/XML); `connectors/attachment_store.py`; `connectors/pipeline.py` `IngestionPipeline` (dedupe by hash, chunk, embed, store) | PARTIAL | Everything before "chunk": markitdown (MIT, new dependency), the `Sudeep_final_submission` converter with confidence score, OCR fallback, owner review tray; after: wiki compile (F-02). Feed results to `IngestionPipeline.ingest(Iterable[Document])` |
| B-12 | `public_index` vs `owner_index`; public cannot return owner chunks (`SDT-JRV-002`) | `KnowledgeStore(db_path=…)` is per-file; `knowledge_db_path` is injectable into agent tools (`agents/tool_resolver.py:268-277`, `agents/executor.py:469`); store has a `source` column but **no visibility column** | PARTIAL | Two physical DB files (strongest isolation), public app opened with the public file only; test that the public process cannot open the owner file. Do not rely on a `WHERE` filter alone |

### 2.C Daemon, routines, speech (04 §5, §6)

| ID | Requirement | OpenJarvis module and files | Status | `jarvis-core` must add |
|---|---|---|---|---|
| C-01 | 24/7 daemon with restart | `cli/daemon_cmd.py`; `deploy/windows/jarvis-service.ps1`; managed-agent recovery: `agents/manager.py` (`save_checkpoint`, `recover_agent`, `clear_stale_running`), `agents/scheduler.py:_reconcile` (stall handling) | PARTIAL | Our launcher script as the Scheduled Task action; health endpoint check |
| C-02 | Cron schedule in Europe/Dublin | `AgentScheduler` cron + `timezone` (`agents/scheduler.py:21-48,94`; config key `timezone` on each managed agent); `TaskScheduler` needs `metadata.timezone` and a bound `system` (§0.4) | FULL (via managed agents) | Create all routines as managed agents with `schedule_type="cron"`, `timezone="Europe/Dublin"`. `tzdata` is already a dependency (`pyproject.toml:53`). Missed ticks: `AgentScheduler` keeps `next_fire` in memory and recomputes at registration, so a run missed while the PC was off is not replayed *(from reading `register_agent`, not tested)* |
| C-03 | GitHub Pulse every 6 h | Interval agent (`schedule_type="interval"`, `"21600"`); sync via `SyncEngine` | PARTIAL | Needs connector B-01; agent that ignores the LLM and just syncs (§3.4) |
| C-04 | Inbox Gardener 02:00 (`brain.py` + librarian) | Agent + tools (`tools/shell_exec.py` exists but should not be used unguarded) | GAP | Tool `secondbrain_garden` wrapping `brain.py` (subprocess, fixed argv) and a cron agent |
| C-05 | Morning Nexus 07:30: 60 s audio + hologram + optional push | `agents/morning_digest.py` (`@AgentRegistry.register("morning_digest")`, sections `messages/calendar/health/world/music`, persona file, honorific, TTS call), `agents/digest_store.py`, `tools/digest_collect.py`, `tools/text_to_speech.py`, routes `/api/digest*` (`server/digest_routes.py`), `[digest]` config (default cron `0 6 * * *`, tz `America/Los_Angeles`, `honorific="sir"`) | PARTIAL | Default sources are Gmail/Calendar/Oura/etc. Our sections (BOARD.md, GitHub, simulation insight, shortlist) need a custom collector or agent subclass; set tz, persona and honorific |
| C-06 | World Evolution & Quest Generator | None | GAP | Custom agent; domain-specific |
| C-07 | Voice notes in (STT) | `speech/_discovery.py` (order: faster-whisper, openai, deepgram), `speech/faster_whisper.py` (`[speech] model="base"`), `/v1/speech/transcribe` | FULL | Install the `speech` extra (CPU is fine; `device="auto"`). Models download on first use *(size/time unverified)* |
| C-08 | Briefing audio out (TTS) | `speech/kokoro_tts.py` (local; `voice` extra, needs `espeak-ng` on PATH for out-of-dictionary words per `pyproject.toml:118-125`), cloud: openai_tts, cartesia, elevenlabs; default `tts_backend="kokoro"` in `[speech]`, `"cartesia"` in `[digest]` | PARTIAL | Pick Kokoro (R18: local first) and set `[digest] tts_backend`; Windows `espeak-ng` install *(unverified)* |
| C-09 | Optional mobile push | `channels/` (Telegram etc., `channel-telegram` extra, `python-telegram-bot` is already a core dependency), `server/channel_bridge.py` | PARTIAL | Choose a channel; credentials via `core/credentials.py`; this is an outbound "send", so it goes through the approval tray unless the owner allows it |

### 2.D Tools, MCP, security (04 §2 security note; F-44; R16, R22)

| ID | Requirement | OpenJarvis module and files | Status | `jarvis-core` must add |
|---|---|---|---|---|
| D-01 | Allowlisted MCP tool belt (F-44) | `mcp/loader.py:load_mcp_tools_from_config` (`[tools.mcp] servers` as inline JSON or a JSON file; per-server `name`, `url`/`command`+`args`, `token`, `include_tools`, `exclude_tools`; failures isolated per server), `mcp/transport.py` (`StdioTransport`, `StreamableHTTPTransport`), `tools/mcp_adapter.py`; docs `docs/user-guide/mcp-external-servers.md` | FULL | The servers list and allowlist (filesystem, git, fetch, memory); keep a reference to the returned clients or transports get garbage-collected (`loader.py` header) |
| D-02 | Expose our tools to Claude/Antigravity as **read-only** MCP (04 §2 note) | `mcp/server.py` `MCPServer` (initialize, tools/list, tools/call; annotations for read-only hints); only `InProcessTransport` (`mcp/transport.py:43`) and one construction (`system/builder.py:480`) | GAP | stdio loop or HTTP route around `MCPServer.handle` (or the official MCP SDK); allowlist read-only tools only |
| D-03 | Guardrails, RBAC, rate limits, audit, sandbox | `security/` (`setup_security` wraps the engine with `GuardrailsEngine`: secret + PII scanners, modes redact/warn/block; `injection_scanner`; `ssrf`; `capabilities`; `rate_limiter`; `audit` + Merkle log; `taint`; `signing`; `file_policy` with `DEFAULT_SENSITIVE_PATTERNS` such as `.env`, `*.pem`, `id_rsa`); `sandbox/` Docker/Podman and WASM | PARTIAL | Docker is **not installed** here, so `sandbox` is unavailable; keep `sandbox_dangerous` skills off. Set `security.profile`/fields deliberately. Redact mode rewrites PII in prompts, which can damage Twin answers (decide per persona) |
| D-04 | Zero vault leakage (R16) | `security.allowed_dirs` (empty = unrestricted file tools, `core/config.py:1454`); `file_policy`; `data_boundary_audit.py` (config-only report, never reads private content) | PARTIAL | Allowlist only non-private dirs for any agent that can touch files; keep `private_vault/`, `private_inputs/`, `.env` outside every indexed root; extend `scripts/privacy-scan.mjs` for `OPENJARVIS_HOME` artefacts; never place `OPENJARVIS_HOME` in the repo |

### 2.E Operators and the improvement loop (13 §4.2, §5, §6; F-06, F-70, F-71)

| ID | Requirement | OpenJarvis module and files | Status | `jarvis-core` must add |
|---|---|---|---|---|
| E-01 | Operator agents: Repo-Gardener, Librarian-L5, Radar-Owl, Career-Scout, Studio-Cam, Chrono, Jarvis Prime (schedule table 13 §4.2) | Managed agents (`agents/manager.py`, `executor.py`, `scheduler.py`; HTTP `/v1/managed-agents`, `server/agent_manager_routes.py:1651+`); stateful agents `agents/operative.py`, `agents/monitor_operative.py` (state, compression, retrieval across ticks); operator manifest TOML schema (`operators/types.py`, `operators/data/*.toml`); templates `agents/templates/*.toml` | PARTIAL | One managed agent per operator with cron + `timezone`; reuse the operator TOML *schema* for definitions, but do **not** use `OperatorManager.activate` (TaskScheduler, hard-coded agent `operative`, no timezone, `required_capabilities` not copied into the task, `operators/manager.py:90-103`) |
| E-02 | "Drafts only, never sends"; approval tray; every send needs approval each time | `tools/approval_store.py` `ApprovalStore` (tiers `trivial/low/medium/high`; **`high` = always ask, never remember**; remembered `always_approve`/`always_deny` decisions), `tools/proactive_tools.py` (queue, record decision, execute handlers for sms/e-mail/calendar), `agents/proactive_agent.py`, routes `/v1/approvals/pending|approve|deny` (`server/approval_routes.py`) | PARTIAL | Action types for our world (post, publish, apply, e-mail) all at tier `high`; never register auto-execute handlers beyond drafts; do not enable the "remember" decisions; put routes behind owner auth (they are under `/v1/`, so the API key covers them) |
| E-03 | Per-agent daily token budget ("fuel ring"); Tier 4 at €0/day | Agent row accumulates `total_tokens`, `total_cost`; lifetime `max_cost` / `max_total_tokens` checks (`agents/executor.py:827-885`); events `AGENT_BUDGET_EXCEEDED` | GAP (daily) | Daily ledger and reset; expose per-agent remaining fuel to the world HUD |
| E-04 | Self-healing detect → fix → verify (F-06) | Retries and error classes (`agents/executor.py:_run_with_retries`, `agents/errors.py`), stall detection and `recover` (`agents/scheduler.py:_reconcile`, route `/v1/managed-agents/{id}/recover`), `agents/loop_guard.py`, `cli/doctor_cmd.py` | PARTIAL | Index/sync repair agent: detect staleness (`SyncEngine.get_checkpoint`), fix (`reset_checkpoint` + re-sync), verify (counts, a probe query), write proof to the log |
| E-05 | Improvement step 1 Observe: traces, board history, review findings, receipts | `traces/store.py` `TraceStore` (query, messages, steps, outcome, feedback, tokens, latency), `traces/collector.py`, `traces/analyzer.py`; feedback `POST /v1/feedback` (`api_routes.py:1216`), `TraceStore.update_feedback` | PARTIAL | Board history, review findings and prediction receipts are ours; ingest them as extra trace-like records |
| E-06 | Step 2 Score: eval suites, rework rate, Brier, cost, latency | `evals/core/runner.py` `EvalRunner(config, dataset, backend, scorer)`; ABCs `DatasetProvider` (`evals/core/dataset.py`), `Scorer` / `LLMJudgeScorer` (`evals/core/scorer.py`), `InferenceBackend` (`evals/core/backend.py`); `learning/optimize/personal/synthesizer.py` (builds a benchmark from traces); `learning/optimize/feedback/judge.py` `TraceJudge` | PARTIAL | CLI benchmark lookup is hard-coded, so run custom golden sets through the **Python API** (`EvalRunner`), not `openjarvis-eval`. Brier score, rework rate and the real-outcome anchor are ours |
| E-07 | Step 3 Propose (Harness² edits; strategist ranks, F-70/F-72) | `learning/spec_search/diagnose/teacher_agent.py` + `plan/planner.py`; `EditOp` set (`models.py:44-65`): model routing/params, patch/replace system prompt, agent class/param, few-shot, add/remove tool, edit tool description, LoRA | PARTIAL | Harness² itself is external (F-70 "Adopt"), not in OpenJarvis; spec_search is the in-tree analogue. Strategist ranking is ours |
| E-08 | Step 4 Probe: replay the same tasks with fixed seeds | `learning/spec_search/student_runner.py`, `gate/benchmark_gate.py` (`subsample_size`, deterministic `session_seed`), `evals/core/splits.py` (`apply_split` seeded shuffle) | PARTIAL | Replays run against the live harness state with git staging (`checkpoint/store.py`), not an isolated sandbox. Isolation needs our own copy of `OPENJARVIS_HOME` |
| E-09 | Step 5 Gate: better on target, no suite worse, privacy tests pass, cost ≤ +10% | `gate/benchmark_gate.py` (`min_improvement`, `max_regression` per cluster; config defaults `0.0` / `0.01`, `core/config.py:855-858`), `gate/regression.py`, composite reward config | PARTIAL | Privacy-test and cost-delta conditions as extra gate predicates (wrap `scorer` or add our check after `GateResult`) |
| E-10 | Step 6 Adopt: what may change on its own vs owner approval vs never (13 §5.1) | `spec_search/plan/risk_tier.py` `TIER_TABLE` (module-level dict, `:19-38`): **auto** = model routing/params, agent params, **add/remove tool**, tool description; **review** = system prompt (patch/replace), agent class, few-shot; **manual** = LoRA. Autonomy modes `auto`/`tiered`/`manual`; `pending_queue.py` stores review edits as JSON files | PARTIAL | **Mismatches with 13 §5.1:** plan 13 lets prompt wording and skill text change automatically but requires owner approval for any new tool or MCP server; OpenJarvis does the opposite for prompts and tools. Override at import: set `TIER_TABLE[EditOp.ADD_TOOL_TO_AGENT]` to review and decide prompt tiers deliberately. Owner approval UI = our approval tray |
| E-11 | Step 7 Watch 24 h, auto-rollback; versioned registry with one-command rollback (13 §5.2) | `spec_search/checkpoint/store.py` `CheckpointStore`: git repo at `<home>/.git` tracking **only** `config.toml`, `agents/`, `tools/` (`:31`), `begin_stage`/commit/rollback per edit | PARTIAL | 24 h watcher and automatic rollback are ours. Skill overlays (`<home>/learning/skills/`), personas and `services/jarvis-core/app/improve/registry/` are **not** tracked by `CheckpointStore`; version those ourselves |
| E-12 | Hold-out 20% rotated monthly; two-metric rule; real-outcome (Brier) anchor (13 §5.2) | `evals/core/splits.py` (`apply_split`, seeded train/test); `regression_check` (per-cluster drop) | PARTIAL | Hidden hold-out rotation and the Brier-based final judge are ours |
| E-13 | F-71: optimise skills from trace history; benchmark the impact | `learning/agents/skill_optimizer.py` `SkillOptimizer` (per-skill DSPy or GEPA, `min_traces_per_skill`, writes `<home>/learning/skills/<skill>/optimized.toml`), `skills/overlay.py`, `skills/manager.py:_load_overlays`, `learning/agents/skill_discovery.py`, `cli/optimize_cmd.py skills --policy dspy`, `cli/bench_cmd.py skills` (conditions `no_skills`, `skills_on`, `skills_optimized_dspy`, `skills_optimized_gepa`), `evals/skill_benchmark.py` | FULL | Extras `learning-dspy` / `learning-gepa`. `[optimize]` defaults to a paid cloud optimizer (`anthropic` / `claude-sonnet-4-6`) and judge (`gpt-5-mini-…`, `core/config.py:1641-1652`): repoint to local or the CLI bridge (R18) |
| E-14 | Teacher/optimizer LLM through CLIs first (R18) | `SpecSearchLearningConfig.teacher_engine = "cloud"`, `teacher_model = "claude-opus-4-6"`, cost caps `max_cost_per_session_usd=5.0`, `max_total_cost_usd=50.0` (`core/config.py:833-864`); the engine instance is injected into `SpecSearchOrchestrator.from_config(…, teacher_engine=…)` (`orchestrator.py:50-60`) | PARTIAL | Inject our `claude_cli` engine instance. **Risk:** `TeacherAgent` needs OpenAI-style `tool_calls` back from `engine.generate` (`diagnose/teacher_agent.py:141-156`); a CLI bridge must emulate that |
| E-15 | Golden sets / RAG eval for recall (30-question eval in `SDT-JRV-002`) | `evals/datasets/knowledge_base.py`, `doc_qa.py`, `morning_brief.py` (existing examples), ABCs above | PARTIAL | Our datasets as `DatasetProvider` subclasses; judge via local model |

---

## 3. Extension points (no edits to OpenJarvis core files)

General rule: registries are class-level dicts keyed by string; `register(key)` raises `ValueError` on a duplicate (`core/registry.py:33-43`), so use a unique key and import each module once. `RegistryBase.clear()` exists for tests only. Registration must happen before the lookup (`get_engine`, `AgentRegistry.get`, `SystemBuilder.build`, `create_app`).

### 3.1 Add an LLM provider (Claude CLI, Antigravity CLI, router)

- **ABC:** `InferenceEngine` (`engine/_stubs.py:54-136`): `generate(messages, *, model, temperature, max_tokens, **kwargs) -> dict`, `async stream(...) -> AsyncIterator[str]`, `list_models() -> list[str]`, `health() -> bool`; optional `stream_full()` (yields `StreamChunk` with `tool_calls`, `finish_reason`, `usage`), `can_serve(model)`, `close()`, `prepare(model)`.
- **Result dict:** `content`, `usage{prompt_tokens, completion_tokens, total_tokens}`, `model`, `finish_reason`; optional `tool_calls`, `cost_usd`, `ttft` (see `engine/ollama.py:141-235`, and what `TeacherAgent` and `diagnose/tools.py:281` read).
- **Registration:** `@EngineRegistry.register("claude_cli")` (`core/registry.py:105`). Discovery builds custom keys with `cls()` and no arguments (`engine/_discovery.py:66-71`; only built-in keys are in `_HOST_MAP`), so read settings from env or our own config inside `__init__`. `engine.default` is a free string (`core/config.py:480`).
- **Selection:** `SystemBuilder().engine("claude_cli")` goes through `get_engine` (`builder.py:370-410`; an explicit key is never silently substituted, `_discovery.py:201-216`). For a router that owns several tiers use `SystemBuilder().engine_instance(router, key="hybrid")` (`builder.py:57-69`), which health-checks the instance and refuses to fall back.
- **Free wrapping:** once built, the engine is wrapped by telemetry (`Instrumented`) and, if `security.enabled`, `GuardrailsEngine` (secret/PII scan in and out), so our bridges inherit scanning and metrics.
- **Naming trap:** `MultiEngine._engine_for` sends any model starting with `gpt-`, `o1-`, `o3-`, `o4-`, `claude-`, `gemini-` or `openrouter/` that no engine lists to the **cloud** engine (`engine/multi.py`, `_CLOUD_PREFIXES`). Give CLI models a distinct prefix such as `claude-cli/opus` and list them in `list_models()`.
- **Local/cloud class:** fallback in `get_engine` prefers an engine with the same `is_cloud` value (`_discovery.py:241-249`). Decide the value for subscription CLIs on purpose; `security/data_boundary_audit.py:23-48` classifies by engine **key name** (it already lists `claude` as a cloud key), so custom keys may be reported unclassified *(unsure how it renders them)*.
- **Bridge hazard:** `security/subprocess_sandbox.py:build_safe_env` keeps only `PATH, HOME, USER, LANG, TERM, SHELL, LC_ALL, LC_CTYPE, TMPDIR, TZ` (no `USERPROFILE`, `APPDATA`, `SystemRoot`). Do not route the CLI bridges through it, because the CLIs keep their login under the user profile (implication is mine, not tested).

```python
# services/jarvis-core/app/providers/registry.py  (sketch, not run)
from openjarvis.core.registry import EngineRegistry
from openjarvis.engine._stubs import InferenceEngine

@EngineRegistry.register("claude_cli")
class ClaudeCLIEngine(InferenceEngine):
    engine_id = "claude_cli"
    def health(self) -> bool: ...          # shutil.which("claude") and owner-mode flag
    def list_models(self) -> list[str]: return ["claude-cli/opus", "claude-cli/sonnet"]
    def can_serve(self, model: str) -> bool: return model.startswith("claude-cli/")
    def generate(self, messages, *, model, temperature=0.7, max_tokens=1024, **kw) -> dict: ...
    async def stream(self, messages, *, model, temperature=0.7, max_tokens=1024, **kw): ...
```

### 3.2 Add a skill

- Format: a directory with `SKILL.md` (agentskills.io; parsed by `skills/parser.py` `SkillParser`: `name` ≤ 64 chars lowercase-hyphen, `description` ≤ 1024, `allowed-tools`, plus mapped fields `version`, `author`, `tags`, `depends`, `required_capabilities`, `user_invocable`, `disable_model_invocation`) or a legacy TOML `[skill]` with `[[skill.steps]]` (`skills/loader.py`). Types in `skills/types.py`.
- Discovery: `SkillManager.discover([paths])`, first-seen name wins (`skills/manager.py:68-97`); default dir `<home>/skills` (`[skills] skills_dir`, `core/config.py:1713-1729`). So drop our skills in a directory and add it to the discovery path list; no core edit. Skills are exposed to agents as tools (`skills/tool_adapter.py`).
- Trust: `skills/security.py` tiers `bundled > workspace > indexed > unreviewed`; dangerous capabilities `shell:execute`, `network:listen`, `filesystem:write`; optional Ed25519 signature (needs the `security-signing` extra).
- Imports from Hermes/OpenClaw/GitHub (`jarvis skill install …`, `skills/sources/`) are network fetches. Under R24 only copy skills whose licence verdict allows it; `[skills] auto_sync` is `false` by default; leave it that way.
- Optimised overlays are separate files (`<home>/learning/skills/<name>/optimized.toml`, `skills/overlay.py`) applied at discovery, so the original SKILL.md is never rewritten (easy rollback: delete the overlay).

### 3.3 Add an agent

- Subclass `BaseAgent` (or `ToolUsingAgent` for tools): implement `run(input, context=None, **kwargs) -> AgentResult` (`agents/_stubs.py:395`); set `agent_id`, `accepts_tools`, `required_capabilities`. Register `@AgentRegistry.register("career_scout")`.
- Managed use: create a row with `AgentManager.create_agent(name, agent_type="career_scout", config={...})` or `POST /v1/managed-agents`. `AgentExecutor` looks up `AgentRegistry.get(agent_type)` (`agents/executor.py:367-377`), filters constructor kwargs by the class signature, and injects `bus`, `agent_id`, `capability_policy`, `rate_limiter`, `system_prompt`, `session_store`, `memory_backend`, `tools` when accepted (`:488-560`). Config keys that matter: `schedule_type` (`cron`/`interval`/`manual`), `schedule_value`, `timezone`, `model`, `router_policy`, `tools`, `system_prompt`, `max_cost`, `max_total_tokens` (lifetime), `max_turns`, `mcp_tools`.
- A "no-LLM" job (GitHub pulse, index repair, brain.py gardener) can be an agent whose `run()` does the work and returns an `AgentResult`; it then gets scheduling, retries, checkpoints, status, events and traces for free.

### 3.4 Add a scheduled job

Preferred: **managed agent + `AgentScheduler`** (section 3.3), cron plus `timezone="Europe/Dublin"`. `jarvis serve` registers every agent whose config has a `cron`/`interval` schedule and starts the scheduler (`cli/serve.py:701-713`); our own launcher must do the same (`agent_manager.list_agents()` → `agent_scheduler.register_agent(id)` → `start()`), because we are not running `jarvis serve`.

Alternatives and why not:
- `TaskScheduler.create_task(prompt, "cron", "0 7 * * *", agent=…, metadata={"timezone": "Europe/Dublin"})` (`scheduler/scheduler.py:125-150`): persistent in `scheduler.db`, runs overdue tasks after downtime (`SchedulerStore.get_due_tasks`, `scheduler/store.py:104`), but needs us to construct it with `system=` and call `start()`; tasks run sequentially in one thread (`:198-200`).
- Operator manifests (`operators/`): good declarative schema, flawed activation (section 2.E-01).

### 3.5 Add an API route

`create_app(...)` returns a FastAPI app (`server/app.py:569`), and all dependencies are on `app.state` (`engine`, `model`, `agent`, `bus`, `config`, `memory_backend`, `trace_store`, `agent_manager`, `agent_scheduler`, `speech_backend`, `mcp_tools`, `capability_policy`, `rate_limiter`, `audit_logger`, `api_key`, `:285-319`). So: `app.include_router(our_router)` after `create_app`. Notes:
- Mount under `/v1/jarvis/…` or `/api/jarvis/…` to inherit `AuthMiddleware` (`auth_middleware.py:_requires_auth`), or add a WebAuthn dependency. Any other prefix is open.
- Middleware (security headers, timezone, auth, CORS) is registered inside `create_app` (`:490-524`); routes added later are still covered because Starlette builds the stack at first request.
- The SPA catch-all `GET /{full_path:path}` is added only when `server/static/` exists (`:544-567`); it does not exist in this tree (checked), so there is no shadowing in an editable install. A wheel build bundles it (`pyproject.toml:260-264`); if that ever changes, our routes must be included before it.
- CORS: default origins are localhost dev ports and Tauri; override with `OPENJARVIS_CORS_ORIGINS` or the `cors_origins` argument; `"*"` is filtered out (`:262-283`).

### 3.6 Other registries we will probably use

| Need | Registry / ABC | Notes |
|---|---|---|
| Tool | `ToolRegistry`, `BaseTool` (`tools/_stubs.py:140`: `spec -> ToolSpec`, `execute(**params) -> ToolResult`; `ToolSpec` has `requires_confirmation`, `timeout_seconds`, `required_capabilities`) | Tools run on bounded daemon workers (8 workers, 8 pending, `tools/_stubs.py:25-31`) |
| Declarative tool | TOML via `tools/templates/loader.py:discover_templates(dir)` | Only the bundled `builtin/` directory is wired by default (no caller found outside the module); call it ourselves |
| Memory backend | `MemoryRegistry`, `MemoryBackend` (`tools/storage/_stubs.py:50`: `store(content, *, source, metadata) -> id`, `retrieve(query, *, top_k)`, `delete`, `clear`) | `SystemBuilder._resolve_memory` does `MemoryRegistry.create(config.memory.default_backend, db_path=config.memory.db_path)` (`builder.py:435-445`); set `[tools.storage] default_backend = "knowledge"` or register our own. `/v1/memory/*` falls back to `SQLiteMemory()` (needs Rust) when no backend is set (`api_routes.py:204-235`) |
| Fact store | `FactStoreRegistry`, `FactStore` (`memory/store.py:148`) | Backend chosen by `[memory] backend` |
| Connector | `ConnectorRegistry`, `BaseConnector` (`connectors/_stubs.py`) | `sync()` yields `Document`; OAuth hooks optional; `mcp_tools()` optional |
| Compressor | `CompressionRegistry`, `BaseCompressor.compress(messages, threshold)` | Wiring uncertain (§1.5) |
| Router policy | `RouterPolicyRegistry` (`learning/routing/`) | Chooses a model from a `RoutingContext`; per-agent `router_policy` config key |
| STT / TTS | `SpeechRegistry` / `TTSRegistry`; `SpeechBackend.transcribe`, `TTSBackend.synthesize` | `speech/_discovery.py` only auto-tries built-in keys; set `[speech] backend` to our key |
| MCP server tools | `[tools.mcp] servers` JSON | See D-01 |
| Eval | `DatasetProvider`, `Scorer`, `InferenceBackend`, `EvalRunner` | Not CLI-registered; call from Python |
| Event hooks | `EventBus.subscribe(EventType.X, fn)` (`core/events.py`): inference, tool, memory, trace, security, scheduler, agent tick/budget/stall/checkpoint events | Cheapest way to build our budget ledger and metrics without touching core |

---

## 4. Windows + Python 3.12 + Ollama setup

Nothing here was run; these are the steps to execute later (per R17, run Vite/Playwright/Python tooling from a `C:\` path with a capital `C:`).

### 4.1 This machine, as probed

| Item | Result |
|---|---|
| OS | Windows 11 (10.0.26300) |
| Python | `python --version` → 3.12.10 (first on PATH); `uv python list --only-installed` also shows **3.14.7** (`python3`, WindowsApps stubs). OpenJarvis requires `>=3.11,<3.14`, so always pin 3.12 |
| uv / git / Node / winget | uv 0.13.8; git present; Node v24.21.0 (satisfies the "Node >= 22" the Claude runner needs); winget present |
| Ollama | **Not installed** (`where.exe ollama` → "Could not find files") |
| Rust / MSVC | `cargo`, `rustc` not found; `C:\Program Files (x86)\Microsoft Visual Studio` absent |
| Docker | Not found (sandbox features unavailable) |
| Hardware | 23.8 GB RAM; GeForce GTX 1650 with 4 GB VRAM (driver 610.91); i7-9750H, 12 logical cores; **17.6 GB free on `C:`** |

### 4.2 Python range and extras (from `pyproject.toml`)

- `requires-python = ">=3.11,<3.14"` (`:14`); the cap exists because numpy has no Windows cp314 wheel (`:10-13`). Classifiers list 3.11–3.13. Use `uv venv --python 3.12` (or `uv sync --python 3.12`).
- Core dependencies (`:29-55`) include `aiohttp`, `click`, `croniter`, `datasets` (heavy), `ddgs`, `httpx`, `openai`, `posthog`, `psutil`, `python-telegram-bot`, `rich`, `tomlkit`, `tzdata`, `websockets`. `pyyaml` is not listed directly; `skills/loader.py` imports `yaml`, and `uv.lock` shows it arriving transitively (*unsure which package; likely `datasets`*).
- Extras we are likely to want:

| Extra | Pulls | Needed for |
|---|---|---|
| `server` | `fastapi`, `uvicorn`, `pydantic`, `python-multipart` | HTTP API (`create_app`) |
| `speech` (or `desktop`) | `faster-whisper`, `av<19`, `numpy`, `sounddevice`, `soundfile` (+ server deps in `desktop`) | STT, voice I/O |
| `voice` | `kokoro`, `soundfile`, `sounddevice`, `numpy` | Local TTS (also `espeak-ng` on PATH) |
| `memory-pdf` / `pdf` | `pdfplumber` | PDF ingest |
| `learning-dspy`, `learning-gepa` | `dspy>=3.5.0`, `gepa` | Skill optimisation (E-13) |
| `security-signing` | `cryptography` | `jarvis vault`, skill signatures |
| `inference-cloud`, `inference-google` | `anthropic`, `openai`; `google-genai` | Only if Tier 4 uses OpenJarvis's `CloudEngine` |
| `memory-faiss`, `memory-colbert` | `faiss-cpu`, `sentence-transformers`, `torch` | In-memory vector / ColBERT; large downloads, probably skip for now |
| `sandbox-docker`, `sandbox-wasm` | `docker`, `wasmtime` | Sandbox (no Docker here) |
| `dev` | `pytest`, `pytest-asyncio`, `ruff`, `maturin`, … | Running OpenJarvis tests in the scratch environment |

- Dependency group `desktop-native` = `openjarvis-rust`, built from `rust/crates/openjarvis-python` (`pyproject.toml:248-249,325-327`). It is **excluded from wheel metadata**, so `pip install openjarvis[desktop]` never builds it.

### 4.3 The Rust extension decision

| | Option A: build it | Option B: skip it (recommended for Sprint 0–2) |
|---|---|---|
| Needs | Rust 1.89 via rustup (`rust/rust-toolchain.toml`), MSVC Build Tools with the C++ workload, `uv sync --extra desktop --group desktop-native` | Nothing extra |
| Install command from the project's own installer | `winget install --id Microsoft.VisualStudio.2022.BuildTools --override "--wait --quiet --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"` (`deploy/windows/install.ps1:362-365`; multi-GB, UAC prompt) | — |
| Gives | `SQLiteMemory`, `BM25Memory`, faster scanners/tools | Pure-Python fallbacks for everything else; `KnowledgeStore` for retrieval |
| Cost here | Tight on 17.6 GB free | None |
| Catch | Build can fail at `link.exe` without the workload (`install.ps1:318-322`) | `/v1/memory/*` returns 503 unless `app.state.memory_backend` is set; set `[tools.storage] default_backend = "knowledge"`; `jarvis doctor` will report the extension missing |

I checked that the memory-backed code paths fail loudly rather than silently (`tools/storage/_stubs.py:17-37`, `server/api_routes.py:204-235`).

### 4.4 Ollama (official steps)

Sources: `docs.ollama.com/windows`, `ollama.com/download/windows`, `ollama.com/library/*` (fetched for this task), and `deploy/windows/install.ps1:395-475` (how OpenJarvis installs it).

1. **Requirements:** Windows 10 22H2 or newer; NVIDIA driver 551.61 or newer (this PC has 610.91). Install needs at least 4 GB for binaries plus model space; per-user install, no administrator rights. Install location `%LOCALAPPDATA%\Programs\Ollama`; models and config in `%HOMEPATH%\.ollama`; logs in `%LOCALAPPDATA%\Ollama`.
2. **Install, one of:**
   - Download `OllamaSetup.exe` from `https://ollama.com/download/OllamaSetup.exe` ("Download manually" on the download page). Optional `OllamaSetup.exe /DIR="D:\some\location"` to relocate the binaries.
   - Official PowerShell one-liner shown on the download page: `irm https://ollama.com/install.ps1 | iex` (inspect the script first if you prefer).
   - The page does not mention winget; do not assume a winget id.
3. **Model storage:** set the user environment variable `OLLAMA_MODELS` to a roomy drive (the docs' steps: environment variables for your account → create `OLLAMA_MODELS` → restart the tray app or open a new terminal). With 17.6 GB free on `C:`, put models on another drive if one exists.
4. **Verify:** the API listens on `http://localhost:11434`.
   ```powershell
   ollama --version
   Invoke-RestMethod http://localhost:11434/api/tags   # lists installed models; empty list is fine
   ```
5. **Pull the starter models** (sizes from the library pages, fetched today):
   ```powershell
   ollama pull qwen3.5:2b          # 2.7-3.1 GB, 256K context, tools+thinking+vision; what OpenJarvis's installer pulls (install.ps1:469)
   ollama pull nomic-embed-text    # 274 MB, 2K context; default embedder in connectors/embeddings.py and tools/storage/embeddings.py
   ollama list
   ollama run qwen3.5:2b "Reply with the word ok"
   ```
   Larger tags for heavier background work: `qwen3.5:4b` (3.3–4.0 GB), `qwen3.5:9b` (6.6–7.6 GB, also `latest`). OpenJarvis's own picker chooses `qwen3.5:2b` when usable memory is up to 8 GB; with 4 GB of VRAM that is 3.6 GB, so `2b` is the fit (`docs/getting-started/installation.md` table, `core/config.py:311-357`). Larger tags will spill to CPU/RAM on this GPU; speed is *unmeasured*.
6. **Point OpenJarvis at it:** nothing needed for the default host. `OLLAMA_HOST` is honoured by `OllamaEngine` and `OllamaEmbedder` if you ever move it.
7. **Run it always-on:** the Ollama tray app starts at login; headless alternative from the docs is the standalone `ollama-windows-amd64.zip` run with `ollama serve` under a service wrapper such as NSSM (the docs name NSSM; not tested).

### 4.5 Suggested OpenJarvis environment (for `SDT-JRV-001`; not run)

```powershell
# after SDT-OPS-002 vendors the tree to vendor\OpenJarvis
cd C:\Users\sudee\Desktop\Sudeep_digital_twin\Sudeep-DigitalTwin\services\jarvis-core
uv venv --python 3.12
uv pip install -e ..\..\vendor\OpenJarvis[server,speech,memory-pdf,learning-dspy,security-signing]
# Option A only (after MSVC + rustup): uv sync --extra desktop --group desktop-native in vendor\OpenJarvis
$env:OPENJARVIS_HOME = "C:\jarvis-home"            # outside the repo and outside vendor\OpenJarvis (core/paths.py)
$env:OPENJARVIS_NO_UPDATE_CHECK = "1"               # skip the PyPI poll (cli/_version_check.py)
jarvis doctor                                       # reports engine, Ollama, Rust extension status
```

Minimal `config.toml` ideas (keys exist in `core/config.py`; values are recommendations):

```toml
[engine]
default = "ollama"
[intelligence]
default_model = "qwen3.5:2b"
[tools.storage]
default_backend = "knowledge"        # pure-Python KnowledgeStore, no Rust
[memory]
enabled = true                       # auto facts; stays in OPENJARVIS_HOME
[agent_manager]
enabled = true                       # managed agents + AgentScheduler
[traces]
enabled = true
[analytics]
enabled = false
[security]
enabled = true
allowed_dirs = []                    # fill with explicit non-private roots before enabling file tools
[server]
host = "127.0.0.1"
```

Windows service: `deploy/windows/jarvis-service.ps1` registers a task that runs `jarvis serve`. For `jarvis-core` we need the same shape with our launcher as the action (Interactive logon, restart 3× at 1 min). `jarvis start/stop/status` already work on Windows (`cli/daemon_cmd.py:427-430`), and `jarvis scheduler start` falls back when `signal.pause` is missing (`cli/scheduler_cmd.py:329-336`).

---

## 5. Risks and unknowns for `SDT-JRV-001`

| # | Risk or unknown | Evidence | Suggested handling |
|---|---|---|---|
| 1 | Rust extension needed for the default memory backend; build not possible today; disk tight | §0.1, §4.3 | Option B first; decide on A with the owner (MSVC is a multi-GB install) |
| 2 | Silent cloud fallback: `get_engine` may choose a cloud engine when the default local engine is down and any cloud key is in the environment | `engine/_discovery.py:218-262` (logs a warning only) | Use `engine_instance()`; keep cloud keys out of the process env except behind our spend cap; unit-test "Ollama down → no cloud call" |
| 3 | CLI bridges are new code; limit/5 h-reset signals, flags, and subscription terms are unverified | no in-tree precedent; `SDT-RES-003` | Build bridges behind a small interface and a contract test with recorded CLI output |
| 4 | Teacher/judge/optimizer paths default to paid cloud APIs | `core/config.py:833-864` (teacher), `:1641-1652` (`[optimize]` anthropic + OpenAI judge) | Override all three; add a test that no `anthropic`/`openai` network call happens with keys unset |
| 5 | A CLI bridge as teacher needs tool-call emulation | `diagnose/teacher_agent.py:141-156` | Prototype structured-output tool calls early; fall back to local model as teacher |
| 6 | `TaskScheduler` tasks are dry-run unless a system is passed; cron is UTC by default | §0.4 | Use managed agents; if `TaskScheduler` is ever used, pass `system=` and `metadata.timezone` and test |
| 7 | Missed schedules are not replayed by `AgentScheduler` after downtime | `agents/scheduler.py:85-117` (in-memory `next_fire`) | Our catch-up pass at startup (run if last tick older than interval); *(unsure; needs a test)* |
| 8 | Budget caps are lifetime, not daily; `/v1/budget` is inert | §0.5 | Daily ledger fed by `EventBus` inference/agent events; enforce in the router before dispatch |
| 9 | Auth gap and unauthenticated custom prefixes | §0.6 | Single auth dependency for all our routes; test every route returns 401/403 without credentials |
| 10 | `security.capabilities` is off and open by default; `default_deny=False`; `allowed_dirs` empty | `core/config.py:1422-1428,1454` | Turn on `default_deny` for public-facing agents; explicit capability grants per operator |
| 11 | Raw text in `traces.db`, `sessions.db`, `knowledge.db`, `memory_facts.jsonl`, `audit.db`, `scheduler.db` | state list in §1.3 | `OPENJARVIS_HOME` outside the repo and git-ignored; privacy scan covers repo only, so add a scan of build artefacts for home-dir paths; crypto-erase story for R12a (delete store + vacuum) |
| 12 | `CheckpointStore` makes `<OPENJARVIS_HOME>` a git repo and tracks `config.toml`, `agents/`, `tools/` | `checkpoint/store.py:31` | Keep secrets out of `config.toml` (use `credentials.toml`, which is not tracked); do not nest it in our repo |
| 13 | Improvement loop can edit `config.toml` (model/agent params, tools), prompts, few-shot, tool descriptions | `execute/appliers/*.py` write targets | Keep budgets, cloud switches, router tiers and privacy settings in a **separate** `jarvis-core` config that no applier touches (R23); override `TIER_TABLE` (E-10) |
| 14 | Windows detail: `os.chmod` 0o600 not enforced; `build_safe_env` lacks Windows variables; Docker sandbox unavailable | `security/file_utils.py`, `security/subprocess_sandbox.py` | Rely on NTFS ACLs/location; do not use `build_safe_env` for the CLIs |
| 15 | Kokoro TTS and faster-whisper on Windows (espeak-ng, `av`, `onnxruntime`, GPU use) are unproven here | `pyproject.toml:109-125`, `speech/kokoro_tts.py` | Spike during `SDT-JRV-003`; fall back to Windows SAPI or a cloud TTS only with owner approval |
| 16 | Scale: brute-force vector scan, in-memory dense/FAISS/ColBERT | `connectors/hybrid_search.py` docstring, `tools/storage/dense.py:10` | Measure on the real 230-repo corpus; add sqlite-vec/FAISS persistence if latency passes budget |
| 17 | Vendoring weight and drift: 107 MB tree (74 MB `desktop/`), 2,237 tracked files; the upstream moves fast (commit is a traffic-data bot commit) | `du`, `git ls-files` | Pin the SHA in `vendor/MANIFEST.json`; keep our changes outside `vendor/`; no patches to core |
| 18 | `jarvis skill install` / skill `sources` and `index_repo` fetch from the network; licences differ per skill | `skills/sources/`, `core/config.py:1723` | Keep `auto_sync=false`; vet each skill against R24 before copying |
| 19 | Unknown: how `ClaudeCodeAgent` authenticates without an API key (subscription login) | `claude_code_runner/index.mjs:47-48` only sets the key when given | Answer in `SDT-RES-003`; do not depend on it |
| 20 | Unknown: behaviour of the Python fallbacks vs the Rust scanners (security scanners, calculator) | `_rust_bridge.RUST_AVAILABLE` branches | Run OpenJarvis's own tests in a scratch venv before relying on scanner redaction |

---

## 6. Verification

### 6.1 Files read (all under `example_code/core/OpenJarvis/` unless stated)

- **Project rules and plans (desk):** `AGENTS.md`, `docs/plans/briefs/SDT-RES-001.md`, `docs/plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md` (all), `docs/plans/13-…WORKFORCE.md` §4–§6, `docs/plans/12-TOP-FEATURES-HARVEST.md` rows F-01, F-06, F-40, F-44, F-70, F-71, `TASKS.md` lines for `SDT-OPS-002`, `SDT-RES-001..003`, `SDT-JRV-001/002`, `docs/plans/11-GITHUB-REPO-INVENTORY.md` line 212.
- **Top level:** `pyproject.toml`, `README.md`, `LICENSE` (head), `rust/Cargo.toml`, `rust/rust-toolchain.toml`, `rust/crates/openjarvis-python/{Cargo.toml,pyproject.toml}`, `deploy/windows/{README.md,install.ps1,jarvis-service.ps1}`, `docs/architecture/{overview,learning}.md`, `docs/getting-started/{install,installation,windows-native}.md`, `docs/user-guide/{scheduler,mcp-external-servers}.md`, `configs/openjarvis/examples/{spec-search-quickstart,scheduled-monitor}.toml`.
- **`src/openjarvis/core/`:** `registry.py`, `paths.py`, `config.py` (sections: engine, storage, MCP, tools, agent, server, telemetry, analytics, traces, proactive, security, sandbox, scheduler, sessions, operators, speech, optimize, memory files, system prompt, compression, skills, digest, `JarvisConfig`, `load_config`, spec-search config), `events.py` (EventType), `credentials.py` (head).
- **`engine/`:** `_stubs.py`, `_base.py`, `_discovery.py`, `__init__.py`, `ollama.py` (generate), `openai_compat_engines.py`, `multi.py`, `cloud.py` (structure, `can_serve`, env keys).
- **`system/`, `sdk.py`, `__init__.py`:** `builder.py`, `core.py`, `sdk.py` (outline).
- **`server/`:** `app.py`, `auth_middleware.py`, `approval_routes.py`, `digest_routes.py`, `upload_router.py`, route/prefix inventories of `routes.py`, `api_routes.py`, `agent_manager_routes.py`, `connectors_router.py`.
- **`agents/`:** `_stubs.py`, `executor.py` (resolution, budgets), `manager.py` (outline), `scheduler.py`, `claude_code.py`, `claude_code_runner/{index.mjs,package.json}`, `morning_digest.py`, `opencode.py` (head), `errors.py` (classes).
- **`scheduler/`, `operators/`, `daemon/`, `sessions/`:** all key files (`scheduler.py`, `store.py`, `manager.py`, `loader.py`, `types.py`, `data/researcher.toml`, `data/knowledge_curator.toml`, `gateway.py`, `service.py`, `session.py`, `compression.py`).
- **`memory/`, `tools/storage/`, `connectors/`:** `memory/{__init__,store}.py`, `tools/storage/{_stubs,__init__,sqlite,bm25,hybrid,dense,faiss_backend,embeddings,ingest,knowledge_graph}.py`, `connectors/{_stubs,store,pipeline,hybrid_search,retriever,sync_engine,scheduler,embedding_store,chunker,embeddings,obsidian,github_notifications}.py`, `_rust_bridge.py`.
- **`tools/`:** `_stubs.py`, `approval_store.py`, `__init__.py`, `templates/loader.py`, usage of Rust bridge in `calculator.py`, `think.py`, `file_read.py`, `file_write.py`, `git_tool.py`, `http_request.py`.
- **`mcp/`, `speech/`, `security/`, `sandbox/`, `skills/`, `prompt/`, `traces/`, `evals/`:** `mcp/{server,loader,transport}.py`; `speech/{_discovery,_stubs,tts}.py`; `security/{__init__,file_utils,file_policy,subprocess_sandbox,data_boundary_audit,capabilities}.py`; `sandbox/runner.py`; `skills/{types,loader,parser,manager,overlay,security}.py`; `prompt/builder.py`; `traces/*` (outlines), `evals/{cli.py,core/dataset.py,core/scorer.py,core/backend.py,core/runner.py,core/splits.py,core/types.py}`.
- **`learning/`:** `spec_search/{orchestrator,triggers,pending_queue}.py`, `spec_search/plan/risk_tier.py`, `spec_search/gate/benchmark_gate.py`, `spec_search/checkpoint/store.py`, `spec_search/models.py` (EditOp), `spec_search/diagnose/{tools,teacher_agent}.py` (call sites), `spec_search/execute/appliers/*.py` (write targets), `agents/skill_optimizer.py`, `optimize/personal/synthesizer.py`.
- **`cli/`:** `__init__.py`, `serve.py`, `daemon_cmd.py`, `scheduler_cmd.py`, `vault_cmd.py` (head), `tunnel_cmd.py` (head), `_version_check.py`.
- **Web (read-only fetches):** `https://docs.ollama.com/windows`, `https://ollama.com/download/windows`, `https://ollama.com/library/nomic-embed-text`, `https://ollama.com/library/qwen3.5`.

### 6.2 Commands run and real output

```text
$ git -C example_code/core/OpenJarvis rev-parse HEAD
9c03f6c9a37f0131f2c11272e48a68aed8840bc3
$ git -C example_code/core/OpenJarvis log -1 --format='%H %ad %s' --date=short
9c03f6c9a37f0131f2c11272e48a68aed8840bc3 2026-11-28 chore: update clone traffic data [skip ci]
$ git -C example_code/core/OpenJarvis status --short      # (empty: clean)
$ git -C example_code/core/OpenJarvis ls-files | wc -l
2237
$ du -sh --exclude=.git .                                  # 107M ; desktop 74M, src 9.1M, frontend 6.5M, tests 6.8M, rust 1.3M

$ ls src/openjarvis   (directories)          # 32: a2a agents analytics bench channels cli connectors core daemon
                                             #     engine evals intelligence learning mcp memory mining operators
                                             #     prompt recipes sandbox scheduler security server sessions skills
                                             #     speech system telemetry templates tools traces workflow
$ per-package  find <pkg> -name '*.py' | wc -l  and  cat | wc -l
a2a 5/496  agents 54/24335  analytics 7/1149  bench 6/596  channels 34/6321  cli 59/18309  connectors 41/13681
core 9/3979  daemon 4/130  engine 18/5802  evals 147/37366  intelligence 2/1250  learning 81/14521  mcp 6/1231
memory 4/978  mining 16/2483  operators 4/431  prompt 3/398  recipes 3/499  sandbox 4/733  scheduler 4/864
security 20/5017  server 27/12034  sessions 3/470  skills 18/2908  speech 13/1565  system 7/1788
telemetry 19/4293  templates 2/117  tools 58/14575  traces 4/1016  workflow 6/796

$ ls src/openjarvis/server/static
ls: cannot access '.../src/openjarvis/server/static': No such file or directory

$ python --version / sys.version
3.12.10 (tags/v3.12.10:0cc8128, Apr  8 2025, 12:21:36) [MSC v.1943 64 bit (AMD64)]   Windows-11-10.0.26300-SP0
$ uv --version
uv 0.13.8 (3d97a6aad 2026-11-12 x86_64-pc-windows-msvc)
$ uv python list --only-installed
cpython-3.14.7-windows-x86_64-none     C:\Users\sudee\AppData\Local\Python\pythoncore-3.14-64\python.exe   (+ python3/python3.14/python stubs)
cpython-3.12.10-windows-x86_64-none    C:\Users\sudee\AppData\Local\Programs\Python\Python312\python.exe
$ node --version
v24.21.0
$ where.exe cargo ; where.exe rustc ; where.exe ollama ; where.exe docker
INFO: Could not find files for the given pattern(s).        (each of the four)
$ where.exe winget
C:\Users\sudee\AppData\Local\Microsoft\WindowsApps\winget.exe
$ ls "/c/Program Files (x86)/Microsoft Visual Studio"
ls: cannot access '/c/Program Files (x86)/Microsoft Visual Studio': No such file or directory
$ Get-CimInstance Win32_ComputerSystem / Win32_VideoController ; nvidia-smi --query-gpu=...
RAM_GB=23.8 ; NVIDIA GeForce GTX 1650, 4096 MiB, 610.91 ; Intel UHD Graphics 630 ; free C: 17.6 GB
```

Greps that back specific claims (patterns and results):

```text
grep -rIl -i "antigravity|claude -p|output-format|stream-json" src docs scripts configs  → src/openjarvis/agents/hybrid/archon.py only (not a CLI bridge)
grep -rn "get_rust_module()" src (hard dependency, no fallback)  → tools/storage/sqlite.py:53-55 (raises MemoryBackendUnavailable), tools/storage/bm25.py:13
   (calculator, think, file_read, file_write, http_request, git_tool, file_policy, loop_guard, security/* have try/except or RUST_AVAILABLE fallbacks)
grep -rn "_budget_usage\|_budget_limits" --include=*.py src  → only server/api_routes.py:635-660 (never incremented)
grep -rn "TaskScheduler(" src  → system/builder.py:603, cli/scheduler_cmd.py:30,312, cli/digest_cmd.py:109,137  (none passes system=)
grep -rn "scheduler.start()|\.start()" cli/serve.py  → :597 memory_service.start(), :713 agent_scheduler.start()   (no TaskScheduler start)
grep -rn "MCPServer(" src  → system/builder.py:480 only
grep -rn "CompressionRegistry\.\(get\|create\)|config.compression" src  → no matches outside registration and config
grep -rIl -i "pgvector|sqlite_vec|sqlite-vss|tree_sitter|tree-sitter" src  → no matches
grep -rn "entry_points" src → only variable names in cli/daemon_cmd.py (no plugin loading)
```

Web fetch results used (quoted facts): Ollama Windows docs: "Windows 10 22H2 or newer", "NVIDIA driver 551.61 or newer", installer `OllamaSetup.exe`, `/DIR="d:\some\location"`, API `http://localhost:11434`, `OLLAMA_MODELS`, binaries in `%LOCALAPPDATA%\Programs\Ollama`, models in `%HOMEPATH%\.ollama`. Download page: `irm https://ollama.com/install.ps1 | iex` and manual `/download/OllamaSetup.exe`. `nomic-embed-text`: `ollama pull nomic-embed-text`, 274 MB, 2K context. `qwen3.5`: tags 0.8b (1.2–1.3 GB), 2b (2.7–3.1 GB), 4b (3.3–4.0 GB), 9b (6.6–7.6 GB, latest), 27b (17–20 GB), 256K context, tags "vision tools thinking".

### 6.3 What was not verified

- No OpenJarvis code, test, or installer was run; no package was installed; Ollama was not installed.
- Behaviour claims (dry-run scheduler, UTC cron, missed-tick replay, fallback to cloud) come from reading code paths, not from executing them.
- Whether faster-whisper, Kokoro, or the Agent SDK work on this Windows machine is unknown.
- I did not read the Rust crates, the React frontend, the Tauri app, `channels/*`, `mining/*`, or most of `evals/datasets/*` and `learning/intelligence/*`.
