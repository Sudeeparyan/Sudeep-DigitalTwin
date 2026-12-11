# CREDITS

Third-party code and assets used in Sudeep-DigitalTwin. Rule: `AGENTS.md` R19 and R24; licence verdicts in [docs/plans/11-GITHUB-REPO-INVENTORY.md](docs/plans/11-GITHUB-REPO-INVENTORY.md) §4. `SDT-RES-004` adds the skill packs; every later task that copies a file adds its row here.

## Vendored repositories (`vendor/`, see `vendor/MANIFEST.json`)

| Folder | Source | Commit | Licence | Notes |
|---|---|---|---|---|
| `vendor/OpenJarvis` | [Sudeeparyan/OpenJarvis](https://github.com/Sudeeparyan/OpenJarvis), fork of [open-jarvis/OpenJarvis](https://github.com/open-jarvis/OpenJarvis) (Stanford) | `9c03f6c9a37f` | Apache-2.0 | Its `LICENSE` (and any `NOTICE`) are kept unchanged inside the folder. Prebuilt binaries under `desktop/src-tauri/binaries/` are not included. |
| `vendor/billion-context` | [Sudeeparyan/billion-context](https://github.com/Sudeeparyan/billion-context), fork of [ranxianglei/billion-context](https://github.com/ranxianglei/billion-context) | `65b1a32cab53` | MIT with an attribution clause (`LICENSE`, `kernel/LICENSE`) | **Attribution:** billion-context and its `acp-kernel` are © 2026 ranxianglei, used under their licence. `benchmarks/`, `paper/`, `website/` are not included. |
| `vendor/SecondBrain` | [Sudeeparyan/SecondBrain](https://github.com/Sudeeparyan/SecondBrain) | `378fe7987887` | Owner's own work | Based on ideas credited in its own README. |

## Board tool

| File | Source | Licence |
|---|---|---|
| `_board/board.py`, `_board/test_board.py` | Owner's `ai_world/_board` (sha256 `2f9f880a…`) | Owner's own work |

The old portfolio ([Sudeeparyan/sudeeparyan.github.io](https://github.com/Sudeeparyan/sudeeparyan.github.io) at `87bc39ee5c0d`) was vendored until 2026-11-29 and is no longer redistributed here (`AGENTS.md` R16); only cleaned data derived from it is committed.

The 5 images in `packages/world-data/biography/assets/` come from that portfolio at `87bc39ee5c0d` (owner-authored; per image in `biography/licences.json`). The AI Academy family screenshots show a co-founded product: the owner should confirm authorship (`Q23`).

## World app (`apps/world/`)

| Asset | Source | Licence |
|---|---|---|
| Placeholder avatars `public/avatars/look-a.vrm`, `look-b.vrm` | pixiv VRoid beta sample models (via madjin/vrm-samples) | CC0-1.0 |
| Motion set `public/avatars/motion.json` | Quaternius Universal Animation Library, retargeted in the owner's AI_World | CC0-1.0 |
| Art Direction & 13-Robot Concept Sheets `tools/art-direction/` (`SDT-IMG-001`) | Owner-authored deterministic art bible & SVG reference sheets (`licences.json`) | CC0-1.0 |
| Modular 3D Zone Architectural Kits `public/models/kits/*.glb` (`SDT-BLD-002`) | Owner-authored procedural glTF 2.0 architectural kits & baked PBR atlases (`licences.json`) | MIT OR CC0-1.0 |
| Ambient & SFX Audio Pack `public/audio/*.ogg` (`SDT-GEN-003`) | Owner-authored procedural Ogg Vorbis zone soundscapes & SFX (`licences.json`) | CC0-1.0 |
| Sudeep Protagonist Avatar `public/avatars/sudeep.vrm` (`SDT-AVT-001`) | Owner-authored Pipeline B+E VRM 1.0 protagonist compiler (`tools/blender/sudeep/licences.json`) | Owner-Authored |
| 5 Hero AI Robot Rigs `public/models/robots/*.glb` (`SDT-BLD-001`) | Owner-authored procedural stylized non-human robot rigs (`public/models/robots/licences.json`) | MIT OR CC0-1.0 |
| Modular Robot Factory Kit `public/models/robot-factory/*.glb` (`SDT-BLD-003`) | Owner-authored procedural 15-part + combined robot factory kit (`public/models/robot-factory/licences.json`) | MIT OR CC0-1.0 |
| Flagship & M1 Trailer Posters `public/trailers/posters/*.webp` (`SDT-GEN-005`) | Owner-authored Brag Studio WebP posters (`public/trailers/licences.json`, GitHub Release MP4s) | CC0-1.0 OR MIT |

Per-file hashes and evidence: `apps/world/public/avatars/licences.json` (checked by a test). Movement, input, avatar loader, motion decoder and instancing are ported from the owner's AI_World. Libraries (npm, MIT): React, three.js, React Three Fiber, @pixiv/three-vrm, Vite, Vitest, Playwright (Apache-2.0).

## Skill packs (`.agents/skills/`)

Added by `SDT-RES-004`. Read-only clones from the git-ignored `example_code/` ([docs/EXAMPLE_CODE.md](docs/EXAMPLE_CODE.md)), copied file by file; nothing was installed or run. Only rows whose verdict in [11 §4](docs/plans/11-GITHUB-REPO-INVENTORY.md) is *Vendor* or *Copy skills* were used (`AGENTS.md` R24). Each upstream licence (and `NOTICE`, where one exists) is kept in the pack's `LICENSES/` folder. The router is [.agents/SKILL_ROUTER.md](.agents/SKILL_ROUTER.md), which also records what was left out and why.

| Pack | Upstream repo | Commit | Licence | Files copied |
|---|---|---|---|---|
| `blender-3d/` | [arjun988/blender-skills](https://github.com/arjun988/blender-skills) (not the no-licence `kevinbadi` fork) | `904f095d8f36` | MIT, © 2026 blender-skills contributors | 12 skill folders (`blender-director`, `character-artist`, `rigging`, `animation`, `stylized-style`, `hard-surface`, `environment-artist`, `retopology`, `uv-workflow`, `texture-workflow`, `asset-optimization`, `export-pipeline`) from `.claude/skills/`, the shared `references/` (9 files), `LICENSE`. 43 files. |
| `gamedev-threejs/` | [gamedev-skills/awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) | `c6ca6c41c839` | Apache-2.0, © 2026 Abhishek Barali and contributors | 10 skill folders (`threejs-scene-setup`, `threejs-gltf-loading`, `threejs-materials-lighting`, `camera-systems`, `input-systems`, `game-ui-ux`, `performance-optimization`, `create-game-assets`, `physics-tuning`, `game-feel`), `LICENSE`, `NOTICE`. 31 files. Unmodified. |
| `engineering-core/` (skills) | [mattpocock/skills](https://github.com/mattpocock/skills) | `bbadaa631c37` | MIT, © 2026 Matt Pocock | 12 skill folders (`grill-me`, `grilling`, `writing-for-agents`, `to-spec`, `tdd`, `triage`, `implement`, `retro`, `code-review`, `domain-modeling`, `codebase-design`, `research`), `LICENSE`. |
| `engineering-core/rules-nano/` | [mattpocock/agent-rules-books](https://github.com/mattpocock/agent-rules-books) | `a7d764904450` | MIT, © 2026 Maciej Ciemborowicz | The 14 `*.nano.md` rule sets only (not `mini` or `full`), `LICENSE`. |
| `security-and-qa/gstack/` | [garrytan/gstack](https://github.com/garrytan/gstack) | `5bf787370cab` | MIT, © 2026 Garry Tan | 16 Markdown files only: `review/checklist.md`, `review/design-checklist.md`, `review/TODOS-format.md`, 10 files in `review/specialists/`, `qa/references/issue-taxonomy.md`, 2 files in `qa/templates/`; plus `LICENSE` and `NOTICE.md`. gstack's runtime-bound `SKILL.md` files were not copied. The four `security-and-qa/sdt-*` skills are written for this repo (SDT-authored). |
| `ui-quality/modern-web-guidance/` | [GoogleChrome/modern-web-guidance](https://github.com/GoogleChrome/modern-web-guidance) | `2b4aa13a72dd` | Apache-2.0 | `SKILL.md` and 8 guide folders (`accessibility`, `performance`, `css`, `html`, `js`, `user-experience`, `pwa`, `privacy`), `LICENSE`. Unmodified. |
| `ui-quality/emil-skills/` | [emilkowalski/skills](https://github.com/emilkowalski/skills) | `64eb3deb9a5f` | MIT, © 2026 Emil Kowalski | 8 skill folders (`emil-design-eng`, `animate`, `animation-performance`, `animation-vocabulary`, `choreograph`, `gestures`, `mobile-native`, `review-animations`), `LICENSE`. |
| `ui-quality/taste-skill/` | [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | `952435f63ace` | MIT, © 2026 Leonxlnx | `SKILL.md`, `references/` (22 files), `library/` (2 files), `LICENSE`. **Modified:** the `hooks: Stop` block in `SKILL.md` (it ran `scripts/gate.mjs`) was removed and replaced by an `# SDT:` comment; `scripts/` and `assets/` were not copied. |
| `operators/last30days/` | [mvanhorn/last30days-skill](https://github.com/mvanhorn/last30days-skill) | `5aabbc227096` | MIT, © 2026 Matt Van Horn | `SKILL.md` and `references/` only (the engine, scripts, and media were not copied), `LICENSE`. |
| `operators/founder/` | [Jakeschincariol/founder-skill](https://github.com/Jakeschincariol/founder-skill) | `fd9385b0cfe1` | MIT, © 2026 Jake Schincariol | 11 `founder-*` skill folders (with their helper scripts and example data), `LICENSE`. |
| `operators/linkedin/` | [Jakeschincariol/linkedin-agent-skill](https://github.com/Jakeschincariol/linkedin-agent-skill) | `add2c23882fe` | MIT, © 2026 Jake Schincariol | 11 `li-*` skill folders, `templates/`, `LICENSE`. |
| `youtube-showcase/` | [Jakeschincariol/youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill) | `a2feb2104981` | MIT, © 2026 Jake Schincariol | 11 `yt-*` skill folders, `templates/`, `LICENSE`. |
| `secondbrain/` | [Sudeeparyan/SecondBrain](https://github.com/Sudeeparyan/SecondBrain) | `378fe7987887` | Owner's own work | The 9 `.claude/skills/*` folders and `.claude/agents/librarian.md`. No vault content (R16). |

## Agent Hub changes to stored skills (`SDT-HUB-001`)

- **Licences inside each skill folder:** every upstream skill folder now carries a byte-identical copy of its pack's `LICENSE` (and `NOTICE` for gamedev-threejs), so a single-skill install keeps it (checked by `tools/agent-hub/hub.py audit`).
- **Modified:** `blender-3d/blender-director/SKILL.md` had a duplicate `role` key upstream that made it unloadable; `role: specialist` was removed with an `# SDT:` comment.
- **Tool used, not copied:** [vercel-labs/skills](https://github.com/vercel-labs/skills) (MIT), pinned `skills@1.9.1`, run with `npx` for listing and using skills.
- **Adapted:** its `find-skills` skill at `e7fd0e9e52f0` as `.agents/skills/agent-hub/find-skills/` (search and propose only; no installs) (`SDT-HUB-002`). The intake gate's lock hash follows the CLI's documented algorithm.

## Video skills credited for `SDT-OPS-008`

`SDT-OPS-008` owns the copies in `.claude/skills/watch/` and `.claude/skills/brag-slim/` and their `tools/skills/MANIFEST.json`; `SDT-RES-004` copied nothing from these two repos and records the credits here ([14](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md), ADR-015).

| Skill | Upstream repo | Commit | Licence | Credit |
|---|---|---|---|---|
| `/watch` (`.claude/skills/watch/`) | [taoufik123-collab/claude-watch](https://github.com/taoufik123-collab/claude-watch) | `7711231e4c47` | MIT, © 2026 Bradley Bonanno | **Authors:** Taoufik ([taoufik123-collab](https://github.com/taoufik123-collab)) for this distribution (scene-change frames, 0-10 s hook microscope, structured `report.md`, optional Obsidian save); Bradley Bonanno ([bradautomates/claude-video](https://github.com/bradautomates/claude-video), MIT) for the original `/watch` skill (yt-dlp download, ffmpeg frame pipeline, Whisper backends, install flow). Per its `AUTHORS.md`. |
| `/brag-slim` (`.claude/skills/brag-slim/`) | [latent-spaces/brag](https://github.com/latent-spaces/brag) | `06379432a924` | MIT, © 2026 Shunit Haviv Hakimi | **Author:** the `latent-spaces` project (`brag`). **Music:** the bundled tracks are by Sascha Ende, [ende.app](https://ende.app/en) "Happy Beats / Business Moves", **CC BY 4.0**: any video or share copy that uses one carries the line "Music: Sascha Ende, ende.app (CC BY 4.0)". `brag-slim` itself composes its own music and bundles no audio. Sound effects in the full `brag` skill are credited upstream to Kenney ([kenney.nl](https://kenney.nl/)); confirm that licence before any bundled effect is used. Full video generation uses Hyperframes (HeyGen, Apache-2.0) through `npx`; nothing from it is copied. |

## Repo Radar: ideas adapted into our own skills (`SDT-HUB-007`, docs/plans/16)

No text or code was copied from these repos; the skills below were written for this repo from the ideas named. Skills adopted through the intake gate get their own rows here when the owner approves the batch.

| Our skill | Idea | Source | Licence of the source |
|---|---|---|---|
| `video-studio` | production stages from brief to review, one crew per stage | [OpenMontageInc/OpenMontage](https://github.com/OpenMontageInc/OpenMontage) | AGPL-3.0 (ideas only) |
| `video-studio` | Shorts tracks, a beats file as the spine, phone-scale QA, an SFX pass | [hassancs91/claude-faceless-shorts-creator](https://github.com/hassancs91/claude-faceless-shorts-creator) | MIT |
| `video-studio` | a named look kept as a reusable style file | [lemomo-ai/lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) | not recognised (ideas only) |
| `video-studio` | choose a provider per job, local first, paid last | [HKUDS/CLI-Anything](https://github.com/HKUDS/CLI-Anything) | Apache-2.0 |
| `team-orchestration` | team skills with PASS / CONCERNS / FAIL phase gates, story readiness and story done | [Donchitos/Claude-Code-Game-Studios](https://github.com/Donchitos/Claude-Code-Game-Studios) | MIT |
| `team-orchestration` | a strong advisor plans and checks, cheap workers run in parallel | [Shubhamsaboo/awesome-llm-apps](https://github.com/Shubhamsaboo/awesome-llm-apps) | Apache-2.0 |
