# Result — `SDT-UI-002`: 2D `/portfolio` Parity Route Module

- **Task ID:** `SDT-UI-002`
- **Branch:** `lane/sonnet/SDT-UI-002`
- **Status:** Complete (ready for Wave 2 route integration into `route.ts` / `App.tsx`)

## Deliverables

- `apps/world/src/portfolio2d/model.ts`: Pure TypeScript view-model builder (`AGENTS.md` R13, zero Three.js or DOM dependencies) transforming `packages/world-data/biography/biography.json` and `packages/world-data/repos/repos.json` into:
  - **Hero & Roles:** Person identity, headline, location, role pills, live aggregate stats (`232` public repos, `97` originals, `135` curated forks, `12` flagships, `39` core skills, `10` certifications), and external links.
  - **Career Odyssey Timeline:** 5-stage chronological progression (`Sri Chaitanya` -> `Amrita Vishwa Vidyapeetham` -> `Soliton Technologies` -> `National College of Ireland (NCI Dublin)` -> `FDE AI Labs`) with 100% parity across all `4` education and `3` experience biography milestones.
  - **12 Flagship Projects:** All `12` curated flagship repos with factual architecture highlights, language composition, world placement labels, key files, and public GitHub links.
  - **Filterable & Searchable 232-Repo Catalog:** `filterPortfolioRepos()` supporting multi-word instant search over a precomputed lowercase index (`< 1ms` per query, well below the `10ms` budget), plus kind (`all` / `original` / `fork`), group (`A`–`G`, `1`–`10`, `unreviewed`), primary language, and flagship-only filters.
  - **Core Skills Matrix, Certifications & Showcase Builds:** Full parity with all `6` skill groups, `10` certifications, `11` biography showcase builds, and external links.
  - **Privacy & Anonymisation Enforcement (`R16`):** `verifyPublicOnlyModel()` explicitly verifies zero private/vault keys, emails, local paths, or leaked peer identifiers; all `14` `peer-collab-*` repos emit `displayName: "Peer collaboration"` and `url: null`, and any `private-shell` record is scrubbed to stack-only metadata.
- `apps/world/src/portfolio2d/PortfolioPage.tsx` & `apps/world/src/portfolio2d/portfolio2d.css`: Semantic, WCAG AA accessible 2D portfolio route (`<header>`, `<nav>`, `<main>`, `<footer>`, skip link, strict `h1` -> `h2` -> `h3` hierarchy) with top navigation linking to **Enter 3D World** (`/`), **Agent Hub** (`#hub`), and section anchors (`#odyssey`, `#flagships`, `#catalog`, `#skills`, `#links`).
- `apps/world/src/portfolio2d/index.ts`: Barrel export exposing `PortfolioPage`, `buildPortfolioModel`, `filterPortfolioRepos`, `verifyPublicOnlyModel`, defaults, and types.
- `apps/world/tests/portfolio2d.test.ts`: 9 Vitest unit and SSR verification tests covering Zod schema parity, all biography milestones and Career Odyssey stages, all 12 flagships, all 232 repos search/filter facets, peer anonymisation (`url === null` and zero peer tokens), zero private/vault field exposure, `< 10ms` search performance, and accessible semantic SSR output.

## Verification

### 1. TypeScript Check (`npm.cmd run -w @sdt/world check`)

```text
> @sdt/world@0.1.0 check
> tsc -p tsconfig.json --noEmit
```

Exit code: `0`

### 2. Vitest Suite (`npm.cmd run -w @sdt/world test`)

```text
 ✓ tests/controls.test.ts (7 tests)
 ✓ tests/physics.test.ts (8 tests)
 ✓ tests/layout.test.ts (6 tests)
 ✓ tests/hub.test.ts (6 tests)
 ✓ tests/fixture.test.ts (5 tests)
 ✓ tests/portfolio2d.test.ts (9 tests)

 Test Files  6 passed (6)
      Tests  41 passed (41)
```

- Instant search across all 232 repos completed in `< 1ms` per query (entire 5-query timing test took `2ms`).

### 3. Browser Layout & WCAG AA Audit (Playwright Chromium + `axe-core`)

Rendered `PortfolioPage` with `apps/world/src/styles.css` + `apps/world/src/portfolio2d/portfolio2d.css` across all three required viewports:

| Viewport | `innerWidth` | `scrollWidth` | Horizontal Overflow | `h1` / `h2` | Flagships / Repos | `axe-core` WCAG 2.0/2.1 AA Violations |
|---|---:|---:|---:|---:|---:|---:|
| Mobile portrait (`390x844`) | `390` | `390` | `0px` | `1` / `5` | `12` / `232` | `0` |
| Mobile landscape (`844x390`) | `844` | `844` | `0px` | `1` / `5` | `12` / `232` | `0` |
| Desktop (`1440x900`) | `1440` | `1440` | `0px` | `1` / `5` | `12` / `232` | `0` |

### 4. Privacy Scan (`node scripts/privacy-scan.mjs apps/world/src/portfolio2d apps/world/tests/portfolio2d.test.ts docs/results/SDT-UI-002.md`)

```text
privacy-scan: PASS, 6 file(s) scanned in apps/world/src/portfolio2d, apps/world/tests/portfolio2d.test.ts, docs/results/SDT-UI-002.md, 0 findings, 0 allowlisted.
```

## Notes for Coordinator Integration

- No shared entrypoint files (`route.ts`, `App.tsx`, `WorldScreen.tsx`, `Hud.tsx`, etc.) were modified.
- Coordinator can lazy-load `apps/world/src/portfolio2d/PortfolioPage` (or import `{ PortfolioPage }` from `./portfolio2d`) when wiring `/portfolio` / `#portfolio` in `route.ts` and `App.tsx`.
