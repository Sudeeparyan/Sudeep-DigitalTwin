# Sudeep's Digital World — Visual Design System (`DESIGN.md`)

> Single source of truth for HUD overlays, 2D parity routes (`/#portfolio`, `/#hub`), and UI quality gates (`SDT-UI-006`; features `F-13`, `F-34`, `F-35`, `F-38`).
> Shared tokens live in `apps/world/src/hud/theme/tokens.css` and `apps/world/src/hud/theme/tokens.ts`.

---

## 1. Visual Identity & Brand Voice

- **Aesthetic:** Deep Space Slate & Telemetry Cyan — calibrated for an interactive 3D engineering world and dark-mode technical command decks.
- **Voice:** Plain, factual, builder-first copy backed by real metrics (AGENTS.md R19). State concrete numbers, technologies, and actions; never use hype adjectives or generic SaaS marketing slogans.
- **World Visual Rule (AGENTS.md R15):** Sudeep is the sole human avatar; every AI agent (`Jarvis`, `Opus`, `Gemini`, `Sonnet`, `Librarian-L5`, `Reel-Scout`, `Studio-Cam`) is represented as a stylized robot.
- **Zero Render-Blocking Fonts:** Use the native system UI stack for instant first paint across desktop and mobile.

---

## 2. Color Palette (Deep Space Slate & Telemetry Cyan)

All semantic foreground/background pairs MUST meet **WCAG 2.1 AA contrast (`>= 4.5:1` for normal text, `>= 3.0:1` for large text and non-text UI boundaries)**.

| Role | Token | Hex | Contrast Reference |
|---|---|---|---|
| Void canvas background | `--sdt-bg-void` | `#0b1120` | Primary dark ground |
| Footer / deep chrome | `--sdt-bg-canvas` | `#080d1a` | Recessed chrome ground |
| Card / panel surface | `--sdt-surface` | `#111a2e` | Primary card container |
| Elevated control surface | `--sdt-surface-elevated` | `#1e293b` | Secondary buttons & pills |
| Input / recessed field | `--sdt-surface-input` | `#0f172a` | Text inputs, selects, code |
| Default border | `--sdt-border` | `#25304a` | 1px card & divider stroke |
| Strong control border | `--sdt-border-strong` | `#334155` | Inputs & interactive controls |
| Primary heading text | `--sdt-text-primary` | `#f8fafc` | `18.0:1` on `#0b1120`, `16.57:1` on `#111a2e` |
| Body copy | `--sdt-text-body` | `#e2e8f0` | `15.27:1` on `#0b1120`, `14.07:1` on `#111a2e`, `11.87:1` on `#1e293b` |
| Secondary copy | `--sdt-text-secondary` | `#cbd5e1` | `12.68:1` on `#0b1120` |
| Muted metadata | `--sdt-text-muted` | `#94a3b8` | `7.34:1` on `#0b1120`, `6.76:1` on `#111a2e`, `5.71:1` on `#1e293b` |
| Telemetry cyan link | `--sdt-accent-cyan` | `#67e8f9` | `12.99:1` on `#0b1120`, `11.96:1` on `#111a2e` |
| Telemetry teal highlight | `--sdt-accent-teal` | `#5eead4` | `12.73:1` on `#0b1120`, `11.72:1` on `#111a2e` |
| Primary action fill | `--sdt-accent-teal-strong` | `#0f766e` | `5.23:1` with `#f8fafc` text |
| Primary action hover | `--sdt-accent-teal-hover` | `#115e59` | `7.25:1` with `#f8fafc` text |
| Status OK | `--sdt-status-ok` | `#34d399` | `9.02:1` on `#111a2e` |
| Status Info | `--sdt-status-info` | `#60a5fa` | `6.82:1` on `#111a2e` |
| Status Warning | `--sdt-status-warn` | `#fbbf24` | `10.39:1` on `#111a2e` |
| Status Danger | `--sdt-status-danger` | `#f87171` | `6.27:1` on `#111a2e` |

### Forbidden Palette Clichés
- **No violet, purple, indigo, or lavender hero gradients** (`#6366f1`, `#7c3aed`, `#8b5cf6`, `#a855f7`, `from-purple-*`, `via-indigo-*`, `to-violet-*`). Use flat Deep Space Slate surfaces or subtle slate-to-slate tonal gradients (`#111a2e` -> `#0b1120`).
- **No low-contrast translucent glassmorphism:** Any element with `backdrop-filter: blur(...)` that carries text MUST use a dark slate backing with opacity `>= 0.80` (e.g., `rgba(11, 17, 32, 0.94)`). Translucent white frosted panes (`rgba(255, 255, 255, 0.1)`) are banned.

---

## 3. Typography Scale

| Token | Size | Weight | Line Height | Usage |
|---|---|---|---|---|
| `--sdt-font-sans` | `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif` | 400 / 600 / 700 | `1.5` | All HUD & 2D prose |
| `--sdt-font-mono` | `ui-monospace, SFMono-Regular, Menlo, Consolas, monospace` | 400 / 600 | `1.45` | Paths, receipts, commands |
| `--sdt-text-xs` | `0.75rem` (`12px`) | 500–600 | `1.35` | Metadata pills, timestamps |
| `--sdt-text-sm` | `0.875rem` (`14px`) | 400–600 | `1.45` | HUD labels, card body, controls |
| `--sdt-text-base` | `1rem` (`16px`) | 400 | `1.55` | Primary reading copy (max `76ch`) |
| `--sdt-text-lg` | `1.125rem` (`18px`) | 600–700 | `1.3` | Card titles, panel headings |
| `--sdt-text-xl` | `clamp(1.3rem, 2.5vw, 1.75rem)` | 700 | `1.2` | Section `<h2>` headings |
| `--sdt-text-hero` | `clamp(1.75rem, 4vw, 2.6rem)` | 700 | `1.15` | Page `<h1>` display title |

---

## 4. Layout, Spacing & Touch-Target Rules

- **Base grid:** `4px` increments (`--sdt-space-1` = `4px`, `--sdt-space-2` = `8px`, `--sdt-space-3` = `12px`, `--sdt-space-4` = `16px`, `--sdt-space-6` = `24px`, `--sdt-space-8` = `32px`, `--sdt-space-12` = `48px`).
- **Radii:** `--sdt-radius-sm` (`10px`) for controls, `--sdt-radius-md` (`12px`) for HUD cards, `--sdt-radius-lg` (`14px`) for panels, `--sdt-radius-xl` (`18px`) for hero blocks, `--sdt-radius-pill` (`999px`) for status chips.
- **44px Touch-Target Rule:** Every interactive control (`<button>`, `<a>` outside running text, `<input>`, `<select>`, `[role="button"]`, tabs) MUST have a minimum tap target of **`44px × 44px`** (`--sdt-touch-min: 44px`) with at least **`8px`** spacing between adjacent targets.
- **Responsive Zero-Overflow Budget:** `0px` horizontal overflow (`scrollWidth <= innerWidth`) across desktop (`1440×900`), mobile portrait (`390×844`), and mobile landscape (`844×390`). Always respect `env(safe-area-inset-*)` on fixed HUD bars and footers.

---

## 5. Accessibility (WCAG 2.1 AA)

1. **Focus Visibility:** Every interactive control must show a high-contrast focus ring (`2px solid #5eead4; outline-offset: 2px`) on `:focus-visible`. Never suppress `outline` without an explicit replacement.
2. **Accessible Names & Label-in-Name (WCAG 2.5.3):** Icon-only buttons MUST provide an `aria-label`. When a control has visible text, any `aria-label` MUST contain the exact visible text (or omit `aria-label` and rely on the visible label).
3. **Landmarks & Headings:** Every 2D page has a skip link, `<header>`, `<nav>`, `<main>`, `<footer>`, exactly one `<h1>`, and monotonic heading levels (`h1` -> `h2` -> `h3`).
4. **Live Status & Forms:** Async status updates use `role="status"` / `aria-live="polite"`; every input has an explicit `<label>` or `aria-label`.

---

## 6. Motion & `prefers-reduced-motion` Policy

- **Purposeful Micro-Interactions Only:** Interactive state transitions use `--sdt-duration-fast` (`120ms ease`) or `--sdt-duration-base` (`150ms ease`). No scroll-jacking, no 3D card tilt, no unsolicited pulsing glow loops.
- **Mandatory Reduced-Motion Support:** Every CSS file that defines `@keyframes` MUST include a `@media (prefers-reduced-motion: reduce)` block that disables or minimizes those animations and forces `scroll-behavior: auto`. Content must remain 100% visible when motion is reduced.

---

## 7. Automated Anti-Slop & Quality Gate

All UI changes under `apps/world/**` are checked by `apps/world/scripts/ui-quality.mjs` and `.github/workflows/ui-quality.yml`:

| Rule ID | What It Enforces |
|---|---|
| `slop-buzzword` | Blocks AI marketing clichés (`delve`, `tapestry`, `seamless`, `cutting-edge`, `revolutionary`, `synergy`, `unlock the power`, `lorem ipsum`, etc.) |
| `slop-purple-gradient` | Blocks purple/violet/indigo/fuchsia CSS gradients and Tailwind hero gradient utilities |
| `slop-emoji-bullets` | Blocks decorative emoji bullet spam (`🚀`, `✨`, `🔥`, `💡`, `🎯`, `⚡`) |
| `slop-low-contrast-glass` | Blocks low-opacity translucent frosted glass (`backdrop-filter: blur(...)` with alpha `< 0.50` or light glass `< 0.70`) |
| `slop-inline-style-overload` | Flags TSX/JSX components with more than `4` inline `style={{}}` objects (move styling into CSS tokens/classes) |
| `slop-missing-reduced-motion` | Fails any CSS file defining `@keyframes` without `@media (prefers-reduced-motion: reduce)` |
| `slop-small-touch-target` | Fails interactive CSS rules declaring dimensions `< 44px` |
| `slop-unlabelled-icon-button` | Fails icon-only `<button>` elements missing `aria-label` / `aria-labelledby` / `title` |
| `axe-core` WCAG 2.1 AA | Runs `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa` in Chromium on `/`, `/#portfolio`, and `/#hub` at `1440×900` and `390×844` |

### Running Locally

```bash
npm run -w @sdt/world verify
node apps/world/scripts/ui-quality.mjs
node apps/world/scripts/ui-quality.mjs --self-test
```
