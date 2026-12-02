import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  analyzeFiles,
  analyzeSource,
  CSS_CUSTOM_PROPERTIES,
  contrastRatio,
  evaluatePaletteContrast,
  hexToHsl,
  meetsWcagAA,
  meetsWcagAAA,
  PALETTE,
  parseHexColor,
  relativeLuminance,
  TOUCH_TARGET_MIN_PX,
} from "../src/hud/theme/index.ts";

const TEST_DIR = path.dirname(fileURLToPath(import.meta.url));
const APP_DIR = path.resolve(TEST_DIR, "..");

const normalizeLf = (s: string) => s.replace(/\r\n/g, "\n");

describe("WCAG 2.1 contrast & color math (tokens.ts)", () => {
  it("parses 3-digit and 6-digit hex colors and rejects malformed values", () => {
    expect(parseHexColor("#fff")).toEqual({ r: 255, g: 255, b: 255 });
    expect(parseHexColor("#0b1120")).toEqual({ r: 11, g: 17, b: 32 });
    expect(parseHexColor("5EEAD4")).toEqual({ r: 94, g: 234, b: 212 });
    expect(() => parseHexColor("#12345")).toThrow(/Invalid hex color/);
    expect(() => parseHexColor("not-a-color")).toThrow(/Invalid hex color/);
  });

  it("computes exact WCAG 2.1 relative luminance and contrast ratio bounds", () => {
    expect(relativeLuminance("#000000")).toBeCloseTo(0, 6);
    expect(relativeLuminance("#ffffff")).toBeCloseTo(1, 6);
    expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 5);
    expect(contrastRatio("#0b1120", "#0b1120")).toBeCloseTo(1, 5);
    // Contrast ratio is symmetric
    expect(contrastRatio(PALETTE.accentCyan, PALETTE.bgVoid)).toBeCloseTo(
      contrastRatio(PALETTE.bgVoid, PALETTE.accentCyan),
      6,
    );
  });

  it("distinguishes AA normal (4.5:1), AA large (3.0:1), and AAA (7.0:1)", () => {
    expect(meetsWcagAA("#f8fafc", "#0b1120")).toBe(true);
    expect(meetsWcagAAA("#f8fafc", "#0b1120")).toBe(true);
    // Low-contrast slate-on-slate fails both AA normal and AA large
    expect(meetsWcagAA("#334155", "#1e293b")).toBe(false);
    expect(meetsWcagAA("#334155", "#1e293b", true)).toBe(false);
    // Mid-contrast pair (~3.5:1) fails AA normal but passes AA large
    expect(meetsWcagAA("#64748b", "#0f172a", false)).toBe(false);
    expect(meetsWcagAA("#64748b", "#0f172a", true)).toBe(true);
  });

  it("converts purple hexes into the 245..315 degree hue band while keeping Deep Space Slate outside", () => {
    const indigo = hexToHsl("#6366f1");
    expect(indigo.h).toBeGreaterThanOrEqual(235);
    const violet = hexToHsl("#8b5cf6");
    expect(violet.h).toBeGreaterThanOrEqual(245);
    expect(violet.h).toBeLessThanOrEqual(315);
    const deepSlate = hexToHsl(PALETTE.bgVoid);
    expect(deepSlate.h).toBeLessThan(245);
  });
});

describe("Theme token & DESIGN.md invariants", () => {
  it("passes WCAG 2.1 AA (>= 4.5:1) on every semantic palette pair", () => {
    const audit = evaluatePaletteContrast();
    expect(audit.failures).toEqual([]);
    expect(audit.passed).toBe(true);
    expect(audit.entries.length).toBeGreaterThanOrEqual(15);
    for (const entry of audit.entries) {
      expect(entry.ratio).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("enforces the 44px touch target constant and 1:1 token parity in tokens.css", () => {
    expect(TOUCH_TARGET_MIN_PX).toBe(44);
    const tokensCss = normalizeLf(
      fs.readFileSync(path.join(APP_DIR, "src/hud/theme/tokens.css"), "utf8"),
    );
    for (const [prop, value] of Object.entries(CSS_CUSTOM_PROPERTIES)) {
      expect(tokensCss).toContain(`${prop}: ${value};`);
    }
    expect(tokensCss).toMatch(/@media\s*\(prefers-reduced-motion:\s*reduce\)/);
  });

  it("keeps theme files completely clean under the anti-slop analyzer", () => {
    const tokensCss = normalizeLf(
      fs.readFileSync(path.join(APP_DIR, "src/hud/theme/tokens.css"), "utf8"),
    );
    const tokensTs = normalizeLf(
      fs.readFileSync(path.join(APP_DIR, "src/hud/theme/tokens.ts"), "utf8"),
    );
    const report = analyzeFiles([
      { file: "apps/world/src/hud/theme/tokens.css", content: tokensCss },
      { file: "apps/world/src/hud/theme/tokens.ts", content: tokensTs },
    ]);
    expect(report.findings).toEqual([]);
    expect(report.passed).toBe(true);
  });

  it("documents core visual rules in apps/world/DESIGN.md", () => {
    const designMd = normalizeLf(fs.readFileSync(path.join(APP_DIR, "DESIGN.md"), "utf8"));
    expect(designMd).toContain("Deep Space Slate");
    expect(designMd).toContain("Telemetry Cyan");
    expect(designMd).toContain("44px");
    expect(designMd).toContain("prefers-reduced-motion");
    expect(designMd).toContain("4.5:1");
    expect(designMd).toContain("slop-purple-gradient");
  });
});

describe("Anti-slop static analyzer (antiSlop.ts)", () => {
  it("flags banned cliché buzzwords in JSX copy while ignoring code comments", () => {
    const cleanWithComment = `
// Do not use revolutionary synergy buzzwords in UI copy.
export function CleanCard() {
  return <section><h2>Command Nexus</h2><p>232 public repositories indexed.</p></section>;
}
`;
    expect(analyzeSource(cleanWithComment, "src/CleanCard.tsx")).toEqual([]);

    const slop = `
export function SlopCard() {
  return <p>Unlock the power of our revolutionary, seamless AI synergy.</p>;
}
`;
    const findings = analyzeSource(slop, "src/SlopCard.tsx");
    expect(findings.some((f) => f.ruleId === "slop-buzzword")).toBe(true);
  });

  it("flags purple-indigo gradients (CSS hex, named colors, Tailwind) while allowing Deep Space Slate gradients", () => {
    const slateCss = `.hero { background: linear-gradient(145deg, #111a2e 0%, #0f172a 60%, #0b1120 100%); }`;
    expect(analyzeSource(slateCss, "src/hero.css")).toEqual([]);

    const purpleHexCss = `.hero { background: linear-gradient(135deg, #7c3aed 0%, #a855f7 100%); }`;
    expect(analyzeSource(purpleHexCss, "src/slop.css").map((f) => f.ruleId)).toContain(
      "slop-purple-gradient",
    );

    const purpleNamedCss = `.hero { background: radial-gradient(circle, purple, indigo); }`;
    expect(analyzeSource(purpleNamedCss, "src/slop2.css").map((f) => f.ruleId)).toContain(
      "slop-purple-gradient",
    );

    const purpleTailwindTsx = `export const Hero = () => <div className="bg-gradient-to-r from-purple-500 to-indigo-600">Hi</div>;`;
    expect(analyzeSource(purpleTailwindTsx, "src/Hero.tsx").map((f) => f.ruleId)).toContain(
      "slop-purple-gradient",
    );
  });

  it("flags emoji bullet spam", () => {
    const slop = `export const List = () => <ul><li>🚀 Fast builds</li><li>✨ Magic UI</li></ul>;`;
    const findings = analyzeSource(slop, "src/List.tsx");
    expect(findings.filter((f) => f.ruleId === "slop-emoji-bullets").length).toBe(2);
  });

  it("flags low-contrast glassmorphism while allowing high-opacity slate panels", () => {
    const goodGlass = `.panel { background: rgba(11, 17, 32, 0.94); backdrop-filter: blur(16px); }`;
    expect(analyzeSource(goodGlass, "src/panel.css")).toEqual([]);

    const badGlass = `.card { background: rgba(255, 255, 255, 0.12); backdrop-filter: blur(14px); }`;
    expect(analyzeSource(badGlass, "src/bad.css").map((f) => f.ruleId)).toContain(
      "slop-low-contrast-glass",
    );
  });

  it("flags inline style={{}} overload (> 4) while allowing <= 4 runtime coordinate transforms", () => {
    const okDynamic = `
export const Overlay = ({ x, y }: { x: number; y: number }) => (
  <div>
    <div style={{ left: x }} />
    <div style={{ top: y }} />
    <span style={{ transform: "translate(0, 0)" }}>Label</span>
  </div>
);
`;
    expect(analyzeSource(okDynamic, "src/Overlay.tsx")).toEqual([]);

    const overloaded = `
export const Mess = () => (
  <div>
    <div style={{ a: 1 }} />
    <div style={{ b: 2 }} />
    <div style={{ c: 3 }} />
    <div style={{ d: 4 }} />
    <div style={{ e: 5 }} />
  </div>
);
`;
    expect(analyzeSource(overloaded, "src/Mess.tsx").map((f) => f.ruleId)).toContain(
      "slop-inline-style-overload",
    );
  });

  it("requires prefers-reduced-motion whenever @keyframes are declared", () => {
    const missingReduced = `
@keyframes floatUp { from { opacity: 0; } to { opacity: 1; } }
.card { animation: floatUp 300ms ease; }
`;
    expect(analyzeSource(missingReduced, "src/anim.css").map((f) => f.ruleId)).toContain(
      "slop-missing-reduced-motion",
    );

    const withReduced = `
@keyframes floatUp { from { opacity: 0; } to { opacity: 1; } }
.card { animation: floatUp 300ms ease; }
@media (prefers-reduced-motion: reduce) {
  .card { animation: none; }
}
`;
    expect(analyzeSource(withReduced, "src/anim-ok.css")).toEqual([]);
  });

  it("flags interactive touch targets < 44px while passing >= 44px and decorative dots", () => {
    const cleanCss = `
.action-btn { min-height: 44px; min-width: 44px; }
.status-dot { width: 8px; height: 8px; }
`;
    expect(analyzeSource(cleanCss, "src/clean.css")).toEqual([]);

    const tinyBtnCss = `
button.compact { min-height: 32px; }
.nav-link { height: 36px; }
`;
    const findings = analyzeSource(tinyBtnCss, "src/tiny.css");
    expect(findings.filter((f) => f.ruleId === "slop-small-touch-target").length).toBe(2);
  });

  it("flags unlabelled icon-only buttons while passing labelled or text buttons", () => {
    const cleanTsx = `
export const Controls = () => (
  <div>
    <button type="button">Launch</button>
    <button type="button" aria-label="Close drawer">✕</button>
    <button type="button" aria-label="Settings"><svg><path d="M0 0" /></svg></button>
  </div>
);
`;
    expect(analyzeSource(cleanTsx, "src/Controls.tsx")).toEqual([]);

    const unlabelledTsx = `
export const BadControls = () => (
  <div>
    <button type="button">✕</button>
    <button type="button"><svg><circle r="4" /></svg></button>
  </div>
);
`;
    const findings = analyzeSource(unlabelledTsx, "src/BadControls.tsx");
    expect(findings.filter((f) => f.ruleId === "slop-unlabelled-icon-button").length).toBe(2);
  });

  it("normalizes CRLF and LF identically for cross-platform line reporting", () => {
    const lf = "export const X = () => (\n  <button type=\"button\">✕</button>\n);\n";
    const crlf = lf.replace(/\n/g, "\r\n");
    expect(analyzeSource(crlf, "src/X.tsx")).toEqual(analyzeSource(lf, "src/X.tsx"));
  });
});
