# `@sdt/world` — the 3D world (walking skeleton)

Walk the **Command Nexus** while every public repository floats around you as an island.

```bash
npm install                      # once, from the repo root
npm run -w @sdt/world dev        # http://127.0.0.1:5173
```

| Where | Controls |
|---|---|
| Computer | WASD / arrows move · drag to look · scroll to zoom · Shift sprint · Space jump · C walk |
| Phone | Left thumb: floating joystick · right side: look · Sprint and Jump buttons |

**Agent Hub** (button in the world, or `/hub` on the dev and preview servers, `#hub` on any host): every stored skill and robot, searchable, with a copy-ready `skills use` command. The 3D engine is not downloaded there.

**Look A / Look B** switches the placeholder avatar (CC0 VRoid samples). Your own avatar comes with `SDT-AVT-001`.

## Layout

| Folder | What |
|---|---|
| `src/domain/` | Pure logic, unit-tested: plaza and island layout, movement physics, touch routing, repo helpers |
| `src/world/` | Three.js scene: Nexus blockout, instanced repo islands, sky, player and VRM rig |
| `src/hub/` | The 2D Agent Hub page and its data layer (search, filters, skill-wall tiles) |
| `src/hud/` | HUD overlay and the 2D list for devices without WebGL 2 |
| `src/data/repos.fixture.json` | Public repos in the `sdt.repo-list/1` contract; peer projects anonymised. `npm run -w @sdt/world fixture` rebuilds it (needs `gh` and `uv`). `SDT-REPO-001` replaces it |

## Checks

```bash
npm run -w @sdt/world verify     # types, unit tests, production build
npm run privacy:scan             # leak scan of apps/world/dist
npm run -w @sdt/world shots:hub  # the hub at 3 viewports, plus the world's link to it
npm run -w @sdt/world shots      # 3 viewports + real keyboard and two-thumb input checks (needs a GPU browser)
npm run -w @sdt/world perf       # draw calls and triangles per group (budget < 100)
npm run -w @sdt/world capture -- --check   # same script twice gives the same frames
```
