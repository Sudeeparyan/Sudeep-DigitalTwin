// Draw calls, triangles and a per-group breakdown at spawn (ported from the owner's AI_World).
//   npm run -w @sdt/world build && npm run -w @sdt/world perf -- --budget 100
import { launchBrowser, openWorld, startPreview } from "./lib/preview.mjs";

const at = process.argv.indexOf("--budget");
const budget = at > 0 ? Number(process.argv[at + 1]) : 100;
const server = await startPreview();
const browser = await launchBrowser();
let drawCalls = Infinity;
try {
  const { page, context } = await openWorld(browser, server.url, { viewport: { width: 1440, height: 900 } });
  const m = await page.evaluate(() => window.__world.metrics());
  drawCalls = m.drawCalls;
  console.log(`spawn: drawCalls=${m.drawCalls} triangles=${m.triangles}`);
  const groups = await page.evaluate(() => window.__world.breakdown());
  for (const [name, g] of Object.entries(groups).sort((a, b) => b[1].triangles - a[1].triangles)) {
    console.log(`${name.padEnd(16)} meshes=${String(g.meshes).padStart(3)} instances=${String(g.instances).padStart(4)} triangles=${String(g.triangles).padStart(7)}`);
  }
  await context.close();
} finally {
  await browser.close();
  server.stop();
}
if (drawCalls >= budget) {
  console.error(`BUDGET EXCEEDED: ${drawCalls} >= ${budget} draw calls`);
  process.exit(1);
}
