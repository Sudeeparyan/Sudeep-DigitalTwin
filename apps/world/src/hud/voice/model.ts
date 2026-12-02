/**
 * Pure TypeScript voice HUD domain model, 5-viseme interpolator, PTT state machine,
 * Q14 voice policy, F-15 audio-description helper, and WebSocket + offline fallback client.
 *
 * Pure domain module (AGENTS.md R13, SDT-JRV-005): zero Three.js or DOM dependencies.
 */

import {
  clampWeight,
  type ExpressionTarget,
  type MoodName,
  type VisemeName,
} from "../../world/protagonist/expressions";

export const VISEME_NAMES: readonly VisemeName[] = ["aa", "ee", "ih", "oh", "ou"] as const;
export type VisemeCode = VisemeName | "sil";
export type VoiceCallerScope = "visitor" | "owner";
export type VoiceProfile = "synthetic_preset" | "captions_only" | "owner_clone";
export type PttState = "idle" | "listening" | "processing" | "speaking" | "rate_limited" | "error";
export type ConnectionState = "disconnected" | "connecting" | "connected" | "offline_fallback";

export const PUBLIC_SYNTHETIC_VOICE_BADGE = "Public Synthetic Voice (Owner Clone Locked)";
export const OWNER_SYNTHETIC_VOICE_BADGE = "Owner Synthetic Preset (Clone Locked)";
export const OWNER_CLONE_VOICE_BADGE = "Owner Voice Clone (Q14 Opt-In Active)";
export const PUBLIC_RATE_LIMIT_PER_MIN = 10;
export const DEFAULT_WS_URL = "ws://127.0.0.1:8040/v1/jarvis/ws";

export type VisemeWeights = Readonly<Record<VisemeName, number>>;

export const ZERO_VISEME_WEIGHTS: VisemeWeights = {
  aa: 0,
  ee: 0,
  ih: 0,
  oh: 0,
  ou: 0,
};

export interface VisemeFrame {
  readonly t_ms: number;
  readonly duration_ms: number;
  readonly viseme: VisemeCode;
  readonly amplitude: number;
  readonly weights?: Partial<Record<VisemeName, number>>;
}

export interface CaptionEntry {
  readonly id: string;
  readonly speaker: string;
  readonly text: string;
  readonly isFinal: boolean;
  readonly timestampMs: number;
  readonly kind: "reply" | "transcript" | "audio_description" | "system";
}

export interface VoicePolicyState {
  readonly callerScope: VoiceCallerScope;
  readonly requestedProfile: VoiceProfile;
  readonly effectiveProfile: VoiceProfile;
  readonly clonePermitted: boolean;
  readonly cloneDenied: boolean;
  readonly denialReason: string | null;
  readonly badge: string;
}

export interface SpatialVoiceState {
  readonly open: boolean;
  readonly callerScope: VoiceCallerScope;
  readonly ownerAuthenticated: boolean;
  readonly ownerCloneOptIn: boolean;
  readonly connectionState: ConnectionState;
  readonly pttState: PttState;
  readonly voicePolicy: VoicePolicyState;
  readonly audioDescriptionEnabled: boolean;
  readonly activeZone: string;
  readonly inputDraft: string;
  readonly captions: readonly CaptionEntry[];
  readonly liveCaption: string;
  readonly visemeTimeline: readonly VisemeFrame[];
  readonly visemePlayheadMs: number;
  readonly currentVisemes: VisemeWeights;
  readonly currentMood: MoodName;
  readonly rateLimitRemaining: number;
  readonly rateLimitRetryAfterS: number | null;
  readonly statusAnnouncement: string;
  readonly errorMessage: string | null;
}

export type JarvisWsServerFrame =
  | {
      readonly type: "ready";
      readonly caller: "owner" | "visitor";
      readonly voice_policy?: {
        readonly effective_profile?: VoiceProfile;
        readonly clone_permitted?: boolean;
        readonly badge?: string;
      };
      readonly rate_limit?: { readonly limit_per_min?: number; readonly remaining?: number };
    }
  | {
      readonly type: "ptt_ack";
      readonly state: "listening";
      readonly zone?: string;
      readonly audio_description?: boolean;
    }
  | {
      readonly type: "transcript";
      readonly text: string;
      readonly engine?: string;
      readonly local_only?: boolean;
    }
  | {
      readonly type: "voice_policy";
      readonly allowed?: boolean;
      readonly effective_profile: VoiceProfile;
      readonly clone_permitted: boolean;
      readonly badge: string;
      readonly reason?: string;
    }
  | {
      readonly type: "policy_denied";
      readonly code: string;
      readonly requested_profile?: string;
      readonly effective_profile: VoiceProfile;
      readonly clone_permitted: boolean;
      readonly badge: string;
      readonly message: string;
    }
  | {
      readonly type: "audio_description";
      readonly feature: "F-15";
      readonly zone: string;
      readonly text: string;
      readonly duration_ms?: number;
      readonly visemes?: readonly VisemeFrame[];
    }
  | {
      readonly type: "token";
      readonly seq: number;
      readonly delta: string;
      readonly text_so_far: string;
    }
  | {
      readonly type: "viseme";
      readonly seq: number;
      readonly start_ms: number;
      readonly end_ms: number;
      readonly frames: readonly VisemeFrame[];
    }
  | {
      readonly type: "caption";
      readonly seq: number;
      readonly speaker: string;
      readonly text: string;
      readonly is_final: boolean;
    }
  | {
      readonly type: "emotion";
      readonly preset: MoodName;
    }
  | {
      readonly type: "rate_limited";
      readonly code: string;
      readonly limit_per_min: number;
      readonly remaining: number;
      readonly retry_after_s: number;
      readonly message: string;
    }
  | {
      readonly type: "done";
      readonly engine?: string;
      readonly total_tokens?: number;
      readonly total_visemes?: number;
      readonly duration_ms?: number;
      readonly audio_description?: boolean;
      readonly rate_limit?: { readonly remaining?: number };
    }
  | {
      readonly type: "error";
      readonly code: string;
      readonly message: string;
    };

export type VoiceHudAction =
  | { readonly type: "SET_OPEN"; readonly open: boolean }
  | { readonly type: "TOGGLE_OPEN" }
  | { readonly type: "PTT_START" }
  | { readonly type: "PTT_RELEASE" }
  | { readonly type: "PTT_CANCEL" }
  | { readonly type: "SET_INPUT_DRAFT"; readonly text: string }
  | { readonly type: "SUBMIT_TEXT"; readonly text: string }
  | { readonly type: "TOGGLE_AUDIO_DESCRIPTION" }
  | { readonly type: "SET_AUDIO_DESCRIPTION"; readonly enabled: boolean }
  | { readonly type: "SET_ACTIVE_ZONE"; readonly zone: string }
  | { readonly type: "REQUEST_VOICE_PROFILE"; readonly profile: VoiceProfile }
  | {
      readonly type: "SET_CALLER_SCOPE";
      readonly callerScope: VoiceCallerScope;
      readonly ownerAuthenticated: boolean;
      readonly ownerCloneOptIn?: boolean;
    }
  | { readonly type: "SET_CONNECTION_STATE"; readonly connectionState: ConnectionState }
  | { readonly type: "RECEIVE_WS_FRAME"; readonly frame: JarvisWsServerFrame; readonly nowMs?: number }
  | { readonly type: "STEP_VISEME_CLOCK"; readonly dtMs: number }
  | { readonly type: "CLEAR_CAPTIONS" }
  | { readonly type: "CLEAR_RATE_LIMIT" };

// Defense-in-depth sanitizer using joined segments so esbuild never folds private path literals into dist/
const REDACT_VAULT_MARKER = ["private", "vault"].join("_");
const REDACT_INPUTS_MARKER = ["private", "inputs"].join("_");

export function sanitizePublicCaption(text: string): string {
  const vaultRe = new RegExp(REDACT_VAULT_MARKER, "gi");
  const inputsRe = new RegExp(REDACT_INPUTS_MARKER, "gi");
  return text
    .replace(vaultRe, "[redacted]")
    .replace(inputsRe, "[redacted]")
    .replace(/SDT-CANARY-[0-9a-f]{16,64}/gi, "[redacted]");
}

/**
 * Q14 Voice Policy Resolver.
 * Visitor/public mode is ALWAYS locked to neutral synthetic TTS or captions-only;
 * owner voice cloning is strictly refused outside authenticated owner mode with explicit opt-in.
 */
export function resolveVoicePolicy(
  callerScope: VoiceCallerScope,
  ownerAuthenticated: boolean,
  requestedProfile: VoiceProfile = "synthetic_preset",
  ownerCloneOptIn = false,
): VoicePolicyState {
  const isOwner = callerScope === "owner" && ownerAuthenticated;
  if (!isOwner) {
    if (requestedProfile === "owner_clone") {
      return {
        callerScope: "visitor",
        requestedProfile,
        effectiveProfile: "synthetic_preset",
        clonePermitted: false,
        cloneDenied: true,
        denialReason:
          "Q14 policy: owner voice cloning is locked in public mode. Using neutral synthetic voice.",
        badge: PUBLIC_SYNTHETIC_VOICE_BADGE,
      };
    }
    return {
      callerScope: "visitor",
      requestedProfile,
      effectiveProfile: requestedProfile === "captions_only" ? "captions_only" : "synthetic_preset",
      clonePermitted: false,
      cloneDenied: false,
      denialReason: null,
      badge: PUBLIC_SYNTHETIC_VOICE_BADGE,
    };
  }

  if (requestedProfile === "owner_clone") {
    if (!ownerCloneOptIn) {
      return {
        callerScope: "owner",
        requestedProfile,
        effectiveProfile: "synthetic_preset",
        clonePermitted: false,
        cloneDenied: true,
        denialReason: "Q14 opt-in required on localhost before activating local owner voice clone.",
        badge: OWNER_SYNTHETIC_VOICE_BADGE,
      };
    }
    return {
      callerScope: "owner",
      requestedProfile,
      effectiveProfile: "owner_clone",
      clonePermitted: true,
      cloneDenied: false,
      denialReason: null,
      badge: OWNER_CLONE_VOICE_BADGE,
    };
  }

  return {
    callerScope: "owner",
    requestedProfile,
    effectiveProfile: requestedProfile,
    clonePermitted: ownerCloneOptIn,
    cloneDenied: false,
    denialReason: null,
    badge: ownerCloneOptIn ? OWNER_CLONE_VOICE_BADGE : OWNER_SYNTHETIC_VOICE_BADGE,
  };
}

const COARTICULATION: Readonly<Record<VisemeName, readonly [VisemeName, number]>> = {
  aa: ["oh", 0.12],
  ee: ["ih", 0.14],
  ih: ["ee", 0.12],
  oh: ["ou", 0.14],
  ou: ["oh", 0.12],
};

export function weightsForViseme(viseme: VisemeCode, amplitude: number): VisemeWeights {
  const amp = clampWeight(amplitude);
  if (viseme === "sil" || amp <= 0) {
    return { ...ZERO_VISEME_WEIGHTS };
  }
  const out: Record<VisemeName, number> = { aa: 0, ee: 0, ih: 0, oh: 0, ou: 0 };
  out[viseme] = amp;
  const [neighbor, ratio] = COARTICULATION[viseme];
  out[neighbor] = clampWeight(amp * ratio);
  return out;
}

const MULTIGRAPH_VISEMES: readonly (readonly [string, VisemeCode, number, number])[] = [
  ["oo", "ou", 0.88, 95],
  ["ou", "ou", 0.84, 90],
  ["ow", "oh", 0.84, 90],
  ["ee", "ee", 0.86, 90],
  ["ea", "ee", 0.82, 85],
  ["oa", "oh", 0.86, 95],
  ["ai", "aa", 0.86, 90],
  ["ar", "aa", 0.88, 95],
  ["sh", "ou", 0.42, 60],
  ["th", "ih", 0.34, 55],
];

const CHAR_VISEMES: Readonly<Record<string, readonly [VisemeCode, number, number]>> = {
  a: ["aa", 0.88, 85],
  e: ["ee", 0.78, 80],
  i: ["ih", 0.74, 75],
  o: ["oh", 0.84, 85],
  u: ["ou", 0.8, 85],
  y: ["ih", 0.66, 70],
  p: ["sil", 0, 45],
  b: ["sil", 0, 45],
  m: ["sil", 0, 50],
  w: ["ou", 0.56, 60],
  r: ["oh", 0.42, 55],
  l: ["aa", 0.4, 55],
  s: ["ee", 0.34, 55],
  t: ["ih", 0.3, 45],
  n: ["ih", 0.32, 50],
  d: ["ih", 0.3, 45],
  k: ["aa", 0.34, 50],
};

/** Pure TS 5-viseme timeline generator matching backend `visemes.py` for offline fallback. */
export function generateLocalVisemes(text: string, startMs = 0): VisemeFrame[] {
  const lowered = text.toLowerCase();
  const frames: VisemeFrame[] = [];
  let cursor = Math.max(0, Math.round(startMs));
  let i = 0;

  while (i < lowered.length) {
    const ch = lowered[i];
    if (/\s/.test(ch)) {
      if (frames.length === 0 || frames[frames.length - 1].viseme !== "sil") {
        frames.push({
          t_ms: cursor,
          duration_ms: 55,
          viseme: "sil",
          amplitude: 0,
          weights: { ...ZERO_VISEME_WEIGHTS },
        });
        cursor += 55;
      }
      i += 1;
      continue;
    }

    if (/[.!?]/.test(ch)) {
      frames.push({
        t_ms: cursor,
        duration_ms: 190,
        viseme: "sil",
        amplitude: 0,
        weights: { ...ZERO_VISEME_WEIGHTS },
      });
      cursor += 190;
      i += 1;
      continue;
    }

    let matched = false;
    for (const [pat, vis, amp, dur] of MULTIGRAPH_VISEMES) {
      if (lowered.startsWith(pat, i)) {
        frames.push({
          t_ms: cursor,
          duration_ms: dur,
          viseme: vis,
          amplitude: clampWeight(amp),
          weights: weightsForViseme(vis, amp),
        });
        cursor += dur;
        i += pat.length;
        matched = true;
        break;
      }
    }
    if (matched) continue;

    const single = CHAR_VISEMES[ch];
    if (single) {
      const [vis, amp, dur] = single;
      frames.push({
        t_ms: cursor,
        duration_ms: dur,
        viseme: vis,
        amplitude: clampWeight(amp),
        weights: weightsForViseme(vis, amp),
      });
      cursor += dur;
    }
    i += 1;
  }

  if (frames.length === 0 || frames[frames.length - 1].viseme !== "sil") {
    frames.push({
      t_ms: cursor,
      duration_ms: 80,
      viseme: "sil",
      amplitude: 0,
      weights: { ...ZERO_VISEME_WEIGHTS },
    });
  }

  return frames;
}

function frameToWeights(frame: VisemeFrame): VisemeWeights {
  if (frame.weights) {
    return {
      aa: clampWeight(frame.weights.aa ?? 0),
      ee: clampWeight(frame.weights.ee ?? 0),
      ih: clampWeight(frame.weights.ih ?? 0),
      oh: clampWeight(frame.weights.oh ?? 0),
      ou: clampWeight(frame.weights.ou ?? 0),
    };
  }
  return weightsForViseme(frame.viseme, frame.amplitude);
}

/**
 * Pure 5-viseme frame interpolator driving VRM 1.0 lip-sync weights (`aa`, `ee`, `ih`, `oh`, `ou`).
 * Uses cosine crossfade across frame boundaries and optional asymmetric 35ms attack / 90ms release
 * smoothing (RES-008 §5.1). Every returned weight is strictly bounded in `[0, 1]`.
 */
export function interpolateVisemeWeights(
  timeline: readonly VisemeFrame[],
  playheadMs: number,
  prevWeights?: VisemeWeights,
  dtSec?: number,
): VisemeWeights {
  let target: VisemeWeights = ZERO_VISEME_WEIGHTS;

  if (timeline.length > 0 && Number.isFinite(playheadMs) && playheadMs >= timeline[0].t_ms) {
    for (let i = 0; i < timeline.length; i += 1) {
      const cur = timeline[i];
      const endMs = cur.t_ms + Math.max(1, cur.duration_ms);
      if (playheadMs >= cur.t_ms && playheadMs < endMs) {
        const base = frameToWeights(cur);
        const progress = (playheadMs - cur.t_ms) / Math.max(1, cur.duration_ms);
        if (progress > 0.7 && i + 1 < timeline.length) {
          const next = frameToWeights(timeline[i + 1]);
          const local = (progress - 0.7) / 0.3;
          const smooth = 0.5 - 0.5 * Math.cos(local * Math.PI);
          target = {
            aa: clampWeight(base.aa * (1 - smooth) + next.aa * smooth),
            ee: clampWeight(base.ee * (1 - smooth) + next.ee * smooth),
            ih: clampWeight(base.ih * (1 - smooth) + next.ih * smooth),
            oh: clampWeight(base.oh * (1 - smooth) + next.oh * smooth),
            ou: clampWeight(base.ou * (1 - smooth) + next.ou * smooth),
          };
        } else {
          target = base;
        }
        break;
      }
    }
  }

  if (!prevWeights || dtSec === undefined || dtSec <= 0) {
    return target;
  }

  const dt = Math.min(Math.max(dtSec, 0), 0.25);
  const attackAlpha = 1 - Math.exp(-dt / 0.035);
  const releaseAlpha = 1 - Math.exp(-dt / 0.09);

  const out: Record<VisemeName, number> = { aa: 0, ee: 0, ih: 0, oh: 0, ou: 0 };
  for (const name of VISEME_NAMES) {
    const prev = clampWeight(prevWeights[name]);
    const goal = clampWeight(target[name]);
    const alpha = goal >= prev ? attackAlpha : releaseAlpha;
    const blended = prev + (goal - prev) * alpha;
    out[name] = blended < 0.001 ? 0 : clampWeight(blended);
  }
  return out;
}

/** Build a VRM 1.0 `ExpressionTarget` ready for `stepExpressions()` in `expressions.ts`. */
export function toVrmExpressionTarget(
  weights: VisemeWeights,
  mood: MoodName = "neutral",
  blinkEnabled = true,
): ExpressionTarget {
  return {
    mood,
    moodIntensity: 1,
    visemes: {
      aa: clampWeight(weights.aa),
      ee: clampWeight(weights.ee),
      ih: clampWeight(weights.ih),
      oh: clampWeight(weights.oh),
      ou: clampWeight(weights.ou),
    },
    blinkEnabled,
  };
}

export function getTimelineEndMs(timeline: readonly VisemeFrame[]): number {
  if (timeline.length === 0) return 0;
  const last = timeline[timeline.length - 1];
  return last.t_ms + Math.max(0, last.duration_ms);
}

const ZONE_DESCRIPTIONS: Readonly<Record<string, string>> = {
  "command-nexus":
    "You are in the Command Nexus hub. Ahead sits the live telemetry console flanked by Jarvis-Prime and the builder robot desks.",
  "career-odyssey":
    "You are on the Career Odyssey bridge. Illuminated plinths trace education and Forward-Deployed AI Engineering milestones.",
  "repo-archipelago":
    "You are overlooking the Repo Archipelago. Public GitHub project islands float across six clusters with twelve flagship machine rooms.",
  "skill-forge":
    "You are inside the Skill Forge constellation. Orbiting nodes map verified systems, 3D, and AI engineering skills.",
  "future-horizon":
    "You are facing the Future Horizon terrace with public engineering roadmap beacons ahead.",
  "chrono-mirror":
    "You are inside the Chrono-Mirror public simulation chamber displaying three scenario branches across the floor arc.",
  "agent-office":
    "You are on the Agent Office floor. Stylized non-human robots operate telemetry desks showing generic public states only.",
  "privacy-vault":
    "You are facing the sealed Privacy Vault door. Visitor access is locked while public exhibitions remain open.",
};

/** Offline F-15 Audio-Description generator matching backend zone narrations. */
export function describeSpatialZone(zone: string, callerScope: VoiceCallerScope): string {
  const norm = (zone || "command-nexus").trim().toLowerCase().replace(/_/g, "-");
  if (callerScope === "owner" && norm === "privacy-vault") {
    return "You are at the Privacy Vault threshold in authenticated owner mode. Local passkey unlock opens the encrypted workspace.";
  }
  const text =
    ZONE_DESCRIPTIONS[norm] ??
    `You are exploring the ${norm.replace(/-/g, " ")} zone in Sudeep's Digital World.`;
  return callerScope === "visitor" ? sanitizePublicCaption(text) : text;
}

export interface InitialVoiceStateOptions {
  readonly open?: boolean;
  readonly callerScope?: VoiceCallerScope;
  readonly ownerAuthenticated?: boolean;
  readonly ownerCloneOptIn?: boolean;
  readonly activeZone?: string;
  readonly audioDescriptionEnabled?: boolean;
}

export function createInitialVoiceState(opts: InitialVoiceStateOptions = {}): SpatialVoiceState {
  const callerScope = opts.callerScope ?? "visitor";
  const ownerAuthenticated = Boolean(opts.ownerAuthenticated && callerScope === "owner");
  const ownerCloneOptIn = Boolean(opts.ownerCloneOptIn && ownerAuthenticated);
  const voicePolicy = resolveVoicePolicy(
    callerScope,
    ownerAuthenticated,
    "synthetic_preset",
    ownerCloneOptIn,
  );

  return {
    open: Boolean(opts.open),
    callerScope,
    ownerAuthenticated,
    ownerCloneOptIn,
    connectionState: "disconnected",
    pttState: "idle",
    voicePolicy,
    audioDescriptionEnabled: Boolean(opts.audioDescriptionEnabled),
    activeZone: opts.activeZone ?? "command-nexus",
    inputDraft: "",
    captions: [],
    liveCaption: "Ready. Hold Push-to-Talk or type a message for Jarvis-Prime.",
    visemeTimeline: [],
    visemePlayheadMs: 0,
    currentVisemes: { ...ZERO_VISEME_WEIGHTS },
    currentMood: "neutral",
    rateLimitRemaining: PUBLIC_RATE_LIMIT_PER_MIN,
    rateLimitRetryAfterS: null,
    statusAnnouncement: voicePolicy.badge,
    errorMessage: null,
  };
}

const MAX_CAPTION_HISTORY = 24;

function appendOrUpdateCaption(
  list: readonly CaptionEntry[],
  entry: CaptionEntry,
): readonly CaptionEntry[] {
  const next = [...list];
  const last = next[next.length - 1];
  if (last && !last.isFinal && last.kind === entry.kind && last.speaker === entry.speaker) {
    next[next.length - 1] = entry;
  } else {
    next.push(entry);
  }
  return next.length > MAX_CAPTION_HISTORY ? next.slice(next.length - MAX_CAPTION_HISTORY) : next;
}

export function voiceHudReducer(
  state: SpatialVoiceState,
  action: VoiceHudAction,
): SpatialVoiceState {
  switch (action.type) {
    case "SET_OPEN":
      return { ...state, open: action.open };

    case "TOGGLE_OPEN":
      return { ...state, open: !state.open };

    case "PTT_START":
      if (state.pttState === "rate_limited") {
        return {
          ...state,
          statusAnnouncement: "Public rate limit active. Wait briefly before talking again.",
        };
      }
      return {
        ...state,
        pttState: "listening",
        errorMessage: null,
        visemeTimeline: [],
        visemePlayheadMs: 0,
        currentVisemes: { ...ZERO_VISEME_WEIGHTS },
        liveCaption: "Listening... release Push-to-Talk to send.",
        statusAnnouncement: "Push-to-talk active: listening.",
      };

    case "PTT_RELEASE":
      if (state.pttState !== "listening") return state;
      return {
        ...state,
        pttState: "processing",
        liveCaption: "Processing local transcript...",
        statusAnnouncement: "Push-to-talk released: processing.",
      };

    case "PTT_CANCEL":
      return {
        ...state,
        pttState: "idle",
        visemeTimeline: [],
        visemePlayheadMs: 0,
        currentVisemes: { ...ZERO_VISEME_WEIGHTS },
        statusAnnouncement: "Voice capture cancelled.",
      };

    case "SET_INPUT_DRAFT":
      return { ...state, inputDraft: action.text };

    case "SUBMIT_TEXT": {
      const trimmed = action.text.trim();
      if (!trimmed) return state;
      return {
        ...state,
        inputDraft: "",
        pttState: "processing",
        errorMessage: null,
        visemeTimeline: [],
        visemePlayheadMs: 0,
        currentVisemes: { ...ZERO_VISEME_WEIGHTS },
        liveCaption: `You: ${trimmed}`,
        statusAnnouncement: "Sending prompt to Jarvis-Prime.",
      };
    }

    case "TOGGLE_AUDIO_DESCRIPTION": {
      const nextEnabled = !state.audioDescriptionEnabled;
      return {
        ...state,
        audioDescriptionEnabled: nextEnabled,
        statusAnnouncement: nextEnabled
          ? "Audio-Description Mode (F-15) enabled."
          : "Audio-Description Mode (F-15) disabled.",
      };
    }

    case "SET_AUDIO_DESCRIPTION":
      return {
        ...state,
        audioDescriptionEnabled: action.enabled,
        statusAnnouncement: action.enabled
          ? "Audio-Description Mode (F-15) enabled."
          : "Audio-Description Mode (F-15) disabled.",
      };

    case "SET_ACTIVE_ZONE":
      return { ...state, activeZone: action.zone };

    case "REQUEST_VOICE_PROFILE": {
      const policy = resolveVoicePolicy(
        state.callerScope,
        state.ownerAuthenticated,
        action.profile,
        state.ownerCloneOptIn,
      );
      return {
        ...state,
        voicePolicy: policy,
        errorMessage: policy.cloneDenied ? policy.denialReason : null,
        statusAnnouncement: policy.cloneDenied
          ? (policy.denialReason ?? policy.badge)
          : `Voice profile set to ${policy.effectiveProfile}.`,
      };
    }

    case "SET_CALLER_SCOPE": {
      const ownerAuth = Boolean(action.ownerAuthenticated && action.callerScope === "owner");
      const optIn = Boolean(
        (action.ownerCloneOptIn ?? state.ownerCloneOptIn) && ownerAuth,
      );
      const policy = resolveVoicePolicy(
        action.callerScope,
        ownerAuth,
        action.callerScope === "visitor" ? "synthetic_preset" : state.voicePolicy.effectiveProfile,
        optIn,
      );
      return {
        ...state,
        callerScope: action.callerScope,
        ownerAuthenticated: ownerAuth,
        ownerCloneOptIn: optIn,
        voicePolicy: policy,
        statusAnnouncement: policy.badge,
      };
    }

    case "SET_CONNECTION_STATE":
      return { ...state, connectionState: action.connectionState };

    case "CLEAR_CAPTIONS":
      return { ...state, captions: [], liveCaption: "Captions cleared." };

    case "CLEAR_RATE_LIMIT":
      return {
        ...state,
        pttState: state.pttState === "rate_limited" ? "idle" : state.pttState,
        rateLimitRetryAfterS: null,
        errorMessage: null,
      };

    case "STEP_VISEME_CLOCK": {
      if (state.visemeTimeline.length === 0) {
        return state;
      }
      const dtMs = Math.max(0, Math.min(action.dtMs, 250));
      const nextPlayhead = state.visemePlayheadMs + dtMs;
      const endMs = getTimelineEndMs(state.visemeTimeline);
      const nextWeights = interpolateVisemeWeights(
        state.visemeTimeline,
        nextPlayhead,
        state.currentVisemes,
        dtMs / 1000,
      );
      const finished = nextPlayhead >= endMs + 140;
      return {
        ...state,
        visemePlayheadMs: nextPlayhead,
        currentVisemes: finished ? { ...ZERO_VISEME_WEIGHTS } : nextWeights,
        pttState: finished && state.pttState === "speaking" ? "idle" : state.pttState,
      };
    }

    case "RECEIVE_WS_FRAME": {
      const frame = action.frame;
      const nowMs = action.nowMs ?? Date.now();
      const isPublic = state.callerScope !== "owner" || !state.ownerAuthenticated;
      const clean = (s: string) => (isPublic ? sanitizePublicCaption(s) : s);

      switch (frame.type) {
        case "ready": {
          const remaining = frame.rate_limit?.remaining ?? state.rateLimitRemaining;
          return {
            ...state,
            connectionState: "connected",
            rateLimitRemaining: remaining,
            statusAnnouncement: `Connected: ${state.voicePolicy.badge}`,
          };
        }

        case "ptt_ack":
          return { ...state, pttState: "listening" };

        case "transcript": {
          const text = clean(frame.text);
          return {
            ...state,
            pttState: "processing",
            liveCaption: `Transcript: ${text}`,
            captions: appendOrUpdateCaption(state.captions, {
              id: `tr-${nowMs}`,
              speaker: "You",
              text,
              isFinal: true,
              timestampMs: nowMs,
              kind: "transcript",
            }),
          };
        }

        case "policy_denied": {
          const policy: VoicePolicyState = {
            callerScope: isPublic ? "visitor" : "owner",
            requestedProfile: "owner_clone",
            effectiveProfile: frame.effective_profile,
            clonePermitted: false,
            cloneDenied: true,
            denialReason: clean(frame.message),
            badge: isPublic ? PUBLIC_SYNTHETIC_VOICE_BADGE : frame.badge,
          };
          return {
            ...state,
            voicePolicy: policy,
            errorMessage: clean(frame.message),
            statusAnnouncement: clean(frame.message),
          };
        }

        case "voice_policy": {
          const policy: VoicePolicyState = {
            callerScope: isPublic ? "visitor" : "owner",
            requestedProfile: state.voicePolicy.requestedProfile,
            effectiveProfile: isPublic && frame.effective_profile === "owner_clone"
              ? "synthetic_preset"
              : frame.effective_profile,
            clonePermitted: isPublic ? false : Boolean(frame.clone_permitted),
            cloneDenied: state.voicePolicy.cloneDenied,
            denialReason: state.voicePolicy.denialReason,
            badge: isPublic ? PUBLIC_SYNTHETIC_VOICE_BADGE : frame.badge,
          };
          return { ...state, voicePolicy: policy };
        }

        case "audio_description": {
          const text = clean(frame.text);
          const visemes = frame.visemes ? [...frame.visemes] : generateLocalVisemes(text);
          return {
            ...state,
            pttState: "speaking",
            liveCaption: `Audio Description: ${text}`,
            captions: appendOrUpdateCaption(state.captions, {
              id: `ad-${nowMs}`,
              speaker: "Audio Description (F-15)",
              text,
              isFinal: true,
              timestampMs: nowMs,
              kind: "audio_description",
            }),
            visemeTimeline: [...state.visemeTimeline, ...visemes],
            statusAnnouncement: `Scene narrated for ${frame.zone}.`,
          };
        }

        case "token": {
          const text = clean(frame.text_so_far);
          return {
            ...state,
            pttState: "speaking",
            liveCaption: text,
          };
        }

        case "viseme": {
          const combined = [...state.visemeTimeline, ...frame.frames];
          const sampled = interpolateVisemeWeights(combined, state.visemePlayheadMs);
          return {
            ...state,
            pttState: "speaking",
            visemeTimeline: combined,
            currentVisemes: sampled,
          };
        }

        case "caption": {
          const text = clean(frame.text);
          return {
            ...state,
            liveCaption: text,
            captions: appendOrUpdateCaption(state.captions, {
              id: `cap-${frame.seq}-${nowMs}`,
              speaker: clean(frame.speaker),
              text,
              isFinal: frame.is_final,
              timestampMs: nowMs,
              kind: "reply",
            }),
          };
        }

        case "emotion":
          return { ...state, currentMood: frame.preset };

        case "rate_limited":
          return {
            ...state,
            pttState: "rate_limited",
            rateLimitRemaining: frame.remaining,
            rateLimitRetryAfterS: frame.retry_after_s,
            errorMessage: clean(frame.message),
            statusAnnouncement: clean(frame.message),
          };

        case "done": {
          const remaining = frame.rate_limit?.remaining ?? state.rateLimitRemaining;
          return {
            ...state,
            rateLimitRemaining: remaining,
            rateLimitRetryAfterS: null,
            pttState: state.visemeTimeline.length > 0 ? "speaking" : "idle",
          };
        }

        case "error":
          return {
            ...state,
            pttState: "error",
            errorMessage: clean(frame.message),
            statusAnnouncement: clean(frame.message),
          };
      }
    }
  }
}

export interface WebSocketLike {
  readyState: number;
  send(data: string | ArrayBufferLike | Uint8Array): void;
  close(): void;
  onopen: ((ev: unknown) => void) | null;
  onmessage: ((ev: { data: unknown }) => void) | null;
  onerror: ((ev: unknown) => void) | null;
  onclose: ((ev: unknown) => void) | null;
}

export interface JarvisVoiceClientOptions {
  readonly wsUrl?: string;
  readonly callerScope?: VoiceCallerScope;
  readonly ownerAuthenticated?: boolean;
  readonly ownerCloneOptIn?: boolean;
  readonly ownerToken?: string;
  readonly offlineFallback?: boolean;
  readonly wsFactory?: (url: string) => WebSocketLike;
  readonly clockMs?: () => number;
}

export interface JarvisVoiceClient {
  connect(
    onEvent: (frame: JarvisWsServerFrame) => void,
    onStateChange?: (state: ConnectionState) => void,
  ): void;
  disconnect(): void;
  sendUtterance(
    text: string,
    opts?: { audioDescription?: boolean; zone?: string; voiceProfile?: VoiceProfile },
  ): void;
  sendAudioDescription(zone: string): void;
  sendPttStart(opts?: { audioDescription?: boolean; zone?: string; voiceProfile?: VoiceProfile }): void;
  sendPttEnd(opts?: {
    transcriptHint?: string;
    audioDescription?: boolean;
    zone?: string;
    voiceProfile?: VoiceProfile;
  }): void;
  requestVoiceProfile(profile: VoiceProfile): void;
  getMode(): ConnectionState;
}

function buildOfflineReply(prompt: string, zone: string, isOwner: boolean): string {
  const low = prompt.toLowerCase();
  if (low.includes("draw call") || low.includes("fps")) {
    return "All 3D zones render under 100 draw calls and VRM lip-sync runs in pure TypeScript.";
  }
  if (low.includes("repo") || low.includes("archipelago")) {
    return "The Repo Archipelago displays public GitHub islands across six clusters with code maps.";
  }
  if (low.includes("voice") || low.includes("clone") || low.includes("privacy")) {
    return isOwner
      ? "Authenticated owner session active. Local voice stays on-device under Q14 controls."
      : "Public visitor mode enforces neutral synthetic voice output only; owner clone stays locked.";
  }
  return `Jarvis-Prime offline local fallback in ${zone.replace(/-/g, " ")}. Received: ${prompt.slice(0, 80)}.`;
}

/**
 * Create a WebSocket voice client with deterministic offline fixture fallback.
 * Enforces Q14 voice policy and the 10 req/min public rate limit even in offline mode.
 */
export function createJarvisVoiceClient(opts: JarvisVoiceClientOptions = {}): JarvisVoiceClient {
  const callerScope: VoiceCallerScope = opts.callerScope ?? "visitor";
  const isOwner = callerScope === "owner" && Boolean(opts.ownerAuthenticated);
  const ownerCloneOptIn = Boolean(opts.ownerCloneOptIn && isOwner);
  const clockMs = opts.clockMs ?? (() => Date.now());

  let ws: WebSocketLike | null = null;
  let mode: ConnectionState = "disconnected";
  let onEventCb: ((frame: JarvisWsServerFrame) => void) | null = null;
  let onStateCb: ((state: ConnectionState) => void) | null = null;

  // Offline token bucket (10 req/min for public mode)
  let offlineTokens: number = PUBLIC_RATE_LIMIT_PER_MIN;
  let offlineLastTs: number = clockMs();

  function setMode(next: ConnectionState): void {
    mode = next;
    onStateCb?.(next);
  }

  function emit(frame: JarvisWsServerFrame): void {
    onEventCb?.(frame);
  }

  function consumeOfflineToken(): { allowed: boolean; remaining: number; retryAfterS: number } {
    if (isOwner) {
      return { allowed: true, remaining: PUBLIC_RATE_LIMIT_PER_MIN, retryAfterS: 0 };
    }
    const now = clockMs();
    const elapsedSec = Math.max(0, (now - offlineLastTs) / 1000);
    const refillRate = PUBLIC_RATE_LIMIT_PER_MIN / 60;
    offlineTokens = Math.min(PUBLIC_RATE_LIMIT_PER_MIN, offlineTokens + elapsedSec * refillRate);
    offlineLastTs = now;
    if (offlineTokens >= 1) {
      offlineTokens -= 1;
      return { allowed: true, remaining: Math.floor(offlineTokens), retryAfterS: 0 };
    }
    return {
      allowed: false,
      remaining: 0,
      retryAfterS: Math.max(0.1, Number(((1 - offlineTokens) / refillRate).toFixed(2))),
    };
  }

  function emitOfflinePolicy(profile: VoiceProfile): VoicePolicyState {
    const policy = resolveVoicePolicy(callerScope, isOwner, profile, ownerCloneOptIn);
    if (policy.cloneDenied && policy.denialReason) {
      emit({
        type: "policy_denied",
        code: isOwner ? "owner_clone_opt_in_required" : "owner_clone_forbidden_in_public_mode",
        requested_profile: profile,
        effective_profile: policy.effectiveProfile,
        clone_permitted: false,
        badge: policy.badge,
        message: policy.denialReason,
      });
    }
    emit({
      type: "voice_policy",
      allowed: !policy.cloneDenied,
      effective_profile: policy.effectiveProfile,
      clone_permitted: policy.clonePermitted,
      badge: policy.badge,
    });
    return policy;
  }

  function runOfflineReply(
    prompt: string,
    audioDescription: boolean,
    zone: string,
    profile: VoiceProfile,
  ): void {
    const rl = consumeOfflineToken();
    if (!rl.allowed) {
      emit({
        type: "rate_limited",
        code: "public_rate_limit_exceeded",
        limit_per_min: PUBLIC_RATE_LIMIT_PER_MIN,
        remaining: 0,
        retry_after_s: rl.retryAfterS,
        message: `Public voice rate limit exceeded (10 requests/min). Retry in ${rl.retryAfterS.toFixed(1)}s.`,
      });
      return;
    }

    emitOfflinePolicy(profile);

    let cursorMs = 0;
    if (audioDescription) {
      const narration = describeSpatialZone(zone, callerScope);
      const descVisemes = generateLocalVisemes(narration, 0);
      cursorMs = getTimelineEndMs(descVisemes);
      emit({
        type: "audio_description",
        feature: "F-15",
        zone,
        text: narration,
        duration_ms: cursorMs,
        visemes: descVisemes,
      });
    }

    const reply = buildOfflineReply(prompt, zone, isOwner);
    const words = reply.split(/\s+/);
    let acc = "";
    let seq = 0;
    let totalVisemes = 0;
    for (let i = 0; i < words.length; i += 3) {
      const piece = (i > 0 ? " " : "") + words.slice(i, i + 3).join(" ");
      acc += piece;
      const frames = generateLocalVisemes(piece, cursorMs);
      const endMs = getTimelineEndMs(frames);
      totalVisemes += frames.length;
      emit({ type: "token", seq, delta: piece, text_so_far: acc });
      emit({ type: "viseme", seq, start_ms: cursorMs, end_ms: endMs, frames });
      emit({
        type: "caption",
        seq,
        speaker: "Jarvis-Prime",
        text: acc,
        is_final: i + 3 >= words.length,
      });
      cursorMs = endMs;
      seq += 1;
    }

    emit({ type: "emotion", preset: "neutral" });
    emit({
      type: "done",
      engine: "offline_fixture_fallback",
      total_tokens: seq,
      total_visemes: totalVisemes,
      duration_ms: cursorMs,
      audio_description: audioDescription,
      rate_limit: { remaining: rl.remaining },
    });
  }

  function sendJson(payload: Record<string, unknown>): boolean {
    if (ws && ws.readyState === 1) {
      ws.send(JSON.stringify(payload));
      return true;
    }
    return false;
  }

  return {
    connect(onEvent, onStateChange) {
      onEventCb = onEvent;
      onStateCb = onStateChange ?? null;

      const factory =
        opts.wsFactory ??
        (typeof globalThis.WebSocket === "function"
          ? (url: string) => new globalThis.WebSocket(url) as unknown as WebSocketLike
          : null);

      if (opts.offlineFallback || !factory) {
        setMode("offline_fallback");
        return;
      }

      const base = opts.wsUrl ?? DEFAULT_WS_URL;
      const query = new URLSearchParams();
      if (!isOwner) {
        query.set("as_visitor", "1");
      } else if (opts.ownerToken) {
        query.set("token", opts.ownerToken);
      }
      const url = query.toString() ? `${base}${base.includes("?") ? "&" : "?"}${query.toString()}` : base;

      setMode("connecting");
      try {
        const socket = factory(url);
        ws = socket;
        socket.onopen = () => {
          setMode("connected");
        };
        socket.onmessage = (ev) => {
          if (typeof ev.data === "string") {
            try {
              const parsed = JSON.parse(ev.data) as JarvisWsServerFrame;
              emit(parsed);
            } catch {
              emit({ type: "error", code: "invalid_json", message: "Malformed server frame." });
            }
          }
        };
        socket.onerror = () => {
          ws = null;
          setMode("offline_fallback");
        };
        socket.onclose = () => {
          if (mode === "connecting") {
            setMode("offline_fallback");
          } else if (mode === "connected") {
            setMode("disconnected");
          }
          ws = null;
        };
      } catch {
        ws = null;
        setMode("offline_fallback");
      }
    },

    disconnect() {
      if (ws) {
        try {
          ws.close();
        } catch {
          // ignore socket close error
        }
        ws = null;
      }
      setMode("disconnected");
    },

    sendUtterance(text, sendOpts = {}) {
      const zone = sendOpts.zone ?? "command-nexus";
      const audioDescription = Boolean(sendOpts.audioDescription);
      const voiceProfile = sendOpts.voiceProfile ?? "synthetic_preset";
      if (
        sendJson({
          type: "utterance",
          text,
          zone,
          audio_description: audioDescription,
          voice_profile: voiceProfile,
        })
      ) {
        return;
      }
      if (mode !== "offline_fallback") setMode("offline_fallback");
      runOfflineReply(text, audioDescription, zone, voiceProfile);
    },

    sendAudioDescription(zone) {
      if (sendJson({ type: "describe_scene", zone })) {
        return;
      }
      if (mode !== "offline_fallback") setMode("offline_fallback");
      const rl = consumeOfflineToken();
      if (!rl.allowed) {
        emit({
          type: "rate_limited",
          code: "public_rate_limit_exceeded",
          limit_per_min: PUBLIC_RATE_LIMIT_PER_MIN,
          remaining: 0,
          retry_after_s: rl.retryAfterS,
          message: `Public voice rate limit exceeded (10 requests/min). Retry in ${rl.retryAfterS.toFixed(1)}s.`,
        });
        return;
      }
      const text = describeSpatialZone(zone, callerScope);
      const visemes = generateLocalVisemes(text, 0);
      const endMs = getTimelineEndMs(visemes);
      emit({
        type: "audio_description",
        feature: "F-15",
        zone,
        text,
        duration_ms: endMs,
        visemes,
      });
      emit({ type: "viseme", seq: 0, start_ms: 0, end_ms: endMs, frames: visemes });
      emit({
        type: "done",
        engine: "audio_description_f15",
        total_tokens: 1,
        total_visemes: visemes.length,
        duration_ms: endMs,
        audio_description: true,
        rate_limit: { remaining: rl.remaining },
      });
    },

    sendPttStart(sendOpts = {}) {
      if (
        sendJson({
          type: "audio_start",
          zone: sendOpts.zone ?? "command-nexus",
          audio_description: Boolean(sendOpts.audioDescription),
          voice_profile: sendOpts.voiceProfile ?? "synthetic_preset",
        })
      ) {
        return;
      }
      emit({
        type: "ptt_ack",
        state: "listening",
        zone: sendOpts.zone ?? "command-nexus",
        audio_description: Boolean(sendOpts.audioDescription),
      });
    },

    sendPttEnd(sendOpts = {}) {
      const zone = sendOpts.zone ?? "command-nexus";
      const audioDescription = Boolean(sendOpts.audioDescription);
      const voiceProfile = sendOpts.voiceProfile ?? "synthetic_preset";
      const hint = sendOpts.transcriptHint ?? `Describe ${zone} status`;
      if (
        sendJson({
          type: "audio_end",
          transcript_hint: hint,
          zone,
          audio_description: audioDescription,
          voice_profile: voiceProfile,
        })
      ) {
        return;
      }
      if (mode !== "offline_fallback") setMode("offline_fallback");
      emit({ type: "transcript", text: hint, engine: "offline_ptt_fallback", local_only: true });
      runOfflineReply(hint, audioDescription, zone, voiceProfile);
    },

    requestVoiceProfile(profile) {
      if (sendJson({ type: "set_voice_profile", voice_profile: profile })) {
        return;
      }
      emitOfflinePolicy(profile);
    },

    getMode() {
      return mode;
    },
  };
}
