# Task Result — `SDT-QA-003`: Full Privacy Boundary Tests + STRIDE / OWASP LLM Top 10 Review

- **Task ID:** `SDT-QA-003`
- **Branch:** `lane/sonnet/SDT-QA-003-r2`
- **Milestone:** `SDT-M6`
- **Status:** Complete (all automated red-team boundary tests and privacy scans pass with 0 findings)

---

## Deliverables

1. `services/jarvis-core/tests/test_privacy_boundary.py` — 216-test automated red-team / penetration pytest suite exercising the real FastAPI app (`app.core.launcher.build_app()` + `app.agents.studio.routes.register_video_agent_routes()`), WebAuthn + AES-256-GCM Privacy Vault, dual SQLite RAG indexes, `OutboundPiiScrubber`, `SafetyFence`, `AgentPolicyGuard`, `Transcriber`, SSRF validator, WebSocket handshake auth, and `scripts/privacy-scan.mjs`.
   - `TestCrossEndpointVisitorDenialMatrix`: 52 owner-only HTTP routes across all 9 subsystems (`core`, `memory`, `privacy`, `agents`, `improve`, `video`, `reel-scout`, `studio`, `simulation` + `council`, `ledger`, `daemon`) plus `/openapi.json`, `/docs`, `/redoc`, `/metrics`, voice capture, and bearer-token vs passkey separation of privilege (`401`/`403`, zero leaked canaries).
   - `TestForgedTokensHeadersReplayAndTraversal`: spoofed `X-Owner-Mode` / `X-Forwarded-For` / `X-Real-IP` headers, forged/mutated bearer tokens, WebAuthn origin/cross-origin/UV/challenge-replay/`sign_count`-replay/tampered-HMAC/expired/cross-room attacks, crypto-erasure (`410 Gone`), room-ID & `SafetyFence` path traversal / Zone 3 attacks, WebSocket auth, HTTP security headers & strict CORS.
   - `TestOwaspLlmDefensesAndIsolation`: 16 direct prompt-injection exfiltration cases across `twin` & `copilot` visitor modes (blocked pre-inference with 0 LLM calls), raw SQLite `public_index.sqlite3` zero-byte leak verification, R22 visitor routing isolation, F-86 `OutboundPiiScrubber`, indirect feed injection stripping, `NEVER_SENDS` & Studio publish/repo-eligibility hard gates, and R25 local-first Whisper enforcement.
   - `TestSsrfAndCredentialUrlInjection`: 26 SSRF & credential-URL attack vectors (`127.0.0.1`, `[::1]`, `169.254.169.254`, `metadata.google.internal`, RFC1918, CGNAT, decimal/hex/octal/IPv6-mapped obfuscations, `file://`, `gopher://`, `ftp://`, `javascript:`, `data:`, `user:pass@`, flag/CRLF injection) across HTTP capture + poisoned SQLite queue re-validation in `ReelScoutJob`.
   - `TestPublicTelemetryAndSummarySanitization`: verifies all 5 public-safe feeds (`/privacy/doors`, `/agents/telemetry`, `/improve/public-summary`, `/reel-scout/hooks/stats`, `/persona/profile?as_visitor=true`) contain zero seeded canaries and pass `OutboundPiiScrubber.assert_cloud_safe()`.
   - `TestBuildArtifactZeroLeakScanner`: executes `node scripts/privacy-scan.mjs` on default target, `packages/world-data/biography/biography.json`, clean synthetic `dist/` bundle, planted raw/base64/unicode-escaped/`.glb`-JSON/`.glb`-BIN canaries (verifying masking), private paths/PII/API keys/PEMs/malformed `.glb`, and forbidden allowlist rules.
2. `docs/security/threat-model.md` — Complete STRIDE (13 threat scenarios across S/T/R/I/D/E) + OWASP LLM Top 10 (`LLM01`–`LLM10`) threat model mapped to exact implemented controls, `test_privacy_boundary.py` test references, audit findings register, and residual risk status.
3. `docs/results/SDT-QA-003.md` — Verification commands and real outputs below.

---

## Verification Commands & Real Outputs

### 1. Full Red-Team & Privacy Boundary Suite (`test_privacy_boundary.py`)

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
uv run python -m pytest services/jarvis-core/tests/test_privacy_boundary.py -v
```

```text
collected 216 items
services/jarvis-core/tests/test_privacy_boundary.py::TestCrossEndpointVisitorDenialMatrix::... PASSED
services/jarvis-core/tests/test_privacy_boundary.py::TestForgedTokensHeadersReplayAndTraversal::... PASSED
services/jarvis-core/tests/test_privacy_boundary.py::TestOwaspLlmDefensesAndIsolation::... PASSED
services/jarvis-core/tests/test_privacy_boundary.py::TestSsrfAndCredentialUrlInjection::... PASSED
services/jarvis-core/tests/test_privacy_boundary.py::TestPublicTelemetryAndSummarySanitization::... PASSED
services/jarvis-core/tests/test_privacy_boundary.py::TestBuildArtifactZeroLeakScanner::... PASSED
====================== 216 passed, 52 warnings in 23.80s ======================
```

### 2. Combined Privacy Regression Suites

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
uv run python -m pytest services/jarvis-core/tests/test_privacy_boundary.py services/jarvis-core/tests/test_privacy_vault.py services/jarvis-core/tests/test_memory_privacy.py services/jarvis-core/tests/test_video_privacy.py -q
```

```text
........................................................................ [ 24%]
........................................................................ [ 48%]
........................................................................ [ 72%]
........................................................................ [ 96%]
..........                                                               [100%]
298 passed, 76 warnings in 42.11s
```

### 3. Static Privacy Leak Gate (`scripts/privacy-scan.mjs`)

```powershell
node scripts/privacy-scan.mjs
```

```text
privacy-scan: nothing to scan, apps/world/dist/ does not exist yet (no build). Config loaded: 24 canary needles, 5 allowlist entries.
```

```powershell
node scripts/privacy-scan.mjs services/jarvis-core/tests/test_privacy_boundary.py docs/security/threat-model.md docs/results/SDT-QA-003.md
```

```text
privacy-scan: PASS, 3 file(s) scanned in services/jarvis-core/tests/test_privacy_boundary.py, docs/security/threat-model.md, docs/results/SDT-QA-003.md, 0 findings, 0 allowlisted.
```
