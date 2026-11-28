# Task Brief — `SDT-WLD-001`: Walking Skeleton (Port the AI_World Engine)

- **Task ID:** `SDT-WLD-001` · **Milestone:** `SDT-M1` · **Agent:** `claude` (high tier; may run as an Opus subagent in its own desk)
- **Prerequisite:** `SDT-OPS-003` merged. `SDT-REPO-001` is **not** required to start: use a repo fixture (step 4) and switch to `packages/world-data` when REPO-001 lands.
- **Allowed `touches`:** `apps/world/`

---

## Goal
The thinnest end-to-end slice of the world that runs on a phone: open the page, a placeholder avatar walks around the Command Nexus blockout with a touch joystick (or WASD), and **every public repo floats as an island**, all under 100 draw calls ([TASKS.md](../../../TASKS.md) Sprint 1, [01](../01-3D-WORLD-ZONES-AND-230-REPOS.md), [03 §2](../03-MOBILE-CONTROLS-AND-HUD.md), ADR-001).

## Source to port (owner's own code, read-only)
`C:\Users\sudee\Desktop\ai_world\AI_World\apps\world` (Vite + React 19 + R3F 9.8 + Three 0.187 + `@pixiv/three-vrm`). Port, don't copy wholesale:
- `vite.config.ts`, `tsconfig.json`, `index.html`, `src/main.tsx`, `src/webgl.ts` (WebGL2 check + 2D fallback hook)
- `src/core/input.ts`, `src/core/eventBus.ts`
- `src/world/Player.tsx`, `physics.ts`, `Sky.tsx`, `Instanced.tsx`, `Islands.tsx` (as the pattern for repo islands), `avatar/` (VRM loader), `worldState.ts`, `warmup.ts`
- `scripts/shots.mjs`, `scripts/perf-breakdown.mjs`, `scripts/capture.mjs` (+ `scripts/lib/` helpers they need)
Leave out everything about curriculum, lessons, figures, games, Code Realm, bundles imports. Do not copy text that names other private projects into `src/` (comments included).

## Steps
1. Scaffold `apps/world` as the npm workspace `@sdt/world` with scripts `dev`, `check` (tsc --noEmit), `test` (vitest), `build`, `shots`, `capture`, `verify` (= check + test + build). Pin versions; check `@pixiv/three-vrm` latest (3.6.0 released 2026-11-24) and record the choice.
2. Placeholder avatar: reuse a VRM from AI_World **only if** its licence is CC0/MIT/owner-authored and recorded in `apps/world/public/avatars/licences.json`; otherwise a stylized capsule character. **Never a real person's likeness** (R15; the owner's avatar comes in `SDT-AVT-001`).
3. Command Nexus blockout: circular plaza, a central core, 5 empty robot desk pads, portal ring placeholders. Pure domain logic (movement, collisions, state) stays out of meshes (R13).
4. Repo islands: until `SDT-REPO-001` lands, generate `apps/world/src/data/repos.fixture.json` with `gh api` from **public repos only** (`name`, `isFork`, `primaryLanguage`, `stargazerCount`, `createdAt`), clearly marked as a fixture. Place islands deterministically (ring by group: originals inner, forks outer; seeded positions). One `InstancedMesh` for islands, one for beacons, colour by language; labels only near the player.
5. Touch: a basic left-thumb floating joystick + right-side camera drag using separate `pointerId`s ([03 §2](../03-MOBILE-CONTROLS-AND-HUD.md)); full PUBG layout is `SDT-MOB-001`.
6. `npm run shots` captures 1440×900, 390×844 and 844×390 into `apps/world/verification-shots/` (git-ignored) and prints draw calls per shot.

## Done when
- `npm run -w @sdt/world verify` passes (types, unit tests incl. deterministic island layout + input mapping, production build).
- Shots at all 3 viewports exist and show the avatar, the Nexus and the islands.
- Draw calls < 100 in every shot with all ~219 islands visible (printed by `shots`/`perf-breakdown`).
- `npm run privacy:scan` passes on `apps/world/dist/` once `SDT-QA-001` adds it (until then, grep `dist/` for `private_`, `example_code`, emails: none).
- `docs/results/SDT-WLD-001.md` with real outputs and the three screenshot paths.
