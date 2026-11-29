import { lazy, Suspense, useState } from "react";
import { isHubRoute } from "./route";

// Separate chunks: the 2D hub never downloads three.js, and the world never downloads the hub.
const WorldScreen = lazy(() => import("./WorldScreen"));
const HubPage = lazy(() => import("./hub/HubPage"));

export default function App() {
  const [hub] = useState(() => isHubRoute(window.location.pathname, window.location.hash));
  return (
    <Suspense fallback={<div className="boot" role="status">Opening…</div>}>
      {hub ? <HubPage /> : <WorldScreen />}
    </Suspense>
  );
}
