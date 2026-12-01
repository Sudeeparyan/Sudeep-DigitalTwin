# SDT-GEN-004 Result — Brag Studio Launch-Video Pipeline

- **Task ID:** `SDT-GEN-004`
- **Branch:** `lane/gemini/SDT-GEN-004`
- **Design / Rules:** [14-VIDEO-MEMORY-AND-BRAG-STUDIO.md](../plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) (§5), `AGENTS.md` R13 / R16 / R19 / R20 / R21 / R25
- **Source of truth:** `packages/world-data/repos/repos.json`, `packages/world-data/schema/trailer-manifest.schema.json`

## Deliverables

- `tools/brag-studio/__init__.py` — Package exports.
- `tools/brag-studio/gates.py` — Pure domain + verification implementation of all **4 mandatory Brag Studio gates**:
  1. `authorship_gate`: Refuses forks (`kind="fork"`, `fork=True`, `isFork=True`, or non-empty `upstream`), anonymous repos, private/private-shell repos, and non-`Sudeeparyan` owners.
  2. `privacy_gate`: Invokes `node scripts/privacy-scan.mjs` on storyboard, brag plan, narration, captions, share copy, credits, and metadata; fails closed on any finding or config error.
  3. `fact_gate`: Verifies structured claims and prose/captions/storyboard text against `packages/world-data/repos/repos.json` (stars, forks, languages, byte counts, directories, key files, URLs, homepage) plus licence allowlist validation (`CC0`, `CC BY 4.0`, `MIT`, `Apache-2.0`, `OFL-1.1`, `own-work`).
  4. `self_watch_gate`: Probes video via `ffprobe`, enforces duration (`18.0s <= d <= 24.0s`) and resolution, extracts 4 keyframe PNGs via `ffmpeg`, computes grayscale luma variance (`luma_std >= 8.0`) and Shannon entropy (`>= 1.0` bits) to reject blank/corrupt renders, checks WebP poster (`<= 122,880` bytes), and emits `self-watch-report.json` with `owner_approved: false` until approved.
- `tools/brag-studio/render.py` — Offline-deterministic 4-scene storyboard builder + `ffmpeg` 1080p / 720p (`--fast` for CI) 20-second kinetic-typography & architecture-card H.264/AAC MP4 renderer + `<= 120 KB` WebP poster extractor. Runs Gate 1 before rendering and Gates 2–4 afterward.
- `tools/brag-studio/publish.py` — GitHub Release asset publisher (`--dry-run` default) enforcing R25: live re-verifies all 4 gates, requires `owner_approved: true` in `self-watch-report.json` AND explicit `--owner-approved` flag before building a `sdt.trailer-manifest/1`-compliant entry or invoking `gh release`.
- `tools/brag-studio/cli.py` — Unified CLI (`render`, `check-gates`, `publish`, `list-eligible`).
- `tools/brag-studio/tests/test_brag_studio.py` — 12 unit + real-`ffmpeg` end-to-end tests covering all 4 gates, blank/short video rejection, fork/private/anonymous refusal, privacy-leak blocking, fabricated-metric blocking, and owner-approval publish guards.

## Verification Outputs

### 1. Pytest (`tools/brag-studio/tests`)

Command:
```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
python -m pytest tools/brag-studio/tests -v
```

Result:
```text
tools/brag-studio/tests/test_brag_studio.py::test_gate1_accepts_public_original_owner_repo PASSED
tools/brag-studio/tests/test_brag_studio.py::test_gate1_rejects_fork_from_repos_json_and_explicit_flag PASSED
tools/brag-studio/tests/test_brag_studio.py::test_gate1_rejects_private_repos PASSED
tools/brag-studio/tests/test_brag_studio.py::test_gate1_rejects_anonymous_and_other_owner_repos PASSED
tools/brag-studio/tests/test_brag_studio.py::test_gate2_passes_clean_artifacts PASSED
tools/brag-studio/tests/test_brag_studio.py::test_gate2_rejects_leaked_email_and_api_key PASSED
tools/brag-studio/tests/test_brag_studio.py::test_gate3_passes_grounded_storyboard_and_copy PASSED
tools/brag-studio/tests/test_brag_studio.py::test_gate3_rejects_fabricated_metrics_languages_and_files PASSED
tools/brag-studio/tests/test_brag_studio.py::test_e2e_render_fast_mp4_webp_and_all_four_gates PASSED
tools/brag-studio/tests/test_brag_studio.py::test_gate4_rejects_blank_black_and_short_videos PASSED
tools/brag-studio/tests/test_brag_studio.py::test_render_refuses_fork_before_creating_video PASSED
tools/brag-studio/tests/test_brag_studio.py::test_cli_smoke_fork_refusal_and_list_eligible PASSED
12 passed in 21.58s
```

### 2. End-to-End CLI Smoke (`DSA`, `--fast`)

Commands:
```powershell
python tools/brag-studio/cli.py render --repo DSA --out <temp-dir> --fast
python tools/brag-studio/cli.py check-gates --repo DSA --dir <temp-dir>
python tools/brag-studio/cli.py publish --dir <temp-dir> --dry-run
```

Measured real metrics (`DSA`):
- **Video:** `brag.mp4` — `1280x720`, `24.0 fps`, `480` frames, `20.0 s`, `434,000` bytes (H.264 `yuv420p` + 48 kHz stereo AAC)
- **Poster:** `poster.webp` — `640x360`, `4,934` bytes (strictly `<= 122,880` byte cap)
- **Gate 1 (`authorship_gate`):** PASS (`public`, `original`, `owner=Sudeeparyan`, `fork=false`)
- **Gate 2 (`privacy_gate`):** PASS (`7 file(s) scanned, 0 findings`)
- **Gate 3 (`fact_gate`):** PASS (`stars=0`, `forks=0`, `4 languages`, `7 dirs`, `10 key_files`, `licences_ok=true`)
- **Gate 4 (`self_watch_gate`):** PASS (`4` non-blank keyframes visually verified: `luma_std` `26.487`–`32.844`, `entropy_bits` `1.855`–`2.418`; `owner_approved: false`, `status: "waiting_for_owner_approval"`)
- **Publish guard (`publish --dry-run` without owner approval):** REFUSED (exit `1`, R25 enforced)

### 3. Privacy Scan (`scripts/privacy-scan.mjs`)

Command:
```powershell
node scripts/privacy-scan.mjs tools/brag-studio docs/results/SDT-GEN-004.md
```

Result:
```text
privacy-scan: PASS, 7 file(s) scanned in tools/brag-studio, docs/results/SDT-GEN-004.md, 0 findings, 0 allowlisted.
```
