// Screenshots + end-to-end checks of the built world at desktop, phone portrait and phone landscape.
//   npm run -w @sdt/world build && npm run -w @sdt/world shots
// Saves PNGs to apps/world/verification-shots/ (git-ignored). Exit 1 on any failed check.
// Checks per viewport: no page errors, all islands drawn, draw calls < 100, the avatar moves with real
// input (keyboard on desktop; on phones two simultaneous fingers: joystick moves, camera turns).
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { APP, launchBrowser, openWorld, startPreview } from "./lib/preview.mjs";

const OUT = join(APP, "verification-shots");
const VIEWPORTS = [
  { name: "desktop-1440x900", viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 },
  { name: "phone-390x844", viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true },
  { name: "phone-landscape-844x390", viewport: { width: 844, height: 390 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true },
];

const failures = [];
const check = (name, ok, detail) => {
  console.log(`  ${ok ? "ok  " : "FAIL"} ${detail}`);
  if (!ok) failures.push(`${name}: ${detail}`);
};

/** Two fingers at once through the DevTools protocol: left thumb pushes up, right thumb drags left. */
async function twoThumbs(context, page, { width, height }) {
  const cdp = await context.newCDPSession(page);
  const left = { id: 1, x: width * 0.2, y: height * 0.72 };
  const right = { id: 2, x: width * 0.78, y: height * 0.45 };
  const send = (type, points) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: points });
  await send("touchStart", [left]);
  await send("touchStart", [left, right]);
  for (let i = 1; i <= 10; i++) {
    await send("touchMove", [{ ...left, y: left.y - i * 6 }, { ...right, x: right.x - i * 8 }]);
    await page.waitForTimeout(30);
  }
  await page.waitForTimeout(900);
  const held = await page.evaluate(() => window.__world.state());
  const stickShown = await page.locator(".stick-base").count();
  await send("touchEnd", []);
  return { held, stickShown };
}

const server = await startPreview();
const browser = await launchBrowser();
mkdirSync(OUT, { recursive: true });
try {
  for (const vp of VIEWPORTS) {
    const { name, ...options } = vp;
    console.log(name);
    const { context, page, errors } = await openWorld(browser, server.url, options);
    const m = await page.evaluate(() => window.__world.metrics());
    const before = await page.evaluate(() => window.__world.state());
    await page.screenshot({ path: join(OUT, `${name}.png`) });
    check(name, before.islands >= 219, `${before.islands} islands in the scene`);
    check(name, m.drawCalls > 0 && m.drawCalls < 100, `draw calls ${m.drawCalls} (< 100), ${m.triangles} triangles`);

    if (vp.hasTouch) {
      const { held, stickShown } = await twoThumbs(context, page, vp.viewport);
      const moved = Math.hypot(held.x - before.x, held.z - before.z);
      check(name, moved > 1, `left thumb moved the avatar ${moved.toFixed(2)} m`);
      check(name, Math.abs(held.camYaw - before.camYaw) > 0.2, `right thumb turned the camera ${(held.camYaw - before.camYaw).toFixed(2)} rad`);
      check(name, stickShown === 1, "floating joystick drawn while held");
      await page.waitForTimeout(400);
      check(name, (await page.locator(".stick-base").count()) === 0, "joystick hidden after release");
    } else {
      await page.keyboard.down("KeyW");
      await page.waitForTimeout(900);
      const walking = await page.evaluate(() => window.__world.state());
      await page.keyboard.up("KeyW");
      check(name, before.z - walking.z > 2, `W walked north ${(before.z - walking.z).toFixed(2)} m`);
      check(name, walking.anim === "Running", `animation while walking: ${walking.anim}`);
      await page.keyboard.press("Space");
      await page.waitForTimeout(250);
      const air = await page.evaluate(() => window.__world.state());
      check(name, air.y > 0.3, `Space jumped to ${air.y.toFixed(2)} m`);
    }
    await page.waitForTimeout(700);
    await page.screenshot({ path: join(OUT, `${name}-after-input.png`) });
    const labels = await page.locator(".island-label").allTextContents();
    console.log(`  labels in view: ${labels.length ? labels.join(", ") : "none"}`);
    check(name, errors.length === 0, errors.length ? `page errors: ${errors.slice(0, 3).join(" | ")}` : "no page errors");
    await context.close();
  }
} finally {
  await browser.close();
  server.stop();
}
console.log(`screenshots in ${OUT}`);
if (failures.length) {
  console.error(`FAILED ${failures.length} check(s):\n${failures.join("\n")}`);
  process.exit(1);
}
console.log("all checks passed");
