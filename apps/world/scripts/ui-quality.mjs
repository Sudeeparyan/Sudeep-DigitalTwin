#!/usr/bin/env node
/**
 * Automated UI Quality Gate (SDT-UI-006; F-13, F-34, F-35, F-38).
 *
 * Runs three checks:
 *   1. Design-token WCAG 2.1 AA contrast verification (`tokens.ts`).
 *   2. Static anti-slop scan across `apps/world/src/hud/`, `apps/world/src/portfolio2d/`, and `apps/world/src/hub/`.
 *   3. Playwright + `axe-core` WCAG 2.1 AA audit on `/`, `/#portfolio`, and `/#hub` at 1440x900 and 390x844.
 *
 * Usage:
 *   node apps/world/scripts/ui-quality.mjs               # run gate against built apps/world/dist
 *   node apps/world/scripts/ui-quality.mjs --self-test   # run gate + prove planted slop & a11y errors FAIL
 *   node apps/world/scripts/ui-quality.mjs --static-only # run contrast + anti-slop only (no browser)
 */
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { startPreview } from "./lib/preview.mjs";
import { analyzeFiles } from "../src/hud/theme/antiSlop.ts";
import { evaluatePaletteContrast } from "../src/hud/theme/tokens.ts";

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const APP_DIR = path.resolve(SCRIPT_DIR, "..");
const REPO_ROOT = path.resolve(APP_DIR, "..", "..");
const require = createRequire(import.meta.url);
const AXE_SCRIPT_PATH = require.resolve("axe-core/axe.min.js");

const SCAN_DIRS = [
  "apps/world/src/hud",
  "apps/world/src/portfolio2d",
  "apps/world/src/hub",
];

const SCAN_EXTS = new Set([".ts", ".tsx", ".js", ".jsx", ".css", ".html"]);

/**
 * Strictly scoped baseline waivers for pre-existing code outside SDT-UI-006 touches.
 * Every waiver matches an exact repo-relative file + ruleId + snippet token; any new finding fails immediately.
 */
const BASELINE_STATIC_WAIVERS = [
  {
    file: "apps/world/src/hud/twin/TwinPanel.tsx",
    ruleId: "slop-buzzword",
    match: "seamlessly",
    reason: "Pre-existing empty-state copy from SDT-UI-001 (outside SDT-UI-006 touches); tracked for copy follow-up.",
  },
  {
    file: "apps/world/src/hud/twin/twin.css",
    ruleId: "slop-small-touch-target",
    match: ".twin-close",
    reason: "Pre-existing 40px drawer close button from SDT-UI-001 (outside SDT-UI-006 touches); bump to 44px on next HUD pass.",
  },
  {
    file: "apps/world/src/hud/twin/twin.css",
    ruleId: "slop-small-touch-target",
    match: ".twin-tab",
    reason: "Pre-existing 40px/36px tab controls from SDT-UI-001 (outside SDT-UI-006 touches); bump to 44px on next HUD pass.",
  },
  {
    file: "apps/world/src/hud/twin/twin.css",
    ruleId: "slop-small-touch-target",
    match: ".twin-chip",
    reason: "Pre-existing 36px prompt starter chip from SDT-UI-001 (outside SDT-UI-006 touches); bump to 44px on next HUD pass.",
  },
  {
    file: "apps/world/src/hud/twin/twin.css",
    ruleId: "slop-small-touch-target",
    match: ".twin-btn",
    reason: "Pre-existing 42px secondary button from SDT-UI-001 (outside SDT-UI-006 touches); bump to 44px on next HUD pass.",
  },
  {
    file: "apps/world/src/hub/hub.css",
    ruleId: "slop-small-touch-target",
    match: ".hubpage button",
    reason: "Pre-existing 40px button from SDT-HUB-004 (outside SDT-UI-006 touches); bump to 44px on next Hub pass.",
  },
  {
    file: "apps/world/src/portfolio2d/portfolio2d.css",
    ruleId: "slop-small-touch-target",
    match: ".p2d-nav-anchors a",
    reason: "Pre-existing 40px nav anchor from SDT-UI-002 (outside SDT-UI-006 touches); bump to 44px on next Portfolio pass.",
  },
];

/**
 * Strictly scoped baseline axe-core waivers for pre-existing WCAG 2.5.3 aria-label mismatches
 * in Hud.tsx and HubPage.tsx (outside SDT-UI-006 touches). All WCAG 2.1 AA rules remain enabled.
 */
const BASELINE_A11Y_WAIVERS = [
  {
    route: "world",
    ruleId: "label-content-name-mismatch",
    htmlIncludes: 'aria-label="Switch placeholder avatar look"',
    reason: "Pre-existing Hud.tsx button aria-label vs 'Look A' text (outside SDT-UI-006 touches); align on Coordinator pass.",
  },
  {
    route: "hub",
    ruleId: "label-content-name-mismatch",
    htmlIncludes: 'aria-label="Copy the command that hands ',
    reason: "Pre-existing HubPage.tsx skill copy button aria-label vs 'Copy use command' text (outside SDT-UI-006 touches).",
  },
];

const VIEWPORTS = [
  { name: "desktop-1440x900", viewport: { width: 1440, height: 900 } },
  { name: "mobile-390x844", viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true },
];

const ROUTES = [
  { name: "world", path: "", waitSelector: ".hud-title, .fallback" },
  { name: "portfolio", path: "#portfolio", waitSelector: "#portfolio-main" },
  { name: "hub", path: "#hub", waitSelector: ".skills li" },
];

const WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];

const toPosix = (p) => p.split(path.sep).join("/");

function collectFiles(relDir) {
  const absDir = path.join(REPO_ROOT, relDir);
  if (!fs.existsSync(absDir)) return [];
  const results = [];
  const walk = (dir) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const abs = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(abs);
      } else if (entry.isFile()) {
        const ext = path.extname(entry.name).toLowerCase();
        if (!SCAN_EXTS.has(ext)) continue;
        const rel = toPosix(path.relative(REPO_ROOT, abs));
        // Skip the rule definition catalog itself so its banned-word list does not self-trigger.
        if (rel === "apps/world/src/hud/theme/antiSlop.ts") continue;
        results.push({ file: rel, content: fs.readFileSync(abs, "utf8") });
      }
    }
  };
  walk(absDir);
  return results;
}

async function launchBrowserCrossPlatform() {
  if (process.platform === "win32") {
    const args = ["--use-angle=d3d11", "--ignore-gpu-blocklist", "--enable-gpu"];
    try {
      return await chromium.launch({ args });
    } catch (error) {
      console.warn(`bundled Chromium unavailable (${String(error).split("\n")[0]}); falling back to installed Edge`);
      return chromium.launch({ channel: "msedge", args });
    }
  }
  return chromium.launch();
}

function isWaivedAxeNode(routeName, ruleId, node) {
  const html = String(node.html ?? "");
  return BASELINE_A11Y_WAIVERS.some(
    (w) => w.route === routeName && w.ruleId === ruleId && html.includes(w.htmlIncludes),
  );
}

async function runAxeOnPage(page, routeName, applyWaivers = true) {
  await page.addScriptTag({ path: AXE_SCRIPT_PATH });
  const results = await page.evaluate(
    async (tags) =>
      window.axe.run(document, {
        runOnly: { type: "tag", values: tags },
      }),
    WCAG_TAGS,
  );

  const violations = [];
  const waived = [];

  for (const v of results.violations) {
    const unwaivedNodes = [];
    for (const node of v.nodes) {
      if (applyWaivers && isWaivedAxeNode(routeName, v.id, node)) {
        waived.push({ ruleId: v.id, target: node.target.join(" ") });
      } else {
        unwaivedNodes.push(node);
      }
    }
    if (unwaivedNodes.length > 0) {
      violations.push({
        id: v.id,
        impact: v.impact,
        help: v.help,
        nodeCount: unwaivedNodes.length,
        sample: unwaivedNodes[0].html.slice(0, 140),
      });
    }
  }

  return {
    passes: results.passes.length,
    violations,
    waived,
  };
}

function runStaticChecks() {
  console.log("== Phase 1: Design Token WCAG 2.1 AA Contrast ==");
  const contrast = evaluatePaletteContrast();
  console.log(
    `  ${contrast.passed ? "PASS" : "FAIL"} ${contrast.entries.length} semantic palette pairs checked (${contrast.failures.length} failure(s))`,
  );
  for (const fail of contrast.failures) {
    console.error(`  FAIL contrast ${fail.id}: ${fail.fg} on ${fail.bg} = ${fail.ratio}:1 (< ${fail.minRatio}:1)`);
  }

  console.log("== Phase 2: Static Anti-Slop Scan ==");
  const files = SCAN_DIRS.flatMap(collectFiles);
  const report = analyzeFiles(files, { waivers: BASELINE_STATIC_WAIVERS });
  console.log(
    `  ${report.passed ? "PASS" : "FAIL"} ${files.length} file(s) scanned across ${SCAN_DIRS.join(", ")} -> ${report.errorCount} error(s), ${report.waived.length} tracked baseline waiver(s)`,
  );
  for (const f of report.findings) {
    console.error(`  FAIL ${f.file}:${f.line} [${f.ruleId}] ${f.message}`);
  }
  for (const w of report.waived) {
    console.log(`  info [waived baseline] ${w.finding.file}:${w.finding.line} [${w.finding.ruleId}] ${w.waiver.reason}`);
  }

  return { contrast, report, scannedCount: files.length };
}

async function runAxeAudit(browser, baseUrl) {
  console.log("== Phase 3: Playwright + axe-core WCAG 2.1 AA Audit ==");
  const failures = [];
  let totalPasses = 0;
  let totalWaived = 0;

  for (const vp of VIEWPORTS) {
    for (const route of ROUTES) {
      const context = await browser.newContext(vp);
      const page = await context.newPage();
      const url = `${baseUrl}${route.path}`;
      await page.goto(url, { waitUntil: "domcontentloaded" });
      await page.waitForSelector(route.waitSelector, { timeout: 30000 });
      if (route.name === "world") {
        await page.waitForFunction(() => window.__world?.ready?.(), null, { timeout: 15000 }).catch(() => {});
        await page.waitForTimeout(300);
      }

      const audit = await runAxeOnPage(page, route.name, true);
      totalPasses += audit.passes;
      totalWaived += audit.waived.length;

      const label = `${vp.name} /${route.path}`;
      if (audit.violations.length === 0) {
        const waivedNote = audit.waived.length > 0 ? `, ${audit.waived.length} waived baseline node(s)` : "";
        console.log(`  PASS ${label} (${audit.passes} axe rules passed, 0 violations${waivedNote})`);
      } else {
        console.error(`  FAIL ${label} (${audit.violations.length} violation(s))`);
        for (const v of audit.violations) {
          console.error(`    - [${v.id}] (${v.impact}) ${v.help} (${v.nodeCount} node(s)): ${v.sample}`);
          failures.push(`${label}: ${v.id} (${v.help})`);
        }
      }
      await context.close();
    }
  }

  return { passed: failures.length === 0, failures, totalPasses, totalWaived };
}

async function runSelfTest(browser, baseUrl) {
  console.log("== Self-Test: Negative Controls (Planted Slop & Planted A11y Errors) ==");
  const errors = [];

  // 1. Planted slop snippet covering all 8 static rules
  const plantedSlopTsx = `
export function SlopHero() {
  return (
    <section className="bg-gradient-to-r from-purple-600 via-indigo-600 to-violet-700">
      <h1>Revolutionary Cutting-Edge Synergy Platform</h1>
      <p>Unlock the power of our seamless next-generation tapestry.</p>
      <ul>
        <li>🚀 Supercharge workflows</li>
        <li>✨ Effortless scale</li>
      </ul>
      <div style={{ padding: 1 }} />
      <div style={{ padding: 2 }} />
      <div style={{ padding: 3 }} />
      <div style={{ padding: 4 }} />
      <div style={{ padding: 5 }} />
      <button type="button">✕</button>
    </section>
  );
}
`;
  const plantedSlopCss = `
@keyframes pulseGlow {
  0% { opacity: 0.4; }
  100% { opacity: 1; }
}
.slop-card {
  background: linear-gradient(135deg, #6366f1 0%, #a855f7 100%);
  backdrop-filter: blur(16px);
  background-color: rgba(255, 255, 255, 0.12);
}
.slop-btn {
  height: 28px;
  min-width: 30px;
}
`;
  const slopReport = analyzeFiles([
    { file: "self-test/SlopHero.tsx", content: plantedSlopTsx },
    { file: "self-test/slop.css", content: plantedSlopCss },
  ]);
  const firedRules = new Set(slopReport.findings.map((f) => f.ruleId));
  const expectedRules = [
    "slop-buzzword",
    "slop-purple-gradient",
    "slop-emoji-bullets",
    "slop-low-contrast-glass",
    "slop-inline-style-overload",
    "slop-missing-reduced-motion",
    "slop-small-touch-target",
    "slop-unlabelled-icon-button",
  ];
  const missingRules = expectedRules.filter((r) => !firedRules.has(r));

  if (!slopReport.passed && missingRules.length === 0) {
    console.log(
      `  PASS planted slop reliably FAILED (${slopReport.errorCount} findings across all ${expectedRules.length} rules: ${expectedRules.join(", ")})`,
    );
  } else {
    const msg = `planted slop self-test failed: passed=${slopReport.passed}, missingRules=[${missingRules.join(", ")}]`;
    console.error(`  FAIL ${msg}`);
    errors.push(msg);
  }

  // 2. Planted live DOM a11y errors checked by real axe-core in Playwright
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  await page.goto(`${baseUrl}#portfolio`, { waitUntil: "domcontentloaded" });
  await page.waitForSelector("#portfolio-main", { timeout: 30000 });

  await page.evaluate(() => {
    const container = document.createElement("div");
    container.id = "sdt-a11y-self-test";
    container.style.background = "#1e293b";
    container.style.padding = "16px";
    container.innerHTML = `
      <button id="planted-unlabelled-btn" type="button"></button>
      <img id="planted-no-alt-img" src="data:image/gif;base64,R0lGODlhAQABAAAAACw=" width="16" height="16" />
      <p id="planted-low-contrast" style="color:#334155;background:#1e293b;">Low contrast planted text</p>
      <button id="planted-label-mismatch" type="button" aria-label="Completely different name">Visible Label</button>
    `;
    document.getElementById("portfolio-main")?.appendChild(container);
  });

  const a11yAudit = await runAxeOnPage(page, "self-test", false);
  await context.close();

  const firedAxeIds = new Set(a11yAudit.violations.map((v) => v.id));
  const expectedAxeIds = ["button-name", "image-alt", "color-contrast", "label-content-name-mismatch"];
  const missingAxeIds = expectedAxeIds.filter((id) => !firedAxeIds.has(id));

  if (a11yAudit.violations.length > 0 && missingAxeIds.length === 0) {
    console.log(
      `  PASS planted a11y errors reliably FAILED axe-core (${a11yAudit.violations.length} violations: ${[...firedAxeIds].join(", ")})`,
    );
  } else {
    const msg = `planted a11y self-test failed: violations=[${[...firedAxeIds].join(", ")}], missing=[${missingAxeIds.join(", ")}]`;
    console.error(`  FAIL ${msg}`);
    errors.push(msg);
  }

  return { passed: errors.length === 0, errors };
}

async function main() {
  const args = new Set(process.argv.slice(2));
  const selfTest = args.has("--self-test");
  const staticOnly = args.has("--static-only");

  const { contrast, report } = runStaticChecks();
  let ok = contrast.passed && report.passed;

  if (!staticOnly) {
    const server = await startPreview();
    const browser = await launchBrowserCrossPlatform();
    try {
      const axe = await runAxeAudit(browser, server.url);
      if (!axe.passed) ok = false;

      if (selfTest) {
        const st = await runSelfTest(browser, server.url);
        if (!st.passed) ok = false;
      }
    } finally {
      await browser.close();
      server.stop();
    }
  }

  if (!ok) {
    console.error("UI QUALITY GATE: FAIL");
    process.exit(1);
  }
  console.log(`UI QUALITY GATE: PASS${selfTest ? " (including negative-control --self-test)" : ""}`);
}

await main();
