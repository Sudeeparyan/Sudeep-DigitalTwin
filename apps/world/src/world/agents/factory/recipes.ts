// Pure TypeScript Robot Factory runtime: roster YAML validation, deterministic FNV-1a + Murmur3
// recipe hashing across 6,912 non-human combinations, L1..L5 level trims, and InstancedMesh batch
// planning (SDT-AVT-003, ADR-013, AGENTS.md R13, R14, R15, R20).
// Zero Three.js / React imports live here so domain logic stays 100% deterministic and testable.
import {
  agentRecipeSchema,
  type AgentRecipe,
} from "../../../../../../packages/world-data/generated/ts/agent-recipe";
import agentsYamlRaw from "./agents.yaml?raw";

export type AgentRecipeDocument = AgentRecipe;
export type AgentRecipeEntry = AgentRecipe["recipes"][number];

export type ChassisKind = AgentRecipeEntry["chassis"];
export type HeadKind = AgentRecipeEntry["head"];
export type LocomotionKind = AgentRecipeEntry["locomotion"];
export type BackKind = AgentRecipeEntry["back"];
export type PaletteKind = AgentRecipeEntry["palette"];
export type AgentStatus = "working" | "reviewing" | "done" | "idle" | "paused";
export type SlotKind = "locomotion" | "chassis" | "head" | "back";
export type PartCategory = "chassis" | "head" | "locomotion" | "accessory";
export type LevelTrimTier = "L1" | "L2" | "L3" | "L4" | "L5";
export type Vec3 = readonly [number, number, number];

export type FactoryPartId =
  | "chassis-orb"
  | "chassis-hex"
  | "chassis-monolith"
  | "chassis-biped"
  | "head-visor"
  | "head-lens"
  | "head-radar"
  | "head-crown"
  | "loco-hover"
  | "loco-treads"
  | "loco-biped"
  | "acc-antenna"
  | "acc-wings"
  | "acc-camera"
  | "acc-shield";

export const ROBOT_FACTORY_KIT_PATH = "models/robot-factory/robot-factory-kit.glb" as const;
export const SHARED_ATLAS_MATERIAL_NAME = "robot-factory-pbr-atlas" as const;
export const MAX_TRIANGLES_PER_ROBOT = 4000 as const;
export const MAX_DRAW_CALLS_PER_PART_SLOT = 1 as const;
export const MAX_FACTORY_PARTS = 15 as const;

export const CHASSIS_OPTIONS: readonly ChassisKind[] = [
  "android",
  "mech",
  "drone",
  "biped",
  "hover-sphere",
  "crawler",
] as const;

export const HEAD_OPTIONS: readonly HeadKind[] = [
  "visor",
  "lens",
  "dish",
  "face-screen",
  "antenna-crown",
  "camera",
] as const;

export const LOCOMOTION_OPTIONS: readonly LocomotionKind[] = [
  "stride",
  "hover",
  "wheels",
  "six-legs",
] as const;

export const BACK_OPTIONS: readonly BackKind[] = [
  "satchel",
  "thrusters",
  "antenna-mast",
  "tool-arm",
] as const;

export const PALETTE_OPTIONS: readonly PaletteKind[] = [
  "cyan",
  "gold",
  "blue",
  "emerald",
  "amber",
  "teal",
  "magenta",
  "white-gold",
  "leaf",
  "crimson",
  "coral",
  "violet",
] as const;

export const TOTAL_ROBOT_COMBINATIONS =
  CHASSIS_OPTIONS.length *
  HEAD_OPTIONS.length *
  LOCOMOTION_OPTIONS.length *
  BACK_OPTIONS.length *
  PALETTE_OPTIONS.length; // 6 * 6 * 4 * 4 * 12 = 6,912

export const FACTORY_PART_ORDER: readonly FactoryPartId[] = [
  "chassis-orb",
  "chassis-hex",
  "chassis-monolith",
  "chassis-biped",
  "head-visor",
  "head-lens",
  "head-radar",
  "head-crown",
  "loco-hover",
  "loco-treads",
  "loco-biped",
  "acc-antenna",
  "acc-wings",
  "acc-camera",
  "acc-shield",
] as const;

export interface FactoryPartSpec {
  readonly id: FactoryPartId;
  readonly meshName: FactoryPartId;
  readonly category: PartCategory;
  readonly triangles: number;
  readonly vertices: number;
  readonly materials: 1;
  readonly drawCalls: 1;
  readonly nonHuman: true;
  readonly sockets: {
    readonly chassis?: Vec3;
    readonly head?: Vec3;
    readonly back?: Vec3;
    readonly trim?: Vec3;
    readonly mount?: Vec3;
  };
}

/** Exact modular part geometry metadata from apps/world/public/models/robot-factory/manifest.json. */
export const FACTORY_PARTS: Readonly<Record<FactoryPartId, FactoryPartSpec>> = {
  "chassis-orb": {
    id: "chassis-orb",
    meshName: "chassis-orb",
    category: "chassis",
    triangles: 412,
    vertices: 816,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { head: [0, 0.66, 0], back: [0, 0.36, -0.28], trim: [0, 0.34, 0.29] },
  },
  "chassis-hex": {
    id: "chassis-hex",
    meshName: "chassis-hex",
    category: "chassis",
    triangles: 200,
    vertices: 384,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { head: [0, 0.48, 0], back: [0, 0.26, -0.36], trim: [0, 0.22, 0.4] },
  },
  "chassis-monolith": {
    id: "chassis-monolith",
    meshName: "chassis-monolith",
    category: "chassis",
    triangles: 232,
    vertices: 432,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { head: [0, 0.78, 0], back: [0, 0.48, -0.22], trim: [0, 0.44, 0.24] },
  },
  "chassis-biped": {
    id: "chassis-biped",
    meshName: "chassis-biped",
    category: "chassis",
    triangles: 180,
    vertices: 336,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { head: [0, 0.68, 0.02], back: [0, 0.42, -0.18], trim: [0, 0.44, 0.19] },
  },
  "head-visor": {
    id: "head-visor",
    meshName: "head-visor",
    category: "head",
    triangles: 88,
    vertices: 168,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { mount: [0, 0, 0] },
  },
  "head-lens": {
    id: "head-lens",
    meshName: "head-lens",
    category: "head",
    triangles: 160,
    vertices: 276,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { mount: [0, 0, 0] },
  },
  "head-radar": {
    id: "head-radar",
    meshName: "head-radar",
    category: "head",
    triangles: 160,
    vertices: 288,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { mount: [0, 0, 0] },
  },
  "head-crown": {
    id: "head-crown",
    meshName: "head-crown",
    category: "head",
    triangles: 238,
    vertices: 460,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { mount: [0, 0, 0] },
  },
  "loco-hover": {
    id: "loco-hover",
    meshName: "loco-hover",
    category: "locomotion",
    triangles: 344,
    vertices: 672,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { chassis: [0, 0.48, 0] },
  },
  "loco-treads": {
    id: "loco-treads",
    meshName: "loco-treads",
    category: "locomotion",
    triangles: 272,
    vertices: 504,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { chassis: [0, 0.42, 0] },
  },
  "loco-biped": {
    id: "loco-biped",
    meshName: "loco-biped",
    category: "locomotion",
    triangles: 164,
    vertices: 312,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { chassis: [0, 0.62, 0] },
  },
  "acc-antenna": {
    id: "acc-antenna",
    meshName: "acc-antenna",
    category: "accessory",
    triangles: 98,
    vertices: 192,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { mount: [0, 0, 0] },
  },
  "acc-wings": {
    id: "acc-wings",
    meshName: "acc-wings",
    category: "accessory",
    triangles: 140,
    vertices: 264,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { mount: [0, 0, 0] },
  },
  "acc-camera": {
    id: "acc-camera",
    meshName: "acc-camera",
    category: "accessory",
    triangles: 124,
    vertices: 240,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { mount: [0, 0, 0] },
  },
  "acc-shield": {
    id: "acc-shield",
    meshName: "acc-shield",
    category: "accessory",
    triangles: 128,
    vertices: 252,
    materials: 1,
    drawCalls: 1,
    nonHuman: true,
    sockets: { mount: [0, 0, 0] },
  },
};

export interface SlotMapping {
  readonly partId: FactoryPartId;
  readonly scale: Vec3;
  readonly hoverClearanceM?: number;
}

/** Schema enum -> modular mesh & scale mapping from manifest.json. */
export const SCHEMA_SLOTS = {
  chassis: {
    android: { partId: "chassis-monolith", scale: [0.84, 1.0, 0.86] },
    mech: { partId: "chassis-monolith", scale: [1.14, 1.08, 1.12] },
    drone: { partId: "chassis-orb", scale: [0.96, 0.86, 0.96] },
    biped: { partId: "chassis-biped", scale: [1.0, 1.0, 1.0] },
    "hover-sphere": { partId: "chassis-orb", scale: [1.04, 1.04, 1.04] },
    crawler: { partId: "chassis-hex", scale: [1.06, 1.0, 1.06] },
  } as Readonly<Record<ChassisKind, SlotMapping>>,
  head: {
    visor: { partId: "head-visor", scale: [1.0, 1.0, 1.0] },
    lens: { partId: "head-lens", scale: [1.0, 1.0, 1.0] },
    dish: { partId: "head-radar", scale: [1.0, 1.0, 1.0] },
    "face-screen": { partId: "head-visor", scale: [0.94, 1.14, 0.94] },
    "antenna-crown": { partId: "head-crown", scale: [1.0, 1.0, 1.0] },
    camera: { partId: "head-lens", scale: [1.08, 0.96, 1.18] },
  } as Readonly<Record<HeadKind, SlotMapping>>,
  locomotion: {
    stride: { partId: "loco-biped", scale: [1.0, 1.0, 1.0], hoverClearanceM: 0.0 },
    hover: { partId: "loco-hover", scale: [1.0, 1.0, 1.0], hoverClearanceM: 0.12 },
    wheels: { partId: "loco-treads", scale: [1.0, 1.0, 1.0], hoverClearanceM: 0.0 },
    "six-legs": { partId: "loco-treads", scale: [1.14, 0.92, 1.08], hoverClearanceM: 0.0 },
  } as Readonly<Record<LocomotionKind, SlotMapping>>,
  back: {
    satchel: { partId: "acc-camera", scale: [0.94, 0.96, 0.94] },
    thrusters: { partId: "acc-wings", scale: [1.0, 1.0, 1.0] },
    "antenna-mast": { partId: "acc-antenna", scale: [1.0, 1.0, 1.0] },
    "tool-arm": { partId: "acc-shield", scale: [1.0, 1.0, 1.0] },
  } as Readonly<Record<BackKind, SlotMapping>>,
} as const;

export interface PaletteSpec {
  readonly primary: string;
  readonly secondary: string;
  readonly accent: string;
  readonly emissiveIntensity: number;
}

export const PALETTE_SPECS: Readonly<Record<PaletteKind, PaletteSpec>> = {
  cyan: { primary: "#0F172A", secondary: "#1E293B", accent: "#00E5FF", emissiveIntensity: 2.1 },
  gold: { primary: "#2A2D34", secondary: "#434956", accent: "#F59E0B", emissiveIntensity: 1.85 },
  blue: { primary: "#F1F5F9", secondary: "#1E293B", accent: "#3B82F6", emissiveIntensity: 2.0 },
  emerald: { primary: "#CBD5E1", secondary: "#334155", accent: "#10B981", emissiveIntensity: 1.9 },
  amber: { primary: "#27272A", secondary: "#52525B", accent: "#F97316", emissiveIntensity: 1.8 },
  teal: { primary: "#1E293B", secondary: "#334155", accent: "#14B8A6", emissiveIntensity: 1.85 },
  magenta: { primary: "#18181B", secondary: "#3F3F46", accent: "#EC4899", emissiveIntensity: 1.95 },
  "white-gold": { primary: "#F8FAFC", secondary: "#C8A24A", accent: "#FEF08A", emissiveIntensity: 1.65 },
  leaf: { primary: "#1F2D24", secondary: "#374151", accent: "#22C55E", emissiveIntensity: 1.85 },
  crimson: { primary: "#111114", secondary: "#27272A", accent: "#EF4444", emissiveIntensity: 2.2 },
  coral: { primary: "#1F2937", secondary: "#4B5563", accent: "#FB7185", emissiveIntensity: 1.8 },
  violet: { primary: "#1E1B2E", secondary: "#312E81", accent: "#A855F7", emissiveIntensity: 2.05 },
};

/** Status colour language from docs/plans/02 §2 and 13 §3.2. */
export const AGENT_STATUS_COLORS: Readonly<Record<AgentStatus, string>> = {
  working: "#00E5FF",
  reviewing: "#F59E0B",
  done: "#10B981",
  idle: "#A855F7",
  paused: "#F97316",
};

/** Alias map from tools/agent-hub/agents.json agent IDs to canonical agents.yaml robot IDs. */
export const ROSTER_AGENT_ALIASES: Readonly<Record<string, string>> = {
  claude: "opus-01",
  sonnet: "sonnet-unit",
  gemini: "gemini-scout",
  librarian: "librarian-l5",
};

export interface LevelTrimDescriptor {
  readonly tier: LevelTrimTier;
  readonly level: 1 | 2 | 3 | 4 | 5;
  readonly label: string;
  readonly badgeStyle: string;
  readonly badgeColor: string;
  readonly accentMultiplier: number;
  readonly tintBlend: number;
  readonly badgeScaleBoost: number;
  readonly extraDrawCalls: 0;
}

/** L1..L5 harness progression trim tiers (modifies accent & badge trim with 0 extra draw calls). */
export const LEVEL_TRIMS: Readonly<Record<LevelTrimTier, LevelTrimDescriptor>> = {
  L1: {
    tier: "L1",
    level: 1,
    label: "Matte Slate",
    badgeStyle: "matte-slate",
    badgeColor: "#94A3B8",
    accentMultiplier: 1.0,
    tintBlend: 0.0,
    badgeScaleBoost: 1.0,
    extraDrawCalls: 0,
  },
  L2: {
    tier: "L2",
    level: 2,
    label: "Telemetry Cyan Trim",
    badgeStyle: "telemetry-cyan-trim",
    badgeColor: "#00E5FF",
    accentMultiplier: 1.15,
    tintBlend: 0.16,
    badgeScaleBoost: 1.02,
    extraDrawCalls: 0,
  },
  L3: {
    tier: "L3",
    level: 3,
    label: "Gold Crown Halo",
    badgeStyle: "gold-crown-halo",
    badgeColor: "#F59E0B",
    accentMultiplier: 1.32,
    tintBlend: 0.26,
    badgeScaleBoost: 1.04,
    extraDrawCalls: 0,
  },
  L4: {
    tier: "L4",
    level: 4,
    label: "Prismatic Beacon",
    badgeStyle: "prismatic-beacon",
    badgeColor: "#E879F9",
    accentMultiplier: 1.5,
    tintBlend: 0.36,
    badgeScaleBoost: 1.06,
    extraDrawCalls: 0,
  },
  L5: {
    tier: "L5",
    level: 5,
    label: "Quantum Orbit",
    badgeStyle: "quantum-orbit",
    badgeColor: "#A78BFA",
    accentMultiplier: 1.72,
    tintBlend: 0.45,
    badgeScaleBoost: 1.08,
    extraDrawCalls: 0,
  },
};

export const LEVEL_TRIM_TIERS: readonly LevelTrimTier[] = ["L1", "L2", "L3", "L4", "L5"] as const;

export function normalizeLevelToTrimTier(level: number): LevelTrimTier {
  if (!Number.isFinite(level) || level <= 1) return "L1";
  if (level <= 2) return "L2";
  if (level <= 3) return "L3";
  if (level <= 4) return "L4";
  return "L5";
}

export function getLevelTrim(level: number | LevelTrimTier): LevelTrimDescriptor {
  if (typeof level === "string") {
    return LEVEL_TRIMS[level];
  }
  return LEVEL_TRIMS[normalizeLevelToTrimTier(level)];
}

/**
 * Pure-TS parser for the constrained `sdt.agent-recipe/1` YAML format in `agents.yaml`.
 * Normalizes CRLF line endings, strips comments, parses `schema` and `recipes` sequence items,
 * and validates strictly through `agentRecipeSchema`.
 */
export function parseAgentRecipesYaml(rawYaml: string): AgentRecipeDocument {
  const lines = rawYaml.replace(/\r\n/g, "\n").split("\n");
  let schemaValue: string | undefined;
  const recipes: Record<string, string | number>[] = [];
  let inRecipes = false;
  let current: Record<string, string | number> | null = null;

  const parseScalar = (raw: string): string | number => {
    const trimmed = raw.trim();
    if (
      (trimmed.startsWith('"') && trimmed.endsWith('"')) ||
      (trimmed.startsWith("'") && trimmed.endsWith("'"))
    ) {
      return trimmed.slice(1, -1);
    }
    if (/^-?\d+$/.test(trimmed)) {
      return Number.parseInt(trimmed, 10);
    }
    return trimmed;
  };

  for (const rawLine of lines) {
    // Strip trailing comments outside quotes.
    const line = rawLine.replace(/\s+#.*$/, "");
    if (line.trim().length === 0 || line.trim().startsWith("#")) continue;

    if (!inRecipes) {
      const schemaMatch = /^schema:\s*(.+)$/.exec(line.trim());
      if (schemaMatch) {
        schemaValue = String(parseScalar(schemaMatch[1]));
        continue;
      }
      if (/^recipes:\s*$/.test(line.trim())) {
        inRecipes = true;
        continue;
      }
    } else {
      const itemStart = /^\s*-\s+([a-z_]+):\s*(.+)$/.exec(line);
      if (itemStart) {
        current = { [itemStart[1]]: parseScalar(itemStart[2]) };
        recipes.push(current);
        continue;
      }
      const fieldMatch = /^\s+([a-z_]+):\s*(.+)$/.exec(line);
      if (fieldMatch && current) {
        current[fieldMatch[1]] = parseScalar(fieldMatch[2]);
      }
    }
  }

  return agentRecipeSchema.parse({
    schema: schemaValue,
    recipes,
  });
}

/** Validated explicit roster recipe document loaded from agents.yaml. */
export const ROSTER_RECIPE_DOCUMENT: AgentRecipeDocument = parseAgentRecipesYaml(agentsYamlRaw);
export const ROSTER_RECIPES: readonly AgentRecipeEntry[] = ROSTER_RECIPE_DOCUMENT.recipes;

const ROSTER_BY_AGENT: ReadonlyMap<string, AgentRecipeEntry> = new Map(
  ROSTER_RECIPES.map((entry) => [entry.agent, entry]),
);

export function comboKeyFromParts(
  chassis: ChassisKind,
  head: HeadKind,
  locomotion: LocomotionKind,
  back: BackKind,
  palette: PaletteKind,
): string {
  return `${chassis}:${head}:${locomotion}:${back}:${palette}`;
}

export function comboIndexFromParts(
  chassis: ChassisKind,
  head: HeadKind,
  locomotion: LocomotionKind,
  back: BackKind,
  palette: PaletteKind,
): number {
  const ci = CHASSIS_OPTIONS.indexOf(chassis);
  const hi = HEAD_OPTIONS.indexOf(head);
  const li = LOCOMOTION_OPTIONS.indexOf(locomotion);
  const bi = BACK_OPTIONS.indexOf(back);
  const pi = PALETTE_OPTIONS.indexOf(palette);
  return ((((ci * HEAD_OPTIONS.length + hi) * LOCOMOTION_OPTIONS.length + li) * BACK_OPTIONS.length + bi) * PALETTE_OPTIONS.length) + pi;
}

export function partsFromComboIndex(index: number): {
  chassis: ChassisKind;
  head: HeadKind;
  locomotion: LocomotionKind;
  back: BackKind;
  palette: PaletteKind;
} {
  let n = ((index % TOTAL_ROBOT_COMBINATIONS) + TOTAL_ROBOT_COMBINATIONS) % TOTAL_ROBOT_COMBINATIONS;
  const pi = n % PALETTE_OPTIONS.length;
  n = Math.floor(n / PALETTE_OPTIONS.length);
  const bi = n % BACK_OPTIONS.length;
  n = Math.floor(n / BACK_OPTIONS.length);
  const li = n % LOCOMOTION_OPTIONS.length;
  n = Math.floor(n / LOCOMOTION_OPTIONS.length);
  const hi = n % HEAD_OPTIONS.length;
  n = Math.floor(n / HEAD_OPTIONS.length);
  const ci = n % CHASSIS_OPTIONS.length;
  return {
    chassis: CHASSIS_OPTIONS[ci],
    head: HEAD_OPTIONS[hi],
    locomotion: LOCOMOTION_OPTIONS[li],
    back: BACK_OPTIONS[bi],
    palette: PALETTE_OPTIONS[pi],
  };
}

/** Reserved combination indices belonging to the 13 explicit roster robots. */
const ROSTER_COMBO_INDICES: ReadonlySet<number> = new Set(
  ROSTER_RECIPES.map((r) => comboIndexFromParts(r.chassis, r.head, r.locomotion, r.back, r.palette)),
);

/** FNV-1a 32-bit hash over UTF-8 code points. */
export function fnv1a32(input: string): number {
  let hash = 0x811c9dc5;
  for (let i = 0; i < input.length; i++) {
    hash ^= input.charCodeAt(i);
    hash = Math.imul(hash, 0x01000193);
  }
  return hash >>> 0;
}

/** Murmur3 32-bit finalizer avalanche for uniform low-bit dispersion across sequential IDs. */
export function murmur3Mix32(h: number): number {
  let x = h >>> 0;
  x ^= x >>> 16;
  x = Math.imul(x, 0x85ebca6b);
  x ^= x >>> 13;
  x = Math.imul(x, 0xc2b2ae35);
  x ^= x >>> 16;
  return x >>> 0;
}

/** Deterministic 32-bit hash combining FNV-1a and Murmur3 finalizer mixing. */
export function hashAgentId32(agentId: string): number {
  return murmur3Mix32(fnv1a32(agentId));
}

/** Normalizes any arbitrary agent identifier into a schema-valid `^[a-z][a-z0-9-]*$` slug (<= 40 chars). */
export function normalizeAgentId(rawAgentId: string): string {
  const cleaned = rawAgentId
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9-]+/g, "-")
    .replace(/-+/g, "-")
    .replace(/^-+|-+$/g, "");

  const prefixed = cleaned.length === 0 || !/^[a-z]/.test(cleaned) ? `agent-${cleaned || "unit"}` : cleaned;
  return prefixed.slice(0, 40).replace(/-+$/g, "") || "agent-unit";
}

function clampSchemaTrimLevel(level: number): number {
  if (!Number.isFinite(level)) return 1;
  return Math.max(0, Math.min(10, Math.round(level)));
}

export interface ResolvedPartSlot {
  readonly slot: SlotKind;
  readonly partId: FactoryPartId;
  readonly meshName: FactoryPartId;
  readonly category: PartCategory;
  readonly scale: Vec3;
  readonly triangles: number;
  readonly nonHuman: true;
}

export interface ResolvedRobotRecipe {
  readonly recipe: AgentRecipeEntry;
  /** AGENTS.md R15 invariant: every Robot Factory entity is strictly non-human. */
  readonly isHuman: false;
  readonly hash: number;
  readonly comboIndex: number;
  readonly comboKey: string;
  readonly parts: {
    readonly locomotion: ResolvedPartSlot;
    readonly chassis: ResolvedPartSlot;
    readonly head: ResolvedPartSlot;
    readonly back: ResolvedPartSlot;
  };
  readonly paletteSpec: PaletteSpec;
  readonly trim: LevelTrimDescriptor;
  readonly assembledTriangles: number;
  readonly effectiveEmissiveIntensity: number;
  readonly hoverClearanceM: number;
}

function buildResolvedRecipe(recipe: AgentRecipeEntry, hash: number): ResolvedRobotRecipe {
  const locoSlot = SCHEMA_SLOTS.locomotion[recipe.locomotion];
  const chassisSlot = SCHEMA_SLOTS.chassis[recipe.chassis];
  const headSlot = SCHEMA_SLOTS.head[recipe.head];
  const backSlot = SCHEMA_SLOTS.back[recipe.back];

  const locoPart = FACTORY_PARTS[locoSlot.partId];
  const chassisPart = FACTORY_PARTS[chassisSlot.partId];
  const headPart = FACTORY_PARTS[headSlot.partId];
  const backPart = FACTORY_PARTS[backSlot.partId];

  const paletteSpec = PALETTE_SPECS[recipe.palette];
  const trim = getLevelTrim(recipe.trim_level);
  const comboIndex = comboIndexFromParts(
    recipe.chassis,
    recipe.head,
    recipe.locomotion,
    recipe.back,
    recipe.palette,
  );

  const assembledTriangles =
    locoPart.triangles + chassisPart.triangles + headPart.triangles + backPart.triangles;

  return {
    recipe,
    isHuman: false,
    hash,
    comboIndex,
    comboKey: comboKeyFromParts(
      recipe.chassis,
      recipe.head,
      recipe.locomotion,
      recipe.back,
      recipe.palette,
    ),
    parts: {
      locomotion: {
        slot: "locomotion",
        partId: locoPart.id,
        meshName: locoPart.meshName,
        category: locoPart.category,
        scale: locoSlot.scale,
        triangles: locoPart.triangles,
        nonHuman: true,
      },
      chassis: {
        slot: "chassis",
        partId: chassisPart.id,
        meshName: chassisPart.meshName,
        category: chassisPart.category,
        scale: chassisSlot.scale,
        triangles: chassisPart.triangles,
        nonHuman: true,
      },
      head: {
        slot: "head",
        partId: headPart.id,
        meshName: headPart.meshName,
        category: headPart.category,
        scale: headSlot.scale,
        triangles: headPart.triangles,
        nonHuman: true,
      },
      back: {
        slot: "back",
        partId: backPart.id,
        meshName: backPart.meshName,
        category: backPart.category,
        scale: backSlot.scale,
        triangles: backPart.triangles,
        nonHuman: true,
      },
    },
    paletteSpec,
    trim,
    assembledTriangles,
    effectiveEmissiveIntensity: Number((paletteSpec.emissiveIntensity * trim.accentMultiplier).toFixed(3)),
    hoverClearanceM: locoSlot.hoverClearanceM ?? 0,
  };
}

/**
 * Resolves any known roster robot (or hub alias like `claude`, `sonnet`, `gemini`, `librarian`)
 * from `agents.yaml`, or deterministically synthesizes a unique non-human robot recipe from the
 * 6,912 modular kit combinations using FNV-1a + Murmur3 hashing.
 */
export function resolveRobotRecipe(agentId: string, level?: number): ResolvedRobotRecipe {
  const normalized = normalizeAgentId(agentId);
  const canonical = ROSTER_AGENT_ALIASES[normalized] ?? normalized;
  const hash = hashAgentId32(canonical);

  const rosterEntry = ROSTER_BY_AGENT.get(canonical);
  if (rosterEntry) {
    const entry: AgentRecipeEntry =
      level === undefined
        ? rosterEntry
        : { ...rosterEntry, trim_level: clampSchemaTrimLevel(level) };
    return buildResolvedRecipe(entry, hash);
  }

  let comboIndex = hash % TOTAL_ROBOT_COMBINATIONS;
  // Never clash with any of the 13 reserved roster silhouettes (docs/plans/13 §3.2).
  while (ROSTER_COMBO_INDICES.has(comboIndex)) {
    comboIndex = (comboIndex + 1) % TOTAL_ROBOT_COMBINATIONS;
  }

  const picked = partsFromComboIndex(comboIndex);
  const shortHex = hash.toString(16).padStart(8, "0").slice(0, 4);
  const trimLevel = level === undefined ? 1 : clampSchemaTrimLevel(level);

  const generated: AgentRecipeEntry = {
    agent: normalized,
    robot: `Unit-${shortHex}`,
    source: "hash",
    chassis: picked.chassis,
    head: picked.head,
    locomotion: picked.locomotion,
    back: picked.back,
    palette: picked.palette,
    trim_level: trimLevel,
  };

  return buildResolvedRecipe(generated, hash);
}

/** Returns all 13 validated roster robots as resolved recipes. */
export function resolveAllRosterRecipes(): readonly ResolvedRobotRecipe[] {
  return ROSTER_RECIPES.map((entry) => resolveRobotRecipe(entry.agent));
}

/** Pure-TS hex colour blending helper for per-instance InstancedMesh tinting (no Three.js needed). */
function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace(/^#/, "");
  const n = Number.parseInt(clean, 16);
  return [(n >> 16) & 0xff, (n >> 8) & 0xff, n & 0xff];
}

function rgbToHex(r: number, g: number, b: number): string {
  const clamp = (v: number) => Math.max(0, Math.min(255, Math.round(v)));
  return (
    "#" +
    clamp(r).toString(16).padStart(2, "0") +
    clamp(g).toString(16).padStart(2, "0") +
    clamp(b).toString(16).padStart(2, "0")
  ).toUpperCase();
}

export function blendHexColors(hexA: string, hexB: string, t: number): string {
  const clamped = Math.max(0, Math.min(1, t));
  const [ar, ag, ab] = hexToRgb(hexA);
  const [br, bg, bb] = hexToRgb(hexB);
  return rgbToHex(ar + (br - ar) * clamped, ag + (bg - ag) * clamped, ab + (bb - ab) * clamped);
}

/** Computes a deterministic per-instance tint colour reflecting palette, L1..L5 trim, and optional status. */
export function computeSlotInstanceColor(
  resolved: ResolvedRobotRecipe,
  slot: SlotKind,
  status?: AgentStatus,
): string {
  const accent = status ? blendHexColors(resolved.paletteSpec.accent, AGENT_STATUS_COLORS[status], 0.35) : resolved.paletteSpec.accent;
  const trimmedAccent = blendHexColors(accent, resolved.trim.badgeColor, resolved.trim.tintBlend);
  if (slot === "head" || slot === "back") {
    return blendHexColors("#FFFFFF", trimmedAccent, 0.65);
  }
  if (slot === "chassis") {
    const primaryLift = blendHexColors("#E2E8F0", resolved.paletteSpec.primary, 0.35);
    return blendHexColors(primaryLift, trimmedAccent, 0.25 + resolved.trim.tintBlend * 0.25);
  }
  return blendHexColors("#CBD5E1", resolved.paletteSpec.secondary, 0.45);
}

export interface RobotPlacement {
  readonly agentId: string;
  readonly level?: number;
  readonly position?: Vec3;
  readonly rotationY?: number;
  readonly scale?: number;
  readonly status?: AgentStatus;
}

export interface PartBatchInstance {
  readonly agentId: string;
  readonly robotName: string;
  readonly slot: SlotKind;
  readonly position: Vec3;
  readonly rotationY: number;
  readonly scale: Vec3;
  readonly colorHex: string;
  readonly trimTier: LevelTrimTier;
  readonly hoverAmplitude: number;
  readonly phaseOffset: number;
}

export interface PartBatch {
  readonly partId: FactoryPartId;
  readonly meshName: FactoryPartId;
  readonly category: PartCategory;
  readonly sharedMaterial: typeof SHARED_ATLAS_MATERIAL_NAME;
  readonly trianglesPerInstance: number;
  readonly drawCalls: 1;
  readonly instances: readonly PartBatchInstance[];
}

export interface FactoryBatchPlan {
  readonly agentCount: number;
  readonly resolvedAgents: readonly ResolvedRobotRecipe[];
  readonly batches: readonly PartBatch[];
  readonly totalDrawCalls: number;
  readonly drawCallsPerRobot: number;
  readonly maxDrawCallsPerPartSlot: number;
  readonly maxTrianglesPerRobot: number;
  readonly totalSceneTriangles: number;
  readonly sharedMaterialName: typeof SHARED_ATLAS_MATERIAL_NAME;
  readonly allNonHuman: boolean;
  readonly withinBudget: boolean;
}

function rotateY(offset: Vec3, yaw: number): Vec3 {
  const c = Math.cos(yaw);
  const s = Math.sin(yaw);
  const [x, y, z] = offset;
  return [x * c + z * s, y, -x * s + z * c];
}

function addVec3(a: Vec3, b: Vec3): Vec3 {
  return [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
}

function mulVec3(a: Vec3, b: Vec3): Vec3 {
  return [a[0] * b[0], a[1] * b[1], a[2] * b[2]];
}

function scaleVec3(v: Vec3, scalar: number): Vec3 {
  return [v[0] * scalar, v[1] * scalar, v[2] * scalar];
}

/**
 * Plans InstancedMesh render batches for an arbitrary roster of agents.
 * Every agent's 4 modular slots (`locomotion`, `chassis`, `head`, `back`) are grouped by unique
 * `partId` across the 15-part shared-atlas kit so even 50+ robots render in <= 15 total draw calls
 * (<= 1 draw call per active part slot, <= 0.30 draw calls per robot for 50 robots).
 */
export function planFactoryBatches(
  agents: readonly (RobotPlacement | string)[],
): FactoryBatchPlan {
  const buckets = new Map<FactoryPartId, PartBatchInstance[]>();
  const resolvedAgents: ResolvedRobotRecipe[] = [];
  let maxTrianglesPerRobot = 0;
  let totalSceneTriangles = 0;
  let allNonHuman = true;

  agents.forEach((raw, index) => {
    const placement: RobotPlacement = typeof raw === "string" ? { agentId: raw } : raw;
    const resolved = resolveRobotRecipe(placement.agentId, placement.level);
    resolvedAgents.push(resolved);

    if (resolved.isHuman !== false) allNonHuman = false;
    if (resolved.assembledTriangles > maxTrianglesPerRobot) {
      maxTrianglesPerRobot = resolved.assembledTriangles;
    }
    totalSceneTriangles += resolved.assembledTriangles;

    // Default deterministic grid layout if caller omitted world positions.
    const defaultCol = index % 10;
    const defaultRow = Math.floor(index / 10);
    const origin: Vec3 = placement.position ?? [defaultCol * 2.2, 0, defaultRow * 2.2];
    const yaw = placement.rotationY ?? 0;
    const uniformScale = placement.scale ?? 1;
    const hoverAmp = resolved.hoverClearanceM > 0 ? 0.06 : 0;
    const phaseOffset = ((resolved.hash % 628) / 100);

    const locoSpec = FACTORY_PARTS[resolved.parts.locomotion.partId];
    const chassisSpec = FACTORY_PARTS[resolved.parts.chassis.partId];

    const locoScale = resolved.parts.locomotion.scale;
    const chassisScale = resolved.parts.chassis.scale;
    const badgeBoost = resolved.trim.badgeScaleBoost;
    const headScale = scaleVec3(resolved.parts.head.scale, badgeBoost);
    const backScale = scaleVec3(resolved.parts.back.scale, badgeBoost);

    const chassisLocal = mulVec3(locoSpec.sockets.chassis ?? [0, 0.48, 0], locoScale);
    const headLocal = addVec3(
      chassisLocal,
      mulVec3(chassisSpec.sockets.head ?? [0, 0.66, 0], chassisScale),
    );
    const backLocal = addVec3(
      chassisLocal,
      mulVec3(chassisSpec.sockets.back ?? [0, 0.36, -0.24], chassisScale),
    );

    const slotEntries: Array<{
      slot: SlotKind;
      partId: FactoryPartId;
      localOffset: Vec3;
      slotScale: Vec3;
    }> = [
      {
        slot: "locomotion",
        partId: resolved.parts.locomotion.partId,
        localOffset: [0, 0, 0],
        slotScale: locoScale,
      },
      {
        slot: "chassis",
        partId: resolved.parts.chassis.partId,
        localOffset: chassisLocal,
        slotScale: chassisScale,
      },
      {
        slot: "head",
        partId: resolved.parts.head.partId,
        localOffset: headLocal,
        slotScale: headScale,
      },
      {
        slot: "back",
        partId: resolved.parts.back.partId,
        localOffset: backLocal,
        slotScale: backScale,
      },
    ];

    for (const item of slotEntries) {
      const worldOffset = rotateY(scaleVec3(item.localOffset, uniformScale), yaw);
      const worldPos = addVec3(origin, worldOffset);
      const worldScale = scaleVec3(item.slotScale, uniformScale);
      const list = buckets.get(item.partId) ?? [];
      list.push({
        agentId: resolved.recipe.agent,
        robotName: resolved.recipe.robot,
        slot: item.slot,
        position: worldPos,
        rotationY: yaw,
        scale: worldScale,
        colorHex: computeSlotInstanceColor(resolved, item.slot, placement.status),
        trimTier: resolved.trim.tier,
        hoverAmplitude: hoverAmp,
        phaseOffset,
      });
      buckets.set(item.partId, list);
    }
  });

  const batches: PartBatch[] = [];
  for (const partId of FACTORY_PART_ORDER) {
    const instances = buckets.get(partId);
    if (!instances || instances.length === 0) continue;
    const spec = FACTORY_PARTS[partId];
    if (!spec.nonHuman) allNonHuman = false;
    batches.push({
      partId,
      meshName: spec.meshName,
      category: spec.category,
      sharedMaterial: SHARED_ATLAS_MATERIAL_NAME,
      trianglesPerInstance: spec.triangles,
      drawCalls: 1,
      instances,
    });
  }

  const totalDrawCalls = batches.length;
  const agentCount = agents.length;
  const maxDrawCallsPerPartSlot = batches.length > 0 ? 1 : 0;
  const drawCallsPerRobot = agentCount > 0 ? totalDrawCalls / agentCount : 0;
  const withinBudget =
    totalDrawCalls <= MAX_FACTORY_PARTS &&
    maxDrawCallsPerPartSlot <= MAX_DRAW_CALLS_PER_PART_SLOT &&
    maxTrianglesPerRobot <= MAX_TRIANGLES_PER_ROBOT &&
    allNonHuman;

  return {
    agentCount,
    resolvedAgents,
    batches,
    totalDrawCalls,
    drawCallsPerRobot,
    maxDrawCallsPerPartSlot,
    maxTrianglesPerRobot,
    totalSceneTriangles,
    sharedMaterialName: SHARED_ATLAS_MATERIAL_NAME,
    allNonHuman,
    withinBudget,
  };
}

/** Builds a repo-relative/base-aware public URL for the combined Robot Factory GLB kit. */
export function robotFactoryKitUrl(baseUrl = "/"): string {
  const normalizedBase = baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`;
  return `${normalizedBase}${ROBOT_FACTORY_KIT_PATH}`;
}
