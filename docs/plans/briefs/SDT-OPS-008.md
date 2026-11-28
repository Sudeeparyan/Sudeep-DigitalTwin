# Task Brief — `SDT-OPS-008`: Project-Scoped `/watch` and `/brag-slim`

- **Task ID:** `SDT-OPS-008` · **Milestone:** `SDT-M1` · **Agent:** `claude` (high tier: this decides where personal data goes)
- **Prerequisite:** `SDT-OPS-003` merged ✅
- **Allowed `touches`:** `.claude/skills/watch/`, `.claude/skills/brag-slim/`, `tools/skills/`, `.gitignore`
- **Design:** [14](../14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) §3–§5, [ADR-015](../10-ARCHITECTURE-DECISIONS.md), `AGENTS.md` R24, R25

---

## Goal
Every Claude Code session opened in this repo can run `/watch <video> [why]` and `/brag-slim`, adapted to this project's rules. Nothing is installed in the owner's user-wide Claude settings, no hook is added, nothing runs outside this repo except temporary work folders.

## Sources (read-only, MIT)
- `example_code/voice-video/claude-watch` at `7711231e4c47` (check with `git -C … rev-parse HEAD`; if it moved, re-clone that commit).
- `example_code/voice-video/brag` at `06379432a924`: only `skills/brag-slim/SKILL.md` and `LICENSE`.

## Steps
1. **`.claude/skills/watch/`**: copy `SKILL.md`, `LICENSE`, `AUTHORS.md`, `scripts/*.py`, `scripts/tests/`. Do **not** copy `.claude-plugin/`, `.codex-plugin/`, `hooks/`, `.github/`, `scripts/build-skill.sh`. Adapt, marking each change with a `SDT:` comment:
   1. **Vault:** default `WATCH_VAULT_DIR` = `<repo>/private_vault/SecondBrain`; remove the `~/Second brain`, `~/Documents/Obsidian`, `~/Obsidian` auto-detection and the `obsidian://` open step. Notes land in `00-inbox/watched/<slug>-YYYY-MM-DD/` (note + at most 6 hero frames). Create the folder if missing, after confirming `git check-ignore` covers it.
   2. **Note format:** follow the vault's `CLAUDE.md` (the private copy if present, otherwise `vendor/SecondBrain/CLAUDE.md`): SecondBrain frontmatter + the watch fields of [14 §4.3](../14-VIDEO-MEMORY-AND-BRAG-STUDIO.md). The "ingest" step becomes SecondBrain's `capture`; the Librarian files it later.
   3. **Depth:** add `--depth skim|watch|deep`. `skim` = captions only, **no video download** (`yt-dlp --skip-download --write-subs --write-auto-subs`); `watch` = scene frames, max 40 by default; `deep` = current behaviour incl. the hook microscope. Default `skim` for YouTube URLs (Q17 default), `watch` for local files.
   4. **Transcription:** captions → local Whisper (`faster-whisper` through `uv run --with faster-whisper`, if it works on this PC) → cloud Whisper **only** with a new `--cloud-whisper` flag that the user gave for this video. Without the flag no audio leaves the machine (R25).
   5. **Windows and tools:** `python`, not `python3`, in `SKILL.md`; when `yt-dlp` is not on PATH use `uvx yt-dlp==<pinned version>`; `setup.py` only prints install commands, never runs `brew` / `apt` / `winget` itself.
   6. Tests: keep the upstream tests green; add tests for vault path resolution, `--depth skim` arguments, and "no `urlopen` call to a Whisper endpoint without `--cloud-whisper`" (mock).
2. **`.claude/skills/brag-slim/`**: copy `SKILL.md` + `LICENSE`, then add an **"SDT rules (read first)"** section at the top:
   - Allowed input: a public GitHub repo authored by the owner. Check with `gh repo view <repo> --json isFork,isPrivate,owner` and **refuse forks and private repos** with a one-line reason.
   - Work on a fresh clone in `_desks/studio/<repo>/`. When the repo is this one, never read `private_vault/`, `private_inputs/`, `example_code/`, `.env*`.
   - Write output to `media/trailers/<repo>/<YYYY-MM-DD-HHmmss>/`, never into the project folder.
   - Never upload, post or publish; finish with "waiting for owner approval" (R23, R25).
   - Credit any bundled third-party audio in `share-copy.txt`.
3. **`tools/skills/MANIFEST.json`**: for each skill: source repo, commit, licence, files copied with SHA-256, files adapted, and why. **`tools/skills/check.py`** (stdlib): unchanged files match their hashes, adapted files carry `SDT:` markers, no `hooks/` folder exists in `.claude/skills/*`.
4. **`.gitignore`**: add `media/` and `brag-output*/`.
5. **Credits:** `CREDITS.md` is held by `SDT-RES-004`; put the lines in your `RESULT.md` and the lead adds them at merge (Taoufik + Bradley Bonanno for `claude-watch`; latent-spaces for `brag`).

## Done when
- `python -m unittest discover -s .claude/skills/watch/scripts/tests` passes (upstream + new tests).
- Live: `/watch <a short public, captioned video> --depth skim` writes a valid note into `private_vault/SecondBrain/00-inbox/watched/`, and `git status` does not show it.
- `/brag-slim` refuses `Sudeeparyan/brag` (fork) and a private repo; on a small public original repo it writes `brag-plan.md` under `media/trailers/…` when asked for the plan only (rendering is measured in `SDT-RES-010`).
- `python tools/skills/check.py` passes; pre-commit hook passes; `npm run privacy:scan` passes.
- `docs/results/SDT-OPS-008.md` with real command output and the credit lines.
