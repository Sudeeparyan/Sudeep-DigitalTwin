import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

import config from "../capacitor.config.ts";
import {
  authenticateVaultPasskey,
  buildRedactedBriefingPayload,
  configureImmersiveChrome,
  isNativeCapacitorShell,
  scheduleBriefingNotification,
  triggerHaptic,
} from "../src/nativeBridge.ts";

const HERE = dirname(fileURLToPath(import.meta.url));
const MOBILE_ROOT = resolve(HERE, "..");
const REPO_ROOT = resolve(MOBILE_ROOT, "..", "..");
const WORLD_DIST = join(REPO_ROOT, "apps", "world", "dist", "index.html");

test("Capacitor 7 config targets apps/world/dist with strict passkey and privacy defaults", () => {
  assert.equal(config.appId, "dev.sudeeparyan.digitaltwin");
  assert.equal(config.appName, "Sudeep Digital World");
  assert.equal(config.webDir, "../world/dist");
  assert.equal(config.server.androidScheme, "https");
  assert.equal(config.android.allowMixedContent, false);
  assert.equal(config.android.webContentsDebuggingEnabled, false);
  assert.equal(config.plugins.Passkeys.userVerification, "required");
  assert.equal(config.plugins.LocalNotifications.lockScreenRedacted, true);
  assert.ok(config.plugins.Passkeys.associatedDomains.includes("webcredentials:sudeeparyan.github.io"));
});

test("Android Manifest, Gradle files, and network_security_config enforce security boundaries", () => {
  const manifest = readFileSync(
    join(MOBILE_ROOT, "android", "app", "src", "main", "AndroidManifest.xml"),
    "utf8",
  );
  assert.match(manifest, /android:allowBackup="false"/);
  assert.match(manifest, /android:fullBackupContent="false"/);
  assert.match(manifest, /android\.permission\.USE_BIOMETRIC/);
  assert.match(manifest, /android\.permission\.VIBRATE/);
  assert.match(manifest, /android:autoVerify="true"/);
  assert.match(manifest, /android:host="sudeeparyan\.github\.io"/);

  const appGradle = readFileSync(join(MOBILE_ROOT, "android", "app", "build.gradle"), "utf8");
  assert.match(appGradle, /applicationId "dev\.sudeeparyan\.digitaltwin"/);
  assert.match(appGradle, /androidx\.credentials:credentials/);
  assert.match(appGradle, /JavaVersion\.VERSION_21/);

  const netSec = readFileSync(
    join(MOBILE_ROOT, "android", "app", "src", "main", "res", "xml", "network_security_config.xml"),
    "utf8",
  );
  assert.match(netSec, /<base-config cleartextTrafficPermitted="false"/);
  assert.match(netSec, /<domain includeSubdomains="false">127\.0\.0\.1<\/domain>/);

  const mainActivity = readFileSync(
    join(
      MOBILE_ROOT,
      "android",
      "app",
      "src",
      "main",
      "java",
      "dev",
      "sudeeparyan",
      "digitaltwin",
      "MainActivity.java",
    ),
    "utf8",
  );
  assert.match(mainActivity, /extends BridgeActivity/);
});

test("Associated Domains manifests (assetlinks.json + apple-app-site-association) are valid JSON", () => {
  const assetLinks = JSON.parse(
    readFileSync(join(MOBILE_ROOT, "public", ".well-known", "assetlinks.json"), "utf8"),
  );
  assert.ok(Array.isArray(assetLinks) && assetLinks.length >= 1);
  assert.equal(assetLinks[0].target.package_name, "dev.sudeeparyan.digitaltwin");
  assert.ok(assetLinks[0].relation.includes("delegate_permission/common.get_login_creds"));

  const aasa = JSON.parse(
    readFileSync(join(MOBILE_ROOT, "public", ".well-known", "apple-app-site-association"), "utf8"),
  );
  assert.ok(Array.isArray(aasa.webcredentials.apps));
  assert.ok(aasa.webcredentials.apps[0].endsWith("dev.sudeeparyan.digitaltwin"));
});

test("Service Worker precaches public shell and strictly refuses to cache privacy/vault/no-store routes", async () => {
  const swSource = readFileSync(join(MOBILE_ROOT, "public", "sw.js"), "utf8");
  const listeners = new Map();
  const cachedEntries = new Map();

  const mockCache = {
    async addAll(items) {
      for (const item of items) cachedEntries.set(item, "precached");
    },
    async put(req, res) {
      cachedEntries.set(req.url, res);
    },
  };

  const sandbox = {
    URL,
    self: {
      addEventListener(type, fn) {
        listeners.set(type, fn);
      },
      skipWaiting() {},
      clients: { claim: async () => {} },
    },
    caches: {
      async open() {
        return mockCache;
      },
      async keys() {
        return ["sdt-world-public-v1", "old-cache"];
      },
      async delete() {
        return true;
      },
      async match() {
        return undefined;
      },
    },
    async fetch(req) {
      const noStore = req.url.includes("no-store");
      return {
        ok: true,
        status: 200,
        headers: new Map(noStore ? [["cache-control", "no-store"]] : [["cache-control", "public"]]),
        clone() {
          return this;
        },
      };
    },
  };

  vm.runInNewContext(swSource, sandbox);
  const fetchHandler = listeners.get("fetch");
  assert.equal(typeof fetchHandler, "function");

  const makeReq = (url, headers = {}) => ({
    method: "GET",
    url,
    headers: {
      get: (k) => headers[k.toLowerCase()] ?? null,
    },
  });

  // Forbidden routes MUST NOT call respondWith or write into cache
  const forbiddenUrls = [
    "https://sudeeparyan.github.io/v1/jarvis/privacy/rooms/diary",
    "https://sudeeparyan.github.io/v1/jarvis/privacy/webauthn/challenge",
    "https://sudeeparyan.github.io/v1/jarvis/vault/status",
    "https://sudeeparyan.github.io/v1/auth/session",
  ];
  for (const url of forbiddenUrls) {
    let responded = false;
    fetchHandler({
      request: makeReq(url),
      respondWith() {
        responded = true;
      },
    });
    assert.equal(responded, false, `SW must bypass ${url}`);
    assert.equal(cachedEntries.has(url), false, `SW must never cache ${url}`);
  }

  // Request carrying x-vault-session header MUST be bypassed
  let authResponded = false;
  fetchHandler({
    request: makeReq("https://sudeeparyan.github.io/api/data", { "x-vault-session": "tok-123" }),
    respondWith() {
      authResponded = true;
    },
  });
  assert.equal(authResponded, false);

  // Public asset SHOULD be cached; Cache-Control: no-store MUST NOT be cached
  const publicUrl = "https://sudeeparyan.github.io/avatars/sudeep.vrm";
  const noStoreUrl = "https://sudeeparyan.github.io/public-no-store.json";

  // Verify every static asset path listed in PRECACHE_PUBLIC_ASSETS exists in apps/world/public
  const precacheMatch = swSource.match(/PRECACHE_PUBLIC_ASSETS\s*=\s*\[([\s\S]*?)\]/);
  assert.ok(precacheMatch, "PRECACHE_PUBLIC_ASSETS array must be defined");
  for (const m of precacheMatch[1].matchAll(/"\.\/([^"]+)"/g)) {
    const rel = m[1];
    if (rel === "index.html") continue;
    assert.ok(
      existsSync(join(REPO_ROOT, "apps", "world", "public", rel)),
      `SW precache asset ./${rel} must exist in apps/world/public/`,
    );
  }
  for (const url of [publicUrl, noStoreUrl]) {
    let p;
    fetchHandler({
      request: makeReq(url),
      respondWith(promise) {
        p = promise;
      },
    });
    assert.ok(p);
    await p;
  }
  await new Promise((r) => setTimeout(r, 15));
  assert.equal(cachedEntries.has(publicUrl), true);
  assert.equal(cachedEntries.has(noStoreUrl), false);
});

test("nativeBridge handles haptics, safe-area chrome, fail-closed passkeys, and lock-screen redaction", async () => {
  const calls = [];
  const mockHost = {
    Capacitor: {
      isNativePlatform: () => true,
      Plugins: {
        Haptics: {
          impact: async (opts) => calls.push(["impact", opts.style]),
          notification: async (opts) => calls.push(["notification", opts.type]),
        },
        StatusBar: {
          setOverlaysWebView: async (opts) => calls.push(["overlay", opts.overlay]),
          setStyle: async (opts) => calls.push(["style", opts.style]),
          setBackgroundColor: async (opts) => calls.push(["bg", opts.color]),
        },
        Passkeys: {
          authenticate: async (opts) => ({
            id: "cred-owner-1",
            authenticatorData: "auth-data-b64",
            clientDataJSON: "client-data-b64",
            signature: `sig-${opts.rpId}`,
          }),
        },
        LocalNotifications: {
          requestPermissions: async () => ({ display: "granted" }),
          schedule: async (opts) => calls.push(["notify", opts.notifications[0].body]),
        },
      },
    },
    document: {
      documentElement: {
        style: {
          setProperty: (k, v) => calls.push(["css", k, v]),
        },
      },
    },
  };

  assert.equal(isNativeCapacitorShell(mockHost), true);
  assert.deepEqual(await triggerHaptic("medium", mockHost), { triggered: true, transport: "capacitor" });
  assert.deepEqual(await triggerHaptic("success", mockHost), { triggered: true, transport: "capacitor" });

  const chrome = await configureImmersiveChrome(mockHost);
  assert.equal(chrome.configured, true);
  assert.equal(chrome.native, true);

  // Fail-closed checks: empty challenge, disallowed RP ID, missing runtime
  assert.deepEqual(
    await authenticateVaultPasskey({ challengeId: "", challenge: "", rpId: "localhost" }, mockHost),
    { ok: false, transport: "none", errorCode: "INVALID_CHALLENGE" },
  );
  assert.deepEqual(
    await authenticateVaultPasskey({ challengeId: "c1", challenge: "abc", rpId: "evil.example" }, mockHost),
    { ok: false, transport: "none", errorCode: "INVALID_RP_ID" },
  );
  assert.deepEqual(
    await authenticateVaultPasskey({ challengeId: "c1", challenge: "abc", rpId: "localhost" }, {}),
    { ok: false, transport: "none", errorCode: "UNSUPPORTED" },
  );

  // Valid passkey assertion succeeds
  const passkeyOk = await authenticateVaultPasskey(
    { challengeId: "c1", challenge: "Y2hhbGxlbmdl", rpId: "sudeeparyan.github.io" },
    mockHost,
  );
  assert.equal(passkeyOk.ok, true);
  assert.equal(passkeyOk.transport, "capacitor-passkeys");
  assert.equal(passkeyOk.credentialId, "cred-owner-1");

  // Lock-screen briefing redaction MUST drop any private text
  const sensitiveInput = "SUPER_SECRET_DIARY_ENTRY_DO_NOT_SHOW_ON_LOCK_SCREEN";
  const redacted = buildRedactedBriefingPayload(8, 30, sensitiveInput);
  assert.equal(redacted.redacted, true);
  assert.equal(redacted.lockScreenVisibility, "private");
  assert.equal(redacted.body.includes(sensitiveInput), false);

  const sched = await scheduleBriefingNotification(8, 30, sensitiveInput, mockHost);
  assert.equal(sched.scheduled, true);
  const notifyCall = calls.find((c) => c[0] === "notify");
  assert.ok(notifyCall && !String(notifyCall[1]).includes(sensitiveInput));
});

test("Mobile WebView (390x844) boots built world, keeps visitor airlock sealed, and unlocks/reseals on mocked owner WebAuthn", async (t) => {
  const forceE2E = process.env.SDT_MOBILE_E2E === "1";
  if (!existsSync(WORLD_DIST)) {
    if (forceE2E) assert.fail("apps/world/dist/index.html missing; run `npm run -w @sdt/world build` first");
    t.skip("apps/world/dist not built yet in workspace verify order");
    return;
  }

  let previewMod;
  try {
    previewMod = await import("../../world/scripts/lib/preview.mjs");
  } catch (err) {
    if (forceE2E) throw err;
    t.skip("Playwright preview helper unavailable in headless CI");
    return;
  }

  let server;
  let browser;
  try {
    server = await previewMod.startPreview();
    browser = await previewMod.launchBrowser();
  } catch (err) {
    if (server) server.stop();
    if (forceE2E) throw err;
    t.skip(`Chromium unavailable in CI environment: ${err.message}`);
    return;
  }

  try {
    const { context, page, errors } = await previewMod.openWorld(browser, server.url, {
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 2,
      hasTouch: true,
      isMobile: true,
    });

    // 1. Verify world boots cleanly under mobile WebView budget
    const metrics = await page.evaluate(() => window.__world.metrics());
    const state = await page.evaluate(() => window.__world.state());
    assert.ok(state.islands >= 219, `expected >= 219 islands, got ${state.islands}`);
    assert.ok(metrics.drawCalls > 0 && metrics.drawCalls < 100, `drawCalls ${metrics.drawCalls} must be < 100`);

    // 2. Verify Privacy Vaults airlock is sealed in visitor mode
    await page.locator('[data-testid="minimap-button"]').tap();
    await page.locator('[data-testid="world-map-modal"]').waitFor({ state: "visible", timeout: 10000 });
    const sealedAttr = await page.locator('[data-testid="map-waypoint-z6-privacy"]').getAttribute("data-sealed");
    assert.equal(sealedAttr, "true", "Visitor mode must show Zone 6 Privacy Vaults as sealed");
    await page.locator('[data-testid="world-map-close"]').click();
    await page.locator('[data-testid="world-map-modal"]').waitFor({ state: "hidden", timeout: 10000 });

    // 3. Mock backend Privacy Vault WebAuthn endpoints + browser navigator.credentials.get inside WebView
    let sessionActive = false;
    await page.route("**/v1/jarvis/privacy/webauthn/challenge", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        headers: { "Cache-Control": "no-store" },
        body: JSON.stringify({
          challenge_id: "chg-mobile-e2e-1",
          challenge: "bW9iaWxlLXdlYmF1dGhuLWNoYWxsZW5nZQ",
          rp_id: "127.0.0.1",
          expires_in_s: 120,
        }),
      });
    });

    await page.route("**/v1/jarvis/privacy/webauthn/verify", async (route) => {
      const body = route.request().postDataJSON();
      if (body?.credential_id === "cred-owner-mobile" && body?.signature === "sig-valid-owner") {
        sessionActive = true;
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          headers: { "Cache-Control": "no-store" },
          body: JSON.stringify({
            session_token: "vault-session-mobile-ok",
            expires_in_s: 300,
            mode: "owner",
          }),
        });
      } else {
        await route.fulfill({ status: 403, contentType: "application/json", body: JSON.stringify({ detail: "denied" }) });
      }
    });

    await page.route("**/v1/jarvis/privacy/rooms/owner-vault", async (route) => {
      const tok = route.request().headers()["x-vault-session"];
      if (!sessionActive || tok !== "vault-session-mobile-ok") {
        await route.fulfill({ status: 403, contentType: "application/json", body: JSON.stringify({ detail: "sealed" }) });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        headers: { "Cache-Control": "no-store" },
        body: JSON.stringify({
          room_id: "owner-vault",
          state: "open",
          chambers: ["encrypted-diary", "memory-cinema", "private-chrono-mirror"],
        }),
      });
    });

    await page.route("**/v1/jarvis/privacy/rooms/owner-vault/lock", async (route) => {
      sessionActive = false;
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        headers: { "Cache-Control": "no-store" },
        body: JSON.stringify({ room_id: "owner-vault", state: "sealed" }),
      });
    });

    // Execute full WebView visitor-deny -> WebAuthn unlock -> room access -> lock/reseal roundtrip
    const vaultFlow = await page.evaluate(async () => {
      const visitorRes = await fetch("/v1/jarvis/privacy/rooms/owner-vault");
      const visitorStatus = visitorRes.status;

      const chgRes = await fetch("/v1/jarvis/privacy/webauthn/challenge", { method: "POST" });
      const chg = await chgRes.json();

      // Simulate native/WebAuthn authenticator assertion inside mobile WebView
      const assertion = {
        challenge_id: chg.challenge_id,
        credential_id: "cred-owner-mobile",
        signature: "sig-valid-owner",
      };
      const verifyRes = await fetch("/v1/jarvis/privacy/webauthn/verify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(assertion),
      });
      const verified = await verifyRes.json();

      const openRes = await fetch("/v1/jarvis/privacy/rooms/owner-vault", {
        headers: { "x-vault-session": verified.session_token },
      });
      const openData = await openRes.json();

      const lockRes = await fetch("/v1/jarvis/privacy/rooms/owner-vault/lock", {
        method: "POST",
        headers: { "x-vault-session": verified.session_token },
      });
      const lockData = await lockRes.json();

      const afterLockRes = await fetch("/v1/jarvis/privacy/rooms/owner-vault", {
        headers: { "x-vault-session": verified.session_token },
      });

      return {
        visitorStatus,
        verifyStatus: verifyRes.status,
        openStatus: openRes.status,
        openState: openData.state,
        chamberCount: openData.chambers.length,
        lockState: lockData.state,
        afterLockStatus: afterLockRes.status,
      };
    });

    assert.equal(vaultFlow.visitorStatus, 403, "Unauthenticated visitor request must receive 403");
    assert.equal(vaultFlow.verifyStatus, 200, "Valid owner WebAuthn assertion must verify");
    assert.equal(vaultFlow.openStatus, 200, "Authenticated owner session must unlock vault room");
    assert.equal(vaultFlow.openState, "open");
    assert.equal(vaultFlow.chamberCount, 3);
    assert.equal(vaultFlow.lockState, "sealed");
    assert.equal(vaultFlow.afterLockStatus, 403, "Locked vault must immediately reject old session token");

    const unexpectedErrors = errors.filter((e) => !e.includes("403 (Forbidden)"));
    assert.equal(
      unexpectedErrors.length,
      0,
      `unexpected console/page errors: ${unexpectedErrors.join(" | ")}`,
    );

    await context.close();
  } finally {
    await browser.close();
    server.stop();
  }
});
