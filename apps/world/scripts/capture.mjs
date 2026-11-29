// Deterministic capture of a scripted walk (ADR-012 spirit: same script, same frames), for devlogs and
// regression checks. Ported in reduced form from the owner's AI_World capture.mjs.
//
//   npm run -w @sdt/world build && npm run -w @sdt/world capture            # 3 s at 30 fps -> MP4
//   npm run -w @sdt/world capture -- --check                                 # run twice, compare frames
//
// Output: apps/world/verification-shots/capture/ (git-ignored). --check fails if the two runs differ in
// final position, or if any pixel of a sampled frame differs by more than PIXEL_TOLERANCE (of 255). The GPU is
// not bit-exact: measured noise on the GTX 1650 was a few pixels off by 1. Moving geometry differs far more.
import { execFileSync, spawnSync } from "node:child_process";
import { mkdirSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { APP, launchBrowser, openWorld, startPreview } from "./lib/preview.mjs";

const FPS = 30;
const PIXEL_TOLERANCE = 2;
const OUT = join(APP, "verification-shots", "capture");
/** [seconds, intent, camera yaw rad/s] */
const SCRIPT = [
  [0.8, { forward: 1 }, 0],
  [1.2, { forward: 1, run: true }, 0.5],
  [0.4, { forward: 1, jump: true }, 0.5],
  [0.6, {}, 0.8],
];

/** Largest per-channel difference between two PNGs, decoded in the page (no image library needed). */
function maxPixelDifference(page, a, b) {
  return page.evaluate(async ([x, y]) => {
    const pixels = async (b64) => {
      const bitmap = await createImageBitmap(await (await fetch(`data:image/png;base64,${b64}`)).blob());
      const ctx = new OffscreenCanvas(bitmap.width, bitmap.height).getContext("2d");
      ctx.drawImage(bitmap, 0, 0);
      return ctx.getImageData(0, 0, bitmap.width, bitmap.height).data;
    };
    const [p, q] = await Promise.all([pixels(x), pixels(y)]);
    if (p.length !== q.length) return 255;
    let max = 0;
    for (let i = 0; i < p.length; i++) max = Math.max(max, Math.abs(p[i] - q[i]));
    return max;
  }, [a.toString("base64"), b.toString("base64")]);
}

async function runOnce(page, save) {
  await page.evaluate(() => window.__world.captureBegin());
  const sampled = [];
  let frame = 0;
  for (const [seconds, intent, yaw] of SCRIPT) {
    for (let i = 0; i < Math.round(seconds * FPS); i++) {
      // Jump is a press: only the first step of its segment.
      const once = intent.jump && i > 0 ? { ...intent, jump: false } : intent;
      await page.evaluate(([n, steps, y]) => window.__world.captureStep(n, steps, y), [once, 60 / FPS, yaw]);
      if (save || frame % 15 === 0) {
        const png = await page.screenshot({ type: "png" });
        if (frame % 15 === 0) sampled.push(png);
        if (save) writeFileSync(join(OUT, `frame_${String(frame).padStart(4, "0")}.png`), png);
      }
      frame++;
    }
  }
  const end = await page.evaluate(() => window.__world.state());
  await page.evaluate(() => window.__world.captureEnd());
  return { frames: frame, sampled, end };
}

const check = process.argv.includes("--check");
const server = await startPreview();
const browser = await launchBrowser();
let failed = false;
try {
  mkdirSync(OUT, { recursive: true });
  for (const f of readdirSync(OUT)) if (f.startsWith("frame_")) rmSync(join(OUT, f));
  // The HUD labels are timing-dependent DOM, so captures hide the HUD and record the 3D world only.
  const { page, context, errors } = await openWorld(browser, server.url, { viewport: { width: 960, height: 540 } });
  await page.addStyleTag({ content: ".hud { display: none !important; }" });
  const first = await runOnce(page, !check);
  console.log(`captured ${first.frames} frames; end x=${first.end.x.toFixed(3)} z=${first.end.z.toFixed(3)} yaw=${first.end.camYaw.toFixed(3)}`);
  if (check) {
    const second = await runOnce(page, false);
    const same = ["x", "y", "z", "heading", "camYaw"].every((k) => first.end[k] === second.end[k]);
    // Positive control: two different moments must differ by far more than the tolerance,
    // otherwise the comparison could pass anything.
    const control = await maxPixelDifference(page, first.sampled[0], first.sampled[1]);
    if (control <= PIXEL_TOLERANCE) throw new Error(`comparison is blind: frames 0 and 15 differ by only ${control}`);
    console.log(`control: frames 0 and 15 differ by up to ${control}/255`);
    const diffs = [];
    for (let i = 0; i < first.sampled.length; i++) diffs.push(await maxPixelDifference(page, first.sampled[i], second.sampled[i]));
    const differing = diffs.flatMap((d, i) => (d > PIXEL_TOLERANCE ? [i * 15] : []));
    console.log(`run 2: end state ${same ? "identical" : "DIFFERENT"}; ${diffs.length - differing.length}/${diffs.length} sampled frames match ` +
      `(max pixel difference ${Math.max(...diffs)}/255, tolerance ${PIXEL_TOLERANCE})` +
      (differing.length ? ` (differing frames: ${differing.join(", ")})` : ""));
    failed = !same || differing.length > 0;
    // Keep both versions of a differing frame for inspection.
    for (const f of differing) {
      writeFileSync(join(OUT, `diff_${f}_run1.png`), first.sampled[f / 15]); // gitignored
      writeFileSync(join(OUT, `diff_${f}_run2.png`), second.sampled[f / 15]);
    }
  } else if (spawnSync("ffmpeg", ["-version"]).status === 0) {
    const mp4 = join(OUT, "walk.mp4");
    execFileSync("ffmpeg", ["-hide_banner", "-loglevel", "error", "-y", "-framerate", String(FPS), "-i", join(OUT, "frame_%04d.png"),
      "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", mp4]);
    console.log(`video: ${mp4}`);
  }
  if (errors.length) {
    console.error(`page errors: ${errors.slice(0, 3).join(" | ")}`);
    failed = true;
  }
  await context.close();
} finally {
  await browser.close();
  server.stop();
}
process.exit(failed ? 1 : 0);
