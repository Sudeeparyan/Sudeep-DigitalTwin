/**
 * Zone 6 — Biometric Privacy Vaults React Three Fiber Component (SDT-PRV-002).
 *
 * Visitor mode renders ONLY the sealed Sentinel Biometric Airlock (strictly <= 4 draw calls):
 *   1. Merged obsidian airlock shell, arrival platform, bulkhead buttresses & scanner plinth
 *   2. InstancedMesh split armored blast-door leaves (firmly shut, solid collision barrier)
 *   3. Holographic biometric palm/iris scanner ring
 *   4. InstancedMesh Sentinel status crown & flanking security beacons
 *
 * Owner-only interior chambers (Encrypted Diary Vault, Memory Cinema Bay, Private Chrono-Mirror
 * Alcove) are streamed from `/v1/jarvis/privacy/rooms/{room_id}` and mounted ONLY after a verified
 * WebAuthn passkey session is active (adding strictly 2 InstancedMesh batches -> <= 6 draw calls
 * total, well within AGENTS.md R14 `< 100` world draw-call ceiling).
 *
 * All state transitions, fail-closed guards, blast-door kinematics, privacy audits, and WebAuthn
 * client flows live in pure TypeScript (`./model.ts`, AGENTS.md R13).
 */
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useReducer,
  useRef,
  useSyncExternalStore,
  type CSSProperties,
} from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { PALETTE } from "../../../hud/theme/tokens";
import { worldState } from "../../worldState";
import {
  canEnterVault,
  computeBlastDoorOffsets,
  createInitialVaultState,
  createVaultPrivacyClient,
  estimateVaultDrawCalls,
  isAirlockCollisionActive,
  performOwnerLockFlow,
  performOwnerUnlockFlow,
  resolveSentinelBeaconVisual,
  resolveVisibleVaultRooms,
  toVaultWorldPosition,
  VAULT_AIRLOCK_COLLISION_RADIUS,
  VAULT_AIRLOCK_FACING_YAW,
  VAULT_AIRLOCK_RING_RADIUS,
  VAULT_ANCHOR,
  VAULT_BLAST_DOOR_HALF_WIDTH,
  VAULT_BLAST_DOOR_HEIGHT,
  VAULT_PLATFORM_RADIUS,
  vaultAirlockReducer,
  type StreamedVaultRoomDescriptor,
  type VaultAirlockAction,
  type VaultAirlockState,
  type VaultChallenge,
  type VaultDrawCallBudgetReport,
  type VaultPrivacyClient,
  type VaultWebAuthnAssertionPayload,
  type Vec3,
} from "./model";

export interface PrivacyVaultSnapshot {
  readonly state: VaultAirlockState;
  readonly anchor: Vec3;
  readonly canEnter: boolean;
  readonly collisionActive: boolean;
  readonly collisionCenter: Vec3;
  readonly collisionRadius: number;
  readonly visibleRooms: readonly StreamedVaultRoomDescriptor[];
  readonly activeRoom: StreamedVaultRoomDescriptor | null;
  readonly budget: VaultDrawCallBudgetReport;
}

/**
 * Lightweight non-React bridge for Zone 6 Privacy Vaults (mirrors `agentOfficeStore` pattern).
 * Avoids React re-renders inside `useFrame` while allowing HUD overlays or collision hooks
 * to subscribe cleanly via `useSyncExternalStore`.
 */
export const privacyVaultStore = {
  snapshot: null as PrivacyVaultSnapshot | null,
  listeners: new Set<() => void>(),
  triggerUnlock: null as null | (() => Promise<void>),
  triggerLock: null as null | (() => Promise<void>),
  selectRoom: null as null | ((roomId: string | null) => void),
  subscribe(listener: () => void): () => void {
    privacyVaultStore.listeners.add(listener);
    return () => {
      privacyVaultStore.listeners.delete(listener);
    };
  },
  getSnapshot(): PrivacyVaultSnapshot | null {
    return privacyVaultStore.snapshot;
  },
  publish(snapshot: PrivacyVaultSnapshot): void {
    privacyVaultStore.snapshot = snapshot;
    privacyVaultStore.listeners.forEach((fn) => fn());
  },
};

export interface PrivacyVaultsProps {
  /** World-space origin (defaults to West Z6 anchor [-44, 0, 0]). */
  readonly position?: Vec3;
  /** Y-axis orientation in radians (defaults to facing East +X toward Command Nexus). */
  readonly rotationY?: number;
  /** Optional controlled external state (useful for deterministic tests or parent orchestration). */
  readonly controlledState?: VaultAirlockState;
  /** Optional privacy API client (defaults to live `/v1/jarvis/privacy/*` HTTP adapter). */
  readonly client?: VaultPrivacyClient;
  /** Optional WebAuthn assertion provider (defaults to browser `navigator.credentials.get`). */
  readonly getAssertion?: (challenge: VaultChallenge) => Promise<VaultWebAuthnAssertionPayload>;
  /** Auto-relock inactivity timeout in milliseconds (defaults to 5 minutes). */
  readonly inactivityTimeoutMs?: number;
  /** Enable deterministic `simTime` animations in `useFrame` (default true). */
  readonly animate?: boolean;
  /** Clock provider for deterministic testing (defaults to `Date.now`). */
  readonly now?: () => number;
  /** Fired when a visitor or owner clicks the airlock door or biometric scanner ring. */
  readonly onAirlockInteract?: (state: VaultAirlockState) => void;
  /** Fired when an authenticated owner clicks a streamed interior chamber. */
  readonly onSelectRoom?: (room: StreamedVaultRoomDescriptor) => void;
  /** Fired whenever the exact draw-call budget changes (4 sealed / 6 open). */
  readonly onBudgetReport?: (report: VaultDrawCallBudgetReport) => void;
  /** Fired whenever airlock state transitions. */
  readonly onStateChange?: (state: VaultAirlockState) => void;
}

// Module-scoped scratch Three.js objects (zero per-frame heap allocations).
const _mat = new THREE.Matrix4();
const _pos = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _euler = new THREE.Euler();
const _col = new THREE.Color();
const _cPrimary = new THREE.Color();
const _cSecondary = new THREE.Color();
const _cHighlight = new THREE.Color("#ffffff");

function b64urlToBytes(input: string): Uint8Array {
  const padded = input.replace(/-/g, "+").replace(/_/g, "/");
  const mod = padded.length % 4;
  const full = mod === 0 ? padded : padded + "=".repeat(4 - mod);
  const bin = atob(full);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i += 1) {
    out[i] = bin.charCodeAt(i);
  }
  return out;
}

function bytesToB64url(buf: ArrayBuffer): string {
  const bytes = new Uint8Array(buf);
  let bin = "";
  for (let i = 0; i < bytes.length; i += 1) {
    bin += String.fromCharCode(bytes[i]);
  }
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

/**
 * Browser WebAuthn hardware passkey ceremony adapter (`navigator.credentials.get`).
 * Prompts FaceID / TouchID / Windows Hello / YubiKey with `userVerification: "required"`.
 */
export async function requestBrowserWebAuthnAssertion(
  challenge: VaultChallenge,
): Promise<VaultWebAuthnAssertionPayload> {
  if (typeof navigator === "undefined" || !navigator.credentials?.get) {
    throw new Error("Hardware WebAuthn passkey API is unavailable in this browser");
  }
  const challengeBytes = b64urlToBytes(challenge.challenge);
  const publicKey: PublicKeyCredentialRequestOptions = {
    challenge: challengeBytes.buffer as ArrayBuffer,
    rpId: challenge.rpId,
    timeout: challenge.timeoutMs,
    userVerification: "required",
    allowCredentials: challenge.allowCredentialIds.map((id) => ({
      type: "public-key" as const,
      id: b64urlToBytes(id).buffer as ArrayBuffer,
    })),
  };

  const cred = (await navigator.credentials.get({ publicKey })) as PublicKeyCredential | null;
  if (!cred) {
    throw new Error("Biometric passkey prompt was dismissed");
  }
  const response = cred.response as AuthenticatorAssertionResponse;
  return {
    credential_id: cred.id,
    client_data_json: bytesToB64url(response.clientDataJSON),
    authenticator_data: bytesToB64url(response.authenticatorData),
    signature: bytesToB64url(response.signature),
    room_id: challenge.roomId,
  };
}

function coloredPart(geo: THREE.BufferGeometry, hex: string): THREE.BufferGeometry {
  const nonIndexed = geo.index ? geo.toNonIndexed() : geo;
  nonIndexed.deleteAttribute("uv");
  if (!nonIndexed.attributes.normal) {
    nonIndexed.computeVertexNormals();
  }
  const c = new THREE.Color(hex);
  const count = nonIndexed.attributes.position.count;
  const colors = new Float32Array(count * 3);
  for (let i = 0; i < count; i += 1) {
    colors[i * 3] = c.r;
    colors[i * 3 + 1] = c.g;
    colors[i * 3 + 2] = c.b;
  }
  nonIndexed.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  return nonIndexed;
}

/**
 * Draw Call 1/4 (sealed): Merged static Sentinel Biometric Airlock shell.
 * Obsidian octagonal arrival deck, floating underside spire, heavy metallic bulkhead ring,
 * reinforced flanking buttresses, threshold framing rails, and palm/iris scanner plinth.
 */
function buildAirlockShellGeometry(): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [
    // Octagonal obsidian approach platform
    coloredPart(
      new THREE.CylinderGeometry(VAULT_PLATFORM_RADIUS, VAULT_PLATFORM_RADIUS + 0.4, 0.44, 8).translate(
        0,
        -0.22,
        1.2,
      ),
      "#111827",
    ),
    // Floating underside hull spire
    coloredPart(
      new THREE.ConeGeometry(VAULT_PLATFORM_RADIUS + 0.1, 5.6, 8, 1, true)
        .rotateX(Math.PI)
        .translate(0, -3.22, 1.2),
      "#1e293b",
    ),
    // Deck perimeter accent ring
    coloredPart(
      new THREE.RingGeometry(VAULT_PLATFORM_RADIUS - 0.32, VAULT_PLATFORM_RADIUS - 0.12, 32)
        .rotateX(-Math.PI / 2)
        .translate(0, 0.015, 1.2),
      "#334155",
    ),
    // Outer metallic vault airlock ring framing the blast doors
    coloredPart(
      new THREE.TorusGeometry(VAULT_AIRLOCK_RING_RADIUS, 0.34, 14, 48).translate(
        0,
        VAULT_BLAST_DOOR_HEIGHT * 0.56,
        -0.35,
      ),
      "#334155",
    ),
    // Inner chamfered obsidian bulkhead collar
    coloredPart(
      new THREE.TorusGeometry(VAULT_AIRLOCK_RING_RADIUS - 0.38, 0.14, 10, 48).translate(
        0,
        VAULT_BLAST_DOOR_HEIGHT * 0.56,
        -0.18,
      ),
      "#0f172a",
    ),
    // Left armored bulkhead buttress
    coloredPart(
      new THREE.BoxGeometry(1.1, 4.4, 1.4).translate(-3.1, 2.2, -0.35),
      "#1e293b",
    ),
    // Right armored bulkhead buttress
    coloredPart(
      new THREE.BoxGeometry(1.1, 4.4, 1.4).translate(3.1, 2.2, -0.35),
      "#1e293b",
    ),
    // Upper sentinel crown lintel
    coloredPart(
      new THREE.BoxGeometry(6.8, 0.65, 1.45).translate(0, 4.65, -0.35),
      "#1f2937",
    ),
    // Threshold security sill bar
    coloredPart(
      new THREE.BoxGeometry(5.6, 0.14, 0.9).translate(0, 0.07, -0.35),
      "#475569",
    ),
    // Forward biometric scanner plinth (visitor stands here to scan)
    coloredPart(
      new THREE.CylinderGeometry(0.46, 0.62, 1.15, 6).translate(0, 0.575, 2.45),
      "#1e293b",
    ),
    // Angled scanner console cap
    coloredPart(
      new THREE.BoxGeometry(0.74, 0.08, 0.58)
        .rotateX(0.32)
        .translate(0, 1.18, 2.48),
      "#334155",
    ),
  ];

  const merged = mergeGeometries(parts, false);
  for (const part of parts) {
    part.dispose();
  }
  if (!merged) {
    throw new Error("PrivacyVaults: failed to merge static airlock shell geometry");
  }
  merged.computeBoundingSphere();
  return merged;
}

interface OwnerVaultInteriorProps {
  readonly rooms: readonly StreamedVaultRoomDescriptor[];
  readonly activeRoomId: string | null;
  readonly animate: boolean;
  readonly onSelectRoom?: (room: StreamedVaultRoomDescriptor) => void;
}

/**
 * Owner-only interior chamber renderer (Draw Calls 5 & 6).
 * Mounted STRICTLY ONLY when `canEnterVault(state)` is true and decrypted rooms have streamed
 * from the backend API. Never mounted in visitor mode or while sealed.
 */
function OwnerVaultInterior({
  rooms,
  activeRoomId,
  animate,
  onSelectRoom,
}: OwnerVaultInteriorProps) {
  const chambersRef = useRef<THREE.InstancedMesh>(null);
  const holoNodesRef = useRef<THREE.InstancedMesh>(null);

  useLayoutEffect(() => {
    const chambers = chambersRef.current;
    if (chambers) {
      rooms.forEach((room, i) => {
        _pos.set(room.localPosition[0], room.localPosition[1] - 0.17, room.localPosition[2]);
        _scale.set(room.pedestalScale[0], room.pedestalScale[1], room.pedestalScale[2]);
        chambers.setMatrixAt(i, _mat.compose(_pos, _quat.identity(), _scale));

        _col.set(room.accentColor);
        if (room.roomId === activeRoomId) {
          _col.lerp(_cHighlight, 0.25);
        }
        chambers.setColorAt(i, _col);
      });
      chambers.instanceMatrix.needsUpdate = true;
      if (chambers.instanceColor) chambers.instanceColor.needsUpdate = true;
      chambers.computeBoundingSphere();
    }

    const holos = holoNodesRef.current;
    if (holos) {
      rooms.forEach((room, i) => {
        // Instance 2*i: central decrypted room plinth
        _pos.set(room.localPosition[0], 0.85, room.localPosition[2]);
        _scale.set(0.68, 1.4, 0.68);
        holos.setMatrixAt(i * 2, _mat.compose(_pos, _quat.identity(), _scale));
        _col.set(room.accentColor);
        holos.setColorAt(i * 2, _col);

        // Instance 2*i+1: floating decrypted chamber crystal/beacon
        _pos.set(room.localPosition[0], 2.25, room.localPosition[2]);
        _scale.set(0.55, 0.55, 0.55);
        holos.setMatrixAt(i * 2 + 1, _mat.compose(_pos, _quat.identity(), _scale));
        _col.set(room.beaconColor);
        if (room.roomId === activeRoomId) {
          _col.lerp(_cHighlight, 0.25);
        }
        holos.setColorAt(i * 2 + 1, _col);
      });
      holos.instanceMatrix.needsUpdate = true;
      if (holos.instanceColor) holos.instanceColor.needsUpdate = true;
      holos.computeBoundingSphere();
    }
  }, [rooms, activeRoomId]);

  useFrame(() => {
    if (!animate) return;
    const holos = holoNodesRef.current;
    if (!holos) return;
    const t = worldState.simTime;

    rooms.forEach((room, i) => {
      const wave = Math.sin(t * 1.45 + i * 1.9);
      _pos.set(room.localPosition[0], 2.25 + wave * 0.14, room.localPosition[2]);
      _euler.set(0.25, t * 0.7 + i * 1.2, 0.15);
      _quat.setFromEuler(_euler);
      const pulse = room.roomId === activeRoomId ? 0.66 + wave * 0.06 : 0.54 + wave * 0.04;
      _scale.set(pulse, pulse, pulse);
      holos.setMatrixAt(i * 2 + 1, _mat.compose(_pos, _quat, _scale));
    });
    holos.instanceMatrix.needsUpdate = true;
  });

  const handleChamberClick = (e: ThreeEvent<MouseEvent>) => {
    if (!onSelectRoom) return;
    e.stopPropagation();
    const idx = e.instanceId;
    if (typeof idx !== "number" || idx < 0 || idx >= rooms.length) return;
    onSelectRoom(rooms[idx]);
  };

  const handleHoloClick = (e: ThreeEvent<MouseEvent>) => {
    if (!onSelectRoom) return;
    e.stopPropagation();
    const idx = e.instanceId;
    if (typeof idx !== "number" || idx < 0) return;
    const roomIdx = Math.floor(idx / 2);
    if (roomIdx < 0 || roomIdx >= rooms.length) return;
    onSelectRoom(rooms[roomIdx]);
  };

  return (
    <group name="vault-owner-interior">
      {/* Draw Call 5: Instanced owner-only chamber platforms (Diary, Memory Cinema, Private Chrono-Mirror) */}
      <instancedMesh
        ref={chambersRef}
        key={`vault-chambers-${rooms.length}`}
        args={[undefined, undefined, rooms.length]}
        name="vault-interior-chambers"
        onClick={onSelectRoom ? handleChamberClick : undefined}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial roughness={0.42} metalness={0.34} />
      </instancedMesh>

      {/* Draw Call 6: Instanced decrypted room pedestals & floating chamber beacons */}
      <instancedMesh
        ref={holoNodesRef}
        key={`vault-holos-${rooms.length * 2}`}
        args={[undefined, undefined, rooms.length * 2]}
        name="vault-interior-holo-nodes"
        onClick={onSelectRoom ? handleHoloClick : undefined}
      >
        <octahedronGeometry args={[1, 0]} />
        <meshBasicMaterial toneMapped={false} />
      </instancedMesh>
    </group>
  );
}

export function PrivacyVaults({
  position = VAULT_ANCHOR,
  rotationY = VAULT_AIRLOCK_FACING_YAW,
  controlledState,
  client,
  getAssertion = requestBrowserWebAuthnAssertion,
  inactivityTimeoutMs,
  animate = true,
  now = () => Date.now(),
  onAirlockInteract,
  onSelectRoom,
  onBudgetReport,
  onStateChange,
}: PrivacyVaultsProps) {
  const [internalState, dispatch] = useReducer(
    vaultAirlockReducer,
    { nowMs: now(), inactivityTimeoutMs },
    (init) => createInitialVaultState(init),
  );

  const state = controlledState ?? internalState;
  const resolvedClient = useMemo(() => client ?? createVaultPrivacyClient(), [client]);

  const canEnter = canEnterVault(state);
  const visibleRooms = resolveVisibleVaultRooms(state);
  const interiorMounted = canEnter && visibleRooms.length > 0;
  const beaconVisual = resolveSentinelBeaconVisual(state.phase);
  const budget = useMemo(
    () => estimateVaultDrawCalls(interiorMounted, visibleRooms.length),
    [interiorMounted, visibleRooms.length],
  );

  const shellGeo = useMemo(() => buildAirlockShellGeometry(), []);
  useEffect(() => {
    return () => {
      shellGeo.dispose();
    };
  }, [shellGeo]);

  const doorsRef = useRef<THREE.InstancedMesh>(null);
  const scannerRef = useRef<THREE.Mesh>(null);
  const beaconsRef = useRef<THREE.InstancedMesh>(null);
  const doorProgressRef = useRef<number>(state.doorProgress);
  const stateRef = useRef<VaultAirlockState>(state);
  stateRef.current = state;

  // Keep imperative blast-door progress aligned when state resets or seals.
  useEffect(() => {
    if (!canEnter) {
      doorProgressRef.current = 0;
    } else if (state.doorProgress > doorProgressRef.current) {
      doorProgressRef.current = state.doorProgress;
    }
  }, [canEnter, state.doorProgress]);

  const handleUnlock = useCallback(async () => {
    if (controlledState) return;
    await performOwnerUnlockFlow({
      client: resolvedClient,
      getAssertion,
      dispatch,
      now,
      anchor: position,
    });
  }, [controlledState, resolvedClient, getAssertion, now, position]);

  const handleLock = useCallback(async () => {
    if (controlledState) return;
    await performOwnerLockFlow({
      client: resolvedClient,
      state: stateRef.current,
      dispatch,
      now,
    });
  }, [controlledState, resolvedClient, now]);

  const handleSelectRoomById = useCallback(
    (roomId: string | null) => {
      if (!controlledState) {
        dispatch({ type: "SELECT_ROOM", roomId, nowMs: now() });
      }
      if (roomId) {
        const found = resolveVisibleVaultRooms(stateRef.current).find((r) => r.roomId === roomId);
        if (found) onSelectRoom?.(found);
      }
    },
    [controlledState, now, onSelectRoom],
  );

  const handleRoomObjectSelect = useCallback(
    (room: StreamedVaultRoomDescriptor) => {
      handleSelectRoomById(room.roomId);
    },
    [handleSelectRoomById],
  );

  // Publish non-React snapshot + lifecycle callbacks.
  useEffect(() => {
    const activeRoom =
      visibleRooms.find((room) => room.roomId === state.activeRoomId) ?? null;
    const collisionCenter = toVaultWorldPosition([0, 0, -0.35], position);

    privacyVaultStore.triggerUnlock = handleUnlock;
    privacyVaultStore.triggerLock = handleLock;
    privacyVaultStore.selectRoom = handleSelectRoomById;
    privacyVaultStore.publish({
      state,
      anchor: position,
      canEnter,
      collisionActive: isAirlockCollisionActive(state),
      collisionCenter,
      collisionRadius: VAULT_AIRLOCK_COLLISION_RADIUS,
      visibleRooms,
      activeRoom,
      budget,
    });

    onBudgetReport?.(budget);
    onStateChange?.(state);
  }, [
    state,
    position,
    canEnter,
    visibleRooms,
    budget,
    handleUnlock,
    handleLock,
    handleSelectRoomById,
    onBudgetReport,
    onStateChange,
  ]);

  // Enforce auto-relock on inactivity / session expiry while unlocked.
  useEffect(() => {
    if (controlledState || state.phase !== "open") return;
    const timer = setInterval(() => {
      dispatch({ type: "TICK", nowMs: now() });
    }, 1000);
    return () => clearInterval(timer);
  }, [controlledState, state.phase, now]);

  // Initial matrix & color sync for blast-door leaves and sentinel beacons.
  useLayoutEffect(() => {
    const doors = doorsRef.current;
    if (doors) {
      const offsets = computeBlastDoorOffsets(doorProgressRef.current);
      const halfSpan = VAULT_BLAST_DOOR_HALF_WIDTH * 0.5;

      // Leaf 0 (Left)
      _pos.set(-halfSpan + offsets.leftOffsetX, VAULT_BLAST_DOOR_HEIGHT * 0.5, -0.35);
      _scale.set(VAULT_BLAST_DOOR_HALF_WIDTH, VAULT_BLAST_DOOR_HEIGHT, 0.36);
      doors.setMatrixAt(0, _mat.compose(_pos, _quat.identity(), _scale));

      // Leaf 1 (Right)
      _pos.set(halfSpan + offsets.rightOffsetX, VAULT_BLAST_DOOR_HEIGHT * 0.5, -0.35);
      _scale.set(VAULT_BLAST_DOOR_HALF_WIDTH, VAULT_BLAST_DOOR_HEIGHT, 0.36);
      doors.setMatrixAt(1, _mat.compose(_pos, _quat.identity(), _scale));

      _col.set(canEnter ? "#1e3a4c" : "#1f2937");
      doors.setColorAt(0, _col);
      doors.setColorAt(1, _col);
      doors.instanceMatrix.needsUpdate = true;
      if (doors.instanceColor) doors.instanceColor.needsUpdate = true;
      doors.computeBoundingSphere();
    }

    const beacons = beaconsRef.current;
    if (beacons) {
      const beaconPositions: readonly Vec3[] = [
        [0, 5.25, -0.2],
        [-2.75, 4.55, 0.25],
        [2.75, 4.55, 0.25],
      ];
      _cPrimary.set(beaconVisual.primaryColor);
      beaconPositions.forEach((bp, i) => {
        const s = i === 0 ? 0.38 : 0.22;
        _pos.set(bp[0], bp[1], bp[2]);
        _scale.set(s, s * 1.35, s);
        beacons.setMatrixAt(i, _mat.compose(_pos, _quat.identity(), _scale));
        beacons.setColorAt(i, _cPrimary);
      });
      beacons.instanceMatrix.needsUpdate = true;
      if (beacons.instanceColor) beacons.instanceColor.needsUpdate = true;
      beacons.computeBoundingSphere();
    }
  }, [canEnter, beaconVisual.primaryColor]);

  // Deterministic simTime animation for split blast doors, biometric scanner ring & sentinel beacons.
  useFrame((_rootState, delta) => {
    if (!animate) return;
    const t = worldState.simTime;
    const dt = Math.min(Math.max(delta, 0), 0.1);

    // Smoothly slide blast-door leaves open only while unlocked; firmly shut when sealed.
    const targetProgress = canEnter ? 1 : 0;
    const rate = canEnter ? 1.15 : 1.85;
    if (doorProgressRef.current !== targetProgress) {
      if (doorProgressRef.current < targetProgress) {
        doorProgressRef.current = Math.min(targetProgress, doorProgressRef.current + dt * rate);
      } else {
        doorProgressRef.current = Math.max(targetProgress, doorProgressRef.current - dt * rate);
      }
      const doors = doorsRef.current;
      if (doors) {
        const offsets = computeBlastDoorOffsets(doorProgressRef.current);
        const halfSpan = VAULT_BLAST_DOOR_HALF_WIDTH * 0.5;
        _scale.set(VAULT_BLAST_DOOR_HALF_WIDTH, VAULT_BLAST_DOOR_HEIGHT, 0.36);

        _pos.set(-halfSpan + offsets.leftOffsetX, VAULT_BLAST_DOOR_HEIGHT * 0.5, -0.35);
        doors.setMatrixAt(0, _mat.compose(_pos, _quat.identity(), _scale));

        _pos.set(halfSpan + offsets.rightOffsetX, VAULT_BLAST_DOOR_HEIGHT * 0.5, -0.35);
        doors.setMatrixAt(1, _mat.compose(_pos, _quat.identity(), _scale));
        doors.instanceMatrix.needsUpdate = true;
      }
    }

    // Rotate biometric palm/iris holographic scanner ring.
    const scanner = scannerRef.current;
    if (scanner) {
      scanner.rotation.z = t * (state.phase === "challenging" || state.phase === "unlocking" ? 2.4 : 0.45);
      const scalePulse = 1 + Math.sin(t * beaconVisual.pulseHz * Math.PI * 2) * 0.035;
      scanner.scale.set(scalePulse, scalePulse, 1);
    }

    // Pulse Sentinel crown & flanking lock beacons.
    const beacons = beaconsRef.current;
    if (beacons) {
      _cPrimary.set(beaconVisual.primaryColor);
      _cSecondary.set(beaconVisual.secondaryColor);
      const beaconPositions: readonly Vec3[] = [
        [0, 5.25, -0.2],
        [-2.75, 4.55, 0.25],
        [2.75, 4.55, 0.25],
      ];
      beaconPositions.forEach((bp, i) => {
        const blend = 0.5 + 0.5 * Math.sin(t * beaconVisual.pulseHz * Math.PI * 2 + i * 1.1);
        const s = (i === 0 ? 0.38 : 0.22) * (0.92 + blend * 0.16);
        _pos.set(bp[0], bp[1] + (blend - 0.5) * 0.08, bp[2]);
        _euler.set(0, t * (i === 0 ? 0.85 : -1.1) + i, 0);
        _quat.setFromEuler(_euler);
        _scale.set(s, s * 1.35, s);
        beacons.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
        _col.copy(_cSecondary).lerp(_cPrimary, blend);
        beacons.setColorAt(i, _col);
      });
      beacons.instanceMatrix.needsUpdate = true;
      if (beacons.instanceColor) beacons.instanceColor.needsUpdate = true;
    }
  });

  const handleDoorClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    onAirlockInteract?.(state);
  };

  return (
    <group
      name="privacy-vault-zone"
      position={[position[0], position[1], position[2]]}
      rotation={[0, rotationY, 0]}
    >
      {/* Draw Call 1: Merged obsidian Sentinel airlock shell, platform & scanner plinth */}
      <mesh geometry={shellGeo} name="vault-airlock-shell" onClick={handleDoorClick}>
        <meshStandardMaterial vertexColors roughness={0.68} metalness={0.32} />
      </mesh>

      {/* Draw Call 2: Instanced animated split blast-door leaves (shut in visitor mode) */}
      <instancedMesh
        ref={doorsRef}
        args={[undefined, undefined, 2]}
        name="vault-blast-doors"
        onClick={handleDoorClick}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial roughness={0.34} metalness={0.62} />
      </instancedMesh>

      {/* Draw Call 3: Holographic palm/iris biometric scanner ring */}
      <mesh
        ref={scannerRef}
        name="vault-biometric-scanner-ring"
        position={[0, 1.56, 2.48]}
        rotation={[-0.32, 0, 0]}
        onClick={handleDoorClick}
      >
        <torusGeometry args={[0.42, 0.045, 10, 32]} />
        <meshBasicMaterial color={beaconVisual.scannerColor} toneMapped={false} />
      </mesh>

      {/* Draw Call 4: Instanced Sentinel status crown & flanking security beacons */}
      <instancedMesh
        ref={beaconsRef}
        args={[undefined, undefined, 3]}
        name="vault-sentinel-beacon"
        onClick={handleDoorClick}
      >
        <octahedronGeometry args={[1, 0]} />
        <meshBasicMaterial toneMapped={false} />
      </instancedMesh>

      {/* Owner-only interior chambers: strictly unmounted when sealed / visitor mode (R16) */}
      {interiorMounted ? (
        <OwnerVaultInterior
          rooms={visibleRooms}
          activeRoomId={state.activeRoomId}
          animate={animate}
          onSelectRoom={handleRoomObjectSelect}
        />
      ) : null}
    </group>
  );
}

// ============================================================================
// Optional Compact HUD Prompt Helper (WCAG 2.1 AA, >= 44px/48px touch targets)
// ============================================================================

const PROMPT_STYLES: Readonly<Record<string, CSSProperties>> = {
  panel: {
    backgroundColor: PALETTE.surface,
    border: `1px solid ${PALETTE.borderStrong}`,
    borderRadius: "14px",
    color: PALETTE.textPrimary,
    padding: "16px",
    maxWidth: "360px",
    fontFamily: 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
  },
  header: {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    gap: "12px",
    marginBottom: "8px",
  },
  title: {
    margin: 0,
    fontSize: "1rem",
    fontWeight: 700,
    color: PALETTE.textPrimary,
  },
  status: {
    margin: "0 0 12px 0",
    fontSize: "0.875rem",
    lineHeight: 1.45,
    color: PALETTE.textSecondary,
  },
  error: {
    margin: "0 0 12px 0",
    fontSize: "0.875rem",
    lineHeight: 1.4,
    color: PALETTE.statusDanger,
  },
  actions: {
    display: "flex",
    flexWrap: "wrap",
    gap: "8px",
  },
  primaryButton: {
    minHeight: "48px",
    minWidth: "48px",
    padding: "10px 16px",
    borderRadius: "10px",
    border: `1px solid ${PALETTE.accentTeal}`,
    backgroundColor: PALETTE.accentTealStrong,
    color: PALETTE.textPrimary,
    fontSize: "0.9375rem",
    fontWeight: 600,
    cursor: "pointer",
  },
  secondaryButton: {
    minHeight: "44px",
    minWidth: "44px",
    padding: "8px 14px",
    borderRadius: "10px",
    border: `1px solid ${PALETTE.borderStrong}`,
    backgroundColor: PALETTE.surfaceElevated,
    color: PALETTE.textPrimary,
    fontSize: "0.875rem",
    fontWeight: 600,
    cursor: "pointer",
  },
  roomList: {
    listStyle: "none",
    margin: "12px 0 0 0",
    padding: 0,
    display: "flex",
    flexDirection: "column",
    gap: "8px",
  },
};

export interface VaultAirlockPromptProps {
  /** Optional explicit snapshot override (defaults to subscribing to `privacyVaultStore`). */
  readonly snapshot?: PrivacyVaultSnapshot | null;
  readonly onUnlock?: () => void;
  readonly onLock?: () => void;
  readonly onSelectRoom?: (roomId: string) => void;
}

/**
 * Compact WCAG 2.1 AA HUD prompt for the Sentinel Biometric Airlock.
 * Visitor mode displays only the sealed clearance badge and biometric scan action.
 * Streamed owner room buttons appear ONLY when `snapshot.canEnter` is true.
 */
export function VaultAirlockPrompt({
  snapshot: snapshotProp,
  onUnlock,
  onLock,
  onSelectRoom,
}: VaultAirlockPromptProps) {
  const storeSnapshot = useSyncExternalStore(
    privacyVaultStore.subscribe,
    privacyVaultStore.getSnapshot,
    privacyVaultStore.getSnapshot,
  );
  const snapshot = snapshotProp ?? storeSnapshot;
  if (!snapshot) return null;

  const { state, canEnter, visibleRooms } = snapshot;
  const beacon = resolveSentinelBeaconVisual(state.phase);
  const isBusy = state.phase === "challenging" || state.phase === "unlocking";
  const isLockedOut = state.phase === "locked_out";

  const handleUnlockClick = () => {
    if (onUnlock) {
      onUnlock();
      return;
    }
    void privacyVaultStore.triggerUnlock?.();
  };

  const handleLockClick = () => {
    if (onLock) {
      onLock();
      return;
    }
    void privacyVaultStore.triggerLock?.();
  };

  const handleSelectRoomClick = (roomId: string) => {
    if (onSelectRoom) {
      onSelectRoom(roomId);
      return;
    }
    privacyVaultStore.selectRoom?.(roomId);
  };

  return (
    <section
      aria-label="Sentinel Biometric Airlock"
      aria-live="polite"
      style={PROMPT_STYLES.panel}
    >
      <div style={PROMPT_STYLES.header}>
        <h2 style={PROMPT_STYLES.title}>Sentinel Biometric Airlock</h2>
      </div>

      <p style={PROMPT_STYLES.status}>
        {beacon.statusLabel} — {state.statusMessage}
      </p>

      {state.lastError ? (
        <p role="alert" style={PROMPT_STYLES.error}>
          {state.lastError}
        </p>
      ) : null}

      <div style={PROMPT_STYLES.actions}>
        {!canEnter ? (
          <button
            type="button"
            disabled={isBusy || isLockedOut}
            onClick={handleUnlockClick}
            style={PROMPT_STYLES.primaryButton}
          >
            {isBusy
              ? "Scanning Passkey..."
              : isLockedOut
                ? "Airlock Locked Out"
                : "Biometric Owner Scan"}
          </button>
        ) : (
          <button
            type="button"
            onClick={handleLockClick}
            style={PROMPT_STYLES.primaryButton}
          >
            Seal Vault Now
          </button>
        )}
      </div>

      {canEnter && visibleRooms.length > 0 ? (
        <ul aria-label="Decrypted Owner Vault Chambers" style={PROMPT_STYLES.roomList}>
          {visibleRooms.map((room) => (
            <li key={room.roomId}>
              <button
                type="button"
                onClick={() => handleSelectRoomClick(room.roomId)}
                style={PROMPT_STYLES.secondaryButton}
              >
                {room.title} ({room.itemCount})
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

export type { VaultAirlockAction };
