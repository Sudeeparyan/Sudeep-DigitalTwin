# CREDITS

Third-party code and assets used in Sudeep-DigitalTwin. Rule: `AGENTS.md` R19 and R24; licence verdicts in [docs/plans/11-GITHUB-REPO-INVENTORY.md](docs/plans/11-GITHUB-REPO-INVENTORY.md) §4. `SDT-RES-004` adds the skill packs; every later task that copies a file adds its row here.

## Vendored repositories (`vendor/`, see `vendor/MANIFEST.json`)

| Folder | Source | Commit | Licence | Notes |
|---|---|---|---|---|
| `vendor/OpenJarvis` | [Sudeeparyan/OpenJarvis](https://github.com/Sudeeparyan/OpenJarvis), fork of [open-jarvis/OpenJarvis](https://github.com/open-jarvis/OpenJarvis) (Stanford) | `9c03f6c9a37f` | Apache-2.0 | Its `LICENSE` (and any `NOTICE`) are kept unchanged inside the folder. Prebuilt binaries under `desktop/src-tauri/binaries/` are not included. |
| `vendor/billion-context` | [Sudeeparyan/billion-context](https://github.com/Sudeeparyan/billion-context), fork of [ranxianglei/billion-context](https://github.com/ranxianglei/billion-context) | `65b1a32cab53` | MIT with an attribution clause (`LICENSE`, `kernel/LICENSE`) | **Attribution:** billion-context and its `acp-kernel` are © 2026 ranxianglei, used under their licence. `benchmarks/`, `paper/`, `website/` are not included. |
| `vendor/SecondBrain` | [Sudeeparyan/SecondBrain](https://github.com/Sudeeparyan/SecondBrain) | `378fe7987887` | Owner's own work | Based on ideas credited in its own README. |
| `vendor/portfolio-legacy` | [Sudeeparyan/sudeeparyan.github.io](https://github.com/Sudeeparyan/sudeeparyan.github.io) | `87bc39ee5c0d` | Owner's own work | |

## Board tool

| File | Source | Licence |
|---|---|---|
| `_board/board.py`, `_board/test_board.py` | Owner's `ai_world/_board` (sha256 `2f9f880a…`) | Owner's own work |
