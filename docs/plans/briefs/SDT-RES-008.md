# Task Brief — `SDT-RES-008`: Voice and face spike (F-23–F-25)

- **Task ID:** `SDT-RES-008` · **Milestone:** `SDT-M1` · **Agent:** `gemini`
- **Depends:** `SDT-OWN-001`
- **Touches:** `docs/research/RES-008-voice-face.md`, `docs/results/SDT-RES-008.md`
- **Design:** [02-AVATAR-AND-AI-ROBOT-CREW.md](../02-AVATAR-AND-AI-ROBOT-CREW.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Benchmark STT/TTS & facial viseme pipelines on Windows + GTX 1650 (4 GB VRAM): faster-whisper + local Web Speech / Piper / Kokoro vs voicebox/personaplex, VRM 1.0 aa/ih/ou/ee/oh visemes vs Audio2Face-3D, and Q14 owner-only voice consent rules.

## Requirements & Implementation Notes

Voice and face spike (F-23–F-25): `voicebox` clone quality from the owner's sample, `personaplex` (model licence, GPU need), `Audio2Face-3D` vs VRM visemes; Windows + GPU feasibility; consent rules for `Q14`. **Done when:** recommendation per feature with measured latency and licence notes.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-RES-008.md` records exact commands and real outputs using repo-relative paths only.
