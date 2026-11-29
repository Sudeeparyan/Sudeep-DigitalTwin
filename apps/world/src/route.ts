/** `/hub` (dev and preview servers) or `#hub` (any static host, which has no route fallback). */
export function isHubRoute(pathname: string, hash: string): boolean {
  return /(^|\/)hub\/?$/.test(pathname) || /^#\/?hub\/?$/.test(hash);
}
