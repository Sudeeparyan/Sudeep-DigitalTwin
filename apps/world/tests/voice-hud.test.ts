import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { JarvisSpatialHud } from "../src/hud/JarvisSpatialHud";
import { analyzeFiles } from "../src/hud/theme/antiSlop";
import {
  createInitialVoiceState,
  createJarvisVoiceClient,
  describeSpatialZone,
  generateLocalVisemes,
  getTimelineEndMs,
  interpolateVisemeWeights,
  OWNER_CLONE_VOICE_BADGE,
  OWNER_SYNTHETIC_VOICE_BADGE,
  PUBLIC_RATE_LIMIT_PER_MIN,
  PUBLIC_SYNTHETIC_VOICE_BADGE,
  resolveVoicePolicy,
  sanitizePublicCaption,
  toVrmExpressionTarget,
  VISEME_NAMES,
  voiceHudReducer,
  ZERO_VISEME_WEIGHTS,
  type JarvisWsServerFrame,
  type WebSocketLike,
} from "../src/hud/voice/model";
import {
  createInitialExpressionState,
  stepExpressions,
} from "../src/world/protagonist/expressions";

const TEST_DIR = path.dirname(fileURLToPath(import.meta.url));
const HUD_DIR = path.resolve(TEST_DIR, "../src/hud");

describe("SDT-JRV-005 5-viseme interpolation & VRM 1.0 lip-sync integration", () => {
  it("produces strictly bounded [0..1] VRM lip-sync weights across aa, ee, ih, oh, ou and drives stepExpressions", () => {
    const timeline = generateLocalVisemes("Hello Jarvis, open the Repo Archipelago!");
    expect(timeline.length).toBeGreaterThan(8);
    expect(timeline[timeline.length - 1].viseme).toBe("sil");

    const endMs = getTimelineEndMs(timeline);
    expect(endMs).toBeGreaterThan(400);

    let prev = ZERO_VISEME_WEIGHTS;
    let exprState = createInitialExpressionState();
    const peakByViseme: Record<string, number> = { aa: 0, ee: 0, ih: 0, oh: 0, ou: 0 };

    for (let t = 0; t <= endMs + 250; t += 16) {
      const weights = interpolateVisemeWeights(timeline, t, prev, 0.016);
      for (const name of VISEME_NAMES) {
        expect(Number.isFinite(weights[name])).toBe(true);
        expect(weights[name]).toBeGreaterThanOrEqual(0);
        expect(weights[name]).toBeLessThanOrEqual(1);
        if (weights[name] > peakByViseme[name]) {
          peakByViseme[name] = weights[name];
        }
      }

      // Feed directly into VRM 1.0 protagonist expression crossfade controller
      const target = toVrmExpressionTarget(weights, "neutral");
      exprState = stepExpressions(exprState, target, 0.016);
      for (const name of VISEME_NAMES) {
        expect(exprState.values[name]).toBeGreaterThanOrEqual(0);
        expect(exprState.values[name]).toBeLessThanOrEqual(1);
      }
      prev = weights;
    }

    // Multiple distinct vowel visemes reached active amplitude during the sentence
    const activeCount = VISEME_NAMES.filter((k) => peakByViseme[k] > 0.25).length;
    expect(activeCount).toBeGreaterThanOrEqual(4);

    // Past timeline end with release decay, mouth settles cleanly near zero
    const settled = interpolateVisemeWeights(timeline, endMs + 1000, prev, 0.25);
    for (const name of VISEME_NAMES) {
      expect(settled[name]).toBeLessThan(0.05);
    }

    // Direct lookup past end without prev returns exact zero weights
    expect(interpolateVisemeWeights(timeline, endMs + 500)).toEqual(ZERO_VISEME_WEIGHTS);
  });
});

describe("SDT-JRV-005 Push-to-Talk state machine & Audio-Description (F-15)", () => {
  it("transitions cleanly through idle -> listening -> processing -> speaking -> idle and supports cancel", () => {
    let state = createInitialVoiceState({ open: true, callerScope: "visitor" });
    expect(state.pttState).toBe("idle");

    state = voiceHudReducer(state, { type: "PTT_START" });
    expect(state.pttState).toBe("listening");
    expect(state.liveCaption).toContain("Listening");

    state = voiceHudReducer(state, { type: "PTT_RELEASE" });
    expect(state.pttState).toBe("processing");

    // Receive streamed transcript, viseme, caption, and done frames
    const frames = generateLocalVisemes("Command Nexus ready.");
    state = voiceHudReducer(state, {
      type: "RECEIVE_WS_FRAME",
      frame: { type: "transcript", text: "Check Nexus", local_only: true },
      nowMs: 1000,
    });
    state = voiceHudReducer(state, {
      type: "RECEIVE_WS_FRAME",
      frame: { type: "viseme", seq: 0, start_ms: 0, end_ms: getTimelineEndMs(frames), frames },
      nowMs: 1010,
    });
    state = voiceHudReducer(state, {
      type: "RECEIVE_WS_FRAME",
      frame: { type: "caption", seq: 0, speaker: "Jarvis-Prime", text: "Command Nexus ready.", is_final: true },
      nowMs: 1020,
    });
    expect(state.pttState).toBe("speaking");
    expect(state.liveCaption).toBe("Command Nexus ready.");
    expect(state.captions.some((c) => c.text === "Command Nexus ready.")).toBe(true);

    // Step viseme clock past end -> speaking returns to idle with zeroed mouth
    const endMs = getTimelineEndMs(frames);
    for (let elapsed = 0; elapsed <= endMs + 240; elapsed += 100) {
      state = voiceHudReducer(state, { type: "STEP_VISEME_CLOCK", dtMs: 100 });
    }
    expect(state.pttState).toBe("idle");
    expect(state.currentVisemes).toEqual(ZERO_VISEME_WEIGHTS);

    // Cancel path from listening returns to idle immediately
    state = voiceHudReducer(state, { type: "PTT_START" });
    expect(state.pttState).toBe("listening");
    state = voiceHudReducer(state, { type: "PTT_CANCEL" });
    expect(state.pttState).toBe("idle");
  });

  it("toggles Audio-Description Mode (F-15) and narrates zones safely in visitor mode", () => {
    let state = createInitialVoiceState({ open: true, callerScope: "visitor", activeZone: "command-nexus" });
    expect(state.audioDescriptionEnabled).toBe(false);

    state = voiceHudReducer(state, { type: "TOGGLE_AUDIO_DESCRIPTION" });
    expect(state.audioDescriptionEnabled).toBe(true);
    expect(state.statusAnnouncement).toContain("F-15");

    const adText = describeSpatialZone("command-nexus", "visitor");
    expect(adText).toContain("Command Nexus");

    // Privacy Vault narration in visitor mode explicitly states sealed/locked status
    const vaultPub = describeSpatialZone("privacy-vault", "visitor");
    expect(vaultPub.toLowerCase()).toContain("sealed");
    expect(vaultPub.toLowerCase()).toContain("locked");

    // Receiving an audio_description frame populates captions & visemes
    state = voiceHudReducer(state, {
      type: "RECEIVE_WS_FRAME",
      frame: {
        type: "audio_description",
        feature: "F-15",
        zone: "command-nexus",
        text: adText,
        visemes: generateLocalVisemes(adText),
      },
      nowMs: 2000,
    });
    expect(state.pttState).toBe("speaking");
    expect(state.captions.some((c) => c.kind === "audio_description")).toBe(true);
    expect(state.visemeTimeline.length).toBeGreaterThan(0);

    // Toggle back off
    state = voiceHudReducer(state, { type: "TOGGLE_AUDIO_DESCRIPTION" });
    expect(state.audioDescriptionEnabled).toBe(false);
  });
});

describe("SDT-JRV-005 Visitor Q14 synthetic-only voice policy & offline/WS client", () => {
  it("enforces Q14 synthetic-only voice policy in visitor mode and scrubs private markers", () => {
    const visitorDefault = resolveVoicePolicy("visitor", false, "synthetic_preset", true);
    expect(visitorDefault.clonePermitted).toBe(false);
    expect(visitorDefault.effectiveProfile).toBe("synthetic_preset");
    expect(visitorDefault.badge).toBe(PUBLIC_SYNTHETIC_VOICE_BADGE);

    // Visitor attempting owner_clone is hard-denied even if ownerCloneOptIn=true
    const visitorCloneAttempt = resolveVoicePolicy("visitor", false, "owner_clone", true);
    expect(visitorCloneAttempt.clonePermitted).toBe(false);
    expect(visitorCloneAttempt.cloneDenied).toBe(true);
    expect(visitorCloneAttempt.effectiveProfile).toBe("synthetic_preset");
    expect(visitorCloneAttempt.badge).toBe(PUBLIC_SYNTHETIC_VOICE_BADGE);

    // Owner without opt-in stays on synthetic preset
    const ownerNoOptIn = resolveVoicePolicy("owner", true, "owner_clone", false);
    expect(ownerNoOptIn.clonePermitted).toBe(false);
    expect(ownerNoOptIn.cloneDenied).toBe(true);
    expect(ownerNoOptIn.badge).toBe(OWNER_SYNTHETIC_VOICE_BADGE);

    // Authenticated owner with explicit Q14 opt-in is permitted
    const ownerOptIn = resolveVoicePolicy("owner", true, "owner_clone", true);
    expect(ownerOptIn.clonePermitted).toBe(true);
    expect(ownerOptIn.cloneDenied).toBe(false);
    expect(ownerOptIn.effectiveProfile).toBe("owner_clone");
    expect(ownerOptIn.badge).toBe(OWNER_CLONE_VOICE_BADGE);

    // Downgrading owner -> visitor in reducer immediately locks clone
    let ownerState = createInitialVoiceState({
      open: true,
      callerScope: "owner",
      ownerAuthenticated: true,
      ownerCloneOptIn: true,
    });
    ownerState = voiceHudReducer(ownerState, { type: "REQUEST_VOICE_PROFILE", profile: "owner_clone" });
    expect(ownerState.voicePolicy.effectiveProfile).toBe("owner_clone");

    const downgraded = voiceHudReducer(ownerState, {
      type: "SET_CALLER_SCOPE",
      callerScope: "visitor",
      ownerAuthenticated: false,
    });
    expect(downgraded.voicePolicy.clonePermitted).toBe(false);
    expect(downgraded.voicePolicy.effectiveProfile).toBe("synthetic_preset");
    expect(downgraded.voicePolicy.badge).toBe(PUBLIC_SYNTHETIC_VOICE_BADGE);

    // Sanitizer strips private markers safely
    const leak = `Check ${["private", "vault"].join("_")}/notes.md and SDT-CANARY-0123456789abcdef`;
    const clean = sanitizePublicCaption(leak);
    expect(clean).not.toContain(["private", "vault"].join("_"));
    expect(clean).not.toContain("SDT-CANARY-0123456789abcdef");
  });

  it("streams offline fallback frames and enforces 10 req/min public rate limit + mock WS transport", () => {
    let now = 10_000;
    const received: JarvisWsServerFrame[] = [];
    const offlineClient = createJarvisVoiceClient({
      callerScope: "visitor",
      ownerAuthenticated: false,
      offlineFallback: true,
      clockMs: () => now,
    });
    offlineClient.connect((f) => received.push(f));
    expect(offlineClient.getMode()).toBe("offline_fallback");

    // 10 requests succeed in visitor offline mode
    for (let i = 0; i < PUBLIC_RATE_LIMIT_PER_MIN; i += 1) {
      offlineClient.sendUtterance(`Check draw calls ${i + 1}`, {
        zone: "command-nexus",
        voiceProfile: "owner_clone",
      });
    }
    expect(received.some((f) => f.type === "policy_denied")).toBe(true);
    expect(received.filter((f) => f.type === "done")).toHaveLength(PUBLIC_RATE_LIMIT_PER_MIN);

    // 11th request hits rate_limited frame
    offlineClient.sendUtterance("Request 11");
    const last = received[received.length - 1];
    expect(last.type).toBe("rate_limited");
    if (last.type === "rate_limited") {
      expect(last.remaining).toBe(0);
      expect(last.retry_after_s).toBeGreaterThan(0);
    }

    // Mock WebSocket transport check
    const sentPayloads: string[] = [];
    let mockSocket: WebSocketLike | null = null;
    const wsClient = createJarvisVoiceClient({
      wsUrl: "ws://127.0.0.1:8040/v1/jarvis/ws",
      callerScope: "visitor",
      wsFactory: () => {
        mockSocket = {
          readyState: 1,
          send: (d) => sentPayloads.push(String(d)),
          close: () => {},
          onopen: null,
          onmessage: null,
          onerror: null,
          onclose: null,
        };
        return mockSocket;
      },
    });
    const wsEvents: JarvisWsServerFrame[] = [];
    wsClient.connect((f) => wsEvents.push(f));
    mockSocket!.onopen?.({});
    expect(wsClient.getMode()).toBe("connected");

    wsClient.sendUtterance("Hello Nexus", { zone: "command-nexus", audioDescription: true });
    expect(sentPayloads).toHaveLength(1);
    expect(JSON.parse(sentPayloads[0])).toMatchObject({
      type: "utterance",
      text: "Hello Nexus",
      audio_description: true,
    });

    mockSocket!.onmessage?.({ data: JSON.stringify({ type: "token", seq: 0, delta: "Hi", text_so_far: "Hi" }) });
    expect(wsEvents).toHaveLength(1);
    expect(wsEvents[0].type).toBe("token");
    wsClient.disconnect();
  });
});

describe("SDT-JRV-005 JarvisSpatialHud rendering & UI quality gate", () => {
  it("renders accessible drawer, launcher, embedded variant, live captions, PTT, F-15 switch, visemes & visitor badge", () => {
    // Open drawer in visitor mode
    const openHtml = renderToStaticMarkup(
      createElement(JarvisSpatialHud, {
        open: true,
        callerScope: "visitor",
        ownerAuthenticated: false,
        initialAudioDescription: true,
      }),
    );
    expect(openHtml).toContain('role="dialog"');
    expect(openHtml).toContain('aria-live="polite"');
    expect(openHtml).toContain('data-testid="ptt-button"');
    expect(openHtml).toContain('data-testid="viseme-meter"');
    expect(openHtml).toContain('role="switch"');
    expect(openHtml).toContain('aria-checked="true"');
    expect(openHtml).toContain(PUBLIC_SYNTHETIC_VOICE_BADGE);
    expect(openHtml).toContain("Text Fallback Input");
    for (const v of VISEME_NAMES) {
      expect(openHtml).toContain(`data-viseme="${v}"`);
    }

    // Closed drawer shows launcher button and hides dialog
    const closedHtml = renderToStaticMarkup(
      createElement(JarvisSpatialHud, {
        open: false,
        showLauncher: true,
        callerScope: "visitor",
      }),
    );
    expect(closedHtml).not.toContain('role="dialog"');
    expect(closedHtml).toContain('data-testid="voice-launcher"');
    expect(closedHtml).toContain("Jarvis Voice");

    // Embedded variant renders region without modal dialog backdrop
    const embeddedHtml = renderToStaticMarkup(
      createElement(JarvisSpatialHud, {
        variant: "embedded",
        callerScope: "owner",
        ownerAuthenticated: true,
      }),
    );
    expect(embeddedHtml).toContain('role="region"');
    expect(embeddedHtml).toContain(OWNER_SYNTHETIC_VOICE_BADGE);
  });

  it("passes the SDT-UI-006 static anti-slop quality gate with 0 errors across all voice HUD files", () => {
    const inputs = [
      {
        file: "apps/world/src/hud/voice/model.ts",
        content: fs.readFileSync(path.join(HUD_DIR, "voice/model.ts"), "utf8"),
      },
      {
        file: "apps/world/src/hud/JarvisSpatialHud.tsx",
        content: fs.readFileSync(path.join(HUD_DIR, "JarvisSpatialHud.tsx"), "utf8"),
      },
      {
        file: "apps/world/src/hud/jarvis-spatial-hud.css",
        content: fs.readFileSync(path.join(HUD_DIR, "jarvis-spatial-hud.css"), "utf8"),
      },
    ];
    const report = analyzeFiles(inputs);
    expect(report.findings).toEqual([]);
    expect(report.passed).toBe(true);
    expect(report.errorCount).toBe(0);
  });
});
