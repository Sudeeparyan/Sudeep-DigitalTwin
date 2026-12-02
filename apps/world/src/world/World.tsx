import { Canvas } from "@react-three/fiber";
import { useEffect, useRef } from "react";
import { installInput } from "../core/input";
import type { WorldRepo } from "../domain/repos";
import { HeroRobots } from "./agents";
import { Nexus } from "./Nexus";
import { Player } from "./Player";
import { Probe } from "./Probe";
import { RepoIslands } from "./RepoIslands";
import { SplineRunner } from "./runner";
import { Sky } from "./Sky";
import { TrailerHoloScreens } from "./trailers";
import { RepoArchipelago } from "./zones/archipelago";
import { ChronoMirrorChamber } from "./zones/chrono";
import { FutureHorizon, SkillForge } from "./zones/forge";
import { CommandNexus } from "./zones/nexus";
import { CareerOdyssey } from "./zones/odyssey";
import { AgentOffice } from "./zones/office";
import { PrivacyVaults } from "./zones/vault";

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
        <CommandNexus />
        <HeroRobots visibilityMode="public" />
        <CareerOdyssey />
        <RepoIslands repos={repos} />
        <RepoArchipelago repos={repos} />
        <TrailerHoloScreens repos={repos} />
        <SkillForge />
        <FutureHorizon />
        <ChronoMirrorChamber />
        <PrivacyVaults />
        <AgentOffice visibilityMode="public" />
        <SplineRunner />
        <Player avatarUrl={avatarUrl} />
        <Probe repos={repos} />
      </Canvas>
    </div>
  );
}
