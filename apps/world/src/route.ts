/** `/hub` (dev and preview servers) or `#hub` (any static host, which has no route fallback). */
export function isHubRoute(pathname: string, hash: string): boolean {
  return /(^|\/)hub\/?$/.test(pathname) || /^#\/?hub\/?$/.test(hash);
}

/** `/portfolio` (dev and preview servers) or `#portfolio` (any static host). */
export function isPortfolioRoute(pathname: string, hash: string): boolean {
  return /(^|\/)portfolio\/?$/.test(pathname) || /^#\/?portfolio\/?$/.test(hash);
}

export type AppRoute = "world" | "hub" | "portfolio";

export function resolveRoute(pathname: string, hash: string): AppRoute {
  if (isHubRoute(pathname, hash)) return "hub";
  if (isPortfolioRoute(pathname, hash)) return "portfolio";
  return "world";
}
