# RES-002 — `billion-context`: how to wire it into dev desks and the Jarvis sidecar

- **Task:** `SDT-RES-002` (executed by the `sonnet` worker at the lead's request; the brief and `TASKS.md` list `gemini` as owner)
- **Date:** 2026-11-28
- **Subject:** `example_code/core/billion-context` (fork `Sudeeparyan/billion-context`, HEAD `65b1a32cab53`, package version `0.1.216`)
- **Tested on:** Windows 11, Node `v24.21.0`, npm `11.19.0`, Python 3.12 (stdlib only)
- **Rules:** facts only (R19). Anything not run or not read in source is labelled **[GUESS]** or **[NOT TESTED]**.
- **Scratch:** every experiment ran in a scratch directory outside the repo (`<scratch>` below), with `USERPROFILE`/`HOME`/`XDG_*` redirected to a fake home so nothing touched the real `~/.claude`, `~/.config` or `~/.local`. Checked afterwards: real home untouched, `example_code/` git status clean, all processes stopped.

---

## 0. Answers in one screen

| Question | Answer |
|---|---|
| What is it? | A **Node HTTP proxy** (`bili`, alias `bili-proxy`, same file) that sits between an agent and its model API, injects four context tools (`compress`, `decompress`, `search_context`, `acp_status`), and folds old conversation ranges into summaries. **Not a Python library.** |
| What are `./client`, `./server`, `./dsh`? | **Host plugins** for `dsh` (DeepSeek harness) and `opencode`, not an embeddable API. `./client` is a browser/React bundle (import in plain Node fails: `window is not defined`). Nothing here is usable from Python. |
| Dev desks (a) | Use the **`bili claude` launcher** per session (no config files edited). Do **not** run `bili plugin install claude` on the shared machine: it writes into the *user-global* `~/.claude/settings.json` (also affects the lead's own session). Gemini CLI: `bili gemini` (API-key/gateway auth only). Antigravity: `bili antigravity` (wire-only, undocumented env hook). **None of the three launchers could be run with a real client here** (no `claude`, `gemini`, `agy` on PATH). |
| Jarvis sidecar (b) | **HTTP only.** `jarvis-core` runs `bili` as a localhost child process and points its model base URL at `http://127.0.0.1:<port>/bili/<upstream-url>`. There is **no stdio contract for model traffic** (stdio exists only for `bili mcp`, an MCP tool server). Anthropic Messages, OpenAI chat completions, OpenAI Responses and Google native wires are supported; Ollama works through its OpenAI-compatible endpoint (**tested against a mock, not real Ollama**). |
| Recommended Jarvis pattern | Resident sidecar + `compress.externalSummary` with `autoFold: true` and a **local** summariser model (verified end to end against a mock summariser: 4 blocks, 6,786 tokens saved). See section 3.5. |
| Licence | MIT **plus an attribution clause** (and the same clause in `acp-kernel`). Not plain MIT. See section 5. |
| Plan-04 claim to correct | Plan 04 §3 says bili preserves "`MESSAGE-IDENTITY` pointers back to raw `SecondBrain` Markdown files". **Not true as shipped.** `MESSAGE-IDENTITY` in bili is a content-hash join key for messages on the wire (refs `m00001`...), unrelated to files. Jarvis must carry its own file pointers. See section 5.3. |

---

## 1. What it is (architecture, tools, harness plug-in points)

### 1.1 Package facts (`package.json`, read + `npm view`)

- `name: billion-context`, `version: 0.1.216`, `type: module`, `engines.node: ">=20"`, `license: MIT`, author `ranxianglei`.
- `bin`: `bili` and `bili-proxy` both → `./dist/index.js` (same file; `--help` output of the two is byte-identical, tested).
- Runtime dependencies: only `mysql2` (optional storage backend) and `zod`; optional `jimp`. Everything else is bundled into `dist/` (published tarball: 49,471,093 bytes unpacked; 47.2 MB on disk after install, 93 packages, 21 files in `dist/`).
- Registry: `0.1.216` is published; `latest` is `0.1.217` (same day). Integrity of the tested tarball: `sha512-98Q5eSqk0LyemCJ45OrYmZvEd0qpzBjLokthZlQ4yA7yvgUlzuM7fp6iq9dPAJ4N4vaplnvZeld0JxM4S7Ti1A==`.
- The published build reports commit `6a641f378`, which is **not present in our fork clone** (`git cat-file` fails); our clone HEAD is `65b1a32cab53`. Both say `0.1.216`. They are not shown to be byte-identical.
- `exports` map (verified by importing each in Node 24 inside the scratch install):

| Export | Target | What it actually is | Import result in Node |
|---|---|---|---|
| `.` and `./dsh` | `dist/agent/dsh-native.js` | cordis plugin for the DeepSeek harness (`apply`, `inject`, `name`, many `_*ForTest`) | loads; no default export |
| `./server` | `dist/agent/opencode-native.js` | opencode server plugin (`default` is an object, `createNativeRoute`, `armNativeOpencode`, ...) | loads |
| `./client` | `dist/agent/dsh-native-client.js` | dsh **web UI** client bundle (React) | **fails**: `window is not defined` |
| `./dsh-compaction-gate` | `dist/agent/dsh-compaction-gate.js` | dsh compaction-disable gate | loads (`apply`, `inject`, `name`) |

  Conclusion: none of the exports is a general embedding API. The only general interface is the **HTTP proxy**.

### 1.2 Architecture (read from `README.md`, `docs/architecture.md`, `docs/technical-notes.md`, `src/`)

- One process, one HTTP listener (default `127.0.0.1:8787`, "user zone"; lane-spawned proxies use a separate self-managed zone from `18787` upward, collisions hop +1). Entry: `src/index.ts` (the bin; only dispatches when invoked as a script) → `src/cli.ts` `main()`; HTTP server in `src/server.ts`; request pipeline in `src/server/` (`handle.ts`, `prepare-anthropic.ts`, `prepare-openai.ts`, `prepare-responses.ts`, `prepare-google.ts`, `lane-decisions.ts`, `relay.ts`, `inject.ts`).
- Compression engine: `acp-kernel` (local workspace in `kernel/`, version `0.0.214`, MIT). State is stored in a single SQLite file (`index.db`, unified storage, `node:sqlite` builtin on Node 24).
- Routing: the proxy forwards to whatever absolute URL is embedded after `/bili/`:
  `http://127.0.0.1:8787/bili/https://api.anthropic.com/v1/messages` → `https://api.anthropic.com/v1/messages`. A protocol can be forced with `/bili/<anthropic|openai|responses|google>/<origin>/<path>` (`docs/configuration.md`, `protocol` section).
- Three client attachment styles (README "Quickstart"): (1) native plugin (`bili plugin install <client>`), (2) launcher (`bili <client>`: starts a fresh proxy, points the client at it, stops it on exit), (3) plain URL prefix (`/bili/`).
- Model-driven compression: the proxy injects the tools plus a ~12 KB compression system prompt; the model calls `compress` as the context grows (nudge every ~50K tokens of growth, `compress.nudgeGrowthTokens`; hard preflight fold when the input alone exceeds the window). In **wire mode** the proxy executes the tool call itself and re-requests upstream, so the client never sees it (verified, section 4.5). In **plugin mode** the host registers the tools natively and calls `POST /__bili/plugin/tool` (spec: `docs/plugin-protocol.md`).
- Tools (verified from `GET /__bili/plugin/manifest` of the running proxy): `compress`, `decompress`, `search_context`, `acp_status` **plus** `acp_cache` and `acp_read_original_image` in 0.1.216. The manifest says `protocolVersion: 1` whereas `docs/plugin-protocol.md` says "protocol v2" (doc/code mismatch, harmless).
- Optional **external summariser** (`compress.externalSummary`): the proxy sends fold ranges to a separately configured model and commits the validated summary itself; with `autoFold: true` it folds *before forwarding*, without waiting for the main model to call `compress` (`docs/configuration.md` "Shared external summary service").

### 1.3 Harness support matrix (README "Which do I need?" and `docs/clients.md`; **author claims unless marked tested**)

| Harness | Mode(s) documented | Notes |
|---|---|---|
| **Claude Code** | `bili claude` launcher; `bili plugin install claude` (native posture); Claude Code plugin marketplace (`.claude-plugin/`) | Launcher sets `ANTHROPIC_BASE_URL` to a `/bili/` URL (no CA/MITM), injects an ephemeral `--mcp-config` with the bili MCP server, aligns `CLAUDE_CODE_AUTO_COMPACT_WINDOW`. Custom base URL disables account-bound features such as Remote Control (README, issue #4693). |
| **Gemini CLI** | `bili gemini` (sets `GOOGLE_GEMINI_BASE_URL`), `/bili/` prefix | Launcher-only, no tool injection seam. Needs API-key/gateway auth saved in settings; OAuth personal login (CodeAssist) is **not covered**. README says Gemini CLI itself was discontinued 2026-06 in favour of `agy`. |
| **Antigravity CLI (`agy`)** | `bili antigravity` (sets undocumented `CLOUD_CODE_URL`) | Wire-only. README: env override "verified in the v2.19.1 binary"; if the server uses gRPC paths requests relay uncompressed ("graceful degrade"). Closed-source Go language server; **no one has shown compression working end to end here**. |
| Codex, OpenCode, pi, omp, dsh, kimi, hermes, zcode, aider, goose, copilot, amp, kiro, crush, zed, ... | launchers / native plugins | Out of scope for this project's desks. |

The Claude Code marketplace plugin (`.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `commands/bili-setup.md`) ships **only one slash command** (`/billion-context:bili-setup`), which runs `bili plugin install claude`. It adds no hooks or MCP entries itself. The README commands name the *upstream* repo (`/plugin marketplace add ranxianglei/billion-context`). **[NOT TESTED]**.

---

## 2. (a) Dev-desk integration (Claude Code worker sessions; Antigravity / Gemini)

### 2.1 Install once (pinned, no self-update)

PowerShell, user-level (default npm prefix on Windows is user-writable):

```powershell
npm install -g billion-context@0.1.216          # exact pin; bili self-updates otherwise
bili --version                                    # -> 0.1.216 (<commit>)
```

Tested equivalent in scratch (local install instead of global): `npm install billion-context@0.1.216` → `added 93 packages in 30s`; binaries at `node_modules/.bin/bili(.cmd)`.

Turn off the background updater and the optional update/advisory polls for every desk (environment, or `--no-auto-update` flag):

```powershell
$env:ACP_AUTO_UPDATE = '0'; $env:BILI_ADVISORY_CHECK = '0'; $env:BILI_RELEASE_NOTES_CHECK = '0'
```

Reason: by default the proxy checks npm every 3 minutes and installs newer versions in place (staggered 15 min - 48 h; README "Self-update"), and it force-installs "advisory" targets. A silently changing proxy in the middle of every model request is a supply-chain risk (section 5.2).

### 2.2 Claude Code workers: launcher (recommended)

```powershell
# from the desk's worktree; everything after `--` goes to claude verbatim
bili claude -- <claude args>
```

What the launcher does (docs `Launcher Reference`; partially observed, see 4.7):
1. starts a **fresh proxy instance** on a free port (never reuses a running one) and prints `bili: started proxy at http://127.0.0.1:<port>` plus the log path;
2. injects a single bili MCP server for the session via an ephemeral `--mcp-config` file (nothing written to the real Claude config), so the model gets native `compress`/`decompress`/`search_context`/`acp_status` tools;
3. runs claude with `ANTHROPIC_BASE_URL=http://127.0.0.1:<port>/bili/https://api.anthropic.com` and sets `CLAUDE_CODE_AUTO_COMPACT_WINDOW` to bili's effective window so Claude's own auto-compact does not fight bili;
4. stops the proxy when claude exits.

Session identity: Claude Code sends `x-claude-code-session-id`, which bili uses verbatim as the compression session key. Subagents share the parent's id (README "How sessions work"). **[NOT TESTED with a real Claude Code]**.

Auth: the docs say the `Authorization` header (OAuth bearer) is forwarded untouched, so a subscription login should keep working through the `/bili/` base-URL route; the "OAuth requires MITM" remark in `src/launcher.ts:7249` applies to the opt-in `BILI_LAUNCHER_DIRECT` mode. **[NOT TESTED: no `claude` CLI on PATH in the research shell]**. First action for the lead: run one real `bili claude` session and check `GET http://127.0.0.1:<port>/__bili/sessions` shows a session with `requests > 0`.

Known side effects (documented): Remote Control and other account-bound features are unavailable while the base URL is custom; the lane is subject to the same R22 rule as any subscription CLI (owner machine only).

### 2.3 Why not `bili plugin install claude` on this machine

Tested in a **fake home** (real home untouched, verified by file timestamp):

```text
> bili plugin install claude
bili plugin: claude: MCP registration failed (spawnSync claude ENOENT) — is the claude CLI on PATH?
(the managed settings block at <fakehome>\.claude\settings.json was written; ...)
```

It merged this into the user-global settings file (pre-existing `"model": "sonnet"` preserved):

```json
"env": { "ANTHROPIC_BASE_URL": "http://127.0.0.1:18787/bili/https://api.anthropic.com", "DISABLE_AUTO_COMPACT": "1" },
"hooks": {
  "SessionStart":  [{ "hooks": [{ "type": "command", "command": "node <install>/dist/claude-native-bootstrap.js" }] }],
  "SubagentStart": [{ "hooks": [{ "type": "command", "command": "node <install>/dist/claude-subagent-hook.js" }] }]
}
```

Consequences: every Claude Code session on the machine (including the lead's) would route through bili and have Claude's auto-compact disabled, and the SessionStart hook spawns a detached proxy. That is a machine-wide decision, not a per-desk one. `bili plugin remove claude` restores it (documented, **[NOT TESTED]**). Use the launcher unless the owner explicitly wants global routing.

### 2.4 Per-desk concurrency

Each `bili claude` launch starts its own proxy, but all instances default to the **same** data directory. README "Running multiple instances": several processes writing one local-disk SQLite file is the supported topology (WAL); one *conversation* must stay on one instance. Separate worktrees = separate Claude sessions = separate session ids, so this is fine. **[GUESS]** optional hardening: `BILI_SESSIONS_DIR=<private dir>\<desk>` per desk to keep compression state apart; not required by the docs.

### 2.5 Gemini CLI / Antigravity desks

```powershell
bili gemini        # needs auth.selectedType = "gemini-api-key" (+ GEMINI_API_KEY) for headless -p runs
bili antigravity   # sets CLOUD_CODE_URL=<proxy>/bili/https://daily-cloudcode-pa.googleapis.com
```

- `bili gemini`: documented limits as in 1.3; OAuth/CodeAssist logins bypass it.
- `bili antigravity`: relies on an **undocumented** env override of a closed binary; if it stops working the traffic simply goes direct or uncompressed. Treat compression on the Antigravity desk as **experimental until someone measures it** (check `GET /__bili/sessions` for the session and `requests > 0`, then check `tokensSaved` grows). Fallback documented by the author: cert-MITM via `HTTPS_PROXY` plus trusting bili's root CA.
- Neither launcher has a native-tool mode: no in-loop tool seam, so the model sees the tools only through wire injection (proxy-side).

---

## 3. (b) Jarvis sidecar

### 3.1 Contract

| Aspect | Fact |
|---|---|
| Transport | **HTTP/1.1 on loopback**. No stdio or socket contract for model traffic. (`bili mcp` is a stdio MCP server exposing the tools to an *agent host*; it needs a running proxy: tested, 4.8.) |
| Bind | `127.0.0.1` by default; `--host 0.0.0.0` exposes it with **no authentication** (README). Management endpoints `/__bili/*` are loopback-only. |
| Ports | `8787` default for `bili start`; lane-spawned instances `18787+` (`BILI_ZONE_PORT`). Pin one explicitly for Jarvis with `--port` / `ACP_PORT`. **[GUESS]** any free port, e.g. `18890`. |
| Health | `GET /__bili/health` → `{"ok":true,"upstream":"https://api.anthropic.com","version":"0.1.216",...,"pid":...}` (tested) |
| Introspection | `GET /__bili/sessions`, `/__bili/stats`, `/__bili/status`, `/__bili/cache-report`, `/__bili/plugin/manifest`, `/__bili/plugin/status?conversationId=<id>` (all tested, all `200` JSON) |
| Model traffic | `POST /bili/<absolute upstream URL incl. path>`; the client's own auth headers pass through untouched; bili never stores or needs the key (lane credentials via `apiKeyEnv` are optional). |
| Session identity | request header `x-acp-session: <id>` (configurable via `sessionHeader`); the response carries `x-bili-session: <id>` (tested). Without any id, bili falls back to prefix-affinity from the history. |
| Streaming | SSE pass-through works (tested: Anthropic `message_start ... message_stop` events arrive intact). |
| Shutdown | no graceful-stop endpoint found; terminate the process. |

### 3.2 Supported provider APIs

Read from `docs/configuration.md` (`protocol`, "Model Endpoint Patterns") and `src/server/prepare-*.ts`:
- Anthropic Messages (`/v1/messages`), OpenAI Chat Completions (`/v1/chat/completions`), OpenAI Responses (`/v1/responses`), Google native (`:generateContent` / `:streamGenerateContent`).
- **Ollama:** there is no dedicated adapter. `src/` mentions ollama only in comments about loopback/self-hosted upstreams. Ollama's OpenAI-compatible endpoint (`http://127.0.0.1:11434/v1/chat/completions`) should work as an OpenAI-wire upstream: **tested only against my own mock OpenAI-compatible server on loopback (section 4.4); real Ollama was not installed**. Loopback `http` upstreams are allowed for local clients; a private non-loopback address needs `network.allowPrivateHttpProviders` (README FAQ, #2984).
- Provider URL examples in the docs: Anthropic SDK `base_url="http://127.0.0.1:<port>/bili/https://api.anthropic.com"`; OpenAI-style `OPENAI_BASE_URL=http://127.0.0.1:<port>/bili/http://127.0.0.1:11434/v1` (pattern from the README magpie/opencodex examples). **[NOT TESTED with the official Python SDKs; tested with stdlib `urllib`.]**

### 3.3 Behaviours that matter for `jarvis-core` (all observed against the mock)

1. **Small-budget requests bypass bili.** Requests with `max_tokens <= 200` are classified as side requests (title generation etc.) and forwarded **verbatim**: no tools, no system prompt, no session tracking (`src/server/side-request.ts:28`, `SIDE_REQUEST_MAX_TOKENS = 200`; observed: two Anthropic calls with `max_tokens: 64` reached the upstream unmodified). A request with no `max_tokens` (OpenAI wire) or a larger one is a main turn.
2. **Main turns get a prompt overhead.** On an Anthropic request that had no system prompt and no tools, the upstream received **6 tools** and a system prompt of **12,278 characters** (observed via mock; token cost not measured, **[GUESS]** about 3K tokens). User messages are prefixed with an `<acp tokens="..." type="text" time="...">m00001</acp>` ref tag. This overhead is paid on every main request, and a small local model may handle tool injection poorly **[GUESS]**.
3. **The compress loop is invisible to the client.** When the (mock) model answered with a `compress` tool call, the proxy executed it, sent the `tool_result` upstream in a second request, and returned only the final text to the client (4.5).
4. **Session ids are per protocol.** Reusing one `x-acp-session` for an Anthropic call and then an OpenAI call produced a single session record labelled `protocol: anthropic` with the last request's title and `requests: 1` (observed). The docs warn that mixed payloads under one id corrupt the ledger ("foreign payload under a shared session id", README). Use a distinct id per (thread, protocol/model family).
5. **A summariser call is a model call.** `externalSummary` targets are called by the proxy itself with credentials from `apiKeyEnv`/`credentialRef`, never the main request's credentials. Point it only at local models, or route it through the owner-approved path (R18).

### 3.4 Where data lands (R16)

Verified by running the proxy in a fake home and inspecting the files:

| Path (XDG layout; Windows uses `%USERPROFILE%\.config|.local|.cache`) | Content |
|---|---|
| `<data>/billion-context/sessions/index.db` (+ `-shm`, `-wal`, `.chk`, `.lock`) | **Conversation text in plaintext** (searched the SQLite file for test strings: found) |
| `<data>/billion-context/ca/root-ca-key.pem`, `root-ca.pem`, `combined-ca.pem` | locally generated MITM root CA **private key** (only trusted by clients you configure; created lazily) |
| `<config>/billion-context/billion-context.json` | config; seeded as `{ "providers": {} }` on first start; may hold `apiKeyEnv` names, **do not put literal keys here** |
| `<state>/billion-context/bili.log` | log; in my runs it did **not** contain message text (default log level) |
| `<cache>/billion-context/models-dev.json` (1.45 MB), `.remote-notices-snapshot.json` | downloaded registry / notices (see 5.2) |
| `%TEMP%\bili-proxy-<port>.log` | launcher-spawned proxy log; **not** redirected by XDG variables (I deleted the one my test created) |

Relocate with `BILI_SESSIONS_DIR` (sessions) and `XDG_CONFIG_HOME`/`XDG_DATA_HOME`/`XDG_STATE_HOME`/`XDG_CACHE_HOME`. Rules for this project: all of these must live **outside the repo** and outside anything copied into `apps/world/dist/`; `private_vault/` content must not be sent through a proxy whose store is not vault-grade. `.gitignore` already blocks `*.pem`, `.env`, `private_*`.

### 3.5 Recommended pattern

```text
jarvis-core (Python)
  |  HybridRouter picks the provider (R18): local OpenJarvis/Ollama -> CLI bridge -> approved API
  v
[HTTP providers]  base_url = http://127.0.0.1:<P>/bili/<provider-origin>   header x-acp-session: <thread>-<family>
  |                                                                         (main LLM turns only; keep utility calls with max_tokens <= 200 direct or let them bypass)
  v
bili (child process of jarvis-core, loopback only, pinned version, no self-update)
  |-- main request -> upstream provider
  |-- fold (autoFold) -> local summariser (Ollama OpenAI-compatible, loopback)
  v
<sessions dir> outside the repo (plaintext SQLite: treat as private data)

[CLI-bridged providers: claude -p / agy]  spawn with ANTHROPIC_BASE_URL=http://127.0.0.1:<P>/bili/https://api.anthropic.com
                                          (documented manual /bili/ mode; set CLAUDE_CODE_AUTO_COMPACT_WINDOW yourself)  [NOT TESTED]
```

Steps:
1. **Supervise** one pinned `bili` child from `jarvis-core` (restart on exit; poll `/__bili/health`). Launch line (tested form):
   `node <pinned>/node_modules/billion-context/dist/index.js --port <P> --no-auto-update` with env `ACP_AUTO_UPDATE=0`, `BILI_ADVISORY_CHECK=0`, `BILI_RELEASE_NOTES_CHECK=0`, `BILI_SESSIONS_DIR`, `XDG_*` set to private paths, and `-c jarvis` for a named config.
2. **Config** (`<config>/billion-context/jarvis.json`). The structure below is the one I ran end to end; names are placeholders, the summariser was a mock, **not a real Ollama model**:
   ```json
   {
     "port": 18790,
     "providers": {
       "local-sum": {
         "baseUrl": "http://127.0.0.1:11434/v1",
         "api": "openai",
         "apiKeyEnv": "OLLAMA_API_KEY",
         "models": { "<summariser-model>": { "outputTokens": 1024 } }
       }
     },
     "compress": {
       "modelContextLimit": 12000,
       "externalSummary": {
         "enabled": true,
         "targets": ["local-sum/<summariser-model>"],
         "autoFold": true,
         "autoFoldTargetTokens": 8192,
         "budget": { "totalTimeoutMs": 20000, "targetTimeoutMs": 10000, "maxSummaryBytes": 65536 }
       }
     }
   }
   ```
   `modelContextLimit` here (12,000) was deliberately tiny to force folding in the test; production values come from the model's real window. `autoFoldTargetTokens` must be in `[8192, 10000000]`. The recipe requires exactly one credential reference; Ollama ignores the key, so a dummy env var works **[GUESS]**.
3. **Calling convention** (Python, stdlib shown; official SDKs only need `base_url`):
   ```python
   url = f"http://127.0.0.1:{P}/bili/http://127.0.0.1:11434/v1/chat/completions"
   headers = {"content-type": "application/json", "x-acp-session": "jarvis-lifetime-openai"}
   ```
   One stable id per lifetime thread **and** per protocol; never share one id across providers.
4. **Observe** with `GET /__bili/sessions` (`blocks`, `tokensSaved`, `contextTokens`) and `GET /__bili/plugin/status?conversationId=<id>`.
5. **Fail-open on the Jarvis side [GUESS, design recommendation]:** if `/__bili/health` fails, HybridRouter should call the provider directly (uncompressed) rather than block.
6. **Keep raw-file pointers on the Jarvis side.** Put the `SecondBrain` path/ID inside the message text you send; bili's own refs (`mNNNNN`) only identify wire messages. Whether a summary preserves such a path depends on the compression prompt (`KEEP VERBATIM` rules) **[NOT TESTED]**; do not rely on it for retrieval.

What I could not show: that a real small local model copes with the injected tools, that a real local summariser produces acceptable summaries, or any quality claim (section 4.9).

---

## 4. Tested commands and real output

All run from scratch dirs; paths below are redacted (`<scratch>`, `<fakehome>`). Env used for every bili call: `USERPROFILE=HOME=<fakehome>`, `XDG_CONFIG_HOME/XDG_DATA_HOME/XDG_STATE_HOME/XDG_CACHE_HOME=<fakehome>\...`, `ACP_AUTO_UPDATE=0`, `BILI_ADVISORY_CHECK=0`, `BILI_RELEASE_NOTES_CHECK=0`.

### 4.1 Install and build

| Command | Result |
|---|---|
| `npm view billion-context@0.1.216 version license bin engines` | `0.1.216`, `MIT`, `bin = { bili: 'dist/index.js', 'bili-proxy': 'dist/index.js' }`, `engines = { node: '>=20' }` |
| `npm install billion-context@0.1.216 --no-audit --no-fund` (scratch dir) | `added 93 packages in 30s`; `.bin` has `bili`, `bili-proxy` (`.cmd`, `.ps1`) |
| `npm ci --ignore-scripts` (copy of the fork, no `.git`) | `added 621 packages in 1m` (exit 0). Plain `npm ci` (with the `prepare` script, which checks that `dist/` exists) was **not tested**. |
| `npm run build` (copy) | exit 0 in 33.7 s; ends with `dist-import-annotations: OK`, `dist-external: OK`; `node dist/index.js --version` → `0.1.216 (unknown)` |

### 4.2 CLI

```text
> bili --version
0.1.216 (6a641f378)
> bili --help            # first lines
bili 0.1.216 — billion-context proxy
Usage:
  bili [start] [options]           start the proxy (default: reads <fakehome>\.config\billion-context\billion-context.json)
  bili pi [opts --] [args]         start a proxy + launch pi against it (cert-MITM)
  ...
  bili claude [opts --] [args]     start a proxy + launch claude against it (cert-MITM)
  bili gemini [opts --] [args]     ... (GOOGLE_GEMINI_BASE_URL /bili/ rewrite)
  bili antigravity [opts --] [args] ... (CLOUD_CODE_URL /bili/ rewrite)
  bili plugin install|remove|list|update <agent>   bili mcp   bili doctor   bili sessions ls|rm|archive|restore
> bili-proxy --help      # fc /b against bili --help: "no differences encountered"
```

(Note: the help text still says "cert-MITM" for `bili claude`; the launcher reference in `docs/configuration.md` says Claude Code uses the `/bili/` base-URL form and needs no CA. Doc inconsistency inside the package.)

### 4.3 Proxy start and management endpoints (published 0.1.216, port 18790)

```text
> node dist/index.js --port 18790 --no-auto-update
[acp-config] created empty config at <fakehome>\.config\billion-context\billion-context.json — add your providers ...
[storage] unified FULL mode ENABLED ... [engine: node:sqlite/builtin]
acp-proxy v0.1.216 (pid ..., id ...) listening on http://127.0.0.1:18787      # (this line copied from the launcher-spawned proxy's log, same build)

> GET /__bili/health
{"ok":true,"upstream":"https://api.anthropic.com","version":"0.1.216","commit":"6a641f378","instanceId":"8fea463d-...","pid":15032,"startedAt":...,"blindTunnels":{"total":0,"hosts":{}},"auxProxy":null,...}
> GET /__bili/status     -> 200, "stale": false, "updatePolicy": { "source": "unknown", ... }
> GET /__bili/stats      -> 200, {"sessions":[], "blindTunnels":..., "conflicts":...}
> GET /__bili/plugin/manifest -> 200, toolNames: compress,decompress,search_context,acp_status,acp_cache,acp_read_original_image ; protocolVersion 1
> GET /__bili/sessions   -> 200
> GET /                  -> 200 {"ok":true,"upstream":"https://api.anthropic.com"}   (JSON; the HTML panel was not checked)
```

Startup needs no API key and no network except the background fetches in 5.2.

### 4.4 Wire path from Python (stdlib `urllib`) through the proxy to a loopback mock upstream

The mock (scratch, not in the repo) is a tiny Node server speaking Anthropic Messages and OpenAI chat-completions and logging what it receives. Client: `base = http://127.0.0.1:18790/bili/http://127.0.0.1:18791`.

```text
ANTHROPIC non-stream: 200 x-bili-session= jarvis-lifetime-thread body= {"id":"msg_mock_1","type":"message",...,"content":[{"type":"text","text":"MOCK-ANTHROPIC-REPLY"}],...
ANTHROPIC stream:     200 ct= text/event-stream events= ['event: message_start','event: content_block_start','event: content_block_delta','event: content_block_stop','event: message_delta','event: message_stop']
OPENAI-compat:        200 body= {"id":"chatcmpl-mock","object":"chat.completion",...,"model":"llama3.2",...
```

What the upstream actually received:

```text
/v1/messages   max_tokens=64    -> messageCount=1 toolNames=[] systemChars=0            (side request: verbatim)
/v1/messages   max_tokens=4096  -> messageCount=1 toolNames=[compress,decompress,search_context,acp_status,acp_cache,acp_read_original_image] systemChars=12278
                                   last user text: "<acp tokens=\"8\" type=\"text\" time=\"2026-11-28 16:56:07\">m00001</acp>\nhello from jarvis (main turn)"
/v1/chat/completions (no max_tokens) -> messageCount=2 toolNames=[same six]
headers forwarded: x-acp-session, x-api-key/authorization (masked by the mock), anthropic-version
```

### 4.5 Model-initiated `compress` handled by the proxy (wire mode)

The mock answered with a `tool_use: compress` block on the first call. Observed sequence for session `jarvis-main-B` (9 messages): upstream request 1 (9 messages) → mock replies `tool_use` → proxy executes the tool → upstream request 2 (11 messages, last block is the `tool_result`) → mock replies text → **client receives only** `MOCK-ANTHROPIC-REPLY`. The `tool_result` text the proxy generated:

```text
[Compression FAILED: Total compressible content too small (96 chars across 1 range(s), min 5000). Combine more messages ...
```

With larger histories (13 messages, 1,600 to 3,000-char turns; built in one request or turn by turn, with and without a 6,000-token window override) the result was instead:

```text
[Compression no-op: nothing was folded and nothing failed — Range m00001..m00004 folded nothing — it lies entirely inside the protected zone (the last 3 messages and/or the most recent user message), which always stays visible. ...
```

I did **not** reproduce a successful model-called fold with the mock (root cause not determined; likely the engine's gating needs a real conversation shape, **[GUESS]**). The tool-call interception, server-side execution and client invisibility were verified; the fold itself was verified only through the autoFold path in 4.6.

### 4.6 `externalSummary` + `autoFold` against a loopback summariser (mock)

Config as in 3.5 (summariser = mock model `mock-sum` on the same loopback mock; main model `llama3.2`; window forced to 12,000). 16 sequential turns of ~3,000-char user messages through `/bili/http://127.0.0.1:18791/v1/chat/completions` with one `x-acp-session`:

```text
main  msgs=2  ... msgs=22   (growing; tools=6 on every request)
summariser call 1  model=mock-sum msgs=2 tools=0  (20,637 chars)
summariser call 2  model=mock-sum msgs=2 tools=0  (17,589 chars)
main  msgs=17 -> 19 -> 21 -> 23          <- history shrank from 22 to 17 after the fold
summariser calls 3-4 ... main msgs=19
final: protocol=openai requests=16 blocks=4 tokensSaved=6786 contextTokens=9885 contextWindow=12000
GET /__bili/plugin/status -> blocks: b1..b4 (tier 1, active)
```

So the proxy-driven fold works, calls only the configured summariser, and hides it from the client. Note `tools=6` stayed on main requests under autoFold (tool injection is not switched off by `autoFold`). Disabling it (`compress.injectTool=false`) together with autoFold was **not tested**.

### 4.7 Dev-desk commands

```text
> bili plugin list                       (fake home)
agent     status
pi        not installed
omp       not installed
claude    not installed
codex     not installed
opencode  not installed
dsh       error: no dsh profiles found under <fakehome>\.dsh\profiles ...
kimi      not installed   hermes  not installed   zcode  not installed

> bili plugin install claude             (fake home) -> see 2.3 (settings block written; MCP registration failed: spawnSync claude ENOENT)

> bili claude --version                  (no claude on PATH)
bili: started proxy at http://127.0.0.1:18787 (MITM domains: defaults) (HTTP /bili/ rewrites: 1)
bili: proxy log: %TEMP%\bili-proxy-18787.log
bili: injecting native bili MCP tools for claude (disable with BILI_LAUNCHER_PLUGIN=0).
bili: claude native install detected — overriding its static ANTHROPIC_BASE_URL with this launcher's proxy (http://127.0.0.1:18787/bili/https://api.anthropic.com); the SessionStart hook stays dormant for this session.
'claude' is not recognized as an internal or external command, operable program or batch file.
```

`gemini`, `agy` and `ollama` are also not on PATH in the research shell: **`bili gemini`, `bili antigravity` and real Ollama traffic were not run.**

### 4.8 `bili mcp` (stdio MCP server)

Driven with a small Node script sending `initialize` and `tools/list` over stdin, with `BILI_MCP_PROXY=http://127.0.0.1:18790`:

```text
proxy NOT running:  id 2 ERROR {"code":-32003,"message":"bili proxy unreachable at http://127.0.0.1:18790 (fetch failed) — start bili or set BILI_MCP_PROXY"}
proxy running:      id 2 tools=compress,decompress,search_context,acp_status,acp_cache,acp_read_original_image
```

So the only stdio interface is an MCP face over the same HTTP proxy; it is for agent hosts, not a substitute for the model-traffic HTTP path.

### 4.9 Failures, surprises, and what was not tested

| # | Observation | Why / status |
|---|---|---|
| F1 | `bili plugin install claude`: `MCP registration failed (spawnSync claude ENOENT)` | `claude` not on the research shell's PATH. Settings block was still written (to the fake home). |
| F2 | `bili claude` with a missing client left the launcher-spawned proxy **running** (still listening on 18787 after the command returned) and wrote a log into `%TEMP%` | Observed once on Windows with a missing client binary; docs say the proxy is stopped on client exit. I killed it manually and deleted the log. Cause not investigated. Supervise any launcher-started proxy. |
| F3 | `import "billion-context/client"` in Node: `window is not defined` | Browser bundle (expected). |
| F4 | Successful model-called `compress` not reproduced with the mock (4.5) | See 4.5. |
| F5 | One `x-acp-session` reused across Anthropic and OpenAI wires collapsed into one session record | See 3.3(4). |
| F6 | Disabling auto-update and advisory/release-notes polls did **not** stop the `models.dev` catalog download or the remote-notices fetch (both cache files appeared) | See 5.2. No off-switch found in `docs/configuration.md` or `src/` for those two (only URL overrides such as `BILI_ANNOUNCEMENTS_URL`). |
| N1 | **Not tested:** any real model (Anthropic, OpenAI, Ollama, Gemini), real Claude Code, Gemini CLI, Antigravity (`agy`), cert-MITM mode, Docker image, `bili doctor`, the HTML web panel, the Claude Code marketplace plugin, `bili plugin remove claude`, Windows behaviour of `bili claude` with a present client, latency overhead, and every compression-ratio / cache-hit / benchmark claim in the README and `paper/` (author figures only: "5x fewer tokens", "96-99% cache hit", LongMemEval/ContextBench results). |

---

## 5. Licence, provenance and risks

### 5.1 Licence (LICENSE files opened)

- `LICENSE` (root, also `package.json "license": "MIT"`): MIT text, Copyright (c) 2026 ranxianglei, **plus an "Additional Term — Attribution on Product Surfaces"**: any product or service whose end users can see or interact with it, that uses the software (including `acp-kernel`), must show attribution stating it uses billion-context (and acp-kernel where applicable) with links to `https://github.com/ranxianglei/billion-context` (and `.../acp-kernel`) on the home page, documentation, or an About/Credits page. For purely server-side or embedded use with no user-facing surface, **carrying the notice in shipped documentation satisfies it**. The README repeats this ("one term on top of MIT").
- `kernel/LICENSE` (acp-kernel): MIT with the same additional term.
- GitHub shows `NOASSERTION` for this reason (consistent with plan 06/11 notes).
- **Action for R19:** add `billion-context` and `acp-kernel` to `CREDITS.md` and `licences.json` as "MIT + attribution term", with the two links above, before any shipped build or public page that involves it. Whether the public 3D world counts as "a product users interact with that uses the software" depends on whether bili is part of the delivered product; as a dev tool and server-side sidecar it is not user-facing, so a documentation credit is the conservative reading. **[GUESS: legal interpretation is the owner's call.]**

### 5.2 Operational and supply-chain risks

1. **It sees everything.** Every prompt, tool result and (in headers) credentials transit the proxy; conversation text is stored in plaintext SQLite (3.4). Single-author npm package, 49 MB bundled `dist/`, very high churn (PR numbers in the 7,800s; `0.1.216` → `0.1.217` the same day; `CHANGELOG.md` is 318 KB).
2. **Self-update and advisories** can replace the running code from npm (and force-install an older "target") unless disabled (2.1). `bili pin` / `ACP_AUTO_UPDATE=0` / exact version pin mitigate.
3. **Outbound calls that are not your model:** `https://models.dev/catalog.json` (cached, 1.45 MB), `raw.githubusercontent.com/ranxianglei/billion-context/master/announcements/remote.json` and `.../auto-update-policy.json`, `registry.npmjs.org` (update, advisory, release notes), and a GitHub-sourced blog feed for the web panel (README). No conversation content is documented to go there; I did not packet-capture it. Could not find a switch to disable the models.dev and announcements fetches. **[GUESS]** firewall them or set `BILI_ANNOUNCEMENTS_URL` to a local empty document (untested).
4. **Locally generated MITM root CA** (private key on disk). Only matters if a client is configured to trust it (launchers for cert-MITM clients). The recommended `/bili/` routes for Claude, Gemini and Jarvis do not need it; the files were created anyway at first start.
5. **Prompt overhead and behaviour change:** ~12 KB system prompt + 6 tool schemas on every main turn (4.4); the model is asked to write summaries (or an external model does); folded content is replaced in the wire history (recoverable via `decompress`, per docs). Behaviour on a real model is unmeasured here.
6. **Claude Code side effects:** custom base URL disables Remote Control and similar account-bound features (README #4693). **[GUESS]** Anthropic terms for routing a subscription session through a local proxy are unreviewed; keep it owner-machine only (R22).
7. **Status:** the README's own `## Status` section says "Early ... Real-model integration testing is the next milestone. Expect rough edges." That conflicts with the `paper/` claims of a 4.5-month, 174,327-call production study. Treat quality claims as author-reported.
8. **AGPL provenance note:** `kernel/PROVENANCE.md` states the donor code (`opencode-acp`) was derived from an AGPL project (DCP) and that AGPL-derived files were "reimplemented in fresh expression" in `acp-kernel`. I did not audit this. Running the published package as a separate local process does not distribute it; if we ever vendor or redistribute the code, the owner should read `kernel/PROVENANCE.md` first.
9. **R18:** the summariser and any provider behind bili are still paid-API risks; keep them behind `HybridRouter` with the spend cap.

### 5.3 Corrections to our plan documents

- `docs/plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md` §3, `docs/plans/09-...`, `README.md`, `00-MASTER-ARCHITECTURE.md`, brief `SDT-RES-002`: they say `vendor/billion-context/`. In this checkout the vendored copy does **not** exist (`vendor/` is absent); the clone lives at git-ignored `example_code/core/billion-context` (see `docs/EXAMPLE_CODE.md`). Production use should install the pinned npm package (or vendor deliberately via `SDT-OPS-002`), not run from `example_code/`.
- Plan 04 §3 "over local HTTP/stdio": **HTTP only** for model traffic; stdio exists only for `bili mcp`.
- Plan 04 §3 "preserving `MESSAGE-IDENTITY` pointers back to raw `SecondBrain` Markdown files": bili's `MESSAGE-IDENTITY` (`docs/message-identity.md`) is a content-hash join key (`wire bytes --sha256--> h_<sha16> --byRaw join--> mNNNNN ref`) used to re-pin its ledger onto the message array each turn. It does not reference files.
- Plan 04 §3 "compress rolling episodic conversation blocks": supported only when Jarvis's LLM calls are plain model-API HTTP calls routed through the proxy; CLI-bridged calls need the `ANTHROPIC_BASE_URL` pattern in 3.5.

---

## 6. Verification

**Reproduce the key facts** (PowerShell, scratch dir, fake home as in section 4; stop the proxy afterwards):

```powershell
npm install billion-context@0.1.216 --no-audit --no-fund
$env:ACP_AUTO_UPDATE='0'; $env:BILI_ADVISORY_CHECK='0'; $env:BILI_RELEASE_NOTES_CHECK='0'
.\node_modules\.bin\bili.cmd --version                      # 0.1.216 (6a641f378)
node .\node_modules\billion-context\dist\index.js --port 18790 --no-auto-update   # background
curl.exe -s http://127.0.0.1:18790/__bili/health            # {"ok":true,...,"version":"0.1.216",...}
curl.exe -s http://127.0.0.1:18790/__bili/plugin/manifest   # toolNames: compress,decompress,search_context,acp_status,acp_cache,acp_read_original_image
```

| Claim | Evidence class |
|---|---|
| Package metadata, exports mapping, licence text, additional attribution term | Read from `package.json`, `LICENSE`, `kernel/LICENSE`; `npm view` |
| `bili` ≡ `bili-proxy`; `--version`, `--help` | Run (byte-identical help output) |
| Install, `npm ci --ignore-scripts`, `npm run build`, source build runs | Run (exit codes and timings in 4.1) |
| Export import behaviour (`./client` fails, others load) | Run |
| Proxy starts keyless; health/status/stats/sessions/manifest endpoints | Run |
| `/bili/<url>` routing, header forwarding, streaming, session header, side-request bypass at `max_tokens <= 200`, tool and system-prompt injection, compress-tool interception, autoFold with a local summariser, `tokensSaved` | Run against a loopback **mock** upstream; behaviour on real models not observed |
| `bili mcp` stdio behaviour | Run |
| `bili plugin install claude` writes a user-global settings block | Run in a fake home; real `~/.claude/settings.json` timestamp unchanged |
| Plaintext conversation storage, CA key, cache files | Run + file inspection in the fake home |
| Outbound non-model URLs | Read from `src/*.ts`; the two cache files proved models.dev and notices fetches happened; no packet capture |
| `bili claude` / `gemini` / `antigravity` end-to-end, subscription (OAuth) behaviour, real Ollama, quality and savings claims | **NOT verified** (tools absent or no real model); labelled where mentioned |
| Plan-doc mismatches (5.3) | Compared against `docs/plans/*`, `README.md`, `docs/EXAMPLE_CODE.md` in this checkout |

**Cleanup verified:** all experiment processes stopped (no listeners on 8787/18787/18790/18791), the stray `%TEMP%\bili-proxy-18787.log` removed, real `~/.claude`, `~/.config/billion-context`, `~/.local/*/billion-context` untouched, `example_code/core/billion-context` `git status` clean.

**Suggested follow-up tasks (not done here):** (1) real-session smoke test of `bili claude` on the owner machine (subscription login, `GET /__bili/sessions`); (2) same for `bili antigravity`; (3) real Ollama + autoFold run with the intended summariser model and a quality check against raw SecondBrain content; (4) decide global vs per-desk routing; (5) add the attribution entry to `CREDITS.md` / `licences.json`.
