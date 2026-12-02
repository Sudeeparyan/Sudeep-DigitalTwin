// Mobile Multi-Touch, World Map Fast-Travel & 3-Lane Runner Swipe E2E Regression (SDT-QA-002).
// Runs Playwright Chromium against the built `apps/world/dist` at both phone portrait (390x844)
// and phone landscape (844x390), exiting 0 on full pass and 1 on any failed assertion.
//
// Usage:
//   npm run -w @sdt/world build && node apps/world/scripts/e2e-mobile.mjs
import { launchBrowser, openWorld, startPreview } from "./lib/preview.mjs";

const MOBILE_VIEWPORTS = [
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
];

const failures = [];
const check = (scope, ok, detail) => {
  console.log(`  ${ok ? "ok  " : "FAIL"} [${scope}] ${detail}`);
  if (!ok) failures.push(`[${scope}] ${detail}`);
};

async function measureOverflow(page) {
  return page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
}

/**
 * Simultaneous multi-touch free-roam:
 *   finger 1: left-half floating thumbstick drag upward (walk/sprint forward)
 *   finger 2: right-half camera drag left (yaw turn)
 *   finger 3: tap on the mobile Jump button while thumbs remain active
 */
async function runSimultaneousMultiTouch(context, page, { width, height }) {
  const cdp = await context.newCDPSession(page);
  const send = (type, points) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: points });

  const left = { id: 1, x: Math.round(width * 0.2), y: Math.round(height * 0.72) };
  const right = { id: 2, x: Math.round(width * 0.78), y: Math.round(height * 0.45) };

  await send("touchStart", [left]);
  await send("touchStart", [left, right]);

  let currentLeft = { ...left };
  let currentRight = { ...right };
  for (let i = 1; i <= 10; i++) {
    currentLeft = { ...left, y: Math.round(left.y - i * 6) };
    currentRight = { ...right, x: Math.round(right.x - i * 8) };
    await send("touchMove", [currentLeft, currentRight]);
    await page.waitForTimeout(30);
  }

  await page.waitForTimeout(900);
  const heldState = await page.evaluate(() => window.__world.state());
  const stickShown = await page.locator(".stick-base").count();

  // Trigger a concurrent 3rd-finger tap on the mobile Jump button while movement is held.
  const jumpBox = await page.locator(".hud-buttons .jump").boundingBox();
  let peakY = heldState.y;
  if (jumpBox) {
    const jumpPt = {
      id: 3,
      x: Math.round(jumpBox.x + jumpBox.width / 2),
      y: Math.round(jumpBox.y + jumpBox.height / 2),
    };
    await send("touchStart", [currentLeft, currentRight, jumpPt]);
    await page.waitForTimeout(45);
    await send("touchEnd", [currentLeft, currentRight]);
    for (let s = 0; s < 8; s++) {
      await page.waitForTimeout(45);
      const st = await page.evaluate(() => window.__world.state());
      if (st.y > peakY) peakY = st.y;
    }
  }

  await send("touchEnd", []);
  await page.waitForTimeout(400);
  const stickAfterRelease = await page.locator(".stick-base").count();
  await cdp.detach();

  return { heldState, stickShown, stickAfterRelease, peakY, hasJumpButton: Boolean(jumpBox) };
}

/**
 * Dispatch a crisp touch swipe across the Runner HUD swipe surface via CDP Input.dispatchTouchEvent.
 */
async function dispatchSwipe(cdp, page, startX, startY, dx, dy) {
  const send = (type, points) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: points });
  const steps = 6;
  await send("touchStart", [{ id: 10, x: Math.round(startX), y: Math.round(startY) }]);
  for (let i = 1; i <= steps; i++) {
    const x = Math.round(startX + (dx * i) / steps);
    const y = Math.round(startY + (dy * i) / steps);
    await send("touchMove", [{ id: 10, x, y }]);
    await page.waitForTimeout(16);
  }
  await send("touchEnd", []);
  await page.waitForTimeout(90);
}

const server = await startPreview();
const browser = await launchBrowser();

try {
  for (const vp of MOBILE_VIEWPORTS) {
    const { name, ...contextOptions } = vp;
    console.log(`\n=== ${name} ===`);
    const { context, page, errors } = await openWorld(browser, server.url, contextOptions);

    // 1. Initial render, draw-call budget & zero horizontal overflow
    const initMetrics = await page.evaluate(() => window.__world.metrics());
    const initState = await page.evaluate(() => window.__world.state());
    const initOverflow = await measureOverflow(page);

    check(name, initState.islands >= 219, `${initState.islands} islands mounted`);
    check(
      name,
      initMetrics.drawCalls > 0 && initMetrics.drawCalls < 100,
      `initial draw calls ${initMetrics.drawCalls} (< 100), ${initMetrics.triangles} triangles`,
    );
    check(
      name,
      initOverflow.scrollWidth <= initOverflow.innerWidth + 1,
      `initial horizontal overflow check: scrollWidth=${initOverflow.scrollWidth} <= innerWidth=${initOverflow.innerWidth}`,
    );

    // 2. Simultaneous multi-touch free-roam (left thumbstick + right camera look + concurrent jump)
    const mt = await runSimultaneousMultiTouch(context, page, vp.viewport);
    const movedMeters = Math.hypot(mt.heldState.x - initState.x, mt.heldState.z - initState.z);
    const camYawDelta = Math.abs(mt.heldState.camYaw - initState.camYaw);

    check(name, movedMeters > 1.5, `left thumbstick moved avatar ${movedMeters.toFixed(2)} m (> 1.5 m)`);
    check(name, camYawDelta > 0.15, `right-half drag turned camera ${camYawDelta.toFixed(2)} rad (> 0.15 rad)`);
    check(name, mt.stickShown === 1, "floating joystick shown while held");
    check(name, mt.stickAfterRelease === 0, "floating joystick hidden cleanly after release");
    check(name, mt.hasJumpButton, "mobile Jump touch button rendered");
    check(name, mt.peakY > 0.2, `concurrent multi-touch Jump reached y=${mt.peakY.toFixed(2)} m (> 0.20 m)`);

    // Wait for landing so teleport/runner checks start cleanly
    await page.waitForTimeout(500);

    // 3. Minimap & World Map Fast-Travel (SDT-UI-004)
    const minimapBtn = page.locator('[data-testid="minimap-button"]');
    await minimapBtn.waitFor({ state: "visible", timeout: 10000 });
    await minimapBtn.tap();

    const mapModal = page.locator('[data-testid="world-map-modal"]');
    await mapModal.waitFor({ state: "visible", timeout: 10000 });
    const mapOverflow = await measureOverflow(page);
    const vaultSealedAttr = await page.locator('[data-testid="map-waypoint-z6-privacy"]').getAttribute("data-sealed");

    check(
      name,
      mapOverflow.scrollWidth <= mapOverflow.innerWidth + 1,
      `WorldMapModal zero horizontal overflow (${mapOverflow.scrollWidth} <= ${mapOverflow.innerWidth})`,
    );
    check(name, vaultSealedAttr === "true", "Privacy Vaults waypoint sealed in visitor mode");

    const beforeTeleport = await page.evaluate(() => window.__world.state());
    const odysseyBtn = page.locator('[data-testid="map-waypoint-z2-odyssey"]');
    await odysseyBtn.scrollIntoViewIfNeeded();
    await odysseyBtn.click();
    await mapModal.waitFor({ state: "hidden", timeout: 10000 });
    await page.waitForTimeout(250);
    const afterTeleport = await page.evaluate(() => window.__world.state());
    const teleportDist = Math.hypot(
      afterTeleport.x - beforeTeleport.x,
      afterTeleport.z - beforeTeleport.z,
    );
    check(
      name,
      teleportDist > 5,
      `WorldMapModal fast-travel closed cleanly and moved avatar ${teleportDist.toFixed(1)} m to Career Odyssey`,
    );

    // 4. Temple Run 3-Lane Spline Runner Mode (SDT-MOB-002): 4-way swipes + accessible fallback buttons
    const runnerToggle = page.locator('button[aria-label^="Runner"]');
    await runnerToggle.scrollIntoViewIfNeeded();
    await runnerToggle.click();

    const swipeSurface = page.locator('[data-runner-surface="swipe"]');
    await swipeSurface.waitFor({ state: "visible", timeout: 10000 });

    const surfaceBox = await swipeSurface.boundingBox();
    check(name, Boolean(surfaceBox && surfaceBox.width > 100), "Runner swipe surface active");

    const cx = surfaceBox ? surfaceBox.x + surfaceBox.width * 0.5 : vp.viewport.width * 0.5;
    const cy = surfaceBox ? surfaceBox.y + surfaceBox.height * 0.52 : vp.viewport.height * 0.52;
    const cdp = await context.newCDPSession(page);

    const laneInitial = (await page.locator('[data-runner-stat="lane"]').textContent())?.trim();
    // Swipe Left -> Left lane
    await dispatchSwipe(cdp, page, cx + 45, cy, -95, 0);
    const laneAfterLeft = (await page.locator('[data-runner-stat="lane"]').textContent())?.trim();
    // Swipe Right -> Center lane
    await dispatchSwipe(cdp, page, cx - 45, cy, 95, 0);
    const laneAfterRight1 = (await page.locator('[data-runner-stat="lane"]').textContent())?.trim();
    // Swipe Right -> Right lane
    await dispatchSwipe(cdp, page, cx - 45, cy, 95, 0);
    const laneAfterRight2 = (await page.locator('[data-runner-stat="lane"]').textContent())?.trim();
    // Swipe Up (Jump) & Swipe Down (Slide)
    await dispatchSwipe(cdp, page, cx, cy + 45, 0, -95);
    await dispatchSwipe(cdp, page, cx, cy - 45, 0, 95);
    await cdp.detach();

    check(
      name,
      laneInitial === "Center" && laneAfterLeft === "Left" && laneAfterRight1 === "Center" && laneAfterRight2 === "Right",
      `4-way touch swipes updated lanes (${laneInitial} -> ${laneAfterLeft} -> ${laneAfterRight1} -> ${laneAfterRight2})`,
    );

    // Accessible fallback control buttons (>= 48px touch targets)
    await page.locator('[data-runner-action="left"]').click();
    await page.waitForTimeout(80);
    const laneAfterBtnLeft = (await page.locator('[data-runner-stat="lane"]').textContent())?.trim();
    await page.locator('[data-runner-action="jump"]').click();
    await page.waitForTimeout(80);
    await page.locator('[data-runner-action="slide"]').click();
    await page.waitForTimeout(80);
    await page.locator('[data-runner-action="right"]').click();
    await page.waitForTimeout(600);

    const distanceText = (await page.locator('[data-runner-stat="distance"]').textContent())?.trim() ?? "0 m";
    const scoreText = (await page.locator('[data-runner-stat="score"]').textContent())?.trim() ?? "0";
    const distanceMeters = Number.parseInt(distanceText, 10) || 0;
    const scoreVal = Number.parseInt(scoreText, 10) || 0;
    const runnerMetrics = await page.evaluate(() => window.__world.metrics());
    const runnerOverflow = await measureOverflow(page);

    check(
      name,
      laneAfterBtnLeft === "Center",
      `accessible Left fallback button shifted lane back to ${laneAfterBtnLeft}`,
    );
    check(
      name,
      distanceMeters > 0 && scoreVal >= 0,
      `Runner live telemetry advanced (distance=${distanceText}, score=${scoreVal})`,
    );
    check(
      name,
      runnerMetrics.drawCalls > 0 && runnerMetrics.drawCalls < 100,
      `Runner active draw calls ${runnerMetrics.drawCalls} (< 100)`,
    );
    check(
      name,
      runnerOverflow.scrollWidth <= runnerOverflow.innerWidth + 1,
      `Runner HUD zero horizontal overflow (${runnerOverflow.scrollWidth} <= ${runnerOverflow.innerWidth})`,
    );

    // Exit Runner cleanly
    await page.locator('[data-runner-action="exit"]').click();
    await swipeSurface.waitFor({ state: "hidden", timeout: 10000 });
    check(name, (await swipeSurface.count()) === 0, "Runner HUD exited cleanly");

    // 5. Final horizontal overflow & zero console/page errors
    const finalOverflow = await measureOverflow(page);
    check(
      name,
      finalOverflow.scrollWidth <= finalOverflow.innerWidth + 1,
      `final horizontal overflow check (${finalOverflow.scrollWidth} <= ${finalOverflow.innerWidth})`,
    );
    check(
      name,
      errors.length === 0,
      errors.length ? `page/console errors: ${errors.slice(0, 3).join(" | ")}` : "0 console/page errors",
    );

    await context.close();
  }
} finally {
  await browser.close();
  server.stop();
}

if (failures.length > 0) {
  console.error(`\nSDT-QA-002 MOBILE E2E FAILED (${failures.length} failure(s)):\n- ${failures.join("\n- ")}`);
  process.exit(1);
}
console.log("\nSDT-QA-002 MOBILE E2E PASSED (phone-390x844 + phone-landscape-844x390)");
