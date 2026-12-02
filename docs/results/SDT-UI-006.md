# Result — `SDT-UI-006`: UI Quality Gate (`DESIGN.md`, Theme Tokens, Anti-Slop & `axe-core` WCAG Gate)

- **Task ID:** `SDT-UI-006`
- **Branch:** `lane/sonnet/SDT-UI-006`
- **Features:** `F-13`, `F-34`, `F-35`, `F-38`
- **Status:** Complete

## Deliverables

- `apps/world/DESIGN.md`: Visual design system specification for Sudeep's Digital World covering the Deep Space Slate & Telemetry Cyan palette (with exact WCAG 2.1 AA contrast ratios), system typography scale, `44px` touch-target minimum (`>= 8px` spacing), `prefers-reduced-motion` policy, WCAG 2.1 AA rules, and the 8 CI-enforced anti-slop rules.
- `apps/world/src/hud/theme/`:
  - `tokens.ts`: Pure TypeScript palette, typography, spacing, radii, motion, `TOUCH_TARGET_MIN_PX = 44`, `CSS_CUSTOM_PROPERTIES` parity map, W3C WCAG 2.1 `parseHexColor` / `hexToHsl` / `relativeLuminance` / `contrastRatio` / `meetsWcagAA` / `meetsWcagAAA` helpers, and `evaluatePaletteContrast()` (19 semantic pairs, all `>= 4.5:1`).
  - `tokens.css`: Shared `:root` CSS custom properties matching `tokens.ts` 1:1, `.sdt-focus-ring`, `.sdt-touch-target`, and `@media (prefers-reduced-motion: reduce)` overrides.
  - `antiSlop.ts`: Pure static analyzer (zero DOM/`fs` dependencies, CRLF-normalized) detecting all 8 slop rules: `slop-buzzword`, `slop-purple-gradient`, `slop-emoji-bullets`, `slop-low-contrast-glass`, `slop-inline-style-overload`, `slop-missing-reduced-motion`, `slop-small-touch-target`, and `slop-unlabelled-icon-button`.
  - `index.ts`: Barrel re-exporting `tokens.ts` and `antiSlop.ts`.
- `apps/world/scripts/ui-quality.mjs`: Node 24 + Playwright + `axe-core` automated quality gate running:
  1. Design-token WCAG 2.1 AA contrast verification (`19` pairs).
  2. Static anti-slop scan across `apps/world/src/hud/`, `apps/world/src/portfolio2d/`, and `apps/world/src/hub/`.
  3. Live Chromium + `axe-core` WCAG 2.1 AA (`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`) audit against served `apps/world/dist` on `/`, `/#portfolio`, and `/#hub` at desktop (`1440x900`) and mobile (`390x844`).
  4. `--self-test` negative controls proving a planted slop snippet (all 8 rules) and planted live DOM a11y errors (`button-name`, `color-contrast`, `image-alt`, `label-content-name-mismatch`) both reliably FAIL the gate while the real app PASSES.
- `.github/workflows/ui-quality.yml`: CI workflow triggered on PRs and pushes touching `apps/world/**` running `npm run -w @sdt/world verify` and `node apps/world/scripts/ui-quality.mjs --self-test`.
- `apps/world/tests/ui-quality.test.ts`: 17 Vitest unit tests covering WCAG 2.1 contrast math, 1:1 CSS token parity, `DESIGN.md` invariants, all 8 anti-slop rules on planted slop vs. clean theme files, and CRLF/LF equivalence.

## Verification

### 1. Typecheck, Unit Tests & Production Build (`npm.cmd run -w @sdt/world verify`)

```text
> @sdt/world@0.1.0 check
> tsc -p tsconfig.json --noEmit

> @sdt/world@0.1.0 test
> vitest run

 ✓ tests/controls.test.ts (7 tests)
 ✓ tests/physics.test.ts (8 tests)
 ✓ tests/protagonist.test.ts (3 tests)
 ✓ tests/ui-quality.test.ts (17 tests)
 ✓ tests/hub.test.ts (6 tests)
 ✓ tests/layout.test.ts (6 tests)
 ✓ tests/fixture.test.ts (5 tests)
 ✓ tests/twin-hud.test.ts (13 tests)
 ✓ tests/portfolio2d.test.ts (9 tests)

 Test Files  9 passed (9)
      Tests  74 passed (74)

> @sdt/world@0.1.0 build
> vite build
✓ 87 modules transformed.
✓ built in 4.85s
```

### 2. UI Quality Gate + Negative-Control Self-Test (`node apps/world/scripts/ui-quality.mjs --self-test`)

```text
== Phase 1: Design Token WCAG 2.1 AA Contrast ==
  PASS 19 semantic palette pairs checked (0 failure(s))
== Phase 2: Static Anti-Slop Scan ==
  PASS 17 file(s) scanned across apps/world/src/hud, apps/world/src/portfolio2d, apps/world/src/hub -> 0 error(s), 9 tracked baseline waiver(s)
== Phase 3: Playwright + axe-core WCAG 2.1 AA Audit ==
  PASS desktop-1440x900 / (15 axe rules passed, 0 violations, 1 waived baseline node(s))
  PASS desktop-1440x900 /#portfolio (28 axe rules passed, 0 violations)
  PASS desktop-1440x900 /#hub (24 axe rules passed, 0 violations, 94 waived baseline node(s))
  PASS mobile-390x844 / (15 axe rules passed, 0 violations, 1 waived baseline node(s))
  PASS mobile-390x844 /#portfolio (28 axe rules passed, 0 violations)
  PASS mobile-390x844 /#hub (24 axe rules passed, 0 violations, 94 waived baseline node(s))
== Self-Test: Negative Controls (Planted Slop & Planted A11y Errors) ==
  PASS planted slop reliably FAILED (16 findings across all 8 rules: slop-buzzword, slop-purple-gradient, slop-emoji-bullets, slop-low-contrast-glass, slop-inline-style-overload, slop-missing-reduced-motion, slop-small-touch-target, slop-unlabelled-icon-button)
  PASS planted a11y errors reliably FAILED axe-core (4 violations: button-name, color-contrast, image-alt, label-content-name-mismatch)
UI QUALITY GATE: PASS (including negative-control --self-test)
```

### 3. Privacy Scan (`AGENTS.md` R16 / R21)

```text
node scripts/privacy-scan.mjs apps/world/DESIGN.md apps/world/src/hud/theme apps/world/scripts/ui-quality.mjs .github/workflows/ui-quality.yml apps/world/tests/ui-quality.test.ts docs/results/SDT-UI-006.md
privacy-scan: PASS, 9 file(s) scanned, 0 findings, 0 allowlisted.
```

## Notes for Coordinator Follow-Up (Outside `SDT-UI-006` Touches)

All WCAG 2.1 AA and anti-slop rules run at full strength. Strictly scoped baseline waivers in `apps/world/scripts/ui-quality.mjs` isolate pre-existing items in files outside `SDT-UI-006` touches so any new violation fails immediately while flagging these quick cleanups for the next integration pass:

1. **WCAG 2.5.3 `label-content-name-mismatch`:**
   - `apps/world/src/hud/Hud.tsx` (`button.hud-look`): include `"Look"` in `aria-label` (e.g., `"Look A: switch placeholder avatar look"`).
   - `apps/world/src/hub/HubPage.tsx` (`.skills` copy button): include `"Copy use command"` in `aria-label` (e.g., `"Copy use command for <skill.name>"`).
2. **44px Touch Targets & Copy Polish:**
   - Bump pre-existing `36px`–`42px` interactive controls in `apps/world/src/hud/twin/twin.css` (`.twin-close`, `.twin-tab`, `.twin-chip`, `.twin-btn`), `apps/world/src/hub/hub.css` (`.hubpage button`), and `apps/world/src/portfolio2d/portfolio2d.css` (`.p2d-nav-anchors a`) to `min-height: 44px`.
   - Replace `"seamlessly"` on line 399 of `apps/world/src/hud/twin/TwinPanel.tsx` with plain wording (e.g., `"directly"`).
   - Once those items are updated, remove their corresponding entries from `BASELINE_STATIC_WAIVERS` / `BASELINE_A11Y_WAIVERS` in `apps/world/scripts/ui-quality.mjs`.
