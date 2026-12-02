// HUD overlay: title, controls hint, floating joystick, jump and sprint buttons, look switch, island
// labels and the loading card. Panels only; no game logic here.
import { useEffect, useState, useSyncExternalStore } from "react";
import { input, queueJump, router, stickListeners } from "../core/input";
import { JOYSTICK_RADIUS } from "../domain/controls";
import { labelStore, type Label } from "../world/Probe";
import { runnerStore } from "../world/runner";
import { worldState } from "../world/worldState";
import { JarvisSpatialHud } from "./JarvisSpatialHud";
import { MemoryCinemaPanel } from "./memory-cinema";
import { Minimap } from "./Minimap";
import { RepoExplorerPanel } from "./RepoExplorer";
import { RunnerHud } from "./RunnerHud";
import { TwinPanel } from "./twin";
import { WorkforcePanel } from "./Workforce";
import { WorldMapModal } from "./WorldMapModal";

function useStick() {
  const [stick, setStick] = useState(router.stick);
  useEffect(() => {
    const on = () => setStick(router.stick ? { ...router.stick } : null);
    stickListeners.add(on);
    return () => { stickListeners.delete(on); };
  }, []);
  return stick;
}

function useLabels(): Label[] {
  return useSyncExternalStore(
    (cb) => { labelStore.listeners.add(cb); return () => labelStore.listeners.delete(cb); },
    () => labelStore.labels,
  );
}

const isTouch = () => typeof window !== "undefined" && window.matchMedia?.("(pointer: coarse)").matches;

export function Hud({ repoCount, look, onToggleLook }: { repoCount: number; look: "a" | "b"; onToggleLook: () => void }) {
  const stick = useStick();
  const labels = useLabels();
  const [ready, setReady] = useState(false);
  const [sprint, setSprint] = useState(input.touchSprint);
  const [twinOpen, setTwinOpen] = useState(false);
  const [cinemaOpen, setCinemaOpen] = useState(false);
  const [workforceOpen, setWorkforceOpen] = useState(false);
  const [explorerOpen, setExplorerOpen] = useState(false);
  const [voiceOpen, setVoiceOpen] = useState(false);
  const [mapOpen, setMapOpen] = useState(false);
  const runnerSnap = useSyncExternalStore(
    (cb) => runnerStore.subscribe(cb),
    () => runnerStore.getSnapshot(),
  );
  const touch = isTouch();

  useEffect(() => {
    if (ready) return;
    const t = window.setInterval(() => { if (worldState.avatarReady && worldState.framesDrawn > 3) setReady(true); }, 150);
    return () => window.clearInterval(t);
  }, [ready]);

  return (
    <div className="hud">
      {!runnerSnap.active && (
        <>
          <header className="hud-title">
            <strong>Sudeep&rsquo;s Digital World</strong>
            <span>Command Nexus · {repoCount} public repos in the sky</span>
          </header>
          <div className="hud-top-right">
            <button
              type="button"
              className="hud-look"
              onClick={() => { setCinemaOpen(false); setWorkforceOpen(false); setExplorerOpen(false); setVoiceOpen(false); setMapOpen(false); setTwinOpen((v) => !v); }}
              aria-expanded={twinOpen}
              aria-label="Jarvis Twin — Open Jarvis Twin and Simulation panel"
            >
              Jarvis Twin
            </button>
            <button
              type="button"
              className="hud-look"
              onClick={() => { setTwinOpen(false); setCinemaOpen(false); setWorkforceOpen(false); setExplorerOpen(false); setMapOpen(false); setVoiceOpen((v) => !v); }}
              aria-expanded={voiceOpen}
              aria-label="Voice — Open Jarvis Spatial Voice HUD"
            >
              Voice
            </button>
            <button
              type="button"
              className="hud-look"
              onClick={() => { setTwinOpen(false); setWorkforceOpen(false); setExplorerOpen(false); setVoiceOpen(false); setMapOpen(false); setCinemaOpen((v) => !v); }}
              aria-expanded={cinemaOpen}
              aria-label="Cinema — Open Learning Log and Memory Cinema"
            >
              Cinema
            </button>
            <button
              type="button"
              className="hud-look"
              onClick={() => { setTwinOpen(false); setCinemaOpen(false); setExplorerOpen(false); setVoiceOpen(false); setMapOpen(false); setWorkforceOpen((v) => !v); }}
              aria-expanded={workforceOpen}
              aria-label="Workforce — Open Agent Workforce and Approval Tray"
            >
              Workforce
            </button>
            <button
              type="button"
              className="hud-look"
              onClick={() => { setTwinOpen(false); setCinemaOpen(false); setWorkforceOpen(false); setVoiceOpen(false); setMapOpen(false); setExplorerOpen((v) => !v); }}
              aria-expanded={explorerOpen}
              aria-label="Repos — Open Repository Explorer and Search"
            >
              Repos
            </button>
            <button
              type="button"
              className="hud-look"
              onClick={() => {
                setTwinOpen(false);
                setCinemaOpen(false);
                setWorkforceOpen(false);
                setExplorerOpen(false);
                setVoiceOpen(false);
                setMapOpen(false);
                runnerStore.start();
              }}
              aria-pressed={runnerSnap.active}
              aria-label="Runner — Toggle 3-Lane Spline Runner mode"
            >
              Runner
            </button>
            <a className="hud-hub" href={`${import.meta.env.BASE_URL}#portfolio`}>2D Portfolio</a>
            <a className="hud-hub" href={`${import.meta.env.BASE_URL}#hub`} target="_blank" rel="noreferrer">Agent Hub</a>
            <button type="button" className="hud-look" onClick={onToggleLook} aria-label={`Look ${look.toUpperCase()} — Switch placeholder avatar look`}>
              Look {look.toUpperCase()}
            </button>
          </div>
          <Minimap mapOpen={mapOpen} onOpenMap={() => setMapOpen(true)} />
        </>
      )}
      <WorldMapModal
        open={mapOpen}
        onOpenChange={setMapOpen}
        onTeleport={(wp) => {
          worldState.body.x = wp.teleportPosition.x;
          worldState.body.z = wp.teleportPosition.z;
          worldState.body.heading = wp.teleportHeading;
          setMapOpen(false);
        }}
      />
      <RunnerHud />
      <JarvisSpatialHud open={voiceOpen} onOpenChange={setVoiceOpen} variant="drawer" showLauncher={false} />
      <TwinPanel open={twinOpen} onOpenChange={setTwinOpen} variant="drawer" showLauncher={false} />
      <MemoryCinemaPanel open={cinemaOpen} onOpenChange={setCinemaOpen} variant="drawer" showLauncher={false} />
      <WorkforcePanel open={workforceOpen} onOpenChange={setWorkforceOpen} variant="drawer" showLauncher={false} />
      <RepoExplorerPanel
        open={explorerOpen}
        onOpenChange={setExplorerOpen}
        variant="drawer"
        showLauncher={false}
        onTeleportToRepo={(repo) => {
          const target = repo.teleportTarget;
          worldState.body.x = target.x;
          worldState.body.z = target.z;
          worldState.body.heading = target.heading;
          setExplorerOpen(false);
        }}
      />
      {!runnerSnap.active && (
        <p className="hud-hint">
          {touch ? "Left thumb: move · right side: look" : "WASD move · drag to look · Shift sprint · Space jump · C walk"}
        </p>
      )}
      {!runnerSnap.active && touch && (
        <div className="hud-buttons">
          <button type="button" aria-pressed={sprint} className={sprint ? "on" : ""}
            onClick={() => { input.touchSprint = !sprint; setSprint(!sprint); }}>
            Sprint
          </button>
          <button type="button" className="jump" onPointerDown={(e) => { e.preventDefault(); queueJump(); }}>
            Jump
          </button>
        </div>
      )}
      {stick && (
        <>
          <div className="stick-base" style={{ left: stick.origin.x - JOYSTICK_RADIUS, top: stick.origin.y - JOYSTICK_RADIUS }} />
          <div className="stick-knob" style={{ left: stick.knob.x - 24, top: stick.knob.y - 24 }} />
        </>
      )}
      {ready && labels.map((l) => (
        <span key={l.key} className="island-label" style={{ transform: `translate(${l.x}px, ${l.y}px) translate(-50%, -100%)` }}>
          {l.text}
        </span>
      ))}
      {!ready && (
        <div className="hud-loading" role="status">
          <strong>Opening the Nexus…</strong>
          <span>Loading the avatar</span>
        </div>
      )}
    </div>
  );
}
