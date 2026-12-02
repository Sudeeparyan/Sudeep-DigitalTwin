# Result — `SDT-UI-003`: Repo Explorer HUD (Search, Cluster Filter, Inspector)

- **Task ID:** `SDT-UI-003`
- **Branch:** `lane/sonnet/SDT-UI-003`
- **Milestone:** `SDT-M4`
- **Rules verified:** `AGENTS.md` R0–R26 (R13 pure domain logic, R16/R21 zero private leak, R19 facts only, `apps/world/DESIGN.md` WCAG 2.1 AA + `>= 44px` touch targets + reduced motion)

## Deliverables

1. `apps/world/src/hud/RepoExplorer/model.ts`
   - Pure TypeScript search index, filter engine, inspector builder, and 3D teleport math (zero React, DOM, or Three.js imports; R13).
   - Indexes all **232 public repositories** from `packages/world-data/repos/repos.json` plus **85 non-peer-collab Tree-sitter graph summaries** from `packages/world-data/repo-graphs/index.json` (97 graphs total minus 12 anonymised `peer-collab-*` entries).
   - Sub-millisecond/low-millisecond fuzzy + token search (`createRepoSearchIndex`, `searchRepoIndex`) across repository name, description, cluster, primary/secondary languages, topics, and README excerpts with allocation-free subsequence matching and 1-edit typo tolerance.
   - Cluster filter chips (`All`, `Flagships`, plus all 18 distinct repo groups), primary language filter, kind filter (`all` / `original` / `fork`), and deterministic sort (`Flagships First`, `Stars`, `Recently Updated`, `A–Z`).
   - Inspector payload (`RepoInspectorDetail`) with GitHub URL, live demo link (when present), cluster & orbital ring metadata, language breakdown, stars/forks, flagship badge, graph summary (nodes, edges/arcs, districts, layers, summary), 3D island coordinates, and `computeTeleportTarget` landing pad coordinates for `Teleport to Island` and `Open Lite Lab Diorama`.
   - Public-only guard (`isPublicRepo`) excluding `private-shell` repos, `peer-collab-*` anonymisation to `"Peer collaboration"`, and esbuild-safe runtime `Array.join` sensitive-pattern redaction (`containsPrivateLeak`, `redactSensitiveText`).
2. `apps/world/src/hud/RepoExplorer/RepoExplorerPanel.tsx`
   - Controlled/uncontrolled drawer (`open`, `defaultOpen`, `onOpenChange`, `variant?: "drawer" | "embedded"`, `showLauncher?: boolean`, `onTeleportToRepo`, `onInspectDiorama`).
   - Full keyboard support: `Escape` closes drawer and restores focus to launcher, `/` focuses search input when open, `ArrowDown`/`ArrowUp`/`Home`/`End` navigate results and update the inspector, and panel keydown stops propagation so 3D WASD controls do not trigger while searching.
   - Zero inline `style={{}}` blocks; accessible ARIA roles (`dialog`/`region`, `listbox`/`option`, `group`, `status`).
3. `apps/world/src/hud/RepoExplorer/repo-explorer.css`
   - Deep Space Slate & Telemetry Cyan tokens (`apps/world/src/hud/theme/tokens.css`), WCAG 2.1 AA contrast (`>= 4.5:1`), `min-width: 44px; min-height: 44px;` on all interactive controls, responsive zero-overflow layout across `1440x900`, `390x844`, and `844x390`, and `@media (prefers-reduced-motion: reduce)`.
4. `apps/world/src/hud/RepoExplorer/index.ts`
   - Public barrel exporting `RepoExplorerPanel`, model functions, constants, and types.
5. `apps/world/tests/repo-explorer.test.ts`
   - 8 Vitest tests verifying `< 16 ms` search over 262 repos (232 live + 30 synthetic), combined cluster/language/kind filters, 4 sort modes, inspector detail & graph summary & teleport coordinates, keyboard navigation & reducer, public-only leak exclusion/redaction, SSR ARIA rendering, and static anti-slop scan.

## Verification Commands & Real Outputs

### 1. Vitest suite (`apps/world/tests/repo-explorer.test.ts`)

```powershell
Push-Location apps/world; npx.cmd vitest run tests/repo-explorer.test.ts; Pop-Location
```

```text
 RUN  v3.2.7 apps/world

 ✓ tests/repo-explorer.test.ts (8 tests) 855ms

 Test Files  1 passed (1)
      Tests  8 passed (8)
   Duration  2.47s
```

### 2. Search Latency Benchmark (262 repos: 232 live + 30 synthetic)

```text
BENCHMARK_REPOS=262
  query="DSW-Local-RAG" -> matched=1, elapsedMs=1.048
  query="dswrag" -> matched=1, elapsedMs=1.407
  query="SecondBrain" -> matched=1, elapsedMs=0.641
  query="pytohn rag" -> matched=14, elapsedMs=0.841
  query="Applied AI" -> matched=29, elapsedMs=0.503
  query="synthetic-agent-lab-025" -> matched=1, elapsedMs=0.420
  query="telemetry" -> matched=30, elapsedMs=0.454
MAX_SEARCH_MS=1.407 (budget < 16 ms, target < 3 ms)
```

### 3. TypeScript Strict Typecheck

```powershell
npx.cmd tsc -p apps/world/tsconfig.json --noEmit
```

```text
Command exited with code 0 (0 errors).
```

### 4. UI Quality Gate (`apps/world/scripts/ui-quality.mjs --static-only`)

```powershell
node apps/world/scripts/ui-quality.mjs --static-only
```

```text
== Phase 1: Design Token WCAG 2.1 AA Contrast ==
  PASS 19 semantic palette pairs checked (0 failure(s))
== Phase 2: Static Anti-Slop Scan ==
  PASS 30 file(s) scanned across apps/world/src/hud, apps/world/src/portfolio2d, apps/world/src/hub -> 0 error(s), 9 tracked baseline waiver(s)
UI QUALITY GATE: PASS
```

### 5. Responsive Overflow, Touch Target & `axe-core` WCAG 2.1 AA Check (Headless Chromium)

```text
VIEWPORT desktop-1440x900:  docOverflow=0px, panelOverflow=0px, controls=259, smallTargets=0, axePasses=29, axeViolations=0
VIEWPORT mobile-390x844:    docOverflow=0px, panelOverflow=0px, controls=259, smallTargets=0, axePasses=29, axeViolations=0
VIEWPORT landscape-844x390: docOverflow=0px, panelOverflow=0px, controls=259, smallTargets=0, axePasses=29, axeViolations=0
```

### 6. Privacy Scan (`scripts/privacy-scan.mjs`)

```powershell
node scripts/privacy-scan.mjs
node scripts/privacy-scan.mjs apps/world/src/hud/RepoExplorer apps/world/tests/repo-explorer.test.ts docs/results/SDT-UI-003.md
```

```text
privacy-scan: nothing to scan, apps/world/dist/ does not exist yet (no build). Config loaded: 24 canary needles, 5 allowlist entries.
privacy-scan: PASS, 6 file(s) scanned in apps/world/src/hud/RepoExplorer, apps/world/tests/repo-explorer.test.ts, docs/results/SDT-UI-003.md, 0 findings, 0 allowlisted.
```
