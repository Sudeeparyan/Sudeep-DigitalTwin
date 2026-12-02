# SDT-GEN-005 Result — First 13 Trailer Posters & Catalog (12 Flagship Labs + SDT-M1 World Brag)

- **Task ID:** `SDT-GEN-005`
- **Branch:** `lane/gemini/SDT-GEN-005`
- **Design / Rules:** [14-VIDEO-MEMORY-AND-BRAG-STUDIO.md](../plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) (§5.1, §5.4, §5.5, Q18), `AGENTS.md` R13 / R16 / R19 / R21 / R25
- **Source of truth:** `packages/world-data/repos/repos.json`, `tools/brag-studio/gates.py`, `tools/brag-studio/render.py`

## Deliverables

- `tools/brag-studio/generate_trailers.py` — Deterministic catalog & WebP poster generator:
  - Selects the **12 flagship original public repos** from `packages/world-data/repos/repos.json` plus the **`SDT-M1` `Sudeep-DigitalTwin` world brag** entry = **13 trailer entries**.
  - Runs **Gates 1–3** (`authorship_gate`, `privacy_gate`, `fact_gate`) on every single entry, confirming all 13 are `public`, `original` (non-fork), and `Sudeeparyan`-authored, with zero fabricated claims and zero privacy findings.
  - Renders **13 crisp, high-contrast `640x360` WebP posters** (`2x` supersampled from `1280x720` via `ffmpeg` Lanczos downscale + `libwebp`, each strictly `<= 122,880` bytes / `120 KB`, non-blank verified via grayscale luma standard deviation `>= 8.0` and Shannon entropy `>= 1.0` bits) into `apps/world/public/trailers/posters/<slug>.webp`.
  - Writes `apps/world/public/trailers/trailers.json` (`sdt.trailer-catalog/1`) with `id`, `repo`, `title`, `tagline`, `poster`, `release_mp4_url` (Q18 GitHub Release asset URL pattern `trailers-2026.12/<repo>.mp4`, zero committed binary MP4s), `duration_s` (`20.0`), `gates_passed`, `approval_status` (`"pending_owner_release"`), `poster_sha256`, and `poster_bytes`.
  - Writes `apps/world/public/trailers/licences.json` (Owner-authored `CC0-1.0 OR MIT` entries with exact byte sizes and SHA-256 digests for all 13 posters).
- `tools/brag-studio/tests/test_trailers_catalog.py` — 8 pytest verification tests covering flagship + `SDT-M1` selection, live Gates 1–3 on all 13 entries, fork/private refusal, `trailers.json` contract & Q18 no-MP4 guard, `ffprobe` + luma/entropy non-blank verification of all 13 WebP posters, `licences.json` SHA-256 parity, privacy scan, and byte-for-byte poster reproducibility.
- `apps/world/public/trailers/trailers.json` — Verified 13-item trailer catalog (`approval_status: "pending_owner_release"`).
- `apps/world/public/trailers/licences.json` — Owner-authored licence manifest for all 13 WebP posters.
- `apps/world/public/trailers/posters/*.webp` — 13 verified `640x360` WebP posters (`14,084`–`20,852` bytes each; `217,178` bytes total).

## Generated 13-Poster Metrics

| # | ID | Repo | Kind | Poster | Dims | Bytes | Luma Std | Entropy (bits) | SHA-256 (12) |
|---:|---|---|---|---|---|---:|---:|---:|---|
| 1 | `ai-academy` | `AI_Academy` | flagship | `trailers/posters/ai-academy.webp` | 640x360 | 16,894 | 45.467 | 3.371 | `df016d3b52a8` |
| 2 | `trace` | `TRACE` | flagship | `trailers/posters/trace.webp` | 640x360 | 16,212 | 43.128 | 3.325 | `9d4cfb930185` |
| 3 | `icare` | `ICARE` | flagship | `trailers/posters/icare.webp` | 640x360 | 14,084 | 42.956 | 3.205 | `73d73f70d224` |
| 4 | `grasp` | `GRASP` | flagship | `trailers/posters/grasp.webp` | 640x360 | 15,298 | 41.029 | 3.383 | `e67f0b24e196` |
| 5 | `accessibility-auditor` | `accessibility-auditor` | flagship | `trailers/posters/accessibility-auditor.webp` | 640x360 | 17,530 | 44.422 | 3.334 | `8907f8816b85` |
| 6 | `thesis-project` | `thesis-project` | flagship | `trailers/posters/thesis-project.webp` | 640x360 | 16,212 | 41.294 | 3.359 | `480f3420c6bc` |
| 7 | `dsw-local-rag` | `DSW-Local-RAG` | flagship | `trailers/posters/dsw-local-rag.webp` | 640x360 | 17,962 | 45.883 | 3.397 | `0d606642b2d3` |
| 8 | `unifund-cityupstart` | `UniFund-Cityupstart` | flagship | `trailers/posters/unifund-cityupstart.webp` | 640x360 | 17,326 | 44.198 | 3.329 | `632371f9e3e1` |
| 9 | `sudeep-final-submission` | `Sudeep_final_submission` | flagship | `trailers/posters/sudeep-final-submission.webp` | 640x360 | 18,364 | 44.638 | 3.402 | `1f7efd0c2818` |
| 10 | `secondbrain` | `SecondBrain` | flagship | `trailers/posters/secondbrain.webp` | 640x360 | 15,640 | 47.320 | 3.324 | `770e5470a809` |
| 11 | `template-resume-automation` | `template-resume-automation` | flagship | `trailers/posters/template-resume-automation.webp` | 640x360 | 16,434 | 40.639 | 3.472 | `699448ac6c22` |
| 12 | `dsa` | `DSA` | flagship | `trailers/posters/dsa.webp` | 640x360 | 14,370 | 42.077 | 3.170 | `f0a9ec2dc241` |
| 13 | `sdt-m1-world-brag` | `Sudeep-DigitalTwin` | world_milestone | `trailers/posters/sdt-m1-world-brag.webp` | 640x360 | 20,852 | 50.443 | 3.567 | `731dc88312f4` |

- **Poster size summary:** min `14,084` B, max `20,852` B, total `217,178` B (every poster well below the `122,880` B / `120 KB` cap).
- **Binary MP4 files committed:** `0` (all 13 entries point to GitHub Release tag `trailers-2026.12` per Q18, with `approval_status: "pending_owner_release"` per R25).

## Verification Outputs

### 1. Trailer Poster & Catalog Generation

Command:
```powershell
python tools/brag-studio/generate_trailers.py
```

Result:
```text
ok: true, count: 13 (flagship_count: 12, milestone_count: 1), release_tag: trailers-2026.12, total_poster_bytes: 217178, min_poster_bytes: 14084, max_poster_bytes: 20852, privacy_scan_passed: true
```

### 2. Pytest (`tools/brag-studio/tests/test_trailers_catalog.py` & full `tools/brag-studio/tests`)

Commands:
```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
python -m pytest tools/brag-studio/tests/test_trailers_catalog.py -v
python -m pytest tools/brag-studio/tests -q
```

Results:
```text
tools/brag-studio/tests/test_trailers_catalog.py::test_select_first_13_entries_matches_flagships_plus_sdt_m1 PASSED
tools/brag-studio/tests/test_trailers_catalog.py::test_all_13_entries_pass_gates_1_to_3_and_are_public_non_fork_owner PASSED
tools/brag-studio/tests/test_trailers_catalog.py::test_verify_entry_gates_refuses_fork_and_private_repo PASSED
tools/brag-studio/tests/test_trailers_catalog.py::test_committed_trailers_json_structure_and_no_binary_mp4s PASSED
tools/brag-studio/tests/test_trailers_catalog.py::test_all_13_posters_exist_dimensions_cap_sha256_and_non_blank PASSED
tools/brag-studio/tests/test_trailers_catalog.py::test_licences_json_covers_all_13_posters_with_matching_sha256 PASSED
tools/brag-studio/tests/test_trailers_catalog.py::test_privacy_scan_clean_on_trailers_and_generator PASSED
tools/brag-studio/tests/test_trailers_catalog.py::test_render_poster_webp_to_tmp_dir_is_valid_and_reproducible PASSED
8 passed in 6.29s

tools/brag-studio/tests: 20 passed in 36.93s
```

### 3. Privacy Scan (`scripts/privacy-scan.mjs`)

Command:
```powershell
node scripts/privacy-scan.mjs apps/world/public/trailers tools/brag-studio/generate_trailers.py tools/brag-studio/tests/test_trailers_catalog.py docs/results/SDT-GEN-005.md
```

Result:
```text
privacy-scan: PASS, 18 file(s) scanned in apps/world/public/trailers, tools/brag-studio/generate_trailers.py, tools/brag-studio/tests/test_trailers_catalog.py, docs/results/SDT-GEN-005.md, 0 findings, 0 allowlisted.
```
