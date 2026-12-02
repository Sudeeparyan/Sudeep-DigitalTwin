/**
 * Full End-to-End World Regression Contract Spec (SDT-QA-004).
 *
 * Validates the Playwright E2E regression matrix (`apps/world/scripts/e2e-world.mjs`) against
 * the canonical 8-zone WorldMap model, 3 mandatory viewports, `< 100` draw-call ceiling (`R14`),
 * 60/60 deterministic capture target, and privacy-sealed visitor defaults (`R16/R21`) so `npm run verify`
 * verifies suite integrity cleanly without spawning headless Chromium during unit-test runs.
 *
 * Run the full live browser regression directly via:
 *   node apps/world/scripts/e2e-world.mjs
 */
import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { describe, expect, it } from "vitest";
import { buildZoneWaypoints } from "../src/hud/map/model";

const SCRIPT_PATH = resolve(import.meta.dirname, "..", "scripts", "e2e-world.mjs");
const MOBILE_SCRIPT_PATH = resolve(import.meta.dirname, "..", "scripts", "e2e-mobile.mjs");

interface E2EWorldConfig {
  readonly drawCallCeiling: number;
  readonly minIslands: number;
  readonly captureFrames: number;
  readonly viewports: readonly { readonly name: string }[];
  readonly zoneIds: readonly string[];
  readonly hudDrawers: readonly { readonly labelPrefix: string; readonly name: string }[];
  readonly parityRoutes: readonly string[];
}

async function loadE2EConfig(): Promise<E2EWorldConfig> {
  const url = pathToFileURL(SCRIPT_PATH).href;
  const mod = (await import(/* @vite-ignore */ url)) as { E2E_WORLD_CONFIG: E2EWorldConfig };
  return mod.E2E_WORLD_CONFIG;
}

describe("SDT-QA-004 Full World E2E Regression Contract", () => {
  it("keeps both full-world and mobile Playwright E2E scripts present and syntax-clean", () => {
    expect(existsSync(SCRIPT_PATH)).toBe(true);
    expect(existsSync(MOBILE_SCRIPT_PATH)).toBe(true);
    const src = readFileSync(SCRIPT_PATH, "utf8");
    expect(src).toContain("captureBegin");
    expect(src).toContain("captureStep");
    expect(src).toContain("captureEnd");
    expect(src).toContain("Public Synthetic Voice");
  });

  it("exports the exact 3-viewport, 8-zone, <100 draw-call, and 60/60 capture matrix", async () => {
    const cfg = await loadE2EConfig();

    expect(cfg.drawCallCeiling).toBe(100);
    expect(cfg.captureFrames).toBe(60);
    expect(cfg.minIslands).toBeGreaterThanOrEqual(219);

    const viewportNames = cfg.viewports.map((v) => v.name);
    expect(viewportNames).toEqual(["desktop-1440x900", "phone-390x844", "phone-landscape-844x390"]);

    // Verify exact parity with the canonical 8 mounted 3D zones
    const canonicalIds = buildZoneWaypoints({ callerMode: "visitor", vaultUnlocked: false }).map((w) => w.id);
    expect(cfg.zoneIds).toEqual(canonicalIds);
    expect(cfg.zoneIds).toHaveLength(8);
  });

  it("covers all 5 major HUD drawers and both 2D parity routes with visitor vault sealed", async () => {
    const cfg = await loadE2EConfig();

    expect(cfg.hudDrawers.map((d) => d.labelPrefix)).toEqual([
      "Jarvis Twin",
      "Voice",
      "Cinema",
      "Workforce",
      "Repos",
    ]);
    expect(cfg.parityRoutes).toEqual(["/#portfolio", "/#hub"]);

    const visitorZones = buildZoneWaypoints({ callerMode: "visitor", vaultUnlocked: false });
    const vault = visitorZones.find((z) => z.id === "z6-privacy");
    expect(vault?.sealed).toBe(true);
  });
});
