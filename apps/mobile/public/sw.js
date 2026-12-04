/**
 * Offline-First Service Worker for Sudeep's Digital World Mobile Shell (SDT-MOB-003).
 *
 * Precaches public static shell, 3D avatar/robot GLB/VRM models, poster manifests, and audio.
 * STRICT PRIVACY RULE (AGENTS.md R16/R21):
 * - NEVER caches `/v1/jarvis/privacy/*`, `/v1/jarvis/vault/*`, `/v1/auth/*`, or any request with
 *   `Authorization` / `x-vault-session` headers or `Cache-Control: no-store` responses.
 */
const CACHE_NAME = "sdt-world-public-v1";

const PRECACHE_PUBLIC_ASSETS = [
  "./",
  "./index.html",
  "./favicon.svg",
  "./avatars/sudeep.vrm",
  "./trailers/trailers.json",
  "./audio/manifest.json",
];

const NEVER_CACHE_PATH_PREFIXES = [
  "/v1/jarvis/privacy",
  "/v1/jarvis/vault",
  "/v1/auth",
  "/v1/jarvis/ws",
];

function isForbiddenCacheRequest(request) {
  if (!request || request.method !== "GET") return true;
  let url;
  try {
    url = new URL(request.url);
  } catch {
    return true;
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") return true;
  for (const prefix of NEVER_CACHE_PATH_PREFIXES) {
    if (url.pathname.startsWith(prefix) || url.pathname.includes(prefix)) {
      return true;
    }
  }
  if (request.headers) {
    if (request.headers.get("authorization") || request.headers.get("x-vault-session")) {
      return true;
    }
  }
  return false;
}

function isCacheablePublicResponse(response) {
  if (!response || !response.ok || response.status !== 200) return false;
  const cc = (response.headers?.get?.("cache-control") || "").toLowerCase();
  if (cc.includes("no-store") || cc.includes("private")) return false;
  return true;
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_PUBLIC_ASSETS).catch(() => undefined)),
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (isForbiddenCacheRequest(request)) {
    // Hard pass-through to network; never read from or write into CacheStorage.
    return;
  }

  event.respondWith(
    caches.match(request).then((cached) => {
      if (cached) return cached;
      return fetch(request).then((response) => {
        if (isCacheablePublicResponse(response)) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, clone)).catch(() => undefined);
        }
        return response;
      });
    }),
  );
});
