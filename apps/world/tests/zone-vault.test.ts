import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { vaultDoorSchema } from "../../../packages/world-data/generated/ts/vault-door";
import { analyzeSource } from "../src/hud/theme/antiSlop";
import { buildNexusPortalBeacons } from "../src/world/zones/nexus/model";
import {
  auditVaultPublicSurface,
  canEnterVault,
  computeBlastDoorOffsets,
  createInitialVaultState,
  createMockVaultPrivacyClient,
  createVaultPrivacyClient,
  estimateVaultDrawCalls,
  isAirlockCollisionActive,
  isWithinAirlockPromptRange,
  performOwnerLockFlow,
  performOwnerUnlockFlow,
  PUBLIC_VAULT_DOORS,
  resolveSentinelBeaconVisual,
  resolveVisibleVaultRooms,
  toVaultWorldPosition,
  VAULT_AIRLOCK_COLLISION_RADIUS,
  VAULT_ANCHOR,
  VAULT_API_ENDPOINTS,
  VAULT_BLAST_DOOR_MAX_OFFSET,
  VAULT_LOCKOUT_DURATION_MS,
  VAULT_MAX_FAILED_ATTEMPTS,
  VAULT_OPEN_MAX_DRAW_CALLS,
  VAULT_SEALED_MAX_DRAW_CALLS,
  VAULT_SESSION_HEADER,
  VAULT_ZONE_ID,
  VaultAirlockPrompt,
  vaultAirlockReducer,
  type PrivacyVaultSnapshot,
  type VaultAirlockAction,
  type VaultAirlockState,
} from "../src/world/zones/PrivacyVaults";

const APP_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");

function makeOwnerRoomPayloads() {
  return {
    "encrypted-diary": {
      kind: "encrypted-diary",
      title: "Encrypted Diary Vault",
      summary: "Decrypted daily reflection ledger (in-memory only)",
      items: ["entry-alpha", "entry-beta", "entry-gamma"],
    },
    "memory-cinema": {
      kind: "memory-cinema",
      title: "Memory Cinema Bay",
      summary: "Owner watch-note timeline and video recall shelf",
      items: ["watch-note-1", "watch-note-2"],
    },
    "private-chrono-mirror": {
      kind: "private-chrono-mirror",
      title: "Private Chrono-Mirror Alcove",
      summary: "Owner-only counterfactual decision simulation alcove",
      items: ["sim-branch-1"],
    },
  } as const;
}

function makeSnapshot(state: VaultAirlockState): PrivacyVaultSnapshot {
  const canEnter = canEnterVault(state);
  const visibleRooms = resolveVisibleVaultRooms(state);
  return {
    state,
    anchor: VAULT_ANCHOR,
    canEnter,
    collisionActive: isAirlockCollisionActive(state),
    collisionCenter: toVaultWorldPosition([0, 0, -0.35], VAULT_ANCHOR),
    collisionRadius: VAULT_AIRLOCK_COLLISION_RADIUS,
    visibleRooms,
    activeRoom: visibleRooms.find((r) => r.roomId === state.activeRoomId) ?? null,
    budget: estimateVaultDrawCalls(canEnter && visibleRooms.length > 0, visibleRooms.length),
  };
}

describe("Zone 6 Biometric Privacy Vaults anchor, schema & R13 pure isolation", () => {
  it("matches the Command Nexus West Z6 portal target and keeps model.ts free of Three/React", () => {
    const portals = buildNexusPortalBeacons();
    const z6Portal = portals.find((p) => p.zoneCode === "Z6");
    expect(z6Portal).toBeDefined();
    expect(VAULT_ZONE_ID).toBe("z6-privacy");
    expect(VAULT_ANCHOR).toEqual(z6Portal!.targetPosition);
    expect(VAULT_ANCHOR).toEqual([-44, 0, 0]);

    const modelSource = readFileSync(
      join(APP_ROOT, "src/world/zones/vault/model.ts"),
      "utf8",
    );
    expect(modelSource).not.toMatch(/from\s+["']three/);
    expect(modelSource).not.toMatch(/from\s+["']react/);
    expect(modelSource).not.toMatch(/from\s+["']@react-three/);
  });

  it("validates public door metadata strictly against sdt.vault-door/1 (R20)", () => {
    const parsed = vaultDoorSchema.safeParse(PUBLIC_VAULT_DOORS);
    expect(parsed.success).toBe(true);
    expect(PUBLIC_VAULT_DOORS.doors).toHaveLength(1);
    expect(PUBLIC_VAULT_DOORS.doors[0].type).toBe("biometric");
    expect(PUBLIC_VAULT_DOORS.doors[0].state).toBe("sealed");
    expect(PUBLIC_VAULT_DOORS.doors[0].rule.kind).toBe("owner-passkey");
  });

  it("detects proximity around the Sentinel airlock accurately", () => {
    expect(isWithinAirlockPromptRange([-42, 0, 1])).toBe(true);
    expect(isWithinAirlockPromptRange([0, 0, 12])).toBe(false);
  });
});

describe("Visitor mode fail-closed security invariants (AGENTS.md R16/R21)", () => {
  it("defaults to sealed visitor mode with zero private content in state or HUD render", () => {
    const state = createInitialVaultState({ nowMs: 1_000 });
    expect(state.phase).toBe("sealed");
    expect(state.callerMode).toBe("visitor");
    expect(state.ownerSessionValid).toBe(false);
    expect(state.session).toBeNull();
    expect(state.streamedRooms).toEqual([]);
    expect(canEnterVault(state, 1_000)).toBe(false);
    expect(resolveVisibleVaultRooms(state, 1_000)).toEqual([]);
    expect(isAirlockCollisionActive(state, 1_000)).toBe(true);

    const doorOffsets = computeBlastDoorOffsets(state.doorProgress);
    expect(doorOffsets.leftOffsetX).toBe(0);
    expect(doorOffsets.rightOffsetX).toBe(0);
    expect(doorOffsets.gapWidth).toBe(0);

    const beacon = resolveSentinelBeaconVisual(state.phase);
    expect(beacon.primaryColor).toBe("#ef4444");
    expect(beacon.statusLabel).toContain("SEALED");

    const audit = auditVaultPublicSurface(state);
    expect(audit.ok).toBe(true);
    expect(audit.violations).toEqual([]);

    const html = renderToStaticMarkup(
      createElement(VaultAirlockPrompt, { snapshot: makeSnapshot(state) }),
    );
    expect(html).toContain("Sentinel Biometric Airlock");
    expect(html).toContain("Biometric Owner Scan");
    expect(html).not.toContain("Encrypted Diary Vault");
    expect(html).not.toContain("Memory Cinema Bay");
    expect(html).not.toContain("Private Chrono-Mirror Alcove");
    expect(html).not.toContain("Seal Vault Now");
  });

  it("refuses to expose rooms even if someone tampers with phase without valid owner session", () => {
    const base = createInitialVaultState({ nowMs: 1_000 });
    const tampered: VaultAirlockState = {
      ...base,
      phase: "open",
      ownerSessionValid: false,
      callerMode: "visitor",
    };
    expect(canEnterVault(tampered, 1_000)).toBe(false);
    expect(resolveVisibleVaultRooms(tampered, 1_000)).toEqual([]);
    expect(isAirlockCollisionActive(tampered, 1_000)).toBe(true);

    // Attempting ROOMS_STREAMED while sealed must stay empty and fail closed.
    const afterRogueStream = vaultAirlockReducer(base, {
      type: "ROOMS_STREAMED",
      nowMs: 1_100,
      rooms: [
        {
          roomId: "encrypted-diary",
          kind: "encrypted-diary",
          title: "Injected",
          summary: "Should be ignored",
          accentColor: "#34d399",
          beaconColor: "#6ee7b7",
          localPosition: [-5, 0, -9],
          worldPosition: [-49, 0, -9],
          pedestalScale: [3, 0.3, 3],
          itemCount: 1,
          decryptedAtMs: 1_100,
          payloadKeys: [],
          payload: {},
        },
      ],
    });
    expect(afterRogueStream.phase).toBe("sealed");
    expect(afterRogueStream.streamedRooms).toEqual([]);
  });
});

describe("Invalid & forged WebAuthn assertion rejection", () => {
  it("fails closed on forged WebAuthn assertion, stays sealed, and fetches zero rooms", async () => {
    let nowMs = 10_000;
    const client = createMockVaultPrivacyClient({
      now: () => nowMs,
      roomPayloads: makeOwnerRoomPayloads(),
    });
    const fetchRoomSpy = vi.spyOn(client, "fetchRoom");

    let state = createInitialVaultState({ nowMs });
    const dispatch = (action: VaultAirlockAction) => {
      state = vaultAirlockReducer(state, action);
    };

    const result = await performOwnerUnlockFlow({
      client,
      now: () => nowMs,
      dispatch,
      getAssertion: async () => ({
        credential_id: "forged-attacker-key",
        client_data_json: "Zm9yZ2Vk",
        authenticator_data: "Zm9yZ2Vk",
        signature: "forged-bad-signature",
      }),
    });

    expect(result.unlocked).toBe(false);
    expect(result.rooms).toEqual([]);
    expect(fetchRoomSpy).not.toHaveBeenCalled();
    expect(state.phase).toBe("sealed");
    expect(state.ownerSessionValid).toBe(false);
    expect(state.session).toBeNull();
    expect(state.failedAttempts).toBe(1);
    expect(canEnterVault(state, nowMs)).toBe(false);
    expect(resolveVisibleVaultRooms(state, nowMs)).toEqual([]);
    expect(isAirlockCollisionActive(state, nowMs)).toBe(true);
    expect(computeBlastDoorOffsets(state.doorProgress).gapWidth).toBe(0);
  });

  it("locks out after 3 consecutive failed attempts and recovers only after cooldown expires", async () => {
    let nowMs = 20_000;
    const client = createMockVaultPrivacyClient({
      now: () => nowMs,
      roomPayloads: makeOwnerRoomPayloads(),
    });
    let state = createInitialVaultState({ nowMs });
    const dispatch = (action: VaultAirlockAction) => {
      state = vaultAirlockReducer(state, action);
    };

    for (let attempt = 1; attempt <= VAULT_MAX_FAILED_ATTEMPTS; attempt += 1) {
      await performOwnerUnlockFlow({
        client,
        now: () => nowMs,
        dispatch,
        getAssertion: async () => ({
          credential_id: "owner-passkey-1",
          client_data_json: "Y2xpZW50",
          authenticator_data: "YXV0aA",
          signature: "bad-sig",
        }),
      });
      nowMs += 1_000;
    }

    expect(state.phase).toBe("locked_out");
    expect(state.failedAttempts).toBe(VAULT_MAX_FAILED_ATTEMPTS);
    expect(canEnterVault(state, nowMs)).toBe(false);

    // Retry during cooldown remains locked_out.
    const blocked = vaultAirlockReducer(state, { type: "START_CHALLENGE", nowMs: nowMs + 1_000 });
    expect(blocked.phase).toBe("locked_out");

    // Advance past cooldown -> returns to sealed cleanly.
    const recovered = vaultAirlockReducer(state, {
      type: "TICK",
      nowMs: nowMs + VAULT_LOCKOUT_DURATION_MS + 100,
    });
    expect(recovered.phase).toBe("sealed");
    expect(recovered.failedAttempts).toBe(0);
  });

  it("handles transport failure into error phase and resets cleanly to sealed", () => {
    const initial = createInitialVaultState({ nowMs: 1_000 });
    const errored = vaultAirlockReducer(initial, {
      type: "TRANSPORT_ERROR",
      reason: "Gateway unreachable",
      nowMs: 1_100,
    });
    expect(errored.phase).toBe("error");
    expect(canEnterVault(errored, 1_100)).toBe(false);
    expect(resolveVisibleVaultRooms(errored, 1_100)).toEqual([]);

    const reset = vaultAirlockReducer(errored, { type: "RESET_ERROR", nowMs: 1_200 });
    expect(reset.phase).toBe("sealed");
    expect(reset.lastError).toBeNull();
  });
});

describe("Valid owner unlock, room streaming, blast-door motion & immediate purge on lock/timeout", () => {
  it("unlocks with valid WebAuthn passkey, streams 3 owner chambers, opens blast doors, and purges on lock()", async () => {
    let nowMs = 50_000;
    const client = createMockVaultPrivacyClient({
      now: () => nowMs,
      roomPayloads: makeOwnerRoomPayloads(),
      sessionTtlMs: 120_000,
    });

    const observedPhases: string[] = [];
    let state = createInitialVaultState({ nowMs, inactivityTimeoutMs: 60_000 });
    const dispatch = (action: VaultAirlockAction) => {
      state = vaultAirlockReducer(state, action);
      observedPhases.push(state.phase);
    };

    const result = await performOwnerUnlockFlow({
      client,
      now: () => nowMs,
      dispatch,
      getAssertion: async (challenge) => ({
        credential_id: "owner-passkey-1",
        client_data_json: `client:${challenge.challenge}`,
        authenticator_data: "auth-data-up-uv",
        signature: "valid-es256-signature",
      }),
    });

    expect(result.unlocked).toBe(true);
    expect(observedPhases).toEqual(["challenging", "challenging", "unlocking", "open"]);
    expect(state.phase).toBe("open");
    expect(state.callerMode).toBe("owner");
    expect(state.ownerSessionValid).toBe(true);
    expect(canEnterVault(state, nowMs)).toBe(true);

    const visibleRooms = resolveVisibleVaultRooms(state, nowMs);
    expect(visibleRooms).toHaveLength(3);
    expect(visibleRooms.map((r) => r.kind)).toEqual([
      "encrypted-diary",
      "memory-cinema",
      "private-chrono-mirror",
    ]);
    expect(visibleRooms.map((r) => r.title)).toEqual([
      "Encrypted Diary Vault",
      "Memory Cinema Bay",
      "Private Chrono-Mirror Alcove",
    ]);

    // Advance blast-door kinematics with TICK -> offset strictly > 0 and collision barrier drops.
    for (let step = 0; step < 10; step += 1) {
      nowMs += 100;
      state = vaultAirlockReducer(state, { type: "TICK", nowMs, dtSeconds: 0.1 });
    }
    expect(state.doorProgress).toBeGreaterThan(0.9);
    const openOffsets = computeBlastDoorOffsets(state.doorProgress);
    expect(openOffsets.rightOffsetX).toBeGreaterThan(0);
    expect(openOffsets.leftOffsetX).toBeLessThan(0);
    expect(openOffsets.gapWidth).toBeGreaterThan(VAULT_BLAST_DOOR_MAX_OFFSET * 1.8);
    expect(isAirlockCollisionActive(state, nowMs)).toBe(false);

    // Owner HUD renders streamed chambers and explicit Seal button.
    const openHtml = renderToStaticMarkup(
      createElement(VaultAirlockPrompt, { snapshot: makeSnapshot(state) }),
    );
    expect(openHtml).toContain("Seal Vault Now");
    expect(openHtml).toContain("Encrypted Diary Vault");
    expect(openHtml).toContain("Memory Cinema Bay");
    expect(openHtml).toContain("Private Chrono-Mirror Alcove");

    // Explicit lock immediately purges streamed rooms & session from memory and reseals.
    await performOwnerLockFlow({ client, state, dispatch, now: () => nowMs });
    expect(state.phase).toBe("sealed");
    expect(state.callerMode).toBe("visitor");
    expect(state.ownerSessionValid).toBe(false);
    expect(state.session).toBeNull();
    expect(state.streamedRooms).toEqual([]);
    expect(state.activeRoomId).toBeNull();
    expect(state.doorProgress).toBe(0);
    expect(canEnterVault(state, nowMs)).toBe(false);
    expect(resolveVisibleVaultRooms(state, nowMs)).toEqual([]);
    expect(isAirlockCollisionActive(state, nowMs)).toBe(true);
    expect(client.activeTokens.size).toBe(0);
  });

  it("auto-relocks and purges streamed rooms when inactivity timeout expires", async () => {
    let nowMs = 100_000;
    const client = createMockVaultPrivacyClient({
      now: () => nowMs,
      roomPayloads: makeOwnerRoomPayloads(),
      sessionTtlMs: 600_000,
    });
    let state = createInitialVaultState({ nowMs, inactivityTimeoutMs: 15_000 });
    const dispatch = (action: VaultAirlockAction) => {
      state = vaultAirlockReducer(state, action);
    };

    await performOwnerUnlockFlow({
      client,
      now: () => nowMs,
      dispatch,
      getAssertion: async () => ({
        credential_id: "owner-passkey-1",
        client_data_json: "client",
        authenticator_data: "auth",
        signature: "valid-es256-signature",
      }),
    });

    expect(resolveVisibleVaultRooms(state, nowMs)).toHaveLength(3);

    // Advance past 15s inactivity window -> TICK auto-relocks and scrubs memory.
    nowMs += 15_001;
    expect(canEnterVault(state, nowMs)).toBe(false);
    expect(resolveVisibleVaultRooms(state, nowMs)).toEqual([]);

    state = vaultAirlockReducer(state, { type: "TICK", nowMs });
    expect(state.phase).toBe("sealed");
    expect(state.streamedRooms).toEqual([]);
    expect(state.session).toBeNull();
    expect(state.doorProgress).toBe(0);
    expect(state.statusMessage).toContain("Auto-relocked");
  });
});

describe("HTTP client adapter matching services/jarvis-core/app/privacy/routes.py", () => {
  it("calls challenge, verify, rooms (with x-vault-session), and lock endpoints cleanly", async () => {
    const calls: Array<{ url: string; method: string; headers?: Record<string, string> }> = [];

    const mockFetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      const headers = (init?.headers ?? {}) as Record<string, string>;
      calls.push({ url, method, headers });

      if (url.endsWith(VAULT_API_ENDPOINTS.challenge)) {
        return new Response(
          JSON.stringify({
            challenge_id: "c-1",
            challenge: "nonce-b64url",
            rp_id: "localhost",
            timeout_ms: 60000,
            expires_at: 2_000_000_000,
            user_verification: "required",
            room_id: null,
            allow_credentials: [{ type: "public-key", id: "cred-1" }],
          }),
          { status: 200 },
        );
      }
      if (url.endsWith(VAULT_API_ENDPOINTS.verify)) {
        return new Response(
          JSON.stringify({
            unlocked: true,
            session_id: "s-1",
            session_token: "sdtvs.live-token",
            credential_id: "cred-1",
            rooms: ["encrypted-diary"],
            expires_at: 2_000_000_600,
            sign_count: 1,
          }),
          { status: 200 },
        );
      }
      if (url.endsWith("/v1/jarvis/privacy/rooms/encrypted-diary")) {
        return new Response(
          JSON.stringify({
            room_id: "encrypted-diary",
            vault_id: "sdt-owner-vault",
            unlocked_by: "cred-1",
            session_expires_at: 2_000_000_600,
            payload: { title: "Encrypted Diary Vault", items: ["note-1"] },
          }),
          { status: 200 },
        );
      }
      if (url.endsWith("/v1/jarvis/privacy/rooms/encrypted-diary/lock")) {
        return new Response(
          JSON.stringify({ room_id: "encrypted-diary", state: "sealed", locked: true }),
          { status: 200 },
        );
      }
      return new Response("not found", { status: 404 });
    }) as unknown as typeof fetch;

    const client = createVaultPrivacyClient({ baseUrl: "http://127.0.0.1:8140", fetchImpl: mockFetch });
    const challenge = await client.requestChallenge();
    expect(challenge.challenge).toBe("nonce-b64url");
    expect(challenge.allowCredentialIds).toEqual(["cred-1"]);

    const verified = await client.verifyAssertion({
      credential_id: "cred-1",
      client_data_json: "cdj",
      authenticator_data: "ad",
      signature: "sig",
    });
    expect(verified.session_token).toBe("sdtvs.live-token");

    const room = await client.fetchRoom("encrypted-diary", verified.session_token);
    expect(room.room_id).toBe("encrypted-diary");

    const locked = await client.lockRoom("encrypted-diary", verified.session_token);
    expect(locked.locked).toBe(true);

    expect(calls[0].url).toBe("http://127.0.0.1:8140/v1/jarvis/privacy/webauthn/challenge");
    expect(calls[1].url).toBe("http://127.0.0.1:8140/v1/jarvis/privacy/webauthn/verify");
    expect(calls[2].headers?.[VAULT_SESSION_HEADER]).toBe("sdtvs.live-token");
    expect(calls[3].headers?.[VAULT_SESSION_HEADER]).toBe("sdtvs.live-token");

    // Refuses to stream room without a session token.
    await expect(client.fetchRoom("encrypted-diary", "")).rejects.toThrow(/session token/i);
  });

  it("falls back gracefully to /v1/jarvis/privacy/webauthn/authenticate/options when /challenge returns 404", async () => {
    const urls: string[] = [];
    const mockFetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      urls.push(url);
      if (url.endsWith(VAULT_API_ENDPOINTS.challenge)) {
        return new Response("not found", { status: 404 });
      }
      if (url.endsWith(VAULT_API_ENDPOINTS.authenticateOptions)) {
        return new Response(
          JSON.stringify({
            challenge_id: "opt-1",
            challenge: "nonce-opt",
            rp_id: "localhost",
            timeout_ms: 60000,
          }),
          { status: 200 },
        );
      }
      return new Response("error", { status: 500 });
    }) as unknown as typeof fetch;

    const client = createVaultPrivacyClient({ fetchImpl: mockFetch });
    const chal = await client.requestChallenge();
    expect(chal.challenge).toBe("nonce-opt");
    expect(urls).toEqual([
      VAULT_API_ENDPOINTS.challenge,
      VAULT_API_ENDPOINTS.authenticateOptions,
    ]);
  });
});

describe("R14 draw-call budget & R16/UI quality static checks", () => {
  it("proves strictly <= 4 draw calls when sealed and <= 6 when open with streamed rooms", () => {
    const sealed = estimateVaultDrawCalls(false);
    expect(sealed.ok).toBe(true);
    expect(sealed.totalDrawCalls).toBe(4);
    expect(sealed.totalDrawCalls).toBeLessThanOrEqual(VAULT_SEALED_MAX_DRAW_CALLS);
    expect(sealed.interiorMounted).toBe(false);
    expect(sealed.items.every((item) => !item.ownerOnly)).toBe(true);

    const open = estimateVaultDrawCalls(true, 3);
    expect(open.ok).toBe(true);
    expect(open.totalDrawCalls).toBe(6);
    expect(open.totalDrawCalls).toBeLessThanOrEqual(VAULT_OPEN_MAX_DRAW_CALLS);
    expect(open.interiorMounted).toBe(true);
    expect(open.items.filter((item) => item.ownerOnly)).toHaveLength(2);
  });

  it("contains zero forbidden private-path tokens or UI anti-slop violations in vault sources", () => {
    const modelSrc = readFileSync(join(APP_ROOT, "src/world/zones/vault/model.ts"), "utf8");
    const tsxSrc = readFileSync(join(APP_ROOT, "src/world/zones/vault/PrivacyVaults.tsx"), "utf8");

    const forbidden = [
      ["private", "vault"].join("_"),
      ["private", "inputs"].join("_"),
      ["00", "inbox"].join("-"),
      ["SDT", "CANARY"].join("-"),
    ];
    for (const token of forbidden) {
      expect(modelSrc).not.toContain(token);
      expect(tsxSrc).not.toContain(token);
    }

    const slopFindings = analyzeSource(tsxSrc, "apps/world/src/world/zones/vault/PrivacyVaults.tsx");
    expect(slopFindings).toEqual([]);
  });
});
