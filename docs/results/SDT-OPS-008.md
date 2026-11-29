# Result — `SDT-OPS-008`: Project-Scoped `/watch` and `/brag-slim`

- **Agent:** `claude` (Opus, lead) · **Date:** 2026-11-28 · **Branch:** `task/SDT-OPS-008`
- **Brief:** [SDT-OPS-008](../plans/briefs/SDT-OPS-008.md) · **Design:** [14](../plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md), ADR-015, R25

## What changed

| Path | What |
|---|---|
| `.claude/skills/watch/` | Adapted `claude-watch` at `7711231e4c47`: 8 files unchanged, 8 adapted (each change marked `SDT:`), 4 added |
| `.claude/skills/brag-slim/` | Adapted `brag/skills/brag-slim` at `06379432a924`: `SKILL.md` with an "SDT rules (read first)" section, `LICENSE` unchanged |
| `tools/skills/MANIFEST.json` | Source, commit, licence, SHA-256 of every copied file, why each file was adapted |
| `tools/skills/check.py` | Unchanged files match upstream hashes; adapted/added files carry `SDT:`; no `hooks/`, `hooks.json` or plugin manifests; no unlisted files |
| `tools/skills/brag_gate.py` (+ tests) | Code-level input gate for `/brag-slim`: `gh repo view` → refuse private, fork, other owner; fresh shallow clone in `_desks/studio/`; output folder in `media/trailers/` |
| `.gitignore` | `media/`, `brag-output*/` |
| `.github/workflows/ci.yml` (lead, at merge) | New `skills` job: `check.py` + both test suites, with ffmpeg so the cloud-gate tests cannot silently skip |
| `docs/plans/14-…md` (lead, at merge) | §4.3: inbox notes are a folder (note + hero frames), as the brief says |

## How `/watch` behaves now

- `--depth skim` (default for URLs): captions + metadata only, no video download. `watch` (default for local files): scene frames, 512 px, max 40. `deep`: + 0–10 s hook microscope with word timings, 1024 px, max 30, also in focused mode.
- Transcript: captions → local `faster-whisper` 1.2.1 through `uv run --no-project --with` (nothing installed system-wide) → cloud Whisper **only** with `--cloud-whisper`. `whisper._post_whisper` refuses to open a connection while that gate is off.
- Notes: `vault.py stage` writes `private_vault/SecondBrain/00-inbox/watched/<slug>-YYYY-MM-DD/` (note + ≤ 6 hero frames as WebP), after `git check-ignore` confirms the folder is ignored; refuses a report with unfilled markers; a second watch of the same video ID adds an `## Angle:` section instead of a duplicate. No `obsidian://` step, no wiki edits (SecondBrain `capture`; the Librarian files later).
- `setup.py` only checks and prints commands; it never runs `brew`/`winget` and never writes `~/.config`.

## Upstream problems found and fixed

1. **Audio upload despite `--no-whisper`:** upstream `hook.py` called `load_api_key()` itself when the caller passed no key, so with a key configured the 0–10 s audio went to Groq/OpenAI even after `--no-whisper`. Fixed; covered by `test_no_upload_with_no_whisper_even_if_flag`.
2. **Project `.env` read as a key file:** upstream `load_api_key` also read `.env` in the current folder, which in this repo is the project's secrets file. Removed; covered by `test_key_lookup_ignores_cwd_dotenv`.
3. **ffmpeg 9 removed `-vsync`:** upstream scene-change extraction failed on this PC (`Unrecognized option 'vsync'`; 2 upstream tests errored). Now `-fps_mode vfr`.
4. **Windows output encoding:** the report prints `→`; a cp1252 pipe would crash. `watch.py` and `vault.py` switch stdout/stderr to UTF-8.
5. **faster-whisper 1.2.1 + PyAV ≥ 16:** `open() got an unexpected keyword argument 'metadata_errors'`. Pinned `av==15.1.0` alongside.
6. YouTube needs a JS runtime for yt-dlp; `download.py` passes `--js-runtimes node` when Node is present and Deno is not, and runs `yt-dlp[default]==2026.11.23` through `uvx`.

## Checks (real output)

```text
$ python -m unittest discover -s .claude/skills/watch/scripts/tests
Ran 27 tests
OK                                   # 7 upstream + 20 SDT

$ python -m unittest discover -s tools/skills/tests
Ran 8 tests in 0.013s
OK

$ python tools/skills/check.py
ok: watch: 8 unchanged, 8 adapted, 4 added, brag-slim: 1 unchanged, 1 adapted, 0 added; no hooks or plugin manifests
# negative test: with an empty .claude/skills/watch/hooks/ folder it exits 1:
FAIL watch: forbidden folder hooks (no hooks or plugin manifests)

$ python .claude/skills/watch/scripts/setup.py --check   # exit 0, silent
```

CI on `task/SDT-OPS-008` (`86132c9`): all 5 jobs green, including the new `skills` job. The first run failed because the skim test relied on `uvx` being installed (the runner has none); the test now mocks the lookup, and a new test covers the PATH → uvx → error order.

**Live `/watch` (skim)** on `https://www.youtube.com/watch?v=jNQXAC9IVRw` ("Me at the zoo", 19 s, captioned): 5.6 s wall time, no video downloaded, 6 caption segments. Report filled and staged:

```text
$ python .claude/skills/watch/scripts/vault.py stage <workdir>/report.md
private_vault/SecondBrain/00-inbox/watched/me-at-the-zoo-2026-11-28/me-at-the-zoo-2026-11-28.md
$ git status --short --ignored private_vault
!! private_vault/
```

The frontmatter parses with PyYAML 6.0.3 and has all 15 fields (SecondBrain's 6 + doc 14 §4.3's). Work folder deleted afterwards.

**Local runs on this PC** (synthesized 41 s narration over `testsrc2`):
- `--depth watch --local-whisper tiny`: 8.8 s, 40 frames, 6 transcript segments, local Whisper on `cpu/int8`.
- `--depth deep --start 10 --end 25 --local-whisper tiny`: 15.1 s, 30 frames at 1024 px, hook microscope 20 frames + 26 timed words.
- CUDA attempt: `Library cublas64_12.dll is not found` → CPU fallback worked. GPU setup is for `SDT-RES-010`.

**Live `/brag-slim` gate:**

```text
$ python tools/skills/brag_gate.py check Sudeeparyan/brag
refused: Sudeeparyan/brag is a fork (someone else's work): a brag video would claim it as yours
$ python tools/skills/brag_gate.py check <a private repo of the owner>     # name withheld (public repo)
refused: Sudeeparyan/<private-repo> is private: brag videos are only for public repos
$ python tools/skills/brag_gate.py clone DSA
{"ok": true, "repo": "Sudeeparyan/DSA", "clone_dir": "…/_desks/studio/DSA", "out_dir": "…/media/trailers/DSA/2026-11-28-235524"}
```

Plan only: `media/trailers/DSA/2026-11-28-235524/brag-plan.md` (20 s, 6 scenes on a 120 BPM grid, every claim taken from the repo; git-ignored). Rendering and gates 1–3 are measured in `SDT-RES-010`.

**Privacy scan:** `npm run privacy:scan` prints `privacy-scan: not added yet (SDT-QA-001)`, so it proves nothing yet. A manual grep of the new files found no personal paths, emails or keys; the pre-commit hook passed on commit.

## Not done / notes

- **Nothing installed user-wide:** no plugin, no hook, no `~/.config`. First uses leave caches outside the repo: uv's cache (yt-dlp, faster-whisper, av) and the Hugging Face model cache (`tiny` model so far). The HF cache warns that symlinks need Windows Developer Mode; it works without them, only using more disk.
- The `base` default model and the frame budgets are estimates until `SDT-RES-010` measures them.
- An empty folder `C:\c\` was left by a mistyped test path during development (its contents were deleted; the shell guard blocks removing a top-level folder). Safe to delete by hand.

## Credit lines (for `CREDITS.md`)

`SDT-RES-004` already added both entries to `CREDITS.md` on its branch. The text for reference:

- **claude-watch** — [taoufik123-collab/claude-watch](https://github.com/taoufik123-collab/claude-watch) at `7711231e4c47`, MIT. Taoufik (scene-change frames, hook microscope, structured report) on top of Bradley Bonanno's original `/watch` ([bradautomates/claude-video](https://github.com/bradautomates/claude-video)). Adapted copy in `.claude/skills/watch/`.
- **brag** — [latent-spaces/brag](https://github.com/latent-spaces/brag) at `06379432a924`, MIT. `skills/brag-slim/SKILL.md` adapted in `.claude/skills/brag-slim/`. Its bundled music (CC BY 4.0, ende.app) is not copied.
