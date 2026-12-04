// Starts `vite preview` of the built app on a free port and opens a GPU-capable browser.
import { spawn } from "node:child_process";
import { createServer } from "node:net";
import { createRequire } from "node:module";
import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

export const APP = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");

const freePort = () => new Promise((res, rej) => {
  const s = createServer();
  s.once("error", rej);
  s.listen(0, "127.0.0.1", () => { const { port } = s.address(); s.close(() => res(port)); });
});

export async function startPreview() {
  if (!existsSync(join(APP, "dist", "index.html"))) throw new Error("no build: run `npm run -w @sdt/world build` first");
  const port = await freePort();
  const vite = createRequire(import.meta.url).resolve("vite/package.json");
  const server = spawn(process.execPath, [join(dirname(vite), "bin", "vite.js"), "preview", "--host", "127.0.0.1", "--port", String(port), "--strictPort"], { cwd: APP, stdio: ["ignore", "pipe", "pipe"] });
  const url = `http://127.0.0.1:${port}/`;
  let log = "";
  server.stdout.on("data", (d) => { log += d; });
  server.stderr.on("data", (d) => { log += d; });
  // Ready when it answers (console text can arrive split, so it is not a reliable signal).
  const deadline = Date.now() + 30000;
  for (;;) {
    if (server.exitCode !== null) throw new Error(`vite preview exited with ${server.exitCode}:
${log}`);
    try {
      if ((await fetch(url)).ok) break;
    } catch { /* not listening yet */ }
    if (Date.now() > deadline) { server.kill(); throw new Error(`vite preview did not answer in 30 s:
${log}`); }
    await new Promise((r) => setTimeout(r, 200));
  }
  return { url, stop: () => server.kill() };
}

export async function launchBrowser() {
  const args = [
    ...(process.platform === "win32" ? ["--use-angle=d3d11"] : []),
    "--ignore-gpu-blocklist",
    "--enable-gpu",
  ];
  try {
    return await chromium.launch({ args });
  } catch (error) {
    console.warn(`bundled Chromium unavailable (${String(error).split("\n")[0]}); using installed Edge`);
    return chromium.launch({ channel: "msedge", args });
  }
}

/** Open the app and wait until the avatar is in and frames are drawn. Collects page errors. */
export async function openWorld(browser, url, contextOptions) {
  const context = await browser.newContext(contextOptions);
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto(url);
  await page.waitForFunction(() => window.__world?.ready(), null, { timeout: 90000 });
  await page.waitForTimeout(1500);
  return { context, page, errors };
}
