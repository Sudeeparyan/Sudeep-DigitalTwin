import { lazy, Suspense, useEffect, useState } from "react";
import { resolveRoute, type AppRoute } from "./route";

// Separate chunks: 2D routes (/hub, /portfolio) never download three.js, and the world never downloads them.
const WorldScreen = lazy(() => import("./WorldScreen"));
const HubPage = lazy(() => import("./hub/HubPage"));
const PortfolioPage = lazy(() => import("./portfolio2d/PortfolioPage"));

function currentRoute(): AppRoute {
  return resolveRoute(window.location.pathname, window.location.hash);
}

export default function App() {
  const [route, setRoute] = useState<AppRoute>(currentRoute);

  useEffect(() => {
    const sync = () => setRoute(currentRoute());
    window.addEventListener("hashchange", sync);
    window.addEventListener("popstate", sync);
    return () => {
      window.removeEventListener("hashchange", sync);
      window.removeEventListener("popstate", sync);
    };
  }, []);

  return (
    <Suspense fallback={<div className="boot" role="status">Opening…</div>}>
      {route === "hub" ? <HubPage /> : route === "portfolio" ? <PortfolioPage /> : <WorldScreen />}
    </Suspense>
  );
}
