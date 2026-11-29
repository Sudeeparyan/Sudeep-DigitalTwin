# Result — `SDT-HUB-004`: 2D Agent Hub Page and Skill-Wall Data

- **Agent:** `claude` (lead, Sonnet 5.5; the brief's tier is `sonnet`) · **Date:** 2026-11-29 · **Branch:** `task/SDT-HUB-004`

## What changed

- `apps/world/src/hub/`: `HubPage.tsx` (robots with status and role, search, pack filters, skill cards with origin, licence, robots, notes and a copy-ready `skills use` command), `data.ts` (pure search/filter and `wallTiles()` for the in-world skill wall), styles.
- Routes `/hub` (dev/preview) and `#hub` (any static host); the world HUD has an **Agent Hub** button. The hub and the world are separate lazy chunks.
- `vite.config.ts`: removed hand-made manual chunks: the `r3f` chunk had absorbed React, so every page, `/hub` included, downloaded three.js. The E2E test caught it.
- `tools/agent-hub/hub.py`: public descriptions say "the inbox" instead of the vault folder name `00-inbox/`. The app ships the catalog, and the leak gate must not need an exception that would also let a real vault path through. Caught by `privacy:scan` on the first build; covered by a hub test.
- Capture determinism follow-up for `SDT-WLD-001` (see its result file).

## Checks (real output)

```text
$ npm run -w @sdt/world verify     -> tsc clean · Tests 32 passed · ✓ built
$ npm run -w @sdt/world shots:hub  -> all hub checks passed (1440×900, 390×844, 844×390):
    93/93 skill cards · no 3D engine downloaded (marker found in the world chunk only, and the check
    fails if the marker ever disappears) · "video captions" finds watch with Reel-Scout ·
    Librarian-L5 filter shows its 9 skills · no sideways overflow · no page errors · HUD link opens the hub
$ npm run -w @sdt/world shots      -> all checks passed (36 draw calls, two-thumb input)
$ npm run -w @sdt/world capture -- --check  -> 10/10 runs match (max pixel difference 0–1/255)
$ npm run privacy:scan             -> PASS, 0 findings in apps/world/dist
$ hub tests 21/21
```

The first version of the "no 3D engine" check passed **vacuously** (its marker string is built at runtime and exists in no chunk). It now uses a string that is only in the three.js chunk, and fails if that string is not found anywhere.
