/**
 * Shared design tokens & WCAG 2.1 contrast utilities (SDT-UI-006; apps/world/DESIGN.md).
 * Pure domain module (AGENTS.md R13): zero DOM or Three.js dependencies; runnable in Vite, Vitest, and Node 24.
 */

export const PALETTE = {
  bgVoid: "#0b1120",
  bgCanvas: "#080d1a",
  surface: "#111a2e",
  surfaceElevated: "#1e293b",
  surfaceInput: "#0f172a",
  border: "#25304a",
  borderStrong: "#334155",
  textPrimary: "#f8fafc",
  textBody: "#e2e8f0",
  textSecondary: "#cbd5e1",
  textMuted: "#94a3b8",
  accentCyan: "#67e8f9",
  accentTeal: "#5eead4",
  accentTealStrong: "#0f766e",
  accentTealHover: "#115e59",
  focusRing: "#5eead4",
  statusOk: "#34d399",
  statusInfo: "#60a5fa",
  statusWarn: "#fbbf24",
  statusDanger: "#f87171",
} as const;

export const TYPOGRAPHY = {
  sans: 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
  mono: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
  scale: {
    xs: "0.75rem",
    sm: "0.875rem",
    base: "1rem",
    lg: "1.125rem",
    xl: "clamp(1.3rem, 2.5vw, 1.75rem)",
    hero: "clamp(1.75rem, 4vw, 2.6rem)",
  },
  lineHeights: {
    tight: 1.15,
    snug: 1.3,
    normal: 1.5,
    relaxed: 1.55,
  },
} as const;

export const SPACING = {
  1: "4px",
  2: "8px",
  3: "12px",
  4: "16px",
  6: "24px",
  8: "32px",
  12: "48px",
} as const;

export const RADII = {
  sm: "10px",
  md: "12px",
  lg: "14px",
  xl: "18px",
  pill: "999px",
} as const;

export const MOTION = {
  durationFastMs: 120,
  durationBaseMs: 150,
  easingStandard: "ease",
} as const;

export const TOUCH_TARGET_MIN_PX = 44;
export const TOUCH_TARGET_GAP_MIN_PX = 8;

export const WCAG_THRESHOLDS = {
  AA_NORMAL: 4.5,
  AA_LARGE: 3.0,
  AAA_NORMAL: 7.0,
  AAA_LARGE: 4.5,
} as const;

/** 1:1 map with `tokens.css` custom properties for static contract verification. */
export const CSS_CUSTOM_PROPERTIES: Readonly<Record<string, string>> = {
  "--sdt-bg-void": PALETTE.bgVoid,
  "--sdt-bg-canvas": PALETTE.bgCanvas,
  "--sdt-surface": PALETTE.surface,
  "--sdt-surface-elevated": PALETTE.surfaceElevated,
  "--sdt-surface-input": PALETTE.surfaceInput,
  "--sdt-surface-overlay": "rgba(11, 17, 32, 0.94)",
  "--sdt-border": PALETTE.border,
  "--sdt-border-strong": PALETTE.borderStrong,
  "--sdt-text-primary": PALETTE.textPrimary,
  "--sdt-text-body": PALETTE.textBody,
  "--sdt-text-secondary": PALETTE.textSecondary,
  "--sdt-text-muted": PALETTE.textMuted,
  "--sdt-accent-cyan": PALETTE.accentCyan,
  "--sdt-accent-teal": PALETTE.accentTeal,
  "--sdt-accent-teal-strong": PALETTE.accentTealStrong,
  "--sdt-accent-teal-hover": PALETTE.accentTealHover,
  "--sdt-focus-ring": PALETTE.focusRing,
  "--sdt-status-ok": PALETTE.statusOk,
  "--sdt-status-info": PALETTE.statusInfo,
  "--sdt-status-warn": PALETTE.statusWarn,
  "--sdt-status-danger": PALETTE.statusDanger,
  "--sdt-font-sans": TYPOGRAPHY.sans,
  "--sdt-font-mono": TYPOGRAPHY.mono,
  "--sdt-text-xs": TYPOGRAPHY.scale.xs,
  "--sdt-text-sm": TYPOGRAPHY.scale.sm,
  "--sdt-text-base": TYPOGRAPHY.scale.base,
  "--sdt-text-lg": TYPOGRAPHY.scale.lg,
  "--sdt-text-xl": TYPOGRAPHY.scale.xl,
  "--sdt-text-hero": TYPOGRAPHY.scale.hero,
  "--sdt-space-1": SPACING[1],
  "--sdt-space-2": SPACING[2],
  "--sdt-space-3": SPACING[3],
  "--sdt-space-4": SPACING[4],
  "--sdt-space-6": SPACING[6],
  "--sdt-space-8": SPACING[8],
  "--sdt-space-12": SPACING[12],
  "--sdt-touch-min": `${TOUCH_TARGET_MIN_PX}px`,
  "--sdt-touch-gap": `${TOUCH_TARGET_GAP_MIN_PX}px`,
  "--sdt-radius-sm": RADII.sm,
  "--sdt-radius-md": RADII.md,
  "--sdt-radius-lg": RADII.lg,
  "--sdt-radius-xl": RADII.xl,
  "--sdt-radius-pill": RADII.pill,
  "--sdt-duration-fast": `${MOTION.durationFastMs}ms`,
  "--sdt-duration-base": `${MOTION.durationBaseMs}ms`,
  "--sdt-easing-standard": MOTION.easingStandard,
};

export interface RgbColor {
  readonly r: number;
  readonly g: number;
  readonly b: number;
}

export interface HslColor {
  readonly h: number; // 0..360
  readonly s: number; // 0..100
  readonly l: number; // 0..100
}

export interface ContrastPairSpec {
  readonly id: string;
  readonly fg: string;
  readonly bg: string;
  readonly minRatio: number;
}

export interface ContrastAuditEntry extends ContrastPairSpec {
  readonly ratio: number;
  readonly passes: boolean;
}

/** Parse `#rgb` or `#rrggbb` into 0..255 RGB channels. Throws on malformed input. */
export function parseHexColor(hex: string): RgbColor {
  const cleaned = hex.trim().replace(/^#/, "");
  if (/^[0-9a-fA-F]{3}$/.test(cleaned)) {
    return {
      r: parseInt(cleaned[0] + cleaned[0], 16),
      g: parseInt(cleaned[1] + cleaned[1], 16),
      b: parseInt(cleaned[2] + cleaned[2], 16),
    };
  }
  if (/^[0-9a-fA-F]{6}$/.test(cleaned)) {
    return {
      r: parseInt(cleaned.slice(0, 2), 16),
      g: parseInt(cleaned.slice(2, 4), 16),
      b: parseInt(cleaned.slice(4, 6), 16),
    };
  }
  throw new Error(`Invalid hex color: "${hex}" (expected #rgb or #rrggbb)`);
}

/** Convert `#rgb` / `#rrggbb` to HSL (h in 0..360, s/l in 0..100). */
export function hexToHsl(hex: string): HslColor {
  const { r: r255, g: g255, b: b255 } = parseHexColor(hex);
  const r = r255 / 255;
  const g = g255 / 255;
  const b = b255 / 255;
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const delta = max - min;
  const l = (max + min) / 2;

  if (delta === 0) {
    return { h: 0, s: 0, l: l * 100 };
  }

  const s = delta / (1 - Math.abs(2 * l - 1));
  let h = 0;
  if (max === r) {
    h = ((g - b) / delta) % 6;
  } else if (max === g) {
    h = (b - r) / delta + 2;
  } else {
    h = (r - g) / delta + 4;
  }
  h = Math.round(h * 60);
  if (h < 0) h += 360;

  return { h, s: s * 100, l: l * 100 };
}

function linearizeChannel(channel255: number): number {
  const sRgb = channel255 / 255;
  // W3C WCAG 2.1 relative luminance linearization threshold (0.04045)
  return sRgb <= 0.04045 ? sRgb / 12.92 : ((sRgb + 0.055) / 1.055) ** 2.4;
}

/** Compute W3C WCAG 2.1 relative luminance in [0, 1]. */
export function relativeLuminance(hex: string): number {
  const { r, g, b } = parseHexColor(hex);
  return 0.2126 * linearizeChannel(r) + 0.7152 * linearizeChannel(g) + 0.0722 * linearizeChannel(b);
}

/** Compute W3C WCAG 2.1 contrast ratio in [1, 21]. Symmetric in fg/bg. */
export function contrastRatio(foregroundHex: string, backgroundHex: string): number {
  const l1 = relativeLuminance(foregroundHex);
  const l2 = relativeLuminance(backgroundHex);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

export function meetsWcagAA(foregroundHex: string, backgroundHex: string, largeText = false): boolean {
  const threshold = largeText ? WCAG_THRESHOLDS.AA_LARGE : WCAG_THRESHOLDS.AA_NORMAL;
  return contrastRatio(foregroundHex, backgroundHex) >= threshold;
}

export function meetsWcagAAA(foregroundHex: string, backgroundHex: string, largeText = false): boolean {
  const threshold = largeText ? WCAG_THRESHOLDS.AAA_LARGE : WCAG_THRESHOLDS.AAA_NORMAL;
  return contrastRatio(foregroundHex, backgroundHex) >= threshold;
}

export const REQUIRED_CONTRAST_PAIRS: readonly ContrastPairSpec[] = [
  { id: "primary-on-void", fg: PALETTE.textPrimary, bg: PALETTE.bgVoid, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "body-on-void", fg: PALETTE.textBody, bg: PALETTE.bgVoid, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "secondary-on-void", fg: PALETTE.textSecondary, bg: PALETTE.bgVoid, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "muted-on-void", fg: PALETTE.textMuted, bg: PALETTE.bgVoid, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "primary-on-surface", fg: PALETTE.textPrimary, bg: PALETTE.surface, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "body-on-surface", fg: PALETTE.textBody, bg: PALETTE.surface, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "muted-on-surface", fg: PALETTE.textMuted, bg: PALETTE.surface, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "body-on-elevated", fg: PALETTE.textBody, bg: PALETTE.surfaceElevated, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "muted-on-elevated", fg: PALETTE.textMuted, bg: PALETTE.surfaceElevated, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "cyan-on-void", fg: PALETTE.accentCyan, bg: PALETTE.bgVoid, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "cyan-on-surface", fg: PALETTE.accentCyan, bg: PALETTE.surface, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "teal-on-void", fg: PALETTE.accentTeal, bg: PALETTE.bgVoid, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "teal-on-surface", fg: PALETTE.accentTeal, bg: PALETTE.surface, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "primary-on-teal-strong", fg: PALETTE.textPrimary, bg: PALETTE.accentTealStrong, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "primary-on-teal-hover", fg: PALETTE.textPrimary, bg: PALETTE.accentTealHover, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "status-ok-on-surface", fg: PALETTE.statusOk, bg: PALETTE.surface, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "status-info-on-surface", fg: PALETTE.statusInfo, bg: PALETTE.surface, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "status-warn-on-surface", fg: PALETTE.statusWarn, bg: PALETTE.surface, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
  { id: "status-danger-on-surface", fg: PALETTE.statusDanger, bg: PALETTE.surface, minRatio: WCAG_THRESHOLDS.AA_NORMAL },
];

/** Evaluate all semantic palette pairs against WCAG 2.1 AA thresholds. */
export function evaluatePaletteContrast(): {
  readonly passed: boolean;
  readonly entries: readonly ContrastAuditEntry[];
  readonly failures: readonly ContrastAuditEntry[];
} {
  const entries: ContrastAuditEntry[] = REQUIRED_CONTRAST_PAIRS.map((spec) => {
    const ratio = Number(contrastRatio(spec.fg, spec.bg).toFixed(2));
    return { ...spec, ratio, passes: ratio >= spec.minRatio };
  });
  const failures = entries.filter((e) => !e.passes);
  return { passed: failures.length === 0, entries, failures };
}
