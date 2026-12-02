import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { agentRecipeSchema } from "../../../packages/world-data/generated/ts/agent-recipe";
import {
  computeSlotInstanceColor,
  FACTORY_PART_ORDER,
  FACTORY_PARTS,
  getLevelTrim,
  hashAgentId32,
  LEVEL_TRIM_TIERS,
  MAX_DRAW_CALLS_PER_PART_SLOT,
  MAX_FACTORY_PARTS,
  MAX_TRIANGLES_PER_ROBOT,
  parseAgentRecipesYaml,
  planFactoryBatches,
  resolveAllRosterRecipes,
  resolveRobotRecipe,
  robotFactoryKitUrl,
  ROSTER_AGENT_ALIASES,
  ROSTER_RECIPE_DOCUMENT,
  ROSTER_RECIPES,
  SHARED_ATLAS_MATERIAL_NAME,
  TOTAL_ROBOT_COMBINATIONS,
} from "../src/world/agents/factory";

const APP_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const REPO_ROOT = join(APP_ROOT, "../..");

const EXPECTED_ROSTER_IDS = [
  "opus-01",
  "sonnet-unit",
  "gemini-scout",
  "jarvis-prime",
  "librarian-l5",
  "reel-scout",
  "studio-cam",
  "radar-owl",
  "career-scout",
  "founder-board",
  "repo-gardener",
  "sentinel",
  "chrono",
] as const;

const FIFTY_UNKNOWN_AGENT_IDS = Array.from(
  { length: 50 },
  (_, i) => `synth-scout-${String(i + 1).padStart(2, "0")}-sector-${String((i * 7 + 3) % 97).padStart(2, "0")}`,
);

describe("Robot Factory roster recipes & manifest parity (SDT-AVT-003, ADR-013)", () => {
  it("validates all 13 explicit roster recipes in agents.yaml against agentRecipeSchema", () => {
    const rawYaml = readFileSync(
      join(APP_ROOT, "src/world/agents/factory/agents.yaml"),
      "utf8",
    ).replace(/\r\n/g, "\n");

    const parsedDoc = parseAgentRecipesYaml(rawYaml);
    const crlfDoc = parseAgentRecipesYaml(rawYaml.replace(/\n/g, "\r\n"));
    expect(crlfDoc).toEqual(parsedDoc);

    const schemaResult = agentRecipeSchema.safeParse(parsedDoc);
    expect(
      schemaResult.success,
      schemaResult.success ? "ok" : JSON.stringify(schemaResult.error.issues),
    ).toBe(true);

    expect(ROSTER_RECIPE_DOCUMENT.schema).toBe("sdt.agent-recipe/1");
    expect(ROSTER_RECIPES).toHaveLength(13);
    expect(ROSTER_RECIPES.map((r) => r.agent)).toEqual([...EXPECTED_ROSTER_IDS]);

    // Every single roster recipe validates individually when wrapped in the schema envelope.
    for (const entry of ROSTER_RECIPES) {
      const single = agentRecipeSchema.safeParse({
        schema: "sdt.agent-recipe/1",
        recipes: [entry],
      });
      expect(single.success, `${entry.agent} failed schema validation`).toBe(true);
      expect(entry.source).toBe("roster");
    }

    // All 13 roster robots have distinct visual 5-tuples and R15 isHuman === false.
    const resolvedRoster = resolveAllRosterRecipes();
    expect(resolvedRoster).toHaveLength(13);
    const comboKeys = new Set(resolvedRoster.map((r) => r.comboKey));
    expect(comboKeys.size).toBe(13);
    for (const r of resolvedRoster) {
      expect(r.isHuman).toBe(false);
      expect(r.assembledTriangles).toBeLessThanOrEqual(MAX_TRIANGLES_PER_ROBOT);
    }
  });

  it("matches apps/world/public/models/robot-factory/manifest.json, kit GLB, and Agent Hub roster aliases", () => {
    const manifestRaw = readFileSync(
      join(APP_ROOT, "public/models/robot-factory/manifest.json"),
      "utf8",
    ).replace(/\r\n/g, "\n");
    const manifest = JSON.parse(manifestRaw) as {
      r15_non_human_verified: boolean;
      combinations: { total: number };
      shared_material: { name: string };
      parts: Array<{ id: string; triangles: number; non_human: boolean }>;
      roster_assemblies: Array<{
        id: string;
        agent_id: string;
        display_name: string;
        is_human: boolean;
        assembled_triangles: number;
        recipe: {
          chassis: string;
          head: string;
          locomotion: string;
          back: string;
          palette: string;
        };
      }>;
    };

    expect(manifest.r15_non_human_verified).toBe(true);
    expect(TOTAL_ROBOT_COMBINATIONS).toBe(manifest.combinations.total);
    expect(TOTAL_ROBOT_COMBINATIONS).toBe(6912);
    expect(SHARED_ATLAS_MATERIAL_NAME).toBe(manifest.shared_material.name);
    expect(manifest.parts).toHaveLength(MAX_FACTORY_PARTS);

    for (const part of manifest.parts) {
      const spec = FACTORY_PARTS[part.id as keyof typeof FACTORY_PARTS];
      expect(spec, `missing part ${part.id}`).toBeDefined();
      expect(spec.triangles).toBe(part.triangles);
      expect(spec.nonHuman).toBe(true);
      expect(part.non_human).toBe(true);
    }

    expect(manifest.roster_assemblies).toHaveLength(13);
    for (const assembly of manifest.roster_assemblies) {
      expect(assembly.is_human).toBe(false);
      const byRobotId = resolveRobotRecipe(assembly.id);
      const byAgentId = resolveRobotRecipe(assembly.agent_id);
      expect(byRobotId).toEqual(byAgentId);
      expect(byRobotId.recipe.source).toBe("roster");
      expect(byRobotId.recipe.robot).toBe(assembly.display_name);
      expect(byRobotId.recipe.chassis).toBe(assembly.recipe.chassis);
      expect(byRobotId.recipe.head).toBe(assembly.recipe.head);
      expect(byRobotId.recipe.locomotion).toBe(assembly.recipe.locomotion);
      expect(byRobotId.recipe.back).toBe(assembly.recipe.back);
      expect(byRobotId.recipe.palette).toBe(assembly.recipe.palette);
      expect(byRobotId.assembledTriangles).toBe(assembly.assembled_triangles);
    }

    // Verify Agent Hub roster IDs (tools/agent-hub/agents.json) all resolve to explicit roster robots.
    const hubAgentsRaw = readFileSync(
      join(REPO_ROOT, "tools/agent-hub/agents.json"),
      "utf8",
    ).replace(/\r\n/g, "\n");
    const hubAgents = JSON.parse(hubAgentsRaw) as {
      agents: Array<{ id: string; robot: string }>;
    };
    expect(hubAgents.agents).toHaveLength(13);
    for (const agent of hubAgents.agents) {
      const resolved = resolveRobotRecipe(agent.id);
      expect(resolved.recipe.source).toBe("roster");
      expect(resolved.recipe.robot).toBe(agent.robot);
      expect(resolved.isHuman).toBe(false);
    }
    expect(Object.keys(ROSTER_AGENT_ALIASES).sort()).toEqual([
      "claude",
      "gemini",
      "librarian",
      "sonnet",
    ]);

    // Verify combined robot-factory-kit.glb contains all 15 expected part meshes and 1 shared material.
    const glb = readFileSync(join(APP_ROOT, "public/models/robot-factory/robot-factory-kit.glb"));
    expect(glb.subarray(0, 4).toString("ascii")).toBe("glTF");
    const jsonLen = glb.readUInt32LE(12);
    const gltf = JSON.parse(glb.subarray(20, 20 + jsonLen).toString("utf8")) as {
      meshes: Array<{ name: string }>;
      materials: Array<{ name: string }>;
    };
    expect(gltf.meshes.map((m) => m.name)).toEqual([...FACTORY_PART_ORDER]);
    expect(gltf.materials).toHaveLength(1);
    expect(gltf.materials[0].name).toBe(SHARED_ATLAS_MATERIAL_NAME);
    expect(robotFactoryKitUrl("/")).toBe("/models/robot-factory/robot-factory-kit.glb");
  });
});

describe("Deterministic hash recipe generator for 50 unknown agents (AGENTS.md R15)", () => {
  it("produces 50 stable, schema-valid, distinct, non-human recipes with zero roster clashes", () => {
    const rosterComboKeys = new Set(resolveAllRosterRecipes().map((r) => r.comboKey));
    const run1 = FIFTY_UNKNOWN_AGENT_IDS.map((id) => resolveRobotRecipe(id));
    const run2 = FIFTY_UNKNOWN_AGENT_IDS.map((id) => resolveRobotRecipe(id));

    // Idempotent across repeated calls.
    expect(run1).toEqual(run2);

    // Full batch validates against agentRecipeSchema.
    const batchDocValidation = agentRecipeSchema.safeParse({
      schema: "sdt.agent-recipe/1",
      recipes: run1.map((r) => r.recipe),
    });
    expect(
      batchDocValidation.success,
      batchDocValidation.success ? "ok" : JSON.stringify(batchDocValidation.error.issues),
    ).toBe(true);

    const visualCombos = new Set<string>();
    const hashes = new Set<number>();

    for (const resolved of run1) {
      expect(resolved.recipe.source).toBe("hash");
      expect(resolved.isHuman).toBe(false);
      expect(resolved.parts.locomotion.nonHuman).toBe(true);
      expect(resolved.parts.chassis.nonHuman).toBe(true);
      expect(resolved.parts.head.nonHuman).toBe(true);
      expect(resolved.parts.back.nonHuman).toBe(true);
      expect(resolved.assembledTriangles).toBeLessThanOrEqual(MAX_TRIANGLES_PER_ROBOT);
      expect(rosterComboKeys.has(resolved.comboKey)).toBe(false);
      visualCombos.add(resolved.comboKey);
      hashes.add(resolved.hash);
    }

    expect(hashes.size).toBe(50);
    expect(visualCombos.size).toBe(50);

    // Deterministic FNV-1a + Murmur3 hashing across arbitrary strings.
    expect(hashAgentId32("alpha-scout")).toBe(hashAgentId32("alpha-scout"));
    expect(hashAgentId32("alpha-scout")).not.toBe(hashAgentId32("beta-scout"));
  });
});

describe("InstancedMesh batch planner & draw-call / triangle budgets (AGENTS.md R14)", () => {
  it("batches 50 unknown robots into <= 15 total draw calls (<= 0.30/robot, <= 1/slot) and <= 4,000 tris/robot", () => {
    const placements = FIFTY_UNKNOWN_AGENT_IDS.map((agentId, idx) => ({
      agentId,
      level: (idx % 5) + 1,
      position: [(idx % 10) * 2.4, 0, Math.floor(idx / 10) * 2.4] as const,
      rotationY: (idx % 8) * (Math.PI / 4),
    }));

    const plan = planFactoryBatches(placements);

    expect(plan.agentCount).toBe(50);
    expect(plan.withinBudget).toBe(true);
    expect(plan.allNonHuman).toBe(true);
    expect(plan.sharedMaterialName).toBe(SHARED_ATLAS_MATERIAL_NAME);
    expect(plan.totalDrawCalls).toBeLessThanOrEqual(MAX_FACTORY_PARTS);
    expect(plan.totalDrawCalls).toBeLessThanOrEqual(15);
    expect(plan.drawCallsPerRobot).toBeLessThanOrEqual(0.3);
    expect(plan.maxDrawCallsPerPartSlot).toBeLessThanOrEqual(MAX_DRAW_CALLS_PER_PART_SLOT);
    expect(plan.maxTrianglesPerRobot).toBeLessThanOrEqual(MAX_TRIANGLES_PER_ROBOT);

    // Every single one of the 50 robots contributes 4 modular part instances (200 total).
    const totalInstances = plan.batches.reduce((sum, b) => sum + b.instances.length, 0);
    expect(totalInstances).toBe(50 * 4);

    // Every unique part mesh appears in at most one InstancedMesh batch (1 draw call per slot).
    const partIds = plan.batches.map((b) => b.partId);
    expect(new Set(partIds).size).toBe(plan.batches.length);
    for (const batch of plan.batches) {
      expect(batch.drawCalls).toBe(1);
      expect(batch.sharedMaterial).toBe(SHARED_ATLAS_MATERIAL_NAME);
    }

    // Even 13 roster + 50 unknown = 63 robots stays strictly <= 15 draw calls.
    const combinedPlan = planFactoryBatches([
      ...EXPECTED_ROSTER_IDS,
      ...FIFTY_UNKNOWN_AGENT_IDS,
    ]);
    expect(combinedPlan.agentCount).toBe(63);
    expect(combinedPlan.totalDrawCalls).toBeLessThanOrEqual(15);
    expect(combinedPlan.withinBudget).toBe(true);
  });
});

describe("Level trim tiers L1..L5 (zero extra draw calls)", () => {
  it("produces deterministic L1..L5 trim descriptors with monotonically increasing accent & zero extra draw calls", () => {
    const expectedLabels = [
      "Matte Slate",
      "Telemetry Cyan Trim",
      "Gold Crown Halo",
      "Prismatic Beacon",
      "Quantum Orbit",
    ];

    const trims = LEVEL_TRIM_TIERS.map((tier, i) => {
      const byTier = getLevelTrim(tier);
      const byNumber = getLevelTrim(i + 1);
      expect(byTier).toEqual(byNumber);
      expect(byTier.label).toBe(expectedLabels[i]);
      expect(byTier.extraDrawCalls).toBe(0);
      return byTier;
    });

    for (let i = 1; i < trims.length; i++) {
      expect(trims[i].accentMultiplier).toBeGreaterThan(trims[i - 1].accentMultiplier);
      expect(trims[i].tintBlend).toBeGreaterThan(trims[i - 1].tintBlend);
      expect(trims[i].badgeScaleBoost).toBeGreaterThan(trims[i - 1].badgeScaleBoost);
    }

    // Upgrading an agent from L1 -> L5 modifies effective emissive & per-instance tint without extra draw calls.
    const l1 = resolveRobotRecipe("jarvis-prime", 1);
    const l5 = resolveRobotRecipe("jarvis-prime", 5);
    expect(l1.trim.tier).toBe("L1");
    expect(l5.trim.tier).toBe("L5");
    expect(l5.effectiveEmissiveIntensity).toBeGreaterThan(l1.effectiveEmissiveIntensity);
    expect(computeSlotInstanceColor(l1, "head")).not.toBe(computeSlotInstanceColor(l5, "head"));

    const planL1 = planFactoryBatches([{ agentId: "jarvis-prime", level: 1 }]);
    const planL5 = planFactoryBatches([{ agentId: "jarvis-prime", level: 5 }]);
    expect(planL5.totalDrawCalls).toBe(planL1.totalDrawCalls);
  });
});
