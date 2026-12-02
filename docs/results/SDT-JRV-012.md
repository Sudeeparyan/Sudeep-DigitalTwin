# Result — `SDT-JRV-012`: Reel-Scout + Studio-Cam Video Agents, Hook Library & Self-Watch Loop

- **Task ID:** `SDT-JRV-012`
- **Branch:** `task/SDT-JRV-012`
- **Design Reference:** `docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md` (§6–7), `AGENTS.md` R13/R16/R18/R20/R23/R25

## Deliverables Implemented

1. **Reel-Scout (`services/jarvis-core/app/agents/reel_scout/`)**
   - `services/jarvis-core/app/agents/reel_scout/hooks.py`: `HookLibrary` SQLite store + owner-only JSON export validating every record against the generated `HookPattern` Pydantic contract (`packages/world-data/generated/py/hook_pattern.py`, R20). Stores structural hook patterns, pacing notes, visual beats, and source tags (owner-private by default via `HookLibraryOwnerOnlyError`), while `public_stats()` and `recommend_for_studio()` return sanitized aggregate counts and pacing bands only.
   - `services/jarvis-core/app/agents/reel_scout/job.py`: `ReelScoutJob` implementing the 01:00 `Europe/Dublin` nightly skim schedule with injected clock + offline `CaptionProvider`, FIFO queue processing from `app/video/service.py`, SSRF/private-URL defense (`BlockedUrlError`), daily video/token budget enforcement that defers excess queued items cleanly, local-first watch-note extraction (`allow_cloud_whisper=False`, R25), `HookLibrary` updates, and owner-only morning briefing digests.
   - `services/jarvis-core/app/agents/reel_scout/__init__.py`
2. **Studio-Cam (`services/jarvis-core/app/agents/studio/`)**
   - `services/jarvis-core/app/agents/studio/self_watch.py`: `SelfWatchReviewer` inspecting generated clip metadata, keyframe health, hook latency (`<= 2.0 s`), caption readability (`>= 0.3 s/word`), duration/frame-count checks, WebP poster cap (`<= 120 KiB`), licence credits (Gate 4), and non-relaxable privacy gates (Gates 1–2) with strictly bounded retries (`MAX_SELF_WATCH_RETRIES = 2`).
   - `services/jarvis-core/app/agents/studio/job.py`: `StudioCamJob` release-triggered Brag Studio pipeline enforcing R25 repo eligibility (`RepoEligibilityError` hard-rejects private repos, forks, and non-owner repos), daily video/token budgets (`StudioBudgetExceededError`), `HookLibrary` blueprint consultation, dry-run render + bounded self-watch review, `ApprovalTray` pending item creation, and a hard publish gate (`PublishApprovalError`) requiring explicit owner approval in the tray before validating `TrailerManifest` (R20) and writing an immutable publish audit record.
   - `services/jarvis-core/app/agents/studio/routes.py`: FastAPI `register(app)` / `register_video_agent_routes(app)` mounting owner-only `/v1/jarvis/reel-scout/*` and `/v1/jarvis/studio/*` endpoints plus public-safe aggregate `GET /v1/jarvis/reel-scout/hooks/stats` without modifying `services/jarvis-core/app/agents/routes.py`.
   - `services/jarvis-core/app/agents/studio/__init__.py`
3. **Offline Verification Suite (`services/jarvis-core/tests/test_reel_studio_agents.py`)**
   - 12 offline tests covering the 01:00 nightly skim before morning briefing, SSRF/private URL blocking, daily video & token budget caps, Studio-Cam release flow, self-watch bounded retries (`<= 2`), hard rejection of private/forked/non-owner repos, `PublishApprovalError` pre-approval blocking, post-approval dry-run publish + `TrailerManifest` validation + audit record, and FastAPI owner-auth routes.

## Verification Commands & Real Outputs

### 1. Reel-Scout & Studio-Cam Pytest Suite

Command:

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"; uv run python -m pytest services/jarvis-core/tests/test_reel_studio_agents.py -v
```

Output (12 passed in 40.16s):

```text
collecting ... collected 12 items

services/jarvis-core/tests/test_reel_studio_agents.py::test_reel_scout_nightly_skim_creates_private_note_and_hook_before_briefing PASSED [  8%]
services/jarvis-core/tests/test_reel_studio_agents.py::test_reel_scout_blocks_ssrf_and_private_urls PASSED [ 16%]
services/jarvis-core/tests/test_reel_studio_agents.py::test_reel_scout_budget_cap_halts_excess_nightly_items_cleanly PASSED [ 25%]
services/jarvis-core/tests/test_reel_studio_agents.py::test_reel_scout_token_budget_cap_halts_excess PASSED [ 33%]
services/jarvis-core/tests/test_reel_studio_agents.py::test_studio_cam_public_non_fork_release_creates_approval_tray_item PASSED [ 41%]
services/jarvis-core/tests/test_reel_studio_agents.py::test_self_watch_retries_and_hard_bounds_at_two PASSED [ 50%]
services/jarvis-core/tests/test_reel_studio_agents.py::test_studio_cam_daily_video_budget_enforced PASSED [ 58%]
services/jarvis-core/tests/test_reel_studio_agents.py::test_studio_cam_rejects_private_forked_and_non_owner_repos[bad_event0-not public] PASSED [ 66%]
services/jarvis-core/tests/test_reel_studio_agents.py::test_studio_cam_rejects_private_forked_and_non_owner_repos[bad_event1-fork] PASSED [ 75%]
services/jarvis-core/tests/test_reel_studio_agents.py::test_studio_cam_rejects_private_forked_and_non_owner_repos[bad_event2-not owner-authored] PASSED [ 83%]
services/jarvis-core/tests/test_reel_studio_agents.py::test_studio_cam_publish_blocked_until_owner_approval_then_succeeds_with_audit PASSED [ 91%]
services/jarvis-core/tests/test_reel_studio_agents.py::test_http_routes_owner_auth_and_end_to_end_reel_scout_to_studio_publish PASSED [100%]

======================= 12 passed, 4 warnings in 40.16s =======================
```

### 2. Combined Video Privacy & Operator Agents Regression

Command:

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"; uv run python -m pytest services/jarvis-core/tests/test_reel_studio_agents.py services/jarvis-core/tests/test_video_privacy.py services/jarvis-core/tests/test_operator_agents.py -q
```

Output:

```text
75 passed, 20 warnings in 49.43s
```

### 3. Privacy Scan (`scripts/privacy-scan.mjs`)

Commands:

```powershell
node scripts/privacy-scan.mjs
node scripts/privacy-scan.mjs services/jarvis-core/app/agents/reel_scout services/jarvis-core/app/agents/studio services/jarvis-core/tests/test_reel_studio_agents.py docs/results/SDT-JRV-012.md
```

Outputs:

```text
privacy-scan: nothing to scan, apps/world/dist/ does not exist yet (no build). Config loaded: 24 canary needles, 5 allowlist entries.
privacy-scan: PASS, 9 file(s) scanned in services/jarvis-core/app/agents/reel_scout, services/jarvis-core/app/agents/studio, services/jarvis-core/tests/test_reel_studio_agents.py, docs/results/SDT-JRV-012.md, 0 findings, 0 allowlisted.
```
