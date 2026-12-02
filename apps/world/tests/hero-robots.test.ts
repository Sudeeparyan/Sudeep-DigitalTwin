import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  agentTelemetrySchema,
  type AgentTelemetry,
} from "../../../packages/world-data/generated/ts/agent-telemetry";
import {
  computeBeaconIntensity,
  createDefaultHeroTelemetry,
  getTelemetryVisual,
  HERO_CREW,
  HERO_CREW_DRAW_CALL_BUDGET,
  HERO_ROBOT_IDS,
  normalizeTelemetryState,
  resolveAgentDisplayState,
  resolveHeroCrewRuntimeStates,
  resolveHeroRobotUrl,
  ROBOT_ANIMATION_CLIPS,
  sanitizeTelemetryForPublic,
  TELEMETRY_STATES,
  TELEMETRY_VISUAL_MAP,
  validateAgentTelemetry,
  verifyHeroCrewBudget,
  type RawTelemetryEvent,
} from "../src/world/agents";

const APP_DIR = join(dirname(fileURLToPath(import.meta.url)), "..");
const REPO_ROOT = join(APP_DIR, "../..");

function readNormalizedText(absPath: string): string {
  return readFileSync(absPath, "utf8").replace(/\r\n/g, "\n");
}

function readGlbJsonChunk(absPath: string): {
  meshes: Array<{ name: string; primitives: unknown[] }>;
  materials: Array<{ name: string; emissiveTexture?: unknown }>;
  animations: Array<{ name: string }>;
} {
  const buf = readFileSync(absPath);
  expect(buf.subarray(0, 4).toString("ascii")).toBe("glTF");
  expect(buf.readUInt32LE(4)).toBe(2);
  expect(buf.readUInt32LE(8)).toBe(buf.length);
  const jsonLen = buf.readUInt32LE(12);
  return JSON.parse(buf.subarray(20, 20 + jsonLen).toString("utf8"));
}

interface ManifestRobot {
  id: string;
  agent_id: string;
  display_name: string;
  path: string;
  archetype: string;
  zone_station: string;
  locomotion: "hover" | "stride";
  entity_class: string;
  r15_robotic_only: boolean;
  triangles: number;
  materials: number;
  draw_calls: number;
  animations: string[];
}

interface RobotManifest {
  schema: string;
  budgets: {
    target_draw_calls_per_robot: number;
    max_triangles_per_robot: number;
  };
  summary: {
    robot_count: number;
  };
  robots: ManifestRobot[];
}

describe("telemetry state mapping (SDT-AVT-002, AGENTS.md R13)", () => {
  it("maps every telemetry state cleanly to a valid animation clip, emissive hex color, pulseHz, and generic public badge", () => {
    const validClips = new Set<string>(ROBOT_ANIMATION_CLIPS);
    const hexColorRe = /^#[0-9a-f]{6}$/i;

    for (const state of TELEMETRY_STATES) {
      const spec = getTelemetryVisual(state);
      expect(spec).toEqual(TELEMETRY_VISUAL_MAP[state]);
      expect(validClips.has(spec.clip)).toBe(true);
      expect(hexColorRe.test(spec.emissiveColor)).toBe(true);
      expect(spec.pulseHz).toBeGreaterThan(0);
      expect(spec.emissiveIntensityMax).toBeGreaterThan(spec.emissiveIntensityMin);
      expect(spec.publicBadge.trim().length).toBeGreaterThan(0);

      // Verify sinusoidal beacon pulse stays cleanly within [min, max] across time samples.
      for (const t of [0, 0.25, 0.5, 1.3, 4.7]) {
        const intensity = computeBeaconIntensity(spec, t);
        expect(intensity).toBeGreaterThanOrEqual(spec.emissiveIntensityMin - 1e-9);
        expect(intensity).toBeLessThanOrEqual(spec.emissiveIntensityMax + 1e-9);
      }
    }

    expect(getTelemetryVisual("working").clip).toBe("working");
    expect(getTelemetryVisual("review").clip).toBe("review");
    expect(getTelemetryVisual("reviewing").clip).toBe("review");
    expect(getTelemetryVisual("done").clip).toBe("done");
    expect(getTelemetryVisual("idle").clip).toBe("idle");
    expect(getTelemetryVisual("paused").clip).toBe("paused");
    expect(getTelemetryVisual("blocked").clip).toBe("paused");
    expect(getTelemetryVisual("error").clip).toBe("paused");

    // Aliases & unknown fallback
    expect(normalizeTelemetryState("in_progress")).toBe("working");
    expect(normalizeTelemetryState("waiting")).toBe("idle");
    expect(normalizeTelemetryState("unknown-state")).toBe("idle");
  });
});

describe("public vs. owner telemetry privacy boundary (AGENTS.md R16/R21)", () => {
  it("strips ALL private task titles, file paths, notes, prompt snippets, and vault tokens in public mode while preserving owner labels", () => {
    // Construct synthetic sensitive strings dynamically so static source remains privacy-scan clean.
    const fakeVaultPath = [["private", "vault"].join("_"), "notes", "career-offer.md"].join("/");
    const fakeLocalPath = ["C:", "Users", "demo", "Desktop", "secret.txt"].join("\\");
    const fakeApiKey = ["sk", "TestRedTeamKey9876543210ABC"].join("-");
    const fakeCanary = ["SDT", "CANARY", "0123456789abcdef"].join("-");
    const fakeEmail = ["owner", ["example", "org"].join(".")].join("@");
    const privateTaskTitle = `Draft counter-offer for ${fakeEmail} (${fakeVaultPath})`;
    const privateNote = `Check ${fakeLocalPath} with ${fakeApiKey}`;
    const privatePrompt = `Summarize confidential vault token ${fakeCanary}`;

    const rawEvents: RawTelemetryEvent[] = [
      {
        id: "jarvis-prime",
        robot: "Jarvis Prime",
        workforce: "operators",
        state: "working",
        task: privateTaskTitle,
        parent: null,
        fuel: { used: 1200, budget: 25000 },
        harness_version: 2,
        notes: privateNote,
        filePath: fakeLocalPath,
        promptSnippet: privatePrompt,
        vaultToken: fakeCanary,
        extraSecret: fakeApiKey,
      },
      {
        id: "claude",
        robot: "Opus-01",
        workforce: "builders",
        state: "review",
        task: "SDT-PRV-999: Rotate master vault passkey",
        parent: null,
        fuel: { used: 3400, budget: 50000 },
        harness_version: 4,
        note: privateNote,
      },
      {
        id: "custom-leak",
        robot: `RogueBot ${fakeVaultPath}`,
        workforce: "operators",
        state: "blocked",
        task: `Inspect ${fakeLocalPath}`,
        parent: null,
      },
    ];

    const sanitizedEvents = sanitizeTelemetryForPublic(rawEvents);
    expect(sanitizedEvents).toHaveLength(3);

    const serializedPublic = JSON.stringify(sanitizedEvents);
    for (const forbidden of [
      fakeVaultPath,
      fakeLocalPath,
      fakeApiKey,
      fakeCanary,
      fakeEmail,
      "counter-offer",
      "passkey",
      "SDT-PRV-999",
      "notes",
      "filePath",
      "promptSnippet",
      "vaultToken",
      "extraSecret",
    ]) {
      expect(serializedPublic).not.toContain(forbidden);
    }

    expect(sanitizedEvents[0].task).toBeNull();
    expect(sanitizedEvents[0].badge).toBe("Synthesizing");
    expect(sanitizedEvents[1].task).toBeNull();
    expect(sanitizedEvents[1].badge).toBe("In Review");
    expect(sanitizedEvents[2].task).toBeNull();
    expect(sanitizedEvents[2].badge).toBe("Awaiting Input");
    expect(sanitizedEvents[2].robot).toBe("Agent Unit");

    // Verify public vs. owner display state resolution
    const publicView = resolveAgentDisplayState(rawEvents[0], "public");
    expect(publicView.taskLabel).toBeNull();
    expect(publicView.badge).toBe("Synthesizing");
    expect(publicView.showTaskDetails).toBe(false);

    const visitorAliasView = resolveAgentDisplayState(rawEvents[0], "visitor");
    expect(visitorAliasView.taskLabel).toBeNull();
    expect(visitorAliasView.badge).toBe("Synthesizing");
    expect(visitorAliasView.visibilityMode).toBe("public");

    const ownerView = resolveAgentDisplayState(rawEvents[0], "owner");
    expect(ownerView.taskLabel).toBe(privateTaskTitle);
    expect(ownerView.badge).toBe(privateTaskTitle);
    expect(ownerView.showTaskDetails).toBe(true);
    expect(ownerView.visibilityMode).toBe("owner");

    // Verify full hero runtime join hides tasks in public mode and preserves them in owner mode
    const publicCrewStates = resolveHeroCrewRuntimeStates(rawEvents, "public");
    const ownerCrewStates = resolveHeroCrewRuntimeStates(rawEvents, "owner");

    const pubJarvis = publicCrewStates.find((s) => s.robot.id === "jarvis-prime")!;
    const ownJarvis = ownerCrewStates.find((s) => s.robot.id === "jarvis-prime")!;
    expect(pubJarvis.taskLabel).toBeNull();
    expect(pubJarvis.badge).toBe("Synthesizing");
    expect(pubJarvis.clip).toBe("working");
    expect(ownJarvis.taskLabel).toBe(privateTaskTitle);
    expect(ownJarvis.badge).toBe(privateTaskTitle);

    const pubOpus = publicCrewStates.find((s) => s.robot.id === "opus-01")!;
    const ownOpus = ownerCrewStates.find((s) => s.robot.id === "opus-01")!;
    expect(pubOpus.taskLabel).toBeNull();
    expect(pubOpus.badge).toBe("In Review");
    expect(pubOpus.clip).toBe("review");
    expect(ownOpus.taskLabel).toBe("SDT-PRV-999: Rotate master vault passkey");
  });

  it("sanitizes owner AgentTelemetry documents into schema-valid public documents with task=null", () => {
    const ownerDoc = createDefaultHeroTelemetry("owner");
    expect(ownerDoc.agents.some((a) => a.task !== null)).toBe(true);

    const publicDoc = sanitizeTelemetryForPublic(ownerDoc);
    expect(publicDoc.audience).toBe("public");
    expect(publicDoc.agents.every((a) => a.task === null)).toBe(true);

    const validation = validateAgentTelemetry(publicDoc);
    expect(validation.ok, validation.errors.join("; ")).toBe(true);

    // A public document with a non-null task must fail validation per agent-telemetry.schema.json.
    const brokenPublic: AgentTelemetry = {
      ...publicDoc,
      agents: publicDoc.agents.map((a, idx) => (idx === 0 ? { ...a, task: "Leaked private note" } : a)),
    };
    const rejected = validateAgentTelemetry(brokenPublic);
    expect(rejected.ok).toBe(false);
    expect(rejected.errors.some((e) => e.includes("task === null"))).toBe(true);
  });
});

describe("5-hero robot crew manifest alignment & R14/R15 budgets", () => {
  it("matches apps/world/public/models/robots/manifest.json 1:1 (1 draw call each, <= 5 total, R15 robotic-only)", () => {
    const manifestPath = join(APP_DIR, "public/models/robots/manifest.json");
    const manifest = JSON.parse(readNormalizedText(manifestPath)) as RobotManifest;

    expect(manifest.schema).toBe("sdt.hero-robots-manifest/1");
    expect(manifest.summary.robot_count).toBe(5);
    expect(HERO_CREW).toHaveLength(5);
    expect(HERO_ROBOT_IDS).toEqual([
      "jarvis-prime",
      "opus-01",
      "gemini-scout",
      "sonnet-unit",
      "librarian-l5",
    ]);

    const budget = verifyHeroCrewBudget(HERO_CREW);
    expect(budget.ok, budget.violations.join("; ")).toBe(true);
    expect(budget.robotCount).toBe(5);
    expect(budget.totalDrawCalls).toBe(5);
    expect(budget.totalDrawCalls).toBeLessThanOrEqual(HERO_CREW_DRAW_CALL_BUDGET);
    expect(budget.allRoboticOnly).toBe(true);

    for (const hero of HERO_CREW) {
      const m = manifest.robots.find((r) => r.id === hero.id);
      expect(m, `missing manifest entry for ${hero.id}`).toBeDefined();
      expect(hero.agentId).toBe(m!.agent_id);
      expect(hero.displayName).toBe(m!.display_name);
      expect(hero.modelPath).toBe(m!.path);
      expect(hero.archetype).toBe(m!.archetype);
      expect(hero.zoneStation).toBe(m!.zone_station);
      expect(hero.locomotion).toBe(m!.locomotion);
      expect(hero.entityClass).toBe(m!.entity_class);
      expect(hero.r15RoboticOnly).toBe(true);
      expect(m!.r15_robotic_only).toBe(true);
      expect(hero.isHuman).toBe(false);
      expect(hero.drawCalls).toBe(1);
      expect(m!.draw_calls).toBe(1);
      expect(hero.triangles).toBe(m!.triangles);
      expect([...hero.animations]).toEqual(m!.animations);
      expect(resolveHeroRobotUrl(hero.modelPath, "/")).toBe(`/${m!.path}`);

      // Verify the actual GLB binary on disk matches the single-draw-call + 5-clip contract.
      const glbJson = readGlbJsonChunk(join(APP_DIR, "public", m!.path));
      expect(glbJson.meshes).toHaveLength(1);
      expect(glbJson.meshes[0].primitives).toHaveLength(1);
      expect(glbJson.materials).toHaveLength(1);
      expect(glbJson.animations.map((a) => a.name)).toEqual([...ROBOT_ANIMATION_CLIPS]);
    }
  });
});

describe("sdt.agent-telemetry/1 contract validation & sub-agent isolation", () => {
  it("validates default hero fixtures and canonical example against agentTelemetrySchema", () => {
    const publicFixture = createDefaultHeroTelemetry("public");
    const ownerFixture = createDefaultHeroTelemetry("owner");

    expect(agentTelemetrySchema.safeParse(publicFixture).success).toBe(true);
    expect(agentTelemetrySchema.safeParse(ownerFixture).success).toBe(true);
    expect(validateAgentTelemetry(publicFixture).ok).toBe(true);
    expect(validateAgentTelemetry(ownerFixture).ok).toBe(true);

    const examplePath = join(REPO_ROOT, "packages/world-data/schema/examples/agent-telemetry.valid.json");
    const exampleDoc = JSON.parse(readNormalizedText(examplePath)) as AgentTelemetry;
    expect(agentTelemetrySchema.safeParse(exampleDoc).success).toBe(true);
    expect(validateAgentTelemetry(exampleDoc).ok).toBe(true);

    // Example has claude=working and sonnet3 (parent="claude", robot="Sonnet-Unit")=idle.
    // Sub-agents (parent !== null) must not overwrite the primary hero station state.
    const states = resolveHeroCrewRuntimeStates(exampleDoc, "public");
    expect(states).toHaveLength(5);
    expect(states.find((s) => s.robot.id === "opus-01")?.state).toBe("working");
    expect(states.find((s) => s.robot.id === "sonnet-unit")?.state).toBe("idle");
  });
});
