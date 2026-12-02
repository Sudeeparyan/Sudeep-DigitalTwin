/**
 * Pure static UI anti-slop analyzer (SDT-UI-006; F-13, F-34, F-35, F-38).
 * Zero filesystem/DOM dependencies so it runs identically in Vitest, Vite, and Node 24 CLI scripts.
 */
import { hexToHsl, TOUCH_TARGET_MIN_PX } from "./tokens.ts";

export type SlopSeverity = "error" | "warning";

export type SlopRuleId =
  | "slop-buzzword"
  | "slop-purple-gradient"
  | "slop-emoji-bullets"
  | "slop-low-contrast-glass"
  | "slop-inline-style-overload"
  | "slop-missing-reduced-motion"
  | "slop-small-touch-target"
  | "slop-unlabelled-icon-button";

export interface SlopFinding {
  readonly ruleId: SlopRuleId;
  readonly severity: SlopSeverity;
  readonly file: string;
  readonly line: number;
  readonly message: string;
  readonly snippet: string;
}

export interface SlopWaiver {
  readonly file: string;
  readonly ruleId: SlopRuleId;
  readonly match?: string;
  readonly reason: string;
}

export interface WaivedSlopFinding {
  readonly finding: SlopFinding;
  readonly waiver: SlopWaiver;
}

export interface AntiSlopOptions {
  readonly maxInlineStylesPerFile?: number;
  readonly minTouchTargetPx?: number;
  readonly waivers?: readonly SlopWaiver[];
}

export interface SourceInput {
  readonly file: string;
  readonly content: string;
}

export interface AntiSlopReport {
  readonly passed: boolean;
  readonly findings: readonly SlopFinding[];
  readonly waived: readonly WaivedSlopFinding[];
  readonly errorCount: number;
  readonly warningCount: number;
}

export const DEFAULT_MAX_INLINE_STYLES = 4;

/** Banned AI marketing cliché words & stock phrases (taste-skill copy-tells.md + DESIGN.md). */
export const BANNED_BUZZWORDS: readonly string[] = [
  "delve",
  "tapestry",
  "testament to",
  "embark",
  "multifaceted",
  "paradigm",
  "myriad",
  "plethora",
  "meticulous",
  "supercharge",
  "turbocharge",
  "seamless",
  "seamlessly",
  "effortless",
  "cutting-edge",
  "revolutionary",
  "transformative",
  "holistic",
  "next-level",
  "next-generation",
  "world-class",
  "best-in-class",
  "game-changer",
  "game-changing",
  "state-of-the-art",
  "bespoke",
  "synergy",
  "reimagine",
  "unparalleled",
  "unrivalled",
  "unlock the power",
  "in today's fast-paced world",
  "look no further",
  "one-stop shop",
  "at your fingertips",
  "say goodbye to",
  "lorem ipsum",
];

const BUZZWORD_RE = new RegExp(
  `\\b(${BANNED_BUZZWORDS.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})\\b`,
  "gi",
);

const PURPLE_TAILWIND_GRADIENT_RE =
  /\b(?:from|via|to)-(?:purple|violet|indigo|fuchsia)-\d{2,3}\b/gi;

const PURPLE_COLOR_NAME_RE =
  /\b(?:purple|violet|indigo|fuchsia|magenta|rebeccapurple|blueviolet|mediumpurple|darkviolet|lavender|plum|orchid)\b/i;

const CSS_GRADIENT_RE = /(?:linear|radial|conic)-gradient\s*\([^;{}]+\)/gi;

const EMOJI_BULLET_RE =
  /(?:<li\b[^>]*>\s*|(?:^|\n)\s*(?:[-*•]\s*)?)(?:🚀|✨|🔥|💡|🎯|⚡|🌟|🎉|🤖|💎|🧠|🌈)/gu;

const INLINE_STYLE_RE = /\bstyle\s*=\s*\{\{/g;

const INTERACTIVE_SELECTOR_RE =
  /(?:^|[\s,+>~])(?:button|a|input|select|textarea)(?=[\s.,:#[>+~]|$)|\[role\s*=\s*["']?button["']?\]|\.(?:[\w-]*-(?:btn|button|tab|close|chip|link|toggle|launcher)|btn|button|tab|close|chip|toggle|launcher)(?=[\s.,:#[>+~]|$)/i;

const NON_INTERACTIVE_DECORATION_RE =
  /\.(?:[\w-]*-(?:badge|dot|icon|sr-only|visually-hidden)|sr-only|visually-hidden)\b/i;

function normalizeNewlines(text: string): string {
  return text.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
}

function normalizePosix(file: string): string {
  return file.replace(/\\/g, "/");
}

function lineNumberAt(text: string, offset: number): number {
  let line = 1;
  for (let i = 0; i < offset && i < text.length; i++) {
    if (text.charCodeAt(i) === 10) line += 1;
  }
  return line;
}

/** Replace block & single-line comments with spaces/newlines while preserving line numbers. */
function stripCommentsPreservingLines(source: string, isCss: boolean): string {
  let out = source.replace(/\/\*[\s\S]*?\*\//g, (m) => m.replace(/[^\n]/g, " "));
  if (!isCss) {
    // Strip // comments only when not preceded by `:` (preserves `https://`)
    out = out.replace(/(^|[^:\\])\/\/[^\n]*/g, (m, prefix: string) => prefix + " ".repeat(m.length - prefix.length));
  }
  return out;
}

function isPurpleHex(hex: string): boolean {
  try {
    const { h, s, l } = hexToHsl(hex);
    // Purple / violet / indigo / fuchsia band: hue 245..315 deg with visible saturation and non-void luminance.
    return h >= 245 && h <= 315 && s >= 30 && l >= 18 && l <= 88;
  } catch {
    return false;
  }
}

function checkPurpleGradients(clean: string, file: string, out: SlopFinding[]): void {
  for (const m of clean.matchAll(CSS_GRADIENT_RE)) {
    const expr = m[0];
    const index = m.index ?? 0;
    const namedHit = PURPLE_COLOR_NAME_RE.exec(expr);
    const hexHits = [...expr.matchAll(/#[0-9a-fA-F]{3,6}\b/g)]
      .map((h) => h[0])
      .filter((h) => (h.length === 4 || h.length === 7) && isPurpleHex(h));

    if (namedHit || hexHits.length > 0) {
      const detail = namedHit ? namedHit[0] : hexHits.join(", ");
      out.push({
        ruleId: "slop-purple-gradient",
        severity: "error",
        file,
        line: lineNumberAt(clean, index),
        message: `Banned purple/indigo cliché gradient (${detail}). Use Deep Space Slate & Telemetry Cyan tokens.`,
        snippet: expr.trim().slice(0, 120),
      });
    }
  }

  for (const m of clean.matchAll(PURPLE_TAILWIND_GRADIENT_RE)) {
    const index = m.index ?? 0;
    out.push({
      ruleId: "slop-purple-gradient",
      severity: "error",
      file,
      line: lineNumberAt(clean, index),
      message: `Banned purple/indigo Tailwind gradient utility "${m[0]}".`,
      snippet: m[0],
    });
  }
}

function checkBuzzwords(clean: string, file: string, out: SlopFinding[]): void {
  const lines = clean.split("\n");
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const matches = [...line.matchAll(BUZZWORD_RE)];
    if (matches.length === 0) continue;
    const unique = [...new Set(matches.map((m) => m[0].toLowerCase()))];
    out.push({
      ruleId: "slop-buzzword",
      severity: "error",
      file,
      line: i + 1,
      message: `Banned cliché buzzword(s): ${unique.join(", ")}. Replace with plain engineering facts.`,
      snippet: line.trim().slice(0, 120),
    });
  }
}

function checkEmojiBullets(clean: string, file: string, out: SlopFinding[]): void {
  for (const m of clean.matchAll(EMOJI_BULLET_RE)) {
    const index = m.index ?? 0;
    out.push({
      ruleId: "slop-emoji-bullets",
      severity: "error",
      file,
      line: lineNumberAt(clean, index),
      message: "Decorative emoji bullet spam detected. Use clean typography or semantic icons.",
      snippet: m[0].trim().slice(0, 80),
    });
  }
}

function checkInlineStyleOverload(clean: string, file: string, maxInline: number, out: SlopFinding[]): void {
  const matches = [...clean.matchAll(INLINE_STYLE_RE)];
  if (matches.length > maxInline) {
    const firstIndex = matches[0].index ?? 0;
    out.push({
      ruleId: "slop-inline-style-overload",
      severity: "error",
      file,
      line: lineNumberAt(clean, firstIndex),
      message: `Inline style={{}} overload (${matches.length} occurrences, max ${maxInline}). Move styles to CSS classes & theme tokens.`,
      snippet: `${matches.length} inline style={{}} blocks in ${file}`,
    });
  }
}

function checkUnlabelledIconButtons(clean: string, file: string, out: SlopFinding[]): void {
  const buttonRe = /<button\b([^>]*)>([\s\S]*?)<\/button>/gi;
  for (const m of clean.matchAll(buttonRe)) {
    const attrs = m[1] ?? "";
    const inner = m[2] ?? "";
    const index = m.index ?? 0;

    if (/\b(?:aria-label|aria-labelledby|title)\s*=/.test(attrs)) continue;

    // If inner content has JSX expressions `{...}` (e.g. dynamic label text `{tab.label}`), assume labelled unless it's purely icon tags.
    const withoutSvg = inner.replace(/<svg\b[\s\S]*?<\/svg>/gi, "");
    const withoutIconTags = withoutSvg.replace(/<[A-Z][\w.]*Icon\b[^>]*\/?>/g, "");
    const textOnly = withoutIconTags.replace(/<[^>]+>/g, "").trim();

    // Has readable alphanumeric text or JSX interpolation -> acceptable visible label
    if (/[A-Za-z0-9]/.test(textOnly) || /\{[^}]*[A-Za-z0-9][^}]*\}/.test(withoutIconTags)) {
      continue;
    }

    out.push({
      ruleId: "slop-unlabelled-icon-button",
      severity: "error",
      file,
      line: lineNumberAt(clean, index),
      message: "Icon-only <button> is missing an accessible name (aria-label, aria-labelledby, or visible text).",
      snippet: m[0].replace(/\s+/g, " ").trim().slice(0, 120),
    });
  }
}

interface CssBlock {
  readonly selector: string;
  readonly body: string;
  readonly bodyOffset: number;
}

/** Extract leaf CSS declaration blocks (descends into @media / @supports / @layer, skips @keyframes). */
function extractCssBlocks(css: string, baseOffset = 0): CssBlock[] {
  const blocks: CssBlock[] = [];
  let i = 0;
  const len = css.length;

  while (i < len) {
    // Skip whitespace
    while (i < len && /\s/.test(css[i])) i += 1;
    if (i >= len) break;

    const headerStart = i;
    while (i < len && css[i] !== "{" && css[i] !== ";") i += 1;
    if (i >= len) break;
    if (css[i] === ";") {
      i += 1;
      continue;
    }

    const selector = css.slice(headerStart, i).trim();
    const bodyStart = i + 1;
    let depth = 1;
    i = bodyStart;
    while (i < len && depth > 0) {
      if (css[i] === "{") depth += 1;
      else if (css[i] === "}") depth -= 1;
      i += 1;
    }
    const bodyEnd = i - 1;
    const body = css.slice(bodyStart, bodyEnd);

    if (/^@(?:media|supports|layer|container)\b/i.test(selector)) {
      blocks.push(...extractCssBlocks(body, baseOffset + bodyStart));
    } else if (/^@(?:-webkit-)?keyframes\b/i.test(selector)) {
      // Skip keyframe steps
    } else if (!selector.startsWith("@")) {
      blocks.push({ selector, body, bodyOffset: baseOffset + bodyStart });
    }
  }
  return blocks;
}

function checkCssRules(clean: string, file: string, minTouchPx: number, out: SlopFinding[]): void {
  // 1. Keyframes without prefers-reduced-motion
  const keyframesMatch = /@(?:-webkit-)?keyframes\s+([\w-]+)/i.exec(clean);
  if (keyframesMatch) {
    const hasReducedMotion = /@media\s*[^{]*prefers-reduced-motion\s*:\s*reduce/i.test(clean);
    if (!hasReducedMotion) {
      out.push({
        ruleId: "slop-missing-reduced-motion",
        severity: "error",
        file,
        line: lineNumberAt(clean, keyframesMatch.index),
        message: `@keyframes "${keyframesMatch[1]}" declared without a @media (prefers-reduced-motion: reduce) fallback.`,
        snippet: keyframesMatch[0],
      });
    }
  }

  // 2. Parse CSS declaration blocks for low-contrast glassmorphism and small touch targets
  const blocks = extractCssBlocks(clean);
  for (const block of blocks) {
    // Low-contrast glassmorphism: backdrop-filter: blur(...) + translucent alpha background
    if (/backdrop-filter\s*:\s*[^;]*blur\s*\(/i.test(block.body)) {
      const bgRgba = /background(?:-color)?\s*:\s*[^;]*rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([0-9.]+)\s*\)/i.exec(
        block.body,
      );
      if (bgRgba) {
        const r = Number(bgRgba[1]);
        const g = Number(bgRgba[2]);
        const b = Number(bgRgba[3]);
        const alpha = Number(bgRgba[4]);
        const isLightGlass = r >= 180 && g >= 180 && b >= 180 && alpha < 0.7;
        const isUltraTranslucent = alpha < 0.5;
        if (isLightGlass || isUltraTranslucent) {
          out.push({
            ruleId: "slop-low-contrast-glass",
            severity: "error",
            file,
            line: lineNumberAt(clean, block.bodyOffset + bgRgba.index),
            message: `Low-contrast glassmorphism in "${block.selector}" (rgba alpha ${alpha} with backdrop-filter blur). Use opaque/high-alpha Deep Space Slate backing.`,
            snippet: `${block.selector} { ${bgRgba[0].trim()} }`.slice(0, 120),
          });
        }
      }
    }

    // Small touch target check on interactive selectors
    const selectors = block.selector.split(",").map((s) => s.trim());
    const interactiveSelectors = selectors.filter(
      (s) => INTERACTIVE_SELECTOR_RE.test(s) && !NON_INTERACTIVE_DECORATION_RE.test(s),
    );
    if (interactiveSelectors.length === 0) continue;

    // Ignore visually-hidden 1px utility rules
    if (/clip\s*:\s*rect\(\s*0/i.test(block.body)) continue;

    const dimRe = /\b(min-height|height|min-width|width)\s*:\s*(\d+(?:\.\d+)?)px\b/gi;
    for (const dm of block.body.matchAll(dimRe)) {
      const prop = dm[1].toLowerCase();
      const px = Number(dm[2]);
      if (px > 0 && px < minTouchPx) {
        out.push({
          ruleId: "slop-small-touch-target",
          severity: "error",
          file,
          line: lineNumberAt(clean, block.bodyOffset + (dm.index ?? 0)),
          message: `Interactive touch target "${interactiveSelectors[0]}" declares ${prop}: ${px}px (< ${minTouchPx}px minimum).`,
          snippet: `${interactiveSelectors[0]} { ${dm[0]} }`.slice(0, 120),
        });
      }
    }
  }
}

/** Analyze a single source file (CSS, TSX, JSX, HTML, or TS) for anti-slop violations. */
export function analyzeSource(
  source: string,
  filePath: string,
  options: AntiSlopOptions = {},
): readonly SlopFinding[] {
  const file = normalizePosix(filePath);
  const normalized = normalizeNewlines(source);
  const ext = file.slice(file.lastIndexOf(".")).toLowerCase();
  const isCss = ext === ".css";
  const isMarkup = ext === ".tsx" || ext === ".jsx" || ext === ".html" || ext === ".htm";
  const maxInline = options.maxInlineStylesPerFile ?? DEFAULT_MAX_INLINE_STYLES;
  const minTouchPx = options.minTouchTargetPx ?? TOUCH_TARGET_MIN_PX;

  const clean = stripCommentsPreservingLines(normalized, isCss);
  const findings: SlopFinding[] = [];

  // Purple-indigo gradients apply everywhere (CSS, TSX Tailwind classes, inline styles)
  checkPurpleGradients(clean, file, findings);

  if (isCss) {
    checkCssRules(clean, file, minTouchPx, findings);
  }

  if (isMarkup) {
    checkBuzzwords(clean, file, findings);
    checkEmojiBullets(clean, file, findings);
    checkInlineStyleOverload(clean, file, maxInline, findings);
    checkUnlabelledIconButtons(clean, file, findings);

    // Also inspect any embedded <style> blocks inside HTML files
    for (const styleMatch of clean.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/gi)) {
      const cssBody = styleMatch[1] ?? "";
      checkCssRules(cssBody, file, minTouchPx, findings);
    }
  }

  return findings;
}

function matchesWaiver(finding: SlopFinding, waiver: SlopWaiver): boolean {
  if (normalizePosix(waiver.file) !== normalizePosix(finding.file)) return false;
  if (waiver.ruleId !== finding.ruleId) return false;
  if (waiver.match) {
    const haystack = `${finding.message} ${finding.snippet}`.toLowerCase();
    return haystack.includes(waiver.match.toLowerCase());
  }
  return true;
}

/** Analyze a collection of source files and apply any explicit tracked waivers. */
export function analyzeFiles(
  files: readonly SourceInput[],
  options: AntiSlopOptions = {},
): AntiSlopReport {
  const waivers = options.waivers ?? [];
  const findings: SlopFinding[] = [];
  const waived: WaivedSlopFinding[] = [];

  for (const item of files) {
    const fileFindings = analyzeSource(item.content, item.file, options);
    for (const f of fileFindings) {
      const matched = waivers.find((w) => matchesWaiver(f, w));
      if (matched) {
        waived.push({ finding: f, waiver: matched });
      } else {
        findings.push(f);
      }
    }
  }

  const errorCount = findings.filter((f) => f.severity === "error").length;
  const warningCount = findings.filter((f) => f.severity === "warning").length;

  return {
    passed: errorCount === 0,
    findings,
    waived,
    errorCount,
    warningCount,
  };
}
