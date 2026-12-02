# Result — `SDT-QA-007`: Video Memory & Brag Studio Privacy/Safety QA Regression Suite (R16, R21, R25)

- **Task ID:** `SDT-QA-007` · **Agent:** `sonnet` · **Date:** 2026-12-02 · **Branch:** `lane/sonnet/SDT-QA-007`
- **Brief:** [SDT-QA-007](../plans/briefs/SDT-QA-007.md) · **Design:** [14-VIDEO-MEMORY-AND-BRAG-STUDIO.md](../plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) · **Rules:** `AGENTS.md` R16, R19, R21, R25

## Summary of Deliverables

| Path | Summary |
|---|---|
| `services/jarvis-core/tests/test_video_privacy.py` | 51-case Video Memory privacy & safety regression suite verifying owner-only WatchNote isolation across all `/v1/jarvis/video/*` HTTP routes (`401`/`403`, zero title/transcript/note leaks in visitor recall & SQLite `public_index`), local-first transcription blocking cloud Whisper without explicit per-video owner opt-in + budget cap, SSRF / `file://` / embedded-credential URL rejection across 41 attack vectors, and `scripts/privacy-scan.mjs` verification of sanitized summaries. |
| `tools/brag-studio/tests/test_brag_safety_matrix.py` | 71-case Brag Studio safety matrix across all 4 gates (`authorship_gate`, `privacy_gate`, `fact_gate`, `self_watch_gate`), `publish.py`, and `cli.py`: refuses forks (`OpenJarvis`, `billion-context`, all 135 catalog forks), all 14 anonymized `peer-collab-*` repos, private/private-shell and non-owner repos; catches 21 planted secret/email/phone/local-path/vault-path/canary leaks; catches 20 fabricated metric & disallowed-licence cases vs `packages/world-data/repos/repos.json`; rejects black/white/corrupt/empty/out-of-range-duration/tiny MP4s and oversized (`> 120 KiB`) WebP posters; enforces dual owner approval (`--owner-approved` + report `owner_approved: true`) plus live 4-gate re-verification before publish; and runs a static + AST audit proving zero global plugin installs or user-settings hook mutations in `tools/brag-studio/` (R25). |
| `services/jarvis-core/app/video/service.py` | QA-discovered security hardening: added `validate_video_url()` enforcing strict `http(s)` scheme allowlist, rejecting embedded credentials (`user:pass@host`), blocking localhost/internal/metadata hostnames, and blocking loopback/RFC-1918/link-local/CGNAT/IPv6-mapped/obfuscated IPv4 SSRF targets in `is_url()`, `VideoQueue.enqueue()`, and `VideoMemoryService.watch()`. |
| `docs/results/SDT-QA-007.md` | This verification record. |

## Verification (Real Command Outputs)

### 1. New Video Privacy & Brag Safety Matrix Suites (`122/122` passed)

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONPATH = "$PWD;$PWD\services\jarvis-core;$PWD\vendor\OpenJarvis\src"
python -m pytest services/jarvis-core/tests/test_video_privacy.py tools/brag-studio/tests/test_brag_safety_matrix.py -q
```

Result:
```text
122 passed, 12 warnings in 60.55s (0:01:00)
```

Breakdown:
- `services/jarvis-core/tests/test_video_privacy.py`: **51 passed** (HTTP `401`/`403` + `public_index` zero-byte canary isolation, direct `VISITOR` service refusal, R25 local-first & per-video cloud Whisper gate, 41-vector SSRF/`file://`/credential URL sanitization matrix + HTTP `422` checks + 4 valid URL positive controls, `privacy-scan.mjs` clean + negative-control checks).
- `tools/brag-studio/tests/test_brag_safety_matrix.py`: **71 passed** (5 named fork checks + full 232-repo catalog invariant covering all 135 forks, all 14 `peer-collab-*` repos, and all 12 flagships + 14 private/non-owner/anonymous variants + 3 render pre-check refusals; 21 planted secret/PII/path/canary checks + 2 fail-closed checks; 3 grounded flagship checks + 20 fabricated metric/licence checks; Gate 4 black/white/corrupt/empty/duration/dimension/poster-cap matrix; `publish.py` + `cli.py` 12-case dual-approval & live-tamper refusal matrix; R25 static + AST audit).

### 2. Existing Video Memory & Brag Studio Regression Suites (`24/24` passed)

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONPATH = "$PWD;$PWD\services\jarvis-core;$PWD\vendor\OpenJarvis\src"
python -m pytest services/jarvis-core/tests/test_video_memory.py tools/brag-studio/tests/test_brag_studio.py -q
```

Result:
```text
24 passed, 8 warnings in 37.30s
```

### 3. Privacy Scan (`scripts/privacy-scan.mjs`)

```powershell
node scripts/privacy-scan.mjs services/jarvis-core/tests/test_video_privacy.py tools/brag-studio/tests/test_brag_safety_matrix.py docs/results/SDT-QA-007.md
```

Result:
```text
privacy-scan: PASS, 3 file(s) scanned in services/jarvis-core/tests/test_video_privacy.py, tools/brag-studio/tests/test_brag_safety_matrix.py, docs/results/SDT-QA-007.md, 0 findings, 0 allowlisted.
```

## QA Findings & Follow-up Notes

- **Fixed in this task:** `services/jarvis-core/app/video/service.py` previously checked only `http`/`https` + non-empty `netloc`, allowing SSRF URLs (`localhost`, `127.0.0.1`, RFC 1918 LAN IPs, `169.254.169.254`, IPv6 loopback/ULA/mapped IPs, obfuscated IPv4) and embedded credentials (`user:pass@host`) into `video_queue.sqlite3` and `media_fetcher`. Added `validate_video_url()` so both service and HTTP `/capture` + `/watch` reject all 41 tested attack vectors (`ValueError` / HTTP `422`) without breaking local file paths or public YouTube/Vimeo URLs.
- **Follow-up observation (outside `touches`):** `scripts/privacy-scan.mjs` currently omits `.srt` and `.vtt` from `TEXT_EXT`, so subtitle files are scanned with `COMMON_RULES` (keys, PEM headers, local/vault paths, canaries) but not `TEXT_RULES` (emails/phones). Adding `.srt` and `.vtt` to `TEXT_EXT` in a future `SDT-QA-*` pass will extend email/phone scanning to raw caption files as well.

*(Backend/CLI QA test suite only; no UI/3D changes, so Playwright viewport screenshots do not apply.)*
