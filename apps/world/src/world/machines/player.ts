// Pure TypeScript playback engine for sdt.machine-events/1 (ADR-012, AGENTS.md R13).
// Zero Three.js or React dependencies: deterministic state transitions, caption timeline,
// node/edge pulse computation, and instanced draw-call budget verification.
import type { MachineEvents } from "../../../../../packages/world-data/generated/ts/machine-events";
import type {
  MachineEdge,
  MachineEvent,
  MachineProfile,
  MachineStation,
  SwitchValues,
} from "./fixtures";

export type PlaybackStatus = "idle" | "playing" | "paused" | "completed";

export interface MachinePlaybackOptions {
  speed?: number;
  stepDurationMs?: number;
  loop?: boolean;
  autoPlay?: boolean;
}

export interface MachinePlaybackState {
  readonly machineId: string;
  readonly events: MachineEvents;
  readonly switches: Readonly<SwitchValues>;
  readonly status: PlaybackStatus;
  readonly stepIndex: number;
  readonly stepProgress: number; // [0, 1] within current step
  readonly elapsedMs: number;
  readonly speed: number;
  readonly stepDurationMs: number;
  readonly loop: boolean;
}

export interface CaptionTimelineEntry {
  readonly step: number;
  readonly part: string;
  readonly action: string;
  readonly caption: string;
  readonly verdict: string | null;
  readonly tokens: number;
  readonly ms: number;
  readonly trace: string | null;
}

export interface CaptionSnapshot {
  readonly machineId: string;
  readonly configHash: string;
  readonly stepIndex: number;
  readonly totalSteps: number;
  readonly step: number;
  readonly part: string;
  readonly action: string;
  readonly caption: string;
  readonly verdict: string | null;
  readonly evidence: readonly string[];
  readonly cardsInContext: readonly string[];
  readonly trace: string | null;
  readonly cumulativeTokens: number;
  readonly cumulativeMs: number;
  readonly progress: number;
  readonly status: PlaybackStatus;
  readonly switches: Readonly<SwitchValues>;
}

export interface ActivePacketVisual {
  readonly active: boolean;
  readonly fromStationId: string;
  readonly toStationId: string;
  readonly t: number;
  readonly verdict: string | null;
}

export interface VisualPulseState {
  readonly activeStationId: string;
  readonly stationPulses: Readonly<Record<string, number>>;
  readonly edgePulses: Readonly<Record<string, number>>;
  readonly packet: ActivePacketVisual;
}

export interface MachineRoomRenderConfig {
  readonly stationCount: number;
  readonly edgeCount: number;
  readonly packetCount: number;
  readonly switchCount: number;
  readonly includeCodeRealmPortal: boolean;
}

export interface DrawCallBreakdown {
  readonly platformMesh: number;
  readonly stationsInstanced: number;
  readonly edgesInstanced: number;
  readonly packetsInstanced: number;
  readonly switchesInstanced: number;
  readonly codeRealmPortalMesh: number;
}

export interface DrawCallBudgetReport {
  readonly breakdown: DrawCallBreakdown;
  readonly totalDrawCalls: number;
  readonly maxAllowedDrawCalls: number;
  readonly withinBudget: boolean;
  readonly totalInstances: number;
}

export const DEFAULT_STEP_DURATION_MS = 1200;
export const MACHINE_ROOM_DRAW_CALL_CAP = 6;

function clamp(v: number, min: number, max: number): number {
  return v < min ? min : v > max ? max : v;
}

function clampSpeed(speed: number): number {
  if (!Number.isFinite(speed) || speed <= 0) return 1;
  return clamp(speed, 0.25, 4);
}

export function createPlayerState(
  events: MachineEvents,
  switches: SwitchValues = {},
  options: MachinePlaybackOptions = {},
): MachinePlaybackState {
  const stepDurationMs =
    options.stepDurationMs && options.stepDurationMs > 0
      ? Math.round(options.stepDurationMs)
      : DEFAULT_STEP_DURATION_MS;
  return {
    machineId: events.machine,
    events,
    switches: { ...switches },
    status: options.autoPlay ? "playing" : "idle",
    stepIndex: 0,
    stepProgress: 0,
    elapsedMs: 0,
    speed: clampSpeed(options.speed ?? 1),
    stepDurationMs,
    loop: options.loop ?? false,
  };
}

export function createPlayerForProfile(
  profile: MachineProfile,
  switches?: SwitchValues,
  options?: MachinePlaybackOptions,
  seed?: number,
): MachinePlaybackState {
  const merged: SwitchValues = { ...profile.defaultSwitches, ...(switches ?? {}) };
  const events = profile.simulate(merged, seed);
  return createPlayerState(events, merged, options);
}

export function play(state: MachinePlaybackState): MachinePlaybackState {
  if (state.status === "completed") {
    return {
      ...state,
      status: "playing",
      stepIndex: 0,
      stepProgress: 0,
      elapsedMs: 0,
    };
  }
  return state.status === "playing" ? state : { ...state, status: "playing" };
}

export function pause(state: MachinePlaybackState): MachinePlaybackState {
  return state.status === "playing" ? { ...state, status: "paused" } : state;
}

export function togglePlay(state: MachinePlaybackState): MachinePlaybackState {
  return state.status === "playing" ? pause(state) : play(state);
}

export function reset(state: MachinePlaybackState): MachinePlaybackState {
  return {
    ...state,
    status: "idle",
    stepIndex: 0,
    stepProgress: 0,
    elapsedMs: 0,
  };
}

export function setSpeed(state: MachinePlaybackState, speed: number): MachinePlaybackState {
  return { ...state, speed: clampSpeed(speed) };
}

export function stepForward(state: MachinePlaybackState): MachinePlaybackState {
  const last = state.events.events.length - 1;
  const nextIndex = Math.min(last, state.stepIndex + 1);
  const reachedEnd = nextIndex === last && state.stepIndex === last;
  return {
    ...state,
    status: reachedEnd ? "completed" : "paused",
    stepIndex: nextIndex,
    stepProgress: reachedEnd ? 1 : 0,
    elapsedMs: nextIndex * state.stepDurationMs,
  };
}

export function stepBackward(state: MachinePlaybackState): MachinePlaybackState {
  const prevIndex = Math.max(0, state.stepIndex - 1);
  return {
    ...state,
    status: "paused",
    stepIndex: prevIndex,
    stepProgress: 0,
    elapsedMs: prevIndex * state.stepDurationMs,
  };
}

export function scrubToStep(
  state: MachinePlaybackState,
  stepIndex: number,
  progress = 0,
): MachinePlaybackState {
  const last = state.events.events.length - 1;
  const clampedStep = clamp(Math.floor(stepIndex), 0, last);
  const clampedProgress = clamp(progress, 0, 1);
  const elapsedMs = Math.round((clampedStep + clampedProgress) * state.stepDurationMs);
  const completed = clampedStep === last && clampedProgress >= 1;
  return {
    ...state,
    status: completed ? "completed" : state.status === "completed" ? "paused" : state.status,
    stepIndex: clampedStep,
    stepProgress: clampedProgress,
    elapsedMs,
  };
}

export function scrubToProgress(
  state: MachinePlaybackState,
  normalized01: number,
): MachinePlaybackState {
  const total = state.events.events.length;
  const n = clamp(normalized01, 0, 1);
  if (n >= 1) {
    return scrubToStep(state, total - 1, 1);
  }
  const scaled = n * total;
  const idx = Math.min(total - 1, Math.floor(scaled));
  const frac = scaled - idx;
  return scrubToStep(state, idx, frac);
}

/**
 * Pure deterministic time advance. Does nothing unless status === "playing".
 */
export function tick(state: MachinePlaybackState, deltaMs: number): MachinePlaybackState {
  if (state.status !== "playing" || !Number.isFinite(deltaMs) || deltaMs <= 0) {
    return state;
  }
  const totalSteps = state.events.events.length;
  const totalDuration = totalSteps * state.stepDurationMs;
  const advanced = state.elapsedMs + deltaMs * state.speed;

  if (advanced >= totalDuration) {
    if (state.loop) {
      const wrapped = advanced % totalDuration;
      const stepIndex = Math.min(totalSteps - 1, Math.floor(wrapped / state.stepDurationMs));
      const stepProgress = (wrapped - stepIndex * state.stepDurationMs) / state.stepDurationMs;
      return {
        ...state,
        stepIndex,
        stepProgress: clamp(stepProgress, 0, 1),
        elapsedMs: wrapped,
      };
    }
    return {
      ...state,
      status: "completed",
      stepIndex: totalSteps - 1,
      stepProgress: 1,
      elapsedMs: totalDuration,
    };
  }

  const stepIndex = Math.min(totalSteps - 1, Math.floor(advanced / state.stepDurationMs));
  const stepProgress = (advanced - stepIndex * state.stepDurationMs) / state.stepDurationMs;
  return {
    ...state,
    stepIndex,
    stepProgress: clamp(stepProgress, 0, 1),
    elapsedMs: advanced,
  };
}

/**
 * Mutates one or more switches and deterministically re-simulates the event timeline.
 */
export function mutateSwitches(
  state: MachinePlaybackState,
  patch: SwitchValues,
  simulate: (switches: SwitchValues, seed?: number) => MachineEvents,
): MachinePlaybackState {
  const nextSwitches: SwitchValues = { ...state.switches, ...patch };
  const nextEvents = simulate(nextSwitches, state.events.seed);
  return {
    ...state,
    machineId: nextEvents.machine,
    events: nextEvents,
    switches: nextSwitches,
    status: state.status === "playing" ? "playing" : "idle",
    stepIndex: 0,
    stepProgress: 0,
    elapsedMs: 0,
  };
}

/**
 * Cycles a switch in a MachineProfile to its next valid option (for 3D pedestal click).
 */
export function cycleProfileSwitch(
  state: MachinePlaybackState,
  profile: MachineProfile,
  switchId: string,
): MachinePlaybackState {
  const def = profile.switches.find((s) => s.id === switchId);
  if (!def || def.options.length === 0) return state;
  const current = state.switches[switchId] ?? def.defaultValue;
  const idx = def.options.indexOf(current);
  const nextValue = def.options[(idx + 1) % def.options.length];
  return mutateSwitches(state, { [switchId]: nextValue }, profile.simulate);
}

// ---------------------------------------------------------------------------
// Caption Timeline & Visual Pulse Helpers (Pure)
// ---------------------------------------------------------------------------

export function getCurrentEvent(state: MachinePlaybackState): MachineEvent {
  const list = state.events.events;
  const idx = clamp(state.stepIndex, 0, list.length - 1);
  return list[idx];
}

export function getCaptionTimeline(events: MachineEvents): readonly CaptionTimelineEntry[] {
  return events.events.map((e) => ({
    step: e.step,
    part: e.part,
    action: e.action,
    caption: e.caption,
    verdict: e.verdict,
    tokens: e.cost.tokens,
    ms: e.cost.ms,
    trace: e.trace,
  }));
}

export function getCaptionSnapshot(state: MachinePlaybackState): CaptionSnapshot {
  const list = state.events.events;
  const ev = getCurrentEvent(state);
  let cumulativeTokens = 0;
  let cumulativeMs = 0;
  for (let i = 0; i <= state.stepIndex && i < list.length; i++) {
    cumulativeTokens += list[i].cost.tokens;
    cumulativeMs += list[i].cost.ms;
  }
  const progress = clamp((state.stepIndex + state.stepProgress) / list.length, 0, 1);
  return {
    machineId: state.machineId,
    configHash: state.events.config_hash,
    stepIndex: state.stepIndex,
    totalSteps: list.length,
    step: ev.step,
    part: ev.part,
    action: ev.action,
    caption: ev.caption,
    verdict: ev.verdict,
    evidence: ev.evidence,
    cardsInContext: ev.cards_in_context,
    trace: ev.trace,
    cumulativeTokens,
    cumulativeMs,
    progress,
    status: state.status,
    switches: state.switches,
  };
}

/**
 * Computes normalized pulse intensities [0, 1] for every pipeline station & edge,
 * plus the active animated packet's source, target, and interpolation parameter t.
 */
export function computeVisualPulse(
  state: MachinePlaybackState,
  stations: readonly MachineStation[],
  edges: readonly MachineEdge[],
): VisualPulseState {
  const list = state.events.events;
  const current = getCurrentEvent(state);
  const prev = state.stepIndex > 0 ? list[state.stepIndex - 1] : null;
  const visited = new Set<string>();
  for (let i = 0; i < state.stepIndex; i++) {
    visited.add(list[i].part);
  }

  const wave = 0.78 + 0.22 * Math.sin(state.stepProgress * Math.PI);
  const stationPulses: Record<string, number> = {};
  for (const s of stations) {
    if (s.id === current.part) {
      stationPulses[s.id] = Number(wave.toFixed(4));
    } else if (prev && s.id === prev.part) {
      stationPulses[s.id] = 0.45;
    } else if (visited.has(s.id)) {
      stationPulses[s.id] = 0.28;
    } else {
      stationPulses[s.id] = 0.08;
    }
  }

  const edgePulses: Record<string, number> = {};
  let packetFrom = prev ? prev.part : current.part;
  let packetTo = current.part;

  for (const e of edges) {
    if (prev && e.from === prev.part && e.to === current.part) {
      edgePulses[e.id] = Number((0.75 + 0.25 * state.stepProgress).toFixed(4));
      packetFrom = e.from;
      packetTo = e.to;
    } else if (e.to === current.part) {
      edgePulses[e.id] = 0.6;
    } else if (visited.has(e.from) && visited.has(e.to)) {
      edgePulses[e.id] = 0.25;
    } else {
      edgePulses[e.id] = 0.08;
    }
  }

  return {
    activeStationId: current.part,
    stationPulses,
    edgePulses,
    packet: {
      active: stations.length > 0 && packetFrom !== packetTo,
      fromStationId: packetFrom,
      toStationId: packetTo,
      t: clamp(state.stepProgress, 0, 1),
      verdict: current.verdict,
    },
  };
}

// ---------------------------------------------------------------------------
// Instanced Draw-Call Budget Estimator (AGENTS.md R14)
// ---------------------------------------------------------------------------

/**
 * Estimates exact WebGL draw calls for MachineRoom.tsx using InstancedMesh batching.
 * Entire Machine Room stays <= 6 draw calls regardless of station/edge/packet/switch counts.
 */
export function estimateMachineRoomDrawCalls(
  config: MachineRoomRenderConfig,
): DrawCallBudgetReport {
  const breakdown: DrawCallBreakdown = {
    platformMesh: 1,
    stationsInstanced: config.stationCount > 0 ? 1 : 0,
    edgesInstanced: config.edgeCount > 0 ? 1 : 0,
    packetsInstanced: config.packetCount > 0 ? 1 : 0,
    switchesInstanced: config.switchCount > 0 ? 1 : 0,
    codeRealmPortalMesh: config.includeCodeRealmPortal ? 1 : 0,
  };
  const totalDrawCalls =
    breakdown.platformMesh +
    breakdown.stationsInstanced +
    breakdown.edgesInstanced +
    breakdown.packetsInstanced +
    breakdown.switchesInstanced +
    breakdown.codeRealmPortalMesh;

  const totalInstances =
    1 +
    Math.max(0, config.stationCount) +
    Math.max(0, config.edgeCount) +
    Math.max(0, config.packetCount) +
    Math.max(0, config.switchCount) +
    (config.includeCodeRealmPortal ? 1 : 0);

  return {
    breakdown,
    totalDrawCalls,
    maxAllowedDrawCalls: MACHINE_ROOM_DRAW_CALL_CAP,
    withinBudget: totalDrawCalls <= MACHINE_ROOM_DRAW_CALL_CAP,
    totalInstances,
  };
}
