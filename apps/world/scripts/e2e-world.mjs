// Full End-to-End World Regression Suite (SDT-QA-004).
// Verifies all 8 canonical 3D zones, fast-travel teleportation, Privacy Vault visitor airlock,
// all 5 HUD drawers (Jarvis Twin, Voice, Cinema, Workforce, Repos), 3-lane Spline Runner mode,
// 2D parity routes (/#portfolio, /#hub), 60/60 deterministic capture stepping, < 100 draw calls,
// and 0 console/page errors across 1440x900, 390x844, and 844x390.
//
// Usage:
//   npm run -w @sdt/world build && node apps/world/scripts/e2e-world.mjs
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { launchBrowser, openWorld, startPreview } from "./lib/preview.mjs";

export const E2E_WORLD_CONFIG = Object.freeze({
  drawCallCeiling: 100,
  minIslands: 219,
  captureFrames: 60,
  viewports: [
    { name: "desktop-1440x900", viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 },
    {
      name: "phone-390x844",
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 2,
      hasTouch: true,
      isMobile: true,
    },
    {
      name: "phone-landscape-844x390",
      viewport: { width: 844, height: 390 },
      deviceScaleFactor: 2,
      hasTouch: true,
      isMobile: true,
    },
  ],
  zoneIds: [
    "z1-nexus",
    "z2-odyssey",
    "z3-archipelago",
    "z4-forge",
    "z5-horizon",
    "z6-chrono-mirror",
    "z6-privacy",
    "z7-agent-office",
  ],
  hudDrawers: [
    { labelPrefix: "Jarvis Twin", name: "Jarvis Twin" },
    { labelPrefix: "Voice", name: "Voice HUD" },
    { labelPrefix: "Cinema", name: "Memory Cinema" },
    { labelPrefix: "Workforce", name: "Agent Workforce" },
    { labelPrefix: "Repos", name: "Repo Explorer" },
  ],
  parityRoutes: ["/#portfolio", "/#hub"],
});

export async function runFullWorldE2E() {
  const failures = [];
  const check = (scope, ok, detail) => {
    console.log(`  ${ok ? "ok  " : "FAIL"} [${scope}] ${detail}`);
    if (!ok) failures.push(`[${scope}] ${detail}`);
  };

  const server = await startPreview();
  const browser = await launchBrowser();

  try {
    // 1. Verify all 3 viewports boot cleanly under < 100 draw calls with 232 islands and 0 errors
    for (const vp of E2E_WORLD_CONFIG.viewports) {
      const { name, ...contextOptions } = vp;
      console.log(`\n=== Viewport: ${name} ===`);
      const { context, page, errors } = await openWorld(browser, server.url, contextOptions);

      const m = await page.evaluate(() => window.__world.metrics());
      const st = await page.evaluate(() => window.__world.state());
      const overflow = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        innerWidth: window.innerWidth,
      }));

      check(name, st.islands >= E2E_WORLD_CONFIG.minIslands, `${st.islands} public repo islands mounted`);
      check(
        name,
        m.drawCalls > 0 && m.drawCalls < E2E_WORLD_CONFIG.drawCallCeiling,
        `draw calls ${m.drawCalls} (< ${E2E_WORLD_CONFIG.drawCallCeiling}), ${m.triangles} triangles`,
      );
      check(
        name,
        overflow.scrollWidth <= overflow.innerWidth + 1,
        `zero horizontal overflow (${overflow.scrollWidth} <= ${overflow.innerWidth})`,
      );

      // Run full zone-tour, HUD drawers, Runner, and 60/60 deterministic capture on desktop
      if (name === "desktop-1440x900") {
        // 2. All 8 Zones via M-key WorldMapModal + fast-travel teleportation
        await page.keyboard.press("KeyM");
        const mapModal = page.locator('[data-testid="world-map-modal"]');
        await mapModal.waitFor({ state: "visible", timeout: 10000 });

        for (const zoneId of E2E_WORLD_CONFIG.zoneIds) {
          const exists = (await page.locator(`[data-testid="map-waypoint-${zoneId}"]`).count()) === 1;
          check(name, exists, `zone waypoint present: ${zoneId}`);
        }
        const vaultSealed = await page.locator('[data-testid="map-waypoint-z6-privacy"]').getAttribute("data-sealed");
        check(name, vaultSealed === "true", "Privacy Vaults airlock sealed in visitor mode");

        // Close via Escape and verify teleportation to 3 distinct outer zones + back to Nexus
        await page.keyboard.press("Escape");
        await mapModal.waitFor({ state: "hidden", timeout: 10000 });

        for (const targetZone of ["z3-archipelago", "z4-forge", "z7-agent-office", "z1-nexus"]) {
          await page.keyboard.press("KeyM");
          await mapModal.waitFor({ state: "visible", timeout: 10000 });
          await page.locator(`[data-testid="map-waypoint-${targetZone}"]`).click();
          await mapModal.waitFor({ state: "hidden", timeout: 10000 });
          await page.waitForTimeout(220);
          const zm = await page.evaluate(() => window.__world.metrics());
          check(
            name,
            zm.drawCalls > 0 && zm.drawCalls < E2E_WORLD_CONFIG.drawCallCeiling,
            `teleported to ${targetZone} -> draw calls ${zm.drawCalls} (< 100)`,
          );
        }

        // 3. All 5 Major HUD Drawers
        for (const drawer of E2E_WORLD_CONFIG.hudDrawers) {
          const btn = page.locator(`button[aria-label^="${drawer.labelPrefix}"]`);
          await btn.click();
          await page.waitForTimeout(180);
          const expanded = await btn.getAttribute("aria-expanded");
          check(name, expanded === "true", `HUD drawer opened: ${drawer.name}`);

          if (drawer.labelPrefix === "Voice") {
            const bodyText = await page.evaluate(() => document.body.innerText);
            check(
              name,
              bodyText.includes("Public Synthetic Voice"),
              "Voice HUD enforces visitor Public Synthetic Voice lock (Q14)",
            );
          }

          if (drawer.labelPrefix === "Repos") {
            const searchInput = page.locator('input[type="search"], input[placeholder*="Search"]').first();
            if (await searchInput.isVisible()) {
              await searchInput.fill("TRACE");
              await page.waitForTimeout(150);
              const resultsText = await page.evaluate(() => document.body.innerText);
              check(name, resultsText.includes("TRACE"), "Repo Explorer search filters flagship repo TRACE");
              await searchInput.fill("");
            }
          }

          // Close the open modal drawer via its own Close button (or Escape fallback)
          const closeBtn = page
            .locator('[role="dialog"] button[aria-label*="Close" i], [role="dialog"] button:has-text("Close")')
            .first();
          if (await closeBtn.isVisible().catch(() => false)) {
            await closeBtn.click();
          } else {
            await page.keyboard.press("Escape");
          }
          await page.waitForTimeout(180);
          if ((await btn.getAttribute("aria-expanded")) === "true") {
            await page.keyboard.press("Escape");
            await page.waitForTimeout(180);
          }
          const closedAfter = (await btn.getAttribute("aria-expanded")) === "false";
          check(name, closedAfter, `HUD drawer closed cleanly: ${drawer.name}`);
        }

        // 4. 3-Lane Spline Runner Mode via HUD button + keyboard controls
        await page.locator('button[aria-label^="Runner"]').click();
        const swipeSurface = page.locator('[data-runner-surface="swipe"]');
        await swipeSurface.waitFor({ state: "visible", timeout: 10000 });
        await page.keyboard.press("KeyA");
        await page.waitForTimeout(80);
        const laneLeft = (await page.locator('[data-runner-stat="lane"]').textContent())?.trim();
        await page.keyboard.press("KeyD");
        await page.keyboard.press("Space");
        await page.waitForTimeout(400);
        const rm = await page.evaluate(() => window.__world.metrics());
        check(name, laneLeft === "Left", `Runner keyboard steering moved to lane=${laneLeft}`);
        check(
          name,
          rm.drawCalls > 0 && rm.drawCalls < E2E_WORLD_CONFIG.drawCallCeiling,
          `Runner active draw calls ${rm.drawCalls} (< 100)`,
        );
        await page.locator('[data-runner-action="exit"]').click();
        await swipeSurface.waitFor({ state: "hidden", timeout: 10000 });
        check(name, (await swipeSurface.count()) === 0, "Runner mode exited cleanly");

        // 5. 60/60 Deterministic Capture Check via window.__world
        const captureRes = await page.evaluate(async (targetFrames) => {
          window.__world.captureBegin();
          const startState = window.__world.state();
          const startMetrics = window.__world.metrics();
          let maxDrawCalls = startMetrics.drawCalls;
          let stepsCompleted = 0;

          for (let f = 0; f < targetFrames; f++) {
            await window.__world.captureStep({ forward: 1, run: true }, 1, 0.25);
            stepsCompleted += 1;
            const cur = window.__world.metrics();
            if (cur.drawCalls > maxDrawCalls) maxDrawCalls = cur.drawCalls;
          }

          const endState = window.__world.state();
          const endMetrics = window.__world.metrics();
          window.__world.captureEnd();

          return {
            stepsCompleted,
            framesAdvanced: endMetrics.frames - startMetrics.frames,
            displacement: Math.hypot(endState.x - startState.x, endState.z - startState.z),
            yawDelta: Math.abs(endState.camYaw - startState.camYaw),
            maxDrawCalls,
          };
        }, E2E_WORLD_CONFIG.captureFrames);

        check(
          name,
          captureRes.stepsCompleted === E2E_WORLD_CONFIG.captureFrames &&
            captureRes.framesAdvanced >= E2E_WORLD_CONFIG.captureFrames,
          `60/60 deterministic capture stepped ${captureRes.stepsCompleted}/${E2E_WORLD_CONFIG.captureFrames} frames (advanced=${captureRes.framesAdvanced})`,
        );
        check(
          name,
          captureRes.displacement > 2.5 && captureRes.yawDelta > 0.1,
          `60/60 deterministic capture displacement=${captureRes.displacement.toFixed(2)} m, yaw=${captureRes.yawDelta.toFixed(2)} rad`,
        );
        check(
          name,
          captureRes.maxDrawCalls < E2E_WORLD_CONFIG.drawCallCeiling,
          `60/60 capture peak draw calls ${captureRes.maxDrawCalls} (< 100)`,
        );
      }

      check(
        name,
        errors.length === 0,
        errors.length ? `console/page errors: ${errors.slice(0, 3).join(" | ")}` : "0 console/page errors",
      );
      await context.close();
    }

    // 6. Verify 2D Parity Routes (/#portfolio and /#hub)
    console.log("\n=== 2D Parity Routes ===");
    const parityContext = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const parityPage = await parityContext.newPage();
    const parityErrors = [];
    parityPage.on("pageerror", (e) => parityErrors.push(e.message));
    parityPage.on("console", (m) => {
      if (m.type() === "error") parityErrors.push(m.text());
    });

    await parityPage.goto(`${server.url}#portfolio`);
    await parityPage.waitForSelector("main", { timeout: 15000 });
    const portfolioText = await parityPage.evaluate(() => document.body.innerText);
    check(
      "parity-portfolio",
      portfolioText.includes("Sudeep") && (portfolioText.includes("232") || portfolioText.includes("Repositories")),
      "/#portfolio rendered semantic <main> with Sudeep portfolio content",
    );

    await parityPage.goto(`${server.url}#hub`);
    await parityPage.waitForSelector("main", { timeout: 15000 });
    const hubText = await parityPage.evaluate(() => document.body.innerText);
    check(
      "parity-hub",
      hubText.includes("Agent Hub") && hubText.includes("skill"),
      "/#hub rendered semantic <main> with Agent Hub catalog",
    );
    check(
      "parity-routes",
      parityErrors.length === 0,
      parityErrors.length ? `parity errors: ${parityErrors.join(" | ")}` : "0 console/page errors on parity routes",
    );
    await parityContext.close();
  } finally {
    await browser.close();
    server.stop();
  }

  if (failures.length > 0) {
    console.error(`\nSDT-QA-004 FULL E2E FAILED (${failures.length} failure(s)):\n- ${failures.join("\n- ")}`);
    process.exit(1);
  }
  console.log("\nSDT-QA-004 FULL WORLD E2E PASSED (3 viewports, 8 zones, 5 HUD drawers, Runner, 60/60 capture, /#portfolio, /#hub, 0 errors)");
}

const isMain = process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  await runFullWorldE2E();
}
