/**
 * Pure TypeScript domain model & fail-closed airlock state machine for Zone 6 —
 * Biometric Privacy Vaults (SDT-PRV-002).
 *
 * Strictly zero Three.js, React, or DOM imports (AGENTS.md R13).
 * Strictly zero private notes, ciphertexts, passkeys, or forbidden tokens in source/bundle (AGENTS.md R16/R21).
 *
 * Owner-only interior chamber descriptors (Encrypted Diary Vault, Memory Cinema Bay,
 * Private Chrono-Mirror Alcove) are streamed ONLY after a verified WebAuthn passkey
 * unlock session is returned by the backend (or an injected test adapter), and are
 * immediately purged from memory on lock, inactivity timeout, session expiry, or error.
 */
import type { VaultDoor } from "../../../../../../packages/world-data/generated/ts/vault-door";

export type Vec3 = readonly [number, number, number];

export const VAULT_ZONE_ID = "z6-privacy" as const;
export const VAULT_ZONE_CODE = "Z6" as const;
export const VAULT_ZONE_NAME = "Biometric Privacy Vaults" as const;

/**
 * Anchored due West at (-44, 0, 0), matching the Command Nexus West Z6 portal target
 * (`apps/world/src/world/zones/nexus/model.ts`), symmetric with Skill Forge on East (+40/+44),
 * 24.7m south of Chrono Mirror Chamber (-38, 0, -24), and outside Nexus PLAZA_RADIUS (18m).
 */
export const VAULT_ANCHOR: Vec3 = [-44, 0, 0] as const;

/** Faces East (+X) back toward the Command Nexus West portal approach. */
export const VAULT_AIRLOCK_FACING_YAW = Math.PI / 2;

/** Strict R14 draw-call budgets for Zone 6 Privacy Vaults. */
export const VAULT_SEALED_MAX_DRAW_CALLS = 4 as const;
export const VAULT_OPEN_MAX_DRAW_CALLS = 6 as const;
export const VAULT_WORLD_DRAW_CALL_CEILING = 100 as const;

/** Security & airlock timing constants. */
export const VAULT_DEFAULT_INACTIVITY_TIMEOUT_MS = 5 * 60 * 1000;
export const VAULT_MAX_FAILED_ATTEMPTS = 3;
export const VAULT_LOCKOUT_DURATION_MS = 30_000;

/** Physical geometry constants (metres). */
export const VAULT_PLATFORM_RADIUS = 5.4;
export const VAULT_AIRLOCK_RING_RADIUS = 2.85;
export const VAULT_BLAST_DOOR_HALF_WIDTH = 1.9;
export const VAULT_BLAST_DOOR_HEIGHT = 3.6;
export const VAULT_BLAST_DOOR_MAX_OFFSET = 2.15;
export const VAULT_AIRLOCK_COLLISION_RADIUS = 3.2;
export const VAULT_INTERACTION_RADIUS = 6.5;

/**
 * Canonical Privacy Vault HTTP endpoints matching `services/jarvis-core/app/privacy/routes.py`,
 * plus optional alias fallback for `/v1/jarvis/privacy/webauthn/authenticate/options`.
 */
export const VAULT_API_ENDPOINTS = {
  doors: "/v1/jarvis/privacy/doors",
  challenge: "/v1/jarvis/privacy/webauthn/challenge",
  authenticateOptions: "/v1/jarvis/privacy/webauthn/authenticate/options",
  verify: "/v1/jarvis/privacy/webauthn/verify",
  room: (roomId: string) => `/v1/jarvis/privacy/rooms/${encodeURIComponent(roomId)}`,
  lockRoom: (roomId: string) => `/v1/jarvis/privacy/rooms/${encodeURIComponent(roomId)}/lock`,
} as const;

export const VAULT_SESSION_HEADER = "x-vault-session" as const;

/**
 * Public-only door metadata conforming strictly to `packages/world-data/schema/vault-door.schema.json`.
 * Contains placement, public titles, and unlock rule only — never secret contents or interior data.
 */
export const PUBLIC_VAULT_DOORS: VaultDoor = Object.freeze<VaultDoor>({
  schema: "sdt.vault-door/1",
  doors: [
    {
      id: "owner-vault",
      type: "biometric",
      zone: "z6-privacy",
      title: "Sentinel Biometric Airlock",
      position: { x: VAULT_ANCHOR[0], y: VAULT_ANCHOR[1], z: VAULT_ANCHOR[2] },
      rule: { kind: "owner-passkey", metric: null, threshold: null },
      progress: null,
      state: "sealed",
    },
  ],
});

/**
 * Room kinds recognized when the backend streams decrypted owner-only chamber payloads.
 * Note: NO chamber payload contents are bundled in the frontend; these only govern
 * spatial slot placement and visual tinting once streamed over an authenticated session.
 */
export type VaultRoomKind = "encrypted-diary" | "memory-cinema" | "private-chrono-mirror";

export interface StreamedVaultRoomDescriptor {
  readonly roomId: string;
  readonly kind: VaultRoomKind;
  readonly title: string;
  readonly summary: string;
  readonly accentColor: string;
  readonly beaconColor: string;
  readonly localPosition: Vec3;
  readonly worldPosition: Vec3;
  readonly pedestalScale: Vec3;
  readonly itemCount: number;
  readonly decryptedAtMs: number;
  readonly payloadKeys: readonly string[];
  readonly payload: Readonly<Record<string, unknown>>;
}

export type VaultAirlockPhase =
  | "sealed"
  | "challenging"
  | "unlocking"
  | "open"
  | "locked_out"
  | "error";

export type VaultCallerMode = "visitor" | "owner";

export interface VaultChallenge {
  readonly challengeId: string;
  readonly challenge: string;
  readonly rpId: string;
  readonly timeoutMs: number;
  readonly expiresAtMs: number;
  readonly userVerification: string;
  readonly roomId: string | null;
  readonly allowCredentialIds: readonly string[];
}

export interface VaultSession {
  readonly sessionId: string;
  readonly token: string;
  readonly credentialId: string;
  readonly authorizedRooms: readonly string[];
  readonly issuedAtMs: number;
  readonly expiresAtMs: number;
  readonly signCount: number;
}

export interface VaultAirlockState {
  readonly phase: VaultAirlockPhase;
  readonly callerMode: VaultCallerMode;
  readonly ownerSessionValid: boolean;
  readonly challenge: VaultChallenge | null;
  readonly session: VaultSession | null;
  readonly streamedRooms: readonly StreamedVaultRoomDescriptor[];
  readonly activeRoomId: string | null;
  readonly doorProgress: number;
  readonly failedAttempts: number;
  readonly lockedOutUntilMs: number | null;
  readonly lastActivityMs: number;
  readonly inactivityTimeoutMs: number;
  readonly statusMessage: string;
  readonly lastError: string | null;
}

export type VaultAirlockAction =
  | { readonly type: "START_CHALLENGE"; readonly nowMs: number }
  | { readonly type: "CHALLENGE_ISSUED"; readonly challenge: VaultChallenge; readonly nowMs: number }
  | { readonly type: "SUBMIT_ASSERTION"; readonly nowMs: number }
  | {
      readonly type: "UNLOCK_SUCCEEDED";
      readonly session: VaultSession;
      readonly rooms: readonly StreamedVaultRoomDescriptor[];
      readonly nowMs: number;
    }
  | {
      readonly type: "ROOMS_STREAMED";
      readonly rooms: readonly StreamedVaultRoomDescriptor[];
      readonly nowMs: number;
    }
  | { readonly type: "SELECT_ROOM"; readonly roomId: string | null; readonly nowMs: number }
  | { readonly type: "AUTH_FAILED"; readonly reason: string; readonly nowMs: number }
  | { readonly type: "TRANSPORT_ERROR"; readonly reason: string; readonly nowMs: number }
  | { readonly type: "RESET_ERROR"; readonly nowMs: number }
  | { readonly type: "TOUCH_ACTIVITY"; readonly nowMs: number }
  | { readonly type: "TICK"; readonly nowMs: number; readonly dtSeconds?: number }
  | { readonly type: "LOCK"; readonly nowMs: number; readonly reason?: string };

export interface VaultBlastDoorOffsets {
  readonly progress: number;
  readonly smoothed: number;
  readonly leftOffsetX: number;
  readonly rightOffsetX: number;
  readonly gapWidth: number;
}

export interface SentinelBeaconVisual {
  readonly primaryColor: string;
  readonly secondaryColor: string;
  readonly scannerColor: string;
  readonly pulseHz: number;
  readonly statusLabel: string;
}

export interface VaultDrawCallItem {
  readonly id: string;
  readonly kind: "merged-mesh" | "instanced-mesh" | "single-mesh";
  readonly instanceCount: number;
  readonly drawCalls: 1;
  readonly ownerOnly: boolean;
  readonly notes: string;
}

export interface VaultDrawCallBudgetReport {
  readonly ok: boolean;
  readonly isOpen: boolean;
  readonly interiorMounted: boolean;
  readonly totalDrawCalls: number;
  readonly maxDrawCalls: number;
  readonly worldDrawCallCeiling: number;
  readonly items: readonly VaultDrawCallItem[];
  readonly violations: readonly string[];
}

export interface VaultPrivacyAuditReport {
  readonly ok: boolean;
  readonly violations: readonly string[];
}

export interface VaultWebAuthnAssertionPayload {
  readonly credential_id: string;
  readonly client_data_json: string;
  readonly authenticator_data: string;
  readonly signature: string;
  readonly room_id?: string | null;
}

export interface VaultVerifyResponse {
  readonly unlocked: boolean;
  readonly session_id: string;
  readonly session_token: string;
  readonly credential_id: string;
  readonly rooms: readonly string[];
  readonly expires_at: number;
  readonly sign_count: number;
}

export interface VaultRoomApiResponse {
  readonly room_id: string;
  readonly vault_id: string;
  readonly unlocked_by: string;
  readonly session_expires_at: number;
  readonly payload: Readonly<Record<string, unknown>>;
}

export interface VaultLockRoomResponse {
  readonly room_id: string;
  readonly state: string;
  readonly locked: boolean;
  readonly sessions_locked?: number;
}

export interface VaultPrivacyEndpoints {
  readonly doors: string;
  readonly challenge: string;
  readonly authenticateOptions: string;
  readonly verify: string;
  readonly room: (roomId: string) => string;
  readonly lockRoom: (roomId: string) => string;
}

export interface VaultPrivacyClient {
  fetchDoors(sessionToken?: string | null): Promise<VaultDoor>;
  requestChallenge(roomId?: string | null): Promise<VaultChallenge>;
  verifyAssertion(assertion: VaultWebAuthnAssertionPayload): Promise<VaultVerifyResponse>;
  fetchRoom(roomId: string, sessionToken: string): Promise<VaultRoomApiResponse>;
  lockRoom(roomId: string, sessionToken: string): Promise<VaultLockRoomResponse>;
}

const EMPTY_ROOMS: readonly StreamedVaultRoomDescriptor[] = Object.freeze([]);
const ROOM_ID_SLUG_RE = /^[a-z0-9]+(-[a-z0-9]+)*$/;

// Runtime-constructed privacy patterns so esbuild never constant-folds forbidden tokens into dist/ (AGENTS.md R16/R21).
const PRIVATE_TOKEN_PATTERN = new RegExp(
  [
    ["private", "vault"].join("_"),
    ["private", "inputs"].join("_"),
    ["example", "code"].join("_"),
    ["00", "inbox"].join("-"),
    `[\\\\/]${"daily"}[\\\\/]`,
    `[\\\\/]${"people"}[\\\\/]`,
    ["SDT", "CANARY"].join("-"),
  ].join("|"),
  "i",
);

const EMAIL_RE =
  /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}(?![A-Za-z0-9-])/;
const PHONE_RE = /(?<![\w+/=.-])(?:\+[1-9]\d{0,2}[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?![\d-])/;
const LOCAL_PATH_RE =
  /(?<![A-Za-z0-9])[A-Za-z]:(?:\\|\/)(?:Users|Documents and Settings|Desktop|Documents|Downloads)(?:\\|\/)/i;

function round3(v: number): number {
  const r = Math.round(v * 1000) / 1000;
  return r === 0 ? 0 : r;
}

function clamp01(v: number): number {
  if (!Number.isFinite(v)) return 0;
  if (v <= 0) return 0;
  if (v >= 1) return 1;
  return v;
}

function normalizeEpochMs(raw: number, fallbackMs: number): number {
  if (!Number.isFinite(raw) || raw <= 0) return fallbackMs;
  // FastAPI returns Unix timestamps in seconds (~1.7e9); JS uses milliseconds (~1.7e12).
  return raw < 1e11 ? Math.round(raw * 1000) : Math.round(raw);
}

export function toVaultWorldPosition(local: Vec3, anchor: Vec3 = VAULT_ANCHOR): Vec3 {
  return [
    round3(anchor[0] + local[0]),
    round3(anchor[1] + local[1]),
    round3(anchor[2] + local[2]),
  ];
}

export function isWithinAirlockPromptRange(
  playerPos: Vec3,
  anchor: Vec3 = VAULT_ANCHOR,
  radius: number = VAULT_INTERACTION_RADIUS,
): boolean {
  const dx = playerPos[0] - anchor[0];
  const dz = playerPos[2] - anchor[2];
  return Math.hypot(dx, dz) <= radius;
}

export interface InitialVaultStateOptions {
  readonly nowMs?: number;
  readonly inactivityTimeoutMs?: number;
}

/**
 * Creates the default visitor-mode airlock state: firmly sealed, zero owner session,
 * zero streamed interior rooms (fail-closed by construction).
 */
export function createInitialVaultState(
  options: InitialVaultStateOptions = {},
): VaultAirlockState {
  const nowMs = options.nowMs ?? 0;
  const timeoutMs =
    typeof options.inactivityTimeoutMs === "number" &&
    Number.isFinite(options.inactivityTimeoutMs) &&
    options.inactivityTimeoutMs > 0
      ? options.inactivityTimeoutMs
      : VAULT_DEFAULT_INACTIVITY_TIMEOUT_MS;

  return {
    phase: "sealed",
    callerMode: "visitor",
    ownerSessionValid: false,
    challenge: null,
    session: null,
    streamedRooms: EMPTY_ROOMS,
    activeRoomId: null,
    doorProgress: 0,
    failedAttempts: 0,
    lockedOutUntilMs: null,
    lastActivityMs: nowMs,
    inactivityTimeoutMs: timeoutMs,
    statusMessage: "Sealed — Owner Biometric Clearance Required",
    lastError: null,
  };
}

/**
 * Pure fail-closed entry predicate.
 * Returns `true` ONLY when the airlock is open, backed by a valid non-empty owner session token,
 * and neither the cryptographic session TTL nor the inactivity auto-relock timer has expired.
 */
export function canEnterVault(state: VaultAirlockState, nowMs?: number): boolean {
  if (state.phase !== "open") return false;
  if (state.callerMode !== "owner") return false;
  if (!state.ownerSessionValid) return false;
  if (!state.session || state.session.token.trim().length === 0) return false;
  if (state.session.authorizedRooms.length === 0) return false;

  if (typeof nowMs === "number" && Number.isFinite(nowMs)) {
    if (nowMs >= state.session.expiresAtMs) return false;
    if (nowMs - state.lastActivityMs >= state.inactivityTimeoutMs) return false;
  }

  return true;
}

/**
 * Pure fail-closed room resolver.
 * Returns `[]` whenever `state.phase !== "open"` or `!state.ownerSessionValid` (or session expired).
 */
export function resolveVisibleVaultRooms(
  state: VaultAirlockState,
  nowMs?: number,
): readonly StreamedVaultRoomDescriptor[] {
  if (!canEnterVault(state, nowMs)) {
    return EMPTY_ROOMS;
  }
  return state.streamedRooms;
}

/**
 * Returns `true` while the solid airlock collision barrier blocks player entry.
 * Barrier drops only once the vault is legitimately unlocked and the blast doors have opened past 75%.
 */
export function isAirlockCollisionActive(state: VaultAirlockState, nowMs?: number): boolean {
  if (!canEnterVault(state, nowMs)) return true;
  return state.doorProgress < 0.75;
}

/**
 * Pure smoothstep blast-door kinematic solver.
 * Produces 0m offset when sealed (`doorProgress === 0`) and `±VAULT_BLAST_DOOR_MAX_OFFSET` when fully open.
 */
export function computeBlastDoorOffsets(doorProgress: number): VaultBlastDoorOffsets {
  const p = clamp01(doorProgress);
  const smoothed = p * p * (3 - 2 * p);
  const slide = round3(smoothed * VAULT_BLAST_DOOR_MAX_OFFSET);
  return {
    progress: round3(p),
    smoothed: round3(smoothed),
    leftOffsetX: round3(-slide),
    rightOffsetX: round3(slide),
    gapWidth: round3(slide * 2),
  };
}

/**
 * Pure visual mapping for the Sentinel Biometric Airlock status beacon and palm/iris scanner ring.
 */
export function resolveSentinelBeaconVisual(phase: VaultAirlockPhase): SentinelBeaconVisual {
  switch (phase) {
    case "open":
      return {
        primaryColor: "#34d399",
        secondaryColor: "#22d3ee",
        scannerColor: "#34d399",
        pulseHz: 0.9,
        statusLabel: "VAULT UNLOCKED — OWNER SESSION ACTIVE",
      };
    case "challenging":
    case "unlocking":
      return {
        primaryColor: "#f59e0b",
        secondaryColor: "#22d3ee",
        scannerColor: "#22d3ee",
        pulseHz: 2.2,
        statusLabel: "BIOMETRIC PASSKEY SCAN IN PROGRESS",
      };
    case "locked_out":
      return {
        primaryColor: "#dc2626",
        secondaryColor: "#f59e0b",
        scannerColor: "#dc2626",
        pulseHz: 3.2,
        statusLabel: "AIRLOCK LOCKED OUT — COOLDOWN ACTIVE",
      };
    case "error":
      return {
        primaryColor: "#f87171",
        secondaryColor: "#fbbf24",
        scannerColor: "#f87171",
        pulseHz: 1.6,
        statusLabel: "SENTINEL VERIFICATION ERROR",
      };
    case "sealed":
    default:
      return {
        primaryColor: "#ef4444",
        secondaryColor: "#f59e0b",
        scannerColor: "#f59e0b",
        pulseHz: 0.65,
        statusLabel: "SEALED — OWNER BIOMETRIC CLEARANCE REQUIRED",
      };
  }
}

function makeSealedState(
  state: VaultAirlockState,
  overrides: Partial<VaultAirlockState>,
): VaultAirlockState {
  return {
    ...state,
    phase: "sealed",
    callerMode: "visitor",
    ownerSessionValid: false,
    challenge: null,
    session: null,
    streamedRooms: EMPTY_ROOMS,
    activeRoomId: null,
    doorProgress: 0,
    ...overrides,
  };
}

/**
 * Pure deterministic airlock state machine:
 *   `sealed` -> `challenging` -> `unlocking` -> `open` (plus `locked_out` / `error`)
 *
 * Guarantees fail-closed behavior: any lock, timeout, expiry, or invalid assertion
 * immediately purges `session`, `challenge`, and `streamedRooms` from state.
 */
export function vaultAirlockReducer(
  state: VaultAirlockState,
  action: VaultAirlockAction,
): VaultAirlockState {
  switch (action.type) {
    case "START_CHALLENGE": {
      if (state.phase === "locked_out") {
        if (state.lockedOutUntilMs !== null && action.nowMs < state.lockedOutUntilMs) {
          return {
            ...state,
            statusMessage: "Airlock cooldown active — wait before retrying",
          };
        }
      }
      if (state.phase === "open" && canEnterVault(state, action.nowMs)) {
        return {
          ...state,
          lastActivityMs: action.nowMs,
        };
      }
      return makeSealedState(state, {
        phase: "challenging",
        lockedOutUntilMs: null,
        lastActivityMs: action.nowMs,
        lastError: null,
        statusMessage: "Requesting WebAuthn biometric challenge...",
      });
    }

    case "CHALLENGE_ISSUED": {
      if (state.phase !== "challenging") {
        return state;
      }
      if (
        !action.challenge.challenge ||
        action.challenge.challenge.trim().length === 0 ||
        action.challenge.expiresAtMs <= action.nowMs
      ) {
        return makeSealedState(state, {
          phase: "sealed",
          lastActivityMs: action.nowMs,
          lastError: "Invalid or expired WebAuthn challenge",
          statusMessage: "Sealed — Invalid biometric challenge",
        });
      }
      return {
        ...state,
        phase: "challenging",
        challenge: action.challenge,
        lastActivityMs: action.nowMs,
        lastError: null,
        statusMessage: "Present hardware passkey (FaceID / TouchID / Windows Hello)",
      };
    }

    case "SUBMIT_ASSERTION": {
      if (state.phase !== "challenging" || !state.challenge) {
        return makeSealedState(state, {
          phase: "sealed",
          lastActivityMs: action.nowMs,
          lastError: "No active biometric challenge",
          statusMessage: "Sealed — Owner Biometric Clearance Required",
        });
      }
      if (action.nowMs >= state.challenge.expiresAtMs) {
        return makeSealedState(state, {
          phase: "sealed",
          lastActivityMs: action.nowMs,
          lastError: "Biometric challenge expired before verification",
          statusMessage: "Sealed — Challenge expired",
        });
      }
      return {
        ...state,
        phase: "unlocking",
        lastActivityMs: action.nowMs,
        lastError: null,
        statusMessage: "Verifying hardware passkey assertion...",
      };
    }

    case "UNLOCK_SUCCEEDED": {
      const { session, rooms, nowMs } = action;
      const validSession =
        session.token.trim().length > 0 &&
        session.credentialId.trim().length > 0 &&
        session.authorizedRooms.length > 0 &&
        session.expiresAtMs > nowMs;

      if (!validSession) {
        return makeSealedState(state, {
          phase: "sealed",
          lastActivityMs: nowMs,
          lastError: "Rejected invalid or expired vault session payload",
          statusMessage: "Sealed — Owner Biometric Clearance Required",
        });
      }

      const safeRooms = Object.freeze([...rooms]);
      return {
        ...state,
        phase: "open",
        callerMode: "owner",
        ownerSessionValid: true,
        challenge: null,
        session,
        streamedRooms: safeRooms,
        activeRoomId: safeRooms[0]?.roomId ?? null,
        doorProgress: Math.max(state.doorProgress, 0.05),
        failedAttempts: 0,
        lockedOutUntilMs: null,
        lastActivityMs: nowMs,
        lastError: null,
        statusMessage: `Vault unlocked (${safeRooms.length} owner chamber${safeRooms.length === 1 ? "" : "s"} streamed)`,
      };
    }

    case "ROOMS_STREAMED": {
      if (!canEnterVault(state, action.nowMs)) {
        return makeSealedState(state, {
          phase: "sealed",
          lastActivityMs: action.nowMs,
          statusMessage: "Sealed — Owner Biometric Clearance Required",
        });
      }
      const safeRooms = Object.freeze([...action.rooms]);
      const nextActive =
        state.activeRoomId && safeRooms.some((r) => r.roomId === state.activeRoomId)
          ? state.activeRoomId
          : (safeRooms[0]?.roomId ?? null);
      return {
        ...state,
        streamedRooms: safeRooms,
        activeRoomId: nextActive,
        lastActivityMs: action.nowMs,
      };
    }

    case "SELECT_ROOM": {
      if (!canEnterVault(state, action.nowMs)) {
        return makeSealedState(state, {
          phase: "sealed",
          lastActivityMs: action.nowMs,
          statusMessage: "Sealed — Owner Biometric Clearance Required",
        });
      }
      if (action.roomId === null) {
        return { ...state, activeRoomId: null, lastActivityMs: action.nowMs };
      }
      const exists = state.streamedRooms.some((room) => room.roomId === action.roomId);
      if (!exists) return state;
      return {
        ...state,
        activeRoomId: action.roomId,
        lastActivityMs: action.nowMs,
      };
    }

    case "AUTH_FAILED": {
      const nextFailures = state.failedAttempts + 1;
      const shouldLockOut = nextFailures >= VAULT_MAX_FAILED_ATTEMPTS;
      if (shouldLockOut) {
        return makeSealedState(state, {
          phase: "locked_out",
          failedAttempts: nextFailures,
          lockedOutUntilMs: action.nowMs + VAULT_LOCKOUT_DURATION_MS,
          lastActivityMs: action.nowMs,
          lastError: action.reason,
          statusMessage: "Airlock locked out after repeated failed biometric attempts",
        });
      }
      return makeSealedState(state, {
        phase: "sealed",
        failedAttempts: nextFailures,
        lockedOutUntilMs: null,
        lastActivityMs: action.nowMs,
        lastError: action.reason,
        statusMessage: "Sealed — Biometric assertion rejected",
      });
    }

    case "TRANSPORT_ERROR": {
      return makeSealedState(state, {
        phase: "error",
        lastActivityMs: action.nowMs,
        lastError: action.reason,
        statusMessage: "Sentinel airlock verification unavailable",
      });
    }

    case "RESET_ERROR": {
      if (state.phase === "locked_out" && state.lockedOutUntilMs !== null && action.nowMs < state.lockedOutUntilMs) {
        return state;
      }
      return makeSealedState(state, {
        phase: "sealed",
        failedAttempts: state.phase === "locked_out" ? 0 : state.failedAttempts,
        lockedOutUntilMs: null,
        lastActivityMs: action.nowMs,
        lastError: null,
        statusMessage: "Sealed — Owner Biometric Clearance Required",
      });
    }

    case "TOUCH_ACTIVITY": {
      if (state.phase !== "open") return state;
      if (!canEnterVault(state, action.nowMs)) {
        return makeSealedState(state, {
          phase: "sealed",
          lastActivityMs: action.nowMs,
          statusMessage: "Sealed — Session expired, vault auto-relocked",
        });
      }
      return {
        ...state,
        lastActivityMs: action.nowMs,
      };
    }

    case "TICK": {
      const dt = typeof action.dtSeconds === "number" && Number.isFinite(action.dtSeconds)
        ? Math.max(0, Math.min(action.dtSeconds, 0.25))
        : 0;

      // Auto-clear expired lockout cooldown.
      if (
        state.phase === "locked_out" &&
        state.lockedOutUntilMs !== null &&
        action.nowMs >= state.lockedOutUntilMs
      ) {
        return makeSealedState(state, {
          phase: "sealed",
          failedAttempts: 0,
          lockedOutUntilMs: null,
          lastActivityMs: action.nowMs,
          lastError: null,
          statusMessage: "Sealed — Owner Biometric Clearance Required",
        });
      }

      // Enforce session TTL & inactivity auto-relock while open.
      if (state.phase === "open") {
        const sessionExpired = !state.session || action.nowMs >= state.session.expiresAtMs;
        const inactiveExpired = action.nowMs - state.lastActivityMs >= state.inactivityTimeoutMs;
        if (!state.ownerSessionValid || sessionExpired || inactiveExpired) {
          return makeSealedState(state, {
            phase: "sealed",
            lastActivityMs: action.nowMs,
            lastError: null,
            statusMessage: sessionExpired
              ? "Sealed — Passkey session expired, vault resealed"
              : "Sealed — Auto-relocked after inactivity",
          });
        }

        if (dt > 0 && state.doorProgress < 1) {
          return {
            ...state,
            doorProgress: round3(clamp01(state.doorProgress + dt * 1.15)),
          };
        }
        return state;
      }

      // Ensure blast doors stay/return shut when not open.
      if (dt > 0 && state.doorProgress > 0) {
        return {
          ...state,
          doorProgress: round3(clamp01(state.doorProgress - dt * 1.6)),
        };
      }
      return state;
    }

    case "LOCK": {
      return makeSealedState(state, {
        phase: "sealed",
        lastActivityMs: action.nowMs,
        lastError: null,
        statusMessage: action.reason ?? "Sealed — Vault locked by owner",
      });
    }
  }
}

/**
 * Pure R14 draw-call estimator proving strictly `<= 4` draw calls when sealed
 * and `<= 6` draw calls when unlocked with streamed owner interior chambers.
 */
export function estimateVaultDrawCalls(
  isOpen: boolean,
  streamedRoomCount: number = isOpen ? 3 : 0,
): VaultDrawCallBudgetReport {
  const safeRoomCount = isOpen ? Math.max(0, Math.floor(streamedRoomCount)) : 0;
  const interiorMounted = isOpen && safeRoomCount > 0;
  const maxDrawCalls = isOpen ? VAULT_OPEN_MAX_DRAW_CALLS : VAULT_SEALED_MAX_DRAW_CALLS;

  const items: VaultDrawCallItem[] = [
    {
      id: "vault-airlock-shell",
      kind: "merged-mesh",
      instanceCount: 1,
      drawCalls: 1,
      ownerOnly: false,
      notes: "Merged obsidian deck, underside spire, Sentinel airlock ring, bulkhead buttresses & scanner plinth",
    },
    {
      id: "vault-blast-doors",
      kind: "instanced-mesh",
      instanceCount: 2,
      drawCalls: 1,
      ownerOnly: false,
      notes: "Animated split armored blast-door leaves (shut in visitor mode; slides open only on owner unlock)",
    },
    {
      id: "vault-biometric-scanner-ring",
      kind: "single-mesh",
      instanceCount: 1,
      drawCalls: 1,
      ownerOnly: false,
      notes: "Holographic palm/iris biometric scanner torus ring on airlock threshold",
    },
    {
      id: "vault-sentinel-beacon",
      kind: "instanced-mesh",
      instanceCount: 3,
      drawCalls: 1,
      ownerOnly: false,
      notes: "Sentinel status crown & flanking security indicator beacons",
    },
  ];

  if (interiorMounted) {
    items.push(
      {
        id: "vault-interior-chambers",
        kind: "instanced-mesh",
        instanceCount: safeRoomCount,
        drawCalls: 1,
        ownerOnly: true,
        notes: "Streamed owner-only chamber platforms (Encrypted Diary Vault, Memory Cinema Bay, Private Chrono-Mirror Alcove)",
      },
      {
        id: "vault-interior-holo-nodes",
        kind: "instanced-mesh",
        instanceCount: safeRoomCount * 2,
        drawCalls: 1,
        ownerOnly: true,
        notes: "Streamed owner-only decrypted room pedestals & floating holographic chamber beacons",
      },
    );
  }

  const totalDrawCalls = items.reduce((sum, item) => sum + item.drawCalls, 0);
  const violations: string[] = [];

  if (totalDrawCalls > maxDrawCalls) {
    violations.push(
      `Zone 6 Privacy Vault draw calls (${totalDrawCalls}) exceed budget <= ${maxDrawCalls} (${isOpen ? "open" : "sealed"})`,
    );
  }
  if (!isOpen && items.some((item) => item.ownerOnly)) {
    violations.push("Owner-only interior batches must NEVER be mounted while vault is sealed (AGENTS.md R16)");
  }

  return {
    ok: violations.length === 0,
    isOpen,
    interiorMounted,
    totalDrawCalls,
    maxDrawCalls,
    worldDrawCallCeiling: VAULT_WORLD_DRAW_CALL_CEILING,
    items,
    violations,
  };
}

/**
 * Pure privacy audit verifying visitor/sealed state holds zero owner session tokens,
 * zero streamed interior rooms, and zero forbidden patterns in public metadata (R16/R21).
 */
export function auditVaultPublicSurface(state: VaultAirlockState): VaultPrivacyAuditReport {
  const violations: string[] = [];

  if (state.phase !== "open" || state.callerMode !== "owner" || !state.ownerSessionValid) {
    if (state.streamedRooms.length > 0) {
      violations.push("streamedRooms must be empty whenever vault is not open in owner mode");
    }
    if (state.session !== null) {
      violations.push("session must be null whenever vault is not open in owner mode");
    }
    if (canEnterVault(state)) {
      violations.push("canEnterVault must return false outside verified open owner session");
    }
    if (resolveVisibleVaultRooms(state).length > 0) {
      violations.push("resolveVisibleVaultRooms must return [] outside verified open owner session");
    }
  }

  const serializedPublic = JSON.stringify({
    doors: PUBLIC_VAULT_DOORS,
    zoneId: VAULT_ZONE_ID,
    zoneName: VAULT_ZONE_NAME,
    statusMessage: state.phase === "open" ? "owner-active" : state.statusMessage,
  });

  if (PRIVATE_TOKEN_PATTERN.test(serializedPublic)) {
    violations.push("Public vault metadata matched forbidden private path or canary token pattern");
  }
  if (EMAIL_RE.test(serializedPublic)) {
    violations.push("Public vault metadata contains an email address");
  }
  if (PHONE_RE.test(serializedPublic)) {
    violations.push("Public vault metadata contains a phone number");
  }
  if (LOCAL_PATH_RE.test(serializedPublic)) {
    violations.push("Public vault metadata contains a local filesystem path");
  }

  return {
    ok: violations.length === 0,
    violations,
  };
}

interface InteriorSlotSpec {
  readonly kind: VaultRoomKind;
  readonly localPosition: Vec3;
  readonly pedestalScale: Vec3;
  readonly accentColor: string;
  readonly beaconColor: string;
}

const INTERIOR_CHAMBER_SLOTS: readonly InteriorSlotSpec[] = [
  {
    kind: "encrypted-diary",
    localPosition: [-5.2, 0, -9.5],
    pedestalScale: [3.6, 0.34, 3.6],
    accentColor: "#34d399",
    beaconColor: "#6ee7b7",
  },
  {
    kind: "memory-cinema",
    localPosition: [0, 0, -12.5],
    pedestalScale: [4.2, 0.38, 3.8],
    accentColor: "#22d3ee",
    beaconColor: "#67e8f9",
  },
  {
    kind: "private-chrono-mirror",
    localPosition: [5.2, 0, -9.5],
    pedestalScale: [3.6, 0.34, 3.6],
    accentColor: "#f59e0b",
    beaconColor: "#fbbf24",
  },
] as const;

function classifyStreamedRoomKind(roomId: string, payload: Readonly<Record<string, unknown>>, index: number): VaultRoomKind {
  const explicit = typeof payload.kind === "string" ? payload.kind.toLowerCase() : "";
  const combined = `${roomId.toLowerCase()} ${explicit}`;
  if (combined.includes("cinema") || combined.includes("video") || combined.includes("memory")) {
    return "memory-cinema";
  }
  if (combined.includes("chrono") || combined.includes("mirror") || combined.includes("sim")) {
    return "private-chrono-mirror";
  }
  if (combined.includes("diary") || combined.includes("secret") || combined.includes("brain") || combined.includes("owner")) {
    return "encrypted-diary";
  }
  return INTERIOR_CHAMBER_SLOTS[index % INTERIOR_CHAMBER_SLOTS.length].kind;
}

/**
 * Converts a decrypted API room response from `/v1/jarvis/privacy/rooms/{room_id}` into a
 * spatial `StreamedVaultRoomDescriptor`. Called ONLY after authenticated decryption.
 */
export function parseStreamedRoomDescriptor(
  response: VaultRoomApiResponse,
  slotIndex: number,
  nowMs: number,
  anchor: Vec3 = VAULT_ANCHOR,
): StreamedVaultRoomDescriptor {
  const payload = response.payload ?? {};
  const kind = classifyStreamedRoomKind(response.room_id, payload, slotIndex);
  const slot =
    INTERIOR_CHAMBER_SLOTS.find((s) => s.kind === kind) ??
    INTERIOR_CHAMBER_SLOTS[slotIndex % INTERIOR_CHAMBER_SLOTS.length];

  const title =
    typeof payload.title === "string" && payload.title.trim().length > 0
      ? payload.title.trim().slice(0, 120)
      : response.room_id;

  const summary =
    typeof payload.summary === "string" && payload.summary.trim().length > 0
      ? payload.summary.trim().slice(0, 240)
      : "Decrypted owner vault chamber";

  const rawItems = Array.isArray(payload.items)
    ? payload.items.length
    : Array.isArray(payload.entries)
      ? payload.entries.length
      : typeof payload.item_count === "number" && Number.isFinite(payload.item_count)
        ? Math.max(0, Math.floor(payload.item_count))
        : Object.keys(payload).length;

  return {
    roomId: response.room_id,
    kind,
    title,
    summary,
    accentColor: slot.accentColor,
    beaconColor: slot.beaconColor,
    localPosition: slot.localPosition,
    worldPosition: toVaultWorldPosition(slot.localPosition, anchor),
    pedestalScale: slot.pedestalScale,
    itemCount: rawItems,
    decryptedAtMs: nowMs,
    payloadKeys: Object.freeze(Object.keys(payload)),
    payload: Object.freeze({ ...payload }),
  };
}

export interface VaultClientOptions {
  readonly baseUrl?: string;
  readonly fetchImpl?: typeof fetch;
  readonly endpoints?: Partial<VaultPrivacyEndpoints>;
  readonly now?: () => number;
}

function normalizeUrl(baseUrl: string, path: string): string {
  const trimmedBase = baseUrl.replace(/\/+$/, "");
  if (!trimmedBase) return path;
  return `${trimmedBase}${path.startsWith("/") ? path : `/${path}`}`;
}

/**
 * Production HTTP client adapter calling the FastAPI Privacy Vault routes
 * (`services/jarvis-core/app/privacy/routes.py`), with configurable base URL,
 * injectable `fetchImpl`, and fail-closed validation on every response.
 */
export function createVaultPrivacyClient(options: VaultClientOptions = {}): VaultPrivacyClient {
  const baseUrl = options.baseUrl ?? "";
  const fetchFn = options.fetchImpl ?? globalThis.fetch;
  const endpoints: VaultPrivacyEndpoints = {
    doors: options.endpoints?.doors ?? VAULT_API_ENDPOINTS.doors,
    challenge: options.endpoints?.challenge ?? VAULT_API_ENDPOINTS.challenge,
    authenticateOptions:
      options.endpoints?.authenticateOptions ?? VAULT_API_ENDPOINTS.authenticateOptions,
    verify: options.endpoints?.verify ?? VAULT_API_ENDPOINTS.verify,
    room: options.endpoints?.room ?? VAULT_API_ENDPOINTS.room,
    lockRoom: options.endpoints?.lockRoom ?? VAULT_API_ENDPOINTS.lockRoom,
  };
  const now = options.now ?? (() => Date.now());

  return {
    async fetchDoors(sessionToken?: string | null): Promise<VaultDoor> {
      const headers: Record<string, string> = { Accept: "application/json" };
      if (sessionToken && sessionToken.trim().length > 0) {
        headers[VAULT_SESSION_HEADER] = sessionToken.trim();
      }
      const res = await fetchFn(normalizeUrl(baseUrl, endpoints.doors), {
        method: "GET",
        headers,
        cache: "no-store",
        credentials: "same-origin",
      });
      if (!res.ok) {
        throw new Error(`Failed to fetch public vault doors (${res.status})`);
      }
      return (await res.json()) as VaultDoor;
    },

    async requestChallenge(roomId?: string | null): Promise<VaultChallenge> {
      const body = JSON.stringify({ kind: "assertion", room_id: roomId ?? null });
      let res = await fetchFn(normalizeUrl(baseUrl, endpoints.challenge), {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body,
        cache: "no-store",
        credentials: "same-origin",
      });

      // Graceful fallback if reverse proxy exposes `/webauthn/authenticate/options` instead of `/webauthn/challenge`.
      if (res.status === 404 && endpoints.authenticateOptions !== endpoints.challenge) {
        res = await fetchFn(normalizeUrl(baseUrl, endpoints.authenticateOptions), {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body,
          cache: "no-store",
          credentials: "same-origin",
        });
      }

      if (!res.ok) {
        throw new Error(`WebAuthn challenge request rejected (${res.status})`);
      }

      const raw = (await res.json()) as Record<string, unknown>;
      const challenge = typeof raw.challenge === "string" ? raw.challenge : "";
      const challengeId =
        typeof raw.challenge_id === "string" ? raw.challenge_id : `chal-${now()}`;
      const rpId = typeof raw.rp_id === "string" ? raw.rp_id : "localhost";
      const timeoutMs =
        typeof raw.timeout_ms === "number" && Number.isFinite(raw.timeout_ms)
          ? raw.timeout_ms
          : 60_000;
      const expiresAtMs =
        typeof raw.expires_at === "number"
          ? normalizeEpochMs(raw.expires_at, now() + timeoutMs)
          : now() + timeoutMs;
      const rawAllow = Array.isArray(raw.allow_credentials) ? raw.allow_credentials : [];
      const allowCredentialIds = rawAllow
        .map((entry) =>
          entry && typeof entry === "object" && typeof (entry as { id?: unknown }).id === "string"
            ? (entry as { id: string }).id
            : null,
        )
        .filter((id): id is string => id !== null);

      if (!challenge) {
        throw new Error("WebAuthn challenge response missing cryptographic challenge");
      }

      return {
        challengeId,
        challenge,
        rpId,
        timeoutMs,
        expiresAtMs,
        userVerification:
          typeof raw.user_verification === "string" ? raw.user_verification : "required",
        roomId: typeof raw.room_id === "string" ? raw.room_id : null,
        allowCredentialIds,
      };
    },

    async verifyAssertion(
      assertion: VaultWebAuthnAssertionPayload,
    ): Promise<VaultVerifyResponse> {
      const res = await fetchFn(normalizeUrl(baseUrl, endpoints.verify), {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(assertion),
        cache: "no-store",
        credentials: "same-origin",
      });
      if (!res.ok) {
        throw new Error(`WebAuthn assertion verification failed (${res.status})`);
      }
      const data = (await res.json()) as VaultVerifyResponse;
      if (!data.unlocked || !data.session_token || !Array.isArray(data.rooms)) {
        throw new Error("WebAuthn verification response failed closed validation");
      }
      return data;
    },

    async fetchRoom(roomId: string, sessionToken: string): Promise<VaultRoomApiResponse> {
      if (!sessionToken || sessionToken.trim().length === 0) {
        throw new Error("Active passkey session token required to stream vault room");
      }
      if (!ROOM_ID_SLUG_RE.test(roomId)) {
        throw new Error(`Invalid room_id slug: ${roomId}`);
      }
      const res = await fetchFn(normalizeUrl(baseUrl, endpoints.room(roomId)), {
        method: "GET",
        headers: {
          Accept: "application/json",
          [VAULT_SESSION_HEADER]: sessionToken.trim(),
        },
        cache: "no-store",
        credentials: "same-origin",
      });
      if (!res.ok) {
        throw new Error(`Vault room fetch rejected (${res.status})`);
      }
      return (await res.json()) as VaultRoomApiResponse;
    },

    async lockRoom(roomId: string, sessionToken: string): Promise<VaultLockRoomResponse> {
      if (!sessionToken || sessionToken.trim().length === 0) {
        throw new Error("Active passkey session token required to lock vault room");
      }
      if (!ROOM_ID_SLUG_RE.test(roomId)) {
        throw new Error(`Invalid room_id slug: ${roomId}`);
      }
      const res = await fetchFn(normalizeUrl(baseUrl, endpoints.lockRoom(roomId)), {
        method: "POST",
        headers: {
          Accept: "application/json",
          [VAULT_SESSION_HEADER]: sessionToken.trim(),
        },
        cache: "no-store",
        credentials: "same-origin",
      });
      if (!res.ok) {
        throw new Error(`Vault room lock rejected (${res.status})`);
      }
      return (await res.json()) as VaultLockRoomResponse;
    },
  };
}

export interface MockVaultClientOptions {
  readonly expectedSignature?: string;
  readonly expectedCredentialId?: string;
  readonly sessionTtlMs?: number;
  readonly now?: () => number;
  readonly roomPayloads?: Readonly<Record<string, Readonly<Record<string, unknown>>>>;
}

/**
 * Injectable mock `VaultPrivacyClient` for unit & integration tests.
 * Validates assertions strictly (rejects forged signatures/credentials) and streams
 * caller-supplied test room payloads ONLY for an active, unrevoked session token.
 */
export function createMockVaultPrivacyClient(
  options: MockVaultClientOptions = {},
): VaultPrivacyClient & { readonly activeTokens: ReadonlySet<string> } {
  const expectedSignature = options.expectedSignature ?? "valid-es256-signature";
  const expectedCredentialId = options.expectedCredentialId ?? "owner-passkey-1";
  const sessionTtlMs = options.sessionTtlMs ?? 10 * 60 * 1000;
  const now = options.now ?? (() => Date.now());
  const roomPayloads = options.roomPayloads ?? {};

  const activeTokens = new Set<string>();
  const lockedRoomsByToken = new Map<string, Set<string>>();
  let challengeSeq = 0;
  let signCount = 0;

  return {
    activeTokens,

    async fetchDoors(sessionToken?: string | null): Promise<VaultDoor> {
      const unlocked = Boolean(sessionToken && activeTokens.has(sessionToken));
      return {
        schema: "sdt.vault-door/1",
        doors: PUBLIC_VAULT_DOORS.doors.map((door) => ({
          ...door,
          state: unlocked ? "open" : "sealed",
        })),
      };
    },

    async requestChallenge(roomId?: string | null): Promise<VaultChallenge> {
      challengeSeq += 1;
      const issuedAt = now();
      return {
        challengeId: `mock-chal-${challengeSeq}`,
        challenge: `mock-nonce-32b-${challengeSeq}`,
        rpId: "localhost",
        timeoutMs: 60_000,
        expiresAtMs: issuedAt + 60_000,
        userVerification: "required",
        roomId: roomId ?? null,
        allowCredentialIds: [expectedCredentialId],
      };
    },

    async verifyAssertion(
      assertion: VaultWebAuthnAssertionPayload,
    ): Promise<VaultVerifyResponse> {
      if (
        assertion.credential_id !== expectedCredentialId ||
        assertion.signature !== expectedSignature ||
        !assertion.client_data_json ||
        !assertion.authenticator_data
      ) {
        throw new Error("401 Unauthorized: forged or invalid WebAuthn assertion");
      }
      signCount += 1;
      const issuedAt = now();
      const token = `sdtvs.mock-session-${signCount}`;
      activeTokens.add(token);
      lockedRoomsByToken.set(token, new Set());
      const rooms = Object.keys(roomPayloads);
      return {
        unlocked: true,
        session_id: `sess-${signCount}`,
        session_token: token,
        credential_id: expectedCredentialId,
        rooms,
        expires_at: Math.floor((issuedAt + sessionTtlMs) / 1000),
        sign_count: signCount,
      };
    },

    async fetchRoom(roomId: string, sessionToken: string): Promise<VaultRoomApiResponse> {
      if (!activeTokens.has(sessionToken)) {
        throw new Error("401 Unauthorized: invalid or expired passkey session");
      }
      if (lockedRoomsByToken.get(sessionToken)?.has(roomId)) {
        throw new Error("403 Forbidden: room has been sealed");
      }
      const payload = roomPayloads[roomId];
      if (!payload) {
        throw new Error(`404 Not Found: unknown room ${roomId}`);
      }
      return {
        room_id: roomId,
        vault_id: "sdt-owner-vault",
        unlocked_by: expectedCredentialId,
        session_expires_at: Math.floor((now() + sessionTtlMs) / 1000),
        payload,
      };
    },

    async lockRoom(roomId: string, sessionToken: string): Promise<VaultLockRoomResponse> {
      if (!activeTokens.has(sessionToken)) {
        throw new Error("401 Unauthorized: invalid passkey session");
      }
      lockedRoomsByToken.get(sessionToken)?.add(roomId);
      const allRoomIds = Object.keys(roomPayloads);
      const lockedSet = lockedRoomsByToken.get(sessionToken);
      if (lockedSet && allRoomIds.every((id) => lockedSet.has(id))) {
        activeTokens.delete(sessionToken);
      }
      return {
        room_id: roomId,
        state: "sealed",
        locked: true,
        sessions_locked: 1,
      };
    },
  };
}

export interface OwnerUnlockFlowParams {
  readonly client: VaultPrivacyClient;
  readonly getAssertion: (challenge: VaultChallenge) => Promise<VaultWebAuthnAssertionPayload>;
  readonly dispatch: (action: VaultAirlockAction) => void;
  readonly now?: () => number;
  readonly anchor?: Vec3;
}

export interface OwnerUnlockFlowResult {
  readonly unlocked: boolean;
  readonly rooms: readonly StreamedVaultRoomDescriptor[];
  readonly error?: string;
}

/**
 * Pure async WebAuthn unlock ceremony orchestrator (R13).
 * Requests challenge -> obtains hardware assertion -> verifies with backend ->
 * streams authorized owner rooms ONLY after verification succeeds.
 * Fails closed on any invalid/forged assertion or error (never streams rooms).
 */
export async function performOwnerUnlockFlow(
  params: OwnerUnlockFlowParams,
): Promise<OwnerUnlockFlowResult> {
  const now = params.now ?? (() => Date.now());
  const anchor = params.anchor ?? VAULT_ANCHOR;

  params.dispatch({ type: "START_CHALLENGE", nowMs: now() });

  let challenge: VaultChallenge;
  try {
    challenge = await params.client.requestChallenge();
  } catch (err) {
    const reason = err instanceof Error ? err.message : "Failed to request WebAuthn challenge";
    params.dispatch({ type: "TRANSPORT_ERROR", reason, nowMs: now() });
    return { unlocked: false, rooms: EMPTY_ROOMS, error: reason };
  }

  params.dispatch({ type: "CHALLENGE_ISSUED", challenge, nowMs: now() });

  let assertion: VaultWebAuthnAssertionPayload;
  try {
    assertion = await params.getAssertion(challenge);
  } catch (err) {
    const reason = err instanceof Error ? err.message : "Biometric ceremony cancelled";
    params.dispatch({ type: "AUTH_FAILED", reason, nowMs: now() });
    return { unlocked: false, rooms: EMPTY_ROOMS, error: reason };
  }

  params.dispatch({ type: "SUBMIT_ASSERTION", nowMs: now() });

  let verified: VaultVerifyResponse;
  try {
    verified = await params.client.verifyAssertion(assertion);
  } catch (err) {
    const reason = err instanceof Error ? err.message : "WebAuthn assertion rejected";
    params.dispatch({ type: "AUTH_FAILED", reason, nowMs: now() });
    return { unlocked: false, rooms: EMPTY_ROOMS, error: reason };
  }

  if (!verified.unlocked || !verified.session_token || verified.rooms.length === 0) {
    const reason = "Backend returned empty or unauthorized vault session";
    params.dispatch({ type: "AUTH_FAILED", reason, nowMs: now() });
    return { unlocked: false, rooms: EMPTY_ROOMS, error: reason };
  }

  const verifyMs = now();
  const session: VaultSession = {
    sessionId: verified.session_id,
    token: verified.session_token,
    credentialId: verified.credential_id,
    authorizedRooms: Object.freeze([...verified.rooms]),
    issuedAtMs: verifyMs,
    expiresAtMs: normalizeEpochMs(verified.expires_at, verifyMs + 10 * 60 * 1000),
    signCount: verified.sign_count,
  };

  try {
    const streamed: StreamedVaultRoomDescriptor[] = [];
    for (let i = 0; i < session.authorizedRooms.length; i += 1) {
      const roomId = session.authorizedRooms[i];
      const roomResponse = await params.client.fetchRoom(roomId, session.token);
      streamed.push(parseStreamedRoomDescriptor(roomResponse, i, now(), anchor));
    }

    params.dispatch({
      type: "UNLOCK_SUCCEEDED",
      session,
      rooms: streamed,
      nowMs: now(),
    });
    return { unlocked: true, rooms: streamed };
  } catch (err) {
    const reason = err instanceof Error ? err.message : "Failed to stream decrypted vault rooms";
    params.dispatch({ type: "AUTH_FAILED", reason, nowMs: now() });
    return { unlocked: false, rooms: EMPTY_ROOMS, error: reason };
  }
}

export interface OwnerLockFlowParams {
  readonly client?: VaultPrivacyClient | null;
  readonly state: VaultAirlockState;
  readonly dispatch: (action: VaultAirlockAction) => void;
  readonly now?: () => number;
  readonly reason?: string;
}

/**
 * Immediately purges all streamed rooms & session tokens from client state (synchronously),
 * then best-effort seals each room on the backend API.
 */
export async function performOwnerLockFlow(params: OwnerLockFlowParams): Promise<void> {
  const now = params.now ?? (() => Date.now());
  const sessionToRevoke = params.state.session;

  // Purge local memory synchronously first (fail-closed even if network fails).
  params.dispatch({
    type: "LOCK",
    nowMs: now(),
    reason: params.reason ?? "Sealed — Vault locked by owner",
  });

  if (params.client && sessionToRevoke) {
    await Promise.allSettled(
      sessionToRevoke.authorizedRooms.map((roomId) =>
        params.client!.lockRoom(roomId, sessionToRevoke.token),
      ),
    );
  }
}
