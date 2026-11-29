import { Canvas } from "@react-three/fiber";
import { useEffect, useRef } from "react";
import { installInput } from "../core/input";
import type { WorldRepo } from "../domain/repos";
import { Nexus } from "./Nexus";
import { Player } from "./Player";
import { Probe } from "./Probe";
import { RepoIslands } from "./RepoIslands";
import { Sky } from "./Sky";

export function World({ repos, avatarUrl }: { repos: readonly WorldRepo[]; avatarUrl: string }) {
  const surface = useRef<HTMLDivElement>(null);
  useEffect(() => installInput(surface.current!), []);
  return (
    <div ref={surface} className="surface">
      <Canvas
        camera={{ fov: 55, near: 0.1, far: 700, position: [0, 4, 19] }}
        dpr={[1, 1.75]}
        gl={{ antialias: true, powerPreference: "high-performance" }}
      >
        <Sky />
        <Nexus />
        <RepoIslands repos={repos} />
        <Player avatarUrl={avatarUrl} />
        <Probe repos={repos} />
      </Canvas>
    </div>
  );
}
