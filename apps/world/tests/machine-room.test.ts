import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { machineEventsSchema } from "../../../packages/world-data/generated/ts/machine-events";
import {
  buildCodeRealmEvents,
  buildDswLocalRagEvents,
  CODE_REALM_ALGORITHMS,
  CODE_REALM_MACHINE_PROFILE,
  computeVisualPulse,
  createPlayerForProfile,
  createPlayerState,
  cycleProfileSwitch,
  estimateMachineRoomDrawCalls,
  FLAGSHIP_MACHINE_PROFILES,
  getCaptionSnapshot,
  getCaptionTimeline,
  getCurrentEvent,
  getFlagshipMachine,
  mutateSwitches,
  pause,
  play,
  RAG_SWITCH_COMBINATIONS,
  reset,
  scrubToProgress,
  scrubToStep,
  setSpeed,
  stepBackward,
  stepForward,
  tick,
  togglePlay,
} from "../src/world/machines";

const REPO_ROOT = join(dirname(fileURLToPath(import.meta.url)), "../../..");

describe("sdt.machine-events/1 schema validation (ADR-012)", () => {
  it("validates DSW-Local-RAG default and all 8 switch combinations against machineEventsSchema", () => {
    expect(RAG_SWITCH_COMBINATIONS).toHaveLength(8);
    for (const combo of RAG_SWITCH_COMBINATIONS) {
      const payload = buildDswLocalRagEvents(combo, 42);
      const parsed = machineEventsSchema.safeParse(payload);
      expect(
        parsed.success,
        `combo=${JSON.stringify(combo)} errors=${
          parsed.success ? "none" : JSON.stringify(parsed.error.issues)
        }`,
      ).toBe(true);
      expect(payload.schema).toBe("sdt.machine-events/1");
      expect(payload.machine).toBe("dsw-local-rag");
      expect(payload.events.length).toBe(7);
    }
  });

  it("covers all 12 flagship repositories in packages/world-data/repos/repos.json", () => {
    const raw = readFileSync(join(REPO_ROOT, "packages/world-data/repos/repos.json"), "utf8").replace(
      /\r\n/g,
      "\n",
    );
    const repoDoc = JSON.parse(raw) as { repos: Array<{ name: string; flagship: boolean }> };
    const flagshipNames = repoDoc.repos
      .filter((r) => r.flagship)
      .map((r) => r.name)
      .sort();

    expect(flagshipNames).toHaveLength(12);
    expect(FLAGSHIP_MACHINE_PROFILES).toHaveLength(12);
    expect(FLAGSHIP_MACHINE_PROFILES.map((p) => p.repoName).sort()).toEqual(flagshipNames);

    for (const profile of FLAGSHIP_MACHINE_PROFILES) {
      const events = profile.simulate(profile.defaultSwitches, 7);
      const parsed = machineEventsSchema.safeParse(events);
      expect(
        parsed.success,
        `profile=${profile.repoName} errors=${
          parsed.success ? "none" : JSON.stringify(parsed.error.issues)
        }`,
      ).toBe(true);
      // Every event's part must correspond to a station defined in the profile.
      const stationIds = new Set(profile.stations.map((s) => s.id));
      for (const ev of events.events) {
        expect(stationIds.has(ev.part), `${profile.repoName}: unknown station ${ev.part}`).toBe(true);
      }
    }
  });

  it("validates all 4 DSA Code Realm algorithm replays (BFS, DFS, DP, Dijkstra)", () => {
    const algIds = CODE_REALM_ALGORITHMS.map((a) => a.id);
    expect(algIds).toEqual(["bfs", "dfs", "dp", "dijkstra"]);
    const stationIds = new Set(CODE_REALM_MACHINE_PROFILE.stations.map((s) => s.id));

    for (const alg of algIds) {
      const direct = buildCodeRealmEvents(alg, 150);
      const viaProfile = CODE_REALM_MACHINE_PROFILE.simulate({ algorithm: alg }, 150);
      expect(viaProfile).toEqual(direct);

      const parsed = machineEventsSchema.safeParse(direct);
      expect(
        parsed.success,
        `code-realm=${alg} errors=${parsed.success ? "none" : JSON.stringify(parsed.error.issues)}`,
      ).toBe(true);
      expect(direct.events.length).toBeGreaterThanOrEqual(5);
      for (const ev of direct.events) {
        expect(stationIds.has(ev.part), `code-realm ${alg}: unknown station ${ev.part}`).toBe(true);
      }
    }
  });
});

describe("DSW-Local-RAG 8 switch combinations determinism & captions", () => {
  it("produces 8 unique config hashes, retrieval traces, and caption sequences deterministically", () => {
    const hashes = new Set<string>();
    const traceSignatures = new Set<string>();
    const captionSignatures = new Set<string>();
    const finalVerdicts = new Set<string>();

    for (const combo of RAG_SWITCH_COMBINATIONS) {
      const run1 = buildDswLocalRagEvents(combo, 42);
      const run2 = buildDswLocalRagEvents(combo, 42);
      expect(run1).toEqual(run2);

      hashes.add(run1.config_hash);
      traceSignatures.add(run1.events.map((e) => e.trace).join("|"));
      captionSignatures.add(run1.events.map((e) => e.caption).join("|"));

      const finalEvent = run1.events[run1.events.length - 1];
      finalVerdicts.add(finalEvent.verdict ?? "");

      // Verify captions explicitly match each switch setting.
      const splitEvent = run1.events[1];
      const retrieveEvent = run1.events[3];
      const rerankEvent = run1.events[4];

      if (combo.chunkSize === "small") {
        expect(splitEvent.caption).toContain("256-word");
      } else {
        expect(splitEvent.caption).toContain("512-word");
      }

      if (combo.hybridSearch) {
        expect(retrieveEvent.caption.toLowerCase()).toContain("hybrid");
        expect(retrieveEvent.action).toBe("hybrid-rrf");
      } else {
        expect(retrieveEvent.caption.toLowerCase()).toContain("dense-only");
        expect(retrieveEvent.action).toBe("dense-cosine");
      }

      if (combo.rerank) {
        expect(rerankEvent.caption.toLowerCase()).toContain("reranker promotes");
        expect(rerankEvent.action).toBe("cross-encode-rerank");
      } else {
        expect(rerankEvent.caption.toLowerCase()).toContain("reranker off");
        expect(rerankEvent.action).toBe("skip-rerank");
      }

      expect(finalEvent.caption).toContain(combo.chunkSize);
      expect(finalEvent.caption).toContain(`hybrid ${combo.hybridSearch ? "on" : "off"}`);
      expect(finalEvent.caption).toContain(`rerank ${combo.rerank ? "on" : "off"}`);
    }

    expect(hashes.size).toBe(8);
    expect(traceSignatures.size).toBe(8);
    expect(captionSignatures.size).toBe(8);
    expect(finalVerdicts.size).toBe(8);
  });
});

describe("pure playback engine state transitions (AGENTS.md R13)", () => {
  it("handles play, pause, step, scrub, tick, and reset purely and deterministically", () => {
    const ragProfile = getFlagshipMachine("DSW-Local-RAG");
    const initial = createPlayerForProfile(ragProfile, { chunkSize: "small", rerank: true, hybridSearch: true }, { stepDurationMs: 1000 });
    const snapshotBefore = JSON.stringify(initial);

    expect(initial.status).toBe("idle");
    expect(initial.stepIndex).toBe(0);
    expect(getCurrentEvent(initial).part).toBe("library");

    const playing = play(initial);
    expect(playing.status).toBe("playing");
    expect(JSON.stringify(initial)).toBe(snapshotBefore); // immutability check

    // Advance 1.5 steps (1500 ms at 1x)
    const afterTick = tick(playing, 1500);
    expect(afterTick.stepIndex).toBe(1);
    expect(afterTick.stepProgress).toBeCloseTo(0.5, 5);
    expect(getCurrentEvent(afterTick).part).toBe("splitter");

    // Identical tick produces identical state
    expect(tick(playing, 1500)).toEqual(afterTick);

    // Pause stops tick progression
    const paused = pause(afterTick);
    expect(paused.status).toBe("paused");
    expect(tick(paused, 5000)).toEqual(paused);

    // Toggle play resumes
    expect(togglePlay(paused).status).toBe("playing");
    expect(togglePlay(playing).status).toBe("paused");

    // Step forward and backward
    const stepped = stepForward(paused);
    expect(stepped.stepIndex).toBe(2);
    expect(stepped.stepProgress).toBe(0);
    expect(stepBackward(stepped).stepIndex).toBe(1);

    // Scrub to explicit step and normalized progress
    const scrubbed = scrubToStep(stepped, 5, 0.25);
    expect(scrubbed.stepIndex).toBe(5);
    expect(scrubbed.stepProgress).toBe(0.25);
    expect(getCurrentEvent(scrubbed).part).toBe("model");

    const atEnd = scrubToProgress(scrubbed, 1);
    expect(atEnd.stepIndex).toBe(ragProfile.stations.length - 1);
    expect(atEnd.status).toBe("completed");

    // Speed adjustment and full tick to completion
    const fast = setSpeed(play(reset(atEnd)), 2);
    expect(fast.stepIndex).toBe(0);
    expect(fast.speed).toBe(2);
    const completed = tick(fast, 4000); // 4000ms * 2x = 8000ms > 7000ms total
    expect(completed.status).toBe("completed");
    expect(completed.stepIndex).toBe(6);

    // Reset returns to clean idle step 0
    const cleared = reset(completed);
    expect(cleared.status).toBe("idle");
    expect(cleared.stepIndex).toBe(0);
    expect(cleared.elapsedMs).toBe(0);
  });

  it("mutates switches deterministically and updates caption timeline & visual pulses", () => {
    const ragProfile = getFlagshipMachine("dsw-local-rag");
    const s0 = createPlayerForProfile(ragProfile, { chunkSize: "small", rerank: true, hybridSearch: true });
    const c0 = getCaptionSnapshot(s0);
    expect(c0.stepIndex).toBe(0);
    expect(c0.totalSteps).toBe(7);

    const s1 = mutateSwitches(s0, { chunkSize: "large", rerank: false, hybridSearch: false }, ragProfile.simulate);
    expect(s1.events.config_hash).not.toBe(s0.events.config_hash);
    expect(s1.stepIndex).toBe(0);

    const timeline = getCaptionTimeline(s1.events);
    expect(timeline).toHaveLength(7);
    expect(timeline[6].verdict).toBe("warn-noisy-context");

    // Cycle switch pedestal helper
    const cycled = cycleProfileSwitch(s1, ragProfile, "chunkSize");
    expect(cycled.switches.chunkSize).toBe("small");

    // Visual pulse at step 3 (retriever) lights retriever strongly and animates packet from embedder -> retriever
    const atRetriever = scrubToStep(s1, 3, 0.5);
    const pulse = computeVisualPulse(atRetriever, ragProfile.stations, ragProfile.edges);
    expect(pulse.activeStationId).toBe("retriever");
    expect(pulse.stationPulses.retriever).toBeGreaterThan(0.9);
    expect(pulse.stationPulses.answer).toBeLessThan(0.2);
    expect(pulse.packet.active).toBe(true);
    expect(pulse.packet.fromStationId).toBe("embedder");
    expect(pulse.packet.toStationId).toBe("retriever");
    expect(pulse.packet.t).toBe(0.5);
  });

  it("handles looping playback cleanly when loop=true", () => {
    const events = buildCodeRealmEvents("dijkstra", 150);
    const state = createPlayerState(events, { algorithm: "dijkstra" }, { autoPlay: true, loop: true, stepDurationMs: 1000 });
    const wrapped = tick(state, 6500); // 6 steps * 1000ms = 6000ms -> wraps to step 0 at 0.5
    expect(wrapped.status).toBe("playing");
    expect(wrapped.stepIndex).toBe(0);
    expect(wrapped.stepProgress).toBeCloseTo(0.5, 5);
  });
});

describe("instanced draw-call budget verification (AGENTS.md R14)", () => {
  it("keeps draw calls strictly <= 6 (and <= 8) across all 12 flagships, Code Realm, and large stress scenes", () => {
    for (const profile of [...FLAGSHIP_MACHINE_PROFILES, CODE_REALM_MACHINE_PROFILE]) {
      const report = estimateMachineRoomDrawCalls({
        stationCount: profile.stations.length,
        edgeCount: profile.edges.length,
        packetCount: Math.min(3, profile.edges.length),
        switchCount: profile.switches.length,
        includeCodeRealmPortal: true,
      });
      expect(report.withinBudget, `${profile.id} exceeded draw call cap`).toBe(true);
      expect(report.totalDrawCalls).toBeLessThanOrEqual(6);
      expect(report.totalDrawCalls).toBeLessThanOrEqual(8);
    }

    // Stress check: even 200 stations + 199 edges + 64 packets + 16 switches stays at 6 draw calls.
    const stress = estimateMachineRoomDrawCalls({
      stationCount: 200,
      edgeCount: 199,
      packetCount: 64,
      switchCount: 16,
      includeCodeRealmPortal: true,
    });
    expect(stress.totalDrawCalls).toBe(6);
    expect(stress.withinBudget).toBe(true);
    expect(stress.totalInstances).toBe(1 + 200 + 199 + 64 + 16 + 1);
  });
});
