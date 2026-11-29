// E2E for the 2D Agent Hub at three viewports (SDT-HUB-004).
//   npm run -w @sdt/world build && npm run -w @sdt/world shots:hub
// Checks: /hub renders every skill without downloading the 3D engine; search finds a skill and shows its
// robots; a robot filter shows exactly its loadout; no sideways overflow; the world links to the hub.
import { mkdirSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { APP, launchBrowser, openWorld, startPreview } from "./lib/preview.mjs";

const OUT = join(APP, "verification-shots");
const catalog = JSON.parse(readFileSync(join(APP, "..", "..", "packages", "world-data", "agent-hub", "catalog.json"), "utf8"));
const VIEWPORTS = [
  { name: "desktop-1440x900", viewport: { width: 1440, height: 900 } },
  { name: "phone-390x844", viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true },
  { name: "phone-landscape-844x390", viewport: { width: 844, height: 390 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true },
];
const failures = [];

// A three.js log prefix. Positive control: it must exist in the build, or the "no engine" check proves nothing.
const ENGINE_MARKER = "THREE.WebGLRenderer";
const ASSETS = join(APP, "dist", "assets");
const withEngine = readdirSync(ASSETS).filter((f) => f.endsWith(".js") && readFileSync(join(ASSETS, f), "utf8").includes(ENGINE_MARKER));
if (withEngine.length === 0) throw new Error(`engine marker "${ENGINE_MARKER}" not found in the build; update it`);
console.log(`engine marker found in: ${withEngine.join(", ")}`);
const check = (name, ok, detail) => {
  console.log(`  ${ok ? "ok  " : "FAIL"} ${detail}`);
  if (!ok) failures.push(`${name}: ${detail}`);
};

const server = await startPreview();
const browser = await launchBrowser();
mkdirSync(OUT, { recursive: true });
try {
  for (const { name, ...options } of VIEWPORTS) {
    console.log(name);
    const context = await browser.newContext(options);
    const page = await context.newPage();
    const errors = [];
    const requested = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    page.on("request", (r) => requested.push(r.url()));
    await page.goto(`${server.url}hub`);
    await page.waitForSelector(".skills li", { timeout: 30000 });
    const cards = await page.locator(".skills li").count();
    check(name, cards === catalog.skills.length, `${cards} of ${catalog.skills.length} skill cards`);
    // Judge by content, not file names: no downloaded script may contain the three.js renderer. The marker is one of its
    // log prefixes (skill descriptions in the catalog mention "WebGLRenderer", so that word alone is not enough).
    const scripts = await Promise.all(requested.filter((u) => u.endsWith(".js")).map(async (u) => ({ u, body: await (await context.request.get(u)).text() })));
    const engine = scripts.filter((s) => s.body.includes(ENGINE_MARKER)).map((s) => s.u.split("/").pop());
    check(name, scripts.length > 0 && engine.length === 0, engine.length ? `3D engine downloaded on /hub: ${engine.join(", ")}` : `no 3D engine downloaded on /hub (${scripts.length} scripts checked)`);
    await page.screenshot({ path: join(OUT, `hub-${name}.png`) });

    await page.fill('input[type="search"]', "video captions");
    const found = await page.locator(".skills li").evaluateAll((els) => els.map((e) => e.getAttribute("data-skill")));
    check(name, found.includes("watch"), `search "video captions" finds watch (${found.length} result(s))`);
    const carriers = await page.locator('li[data-skill="watch"] .carriers').textContent();
    check(name, carriers?.includes("Reel-Scout"), `watch shows its robot: ${carriers}`);
    await page.fill('input[type="search"]', "");

    await page.getByRole("button", { name: /Librarian-L5/ }).click();
    const shown = await page.locator(".skills li").count();
    const librarian = catalog.agents.find((a) => a.id === "librarian");
    check(name, shown === librarian.skills.length, `Librarian-L5 filter shows its ${librarian.skills.length} skills (${shown})`);

    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    check(name, overflow <= 1, `no sideways overflow (${overflow}px)`);
    await page.mouse.wheel(0, 600);
    await page.waitForTimeout(300);
    await page.screenshot({ path: join(OUT, `hub-${name}-filtered.png`) });
    check(name, errors.length === 0, errors.length ? `page errors: ${errors.slice(0, 3).join(" | ")}` : "no page errors");
    await context.close();
  }
  console.log("world -> hub link");
  const { page, context } = await openWorld(browser, server.url, { viewport: { width: 1440, height: 900 } });
  const [hubTab] = await Promise.all([context.waitForEvent("page"), page.click("a.hud-hub")]);
  await hubTab.waitForSelector(".skills li", { timeout: 30000 });
  check("world-link", (await hubTab.locator(".skills li").count()) === catalog.skills.length, "the HUD link opens the hub (#hub)");
  await context.close();
} finally {
  await browser.close();
  server.stop();
}
if (failures.length) {
  console.error(`FAILED ${failures.length} check(s):\n${failures.join("\n")}`);
  process.exit(1);
}
console.log("all hub checks passed");
