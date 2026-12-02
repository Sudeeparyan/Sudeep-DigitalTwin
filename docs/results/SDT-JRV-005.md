# Result — `SDT-JRV-005`: Push-to-Talk Voice WebSocket, 5-Viseme Lip-Sync & Audio-Description Mode (`F-15`, `Q14`)

- **Task ID:** `SDT-JRV-005`
- **Branch:** `task/SDT-JRV-005-r2`
- **Date:** `2026-12-02`
- **Status:** Complete (all backend, frontend, UI quality, and privacy checks passing)

---

## 1. Deliverables Implemented

### Backend (`services/jarvis-core/app/ws/`)
- `services/jarvis-core/app/ws/visemes.py`: Pure Python text/phoneme-to-5-viseme timeline generator (`aa`, `ee`, `ih`, `oh`, `ou` + `sil`) with monotonic timestamps, coarticulated `[0..1]` amplitudes matching `apps/world/src/world/protagonist/expressions.ts`, streaming `chunk_visemes`, and `sample_viseme_weights`.
- `services/jarvis-core/app/ws/voice.py`: Voice policy & rate-limiter enforcing:
  - **Q14 Owner-Only Voice Cloning:** Public/visitor connections are hard-blocked from owner voice-clone profiles and resolve to neutral synthetic TTS (`synthetic_preset`) or `captions_only`, always displaying `Public Synthetic Voice (Owner Clone Locked)`. Authenticated loopback owner sessions require explicit `JARVIS_VOICE_CLONE_ENABLED=true` opt-in.
  - **Public Token-Bucket Rate Limiter:** Enforces `10` requests/min per public client, returning explicit `rate_limited` frames with `remaining: 0` and `retry_after_s > 0`.
  - **Audio-Description Mode (`F-15`):** `describe_spatial_scene(...)` emits concise zone narrations with 5-viseme timelines and strict visitor redaction for `privacy-vault`.
  - **Streaming Reply Generator:** Integrates `HybridRouter` / scoped memory when live and falls back deterministically to offline local replies.
- `services/jarvis-core/app/ws/routes.py`: FastAPI `register(app)` (auto-discovered by `services/jarvis-core/app/core/launcher.py`) exposing `WS /v1/jarvis/ws` and `GET /v1/jarvis/ws/health`.
- `services/jarvis-core/app/ws/__init__.py`: Package exports.

### Frontend (`apps/world/src/hud/`)
- `apps/world/src/hud/voice/model.ts`: Pure TypeScript module (`AGENTS.md` R13) implementing the 5-viseme frame interpolator (`interpolateVisemeWeights`, `toVrmExpressionTarget`), Push-to-Talk state machine + reducer, live captions buffer, `F-15` Audio-Description toggle & offline zone narrator, Q14 voice policy resolver, and WebSocket client with deterministic offline fixture fallback (including 10 req/min public rate limiting).
- `apps/world/src/hud/JarvisSpatialHud.tsx`: Accessible controlled drawer (`open`, `onOpenChange`, `variant?: "drawer" | "embedded"`, `showLauncher?: boolean`) with `>= 48px` Push-to-Talk button, text fallback form, `aria-live="polite"` live captions banner, `F-15` Audio-Description switch + `Describe Scene` button, 5-viseme SVG lip-sync meter bar, and explicit `Public Synthetic Voice (Owner Clone Locked)` badge in visitor mode.
- `apps/world/src/hud/jarvis-spatial-hud.css`: Deep Space Slate & Telemetry Cyan tokens, all interactive targets `>= 44px` (`>= 48px` for PTT & launcher), WCAG 2.1 AA contrast `>= 4.5:1`, and `@media (prefers-reduced-motion: reduce)` fallbacks.

### Tests
- `services/jarvis-core/tests/test_ws_voice.py`: 7 pytest tests covering 5-viseme generation, Q14 voice policy, token bucket, `/v1/jarvis/ws/health`, end-to-end WebSocket streaming (`token` + `viseme` + `caption` + `emotion` + `done`), PTT binary audio offline fallback, 10 req/min rate-limit enforcement, visitor clone denial, and `F-15` audio-description.
- `apps/world/tests/voice-hud.test.ts`: 7 Vitest tests covering 5-viseme interpolation & `stepExpressions` VRM lip-sync integration, PTT state machine, `F-15` Audio-Description toggle, Q14 visitor synthetic-only policy enforcement, offline + mock WebSocket client, SSR rendering, and static anti-slop quality verification.

---

## 2. Verification Commands & Real Outputs

### 1. Backend Pytest (`services/jarvis-core/tests/test_ws_voice.py`)
```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
uv run python -m pytest services/jarvis-core/tests/test_ws_voice.py -v
```
```text
collecting ... collected 7 items

services/jarvis-core/tests/test_ws_voice.py::test_viseme_timeline_monotonic_and_vrm_bounded PASSED [ 14%]
services/jarvis-core/tests/test_ws_voice.py::test_q14_voice_policy_and_token_bucket_unit PASSED [ 28%]
services/jarvis-core/tests/test_ws_voice.py::test_ws_health_and_end_to_end_streaming_frames PASSED [ 42%]
services/jarvis-core/tests/test_ws_voice.py::test_ws_ptt_binary_audio_flow_offline_fallback PASSED [ 57%]
services/jarvis-core/tests/test_ws_voice.py::test_ws_public_rate_limit_enforced_after_10_requests PASSED [ 71%]
services/jarvis-core/tests/test_ws_voice.py::test_ws_visitor_voice_clone_denied_q14_and_owner_gate PASSED [ 85%]
services/jarvis-core/tests/test_ws_voice.py::test_ws_audio_description_mode_f15_and_privacy_boundary PASSED [100%]

======================= 7 passed, 20 warnings in 6.85s ========================
```

### 2. Frontend Vitest (`apps/world/tests/voice-hud.test.ts`)
```powershell
Push-Location apps/world
npx.cmd vitest run tests/voice-hud.test.ts
Pop-Location
```
```text
 ✓ tests/voice-hud.test.ts (7 tests) 75ms

 Test Files  1 passed (1)
      Tests  7 passed (7)
   Duration  729ms (transform 129ms, setup 0ms, collect 195ms, tests 75ms, environment 0ms, prepare 144ms)
```

### 3. TypeScript Check & Production Build (`@sdt/world`)
```powershell
npm.cmd run -w @sdt/world check
npm.cmd run -w @sdt/world build
```
```text
> @sdt/world@0.1.0 check
> tsc -p tsconfig.json --noEmit

> @sdt/world@0.1.0 build
> vite build
✓ 152 modules transformed.
✓ built in 6.77s
```

### 4. UI Quality Gate (`--static-only`)
```powershell
node apps/world/scripts/ui-quality.mjs --static-only
```
```text
== Phase 1: Design Token WCAG 2.1 AA Contrast ==
  PASS 19 semantic palette pairs checked (0 failure(s))
== Phase 2: Static Anti-Slop Scan ==
  PASS 35 file(s) scanned across apps/world/src/hud, apps/world/src/portfolio2d, apps/world/src/hub -> 0 error(s), 9 tracked baseline waiver(s)
UI QUALITY GATE: PASS
```

### 5. Privacy Scan (`apps/world/dist` & Touched Source Files)
```powershell
node scripts/privacy-scan.mjs
node scripts/privacy-scan.mjs services/jarvis-core/app/ws services/jarvis-core/tests/test_ws_voice.py apps/world/src/hud/voice apps/world/src/hud/JarvisSpatialHud.tsx apps/world/src/hud/jarvis-spatial-hud.css apps/world/tests/voice-hud.test.ts
```
```text
privacy-scan: PASS, 77 file(s) scanned in apps/world/dist, 0 findings, 0 allowlisted.
privacy-scan: PASS, 9 file(s) scanned in services/jarvis-core/app/ws, services/jarvis-core/tests/test_ws_voice.py, apps/world/src/hud/voice, apps/world/src/hud/JarvisSpatialHud.tsx, apps/world/src/hud/jarvis-spatial-hud.css, apps/world/tests/voice-hud.test.ts, 0 findings, 0 allowlisted.
```
