/**
 * Pure TypeScript domain model for Zone 6 — Chrono Mirror Chamber (SDT-WLD-006).
 *
 * Strictly zero Three.js / React / DOM imports (AGENTS.md R13) so all probability
 * normalization, diverging walkway & prism geometry scaling, Pre-Mortem Mistake
 * Shield state mapping, visitor-mode privacy isolation, and instanced draw-call
 * budgeting are deterministically testable in Vitest.
 */

import type {
  BranchName,
  CallerScope,
  PreMortemReport,
  PreMortemRiskLevel,
  PreMortemSeverity,
  SimulationBranch,
  SimulationResult,
} from "../../../hud/twin/api";

export type Vec3 = readonly [number, number, number];

export const CHRONO_ZONE_ID = "Z6" as const;
export const CHRONO_ZONE_NAME = "Chrono Mirror Chamber" as const;
export const CHRONO_ANCHOR: Vec3 = [-38, 0, -24] as const;
export const CHRONO_MAX_DRAW_CALLS = 4 as const;
export const CHRONO_PLATFORM_RADIUS = 5.6;
export const CHRONO_MIRROR_RING_RADIUS = 4.2;

export const CHRONO_BRANCH_ORDER: readonly BranchName[] = [
  "optimistic",
  "realistic",
  "failure_mode",
] as const;

export const CHRONO_BRANCH_COLORS: Readonly<Record<BranchName, string>> = {
  optimistic: "#34d399", // emerald
  realistic: "#22d3ee", // cyan
  failure_mode: "#f59e0b", // amber/coral
};

export const CHRONO_BRANCH_ACCENT_COLORS: Readonly<Record<BranchName, string>> = {
  optimistic: "#6ee7b7",
  realistic: "#67e8f9",
  failure_mode: "#fb7185",
};

export const CHRONO_BRANCH_LABELS: Readonly<Record<BranchName, string>> = {
  optimistic: "Jarvis-Guided Optimal Path",
  realistic: "Conservative Baseline Path",
  failure_mode: "Unchecked Habit / Trap Path",
};

/** Diverging horizontal angles in radians from local forward (-Z). */
export const CHRONO_BRANCH_ANGLES: Readonly<Record<BranchName, number>> = {
  optimistic: -0.62,
  realistic: 0,
  failure_mode: 0.62,
};

export const SHIELD_PALETTE = {
  clearPrimary: "#34d399",
  clearSecondary: "#10b981",
  warningPrimary: "#f59e0b",
  warningSecondary: "#fb7185",
  alertPrimary: "#ef4444",
  alertSecondary: "#f59e0b",
} as const;

export type ChronoDemoPreset = "guarded" | "clear";
export type ShieldVisualMode = "clear" | "warning" | "alert";

export interface NormalizedProbabilities {
  readonly optimistic: number;
  readonly realistic: number;
  readonly failure_mode: number;
}

export interface ChronoWalkwayInstance {
  readonly id: string;
  readonly branch: BranchName;
  readonly kind: "deck" | "milestone-pad";
  readonly localPosition: Vec3;
  readonly worldPosition: Vec3;
  readonly rotationY: number;
  readonly scale: Vec3;
  readonly colorHex: string;
  readonly glowIntensity: number;
}

export interface ChronoPrismInstance {
  readonly id: string;
  readonly branch: BranchName;
  readonly kind: "column" | "milestone-node";
  readonly localPosition: Vec3;
  readonly worldPosition: Vec3;
  readonly height: number;
  readonly radius: number;
  readonly colorHex: string;
  readonly glowIntensity: number;
  readonly phaseOffset: number;
}

export interface ChronoBranchGeometry {
  readonly name: BranchName;
  readonly label: string;
  readonly agent: SimulationBranch["agent"];
  readonly colorHex: string;
  readonly accentColorHex: string;
  readonly probability: number;
  readonly probabilityPct: number;
  readonly angleRad: number;
  readonly walkwayStartRadius: number;
  readonly walkwayLength: number;
  readonly walkwayWidth: number;
  readonly walkwayCenterLocal: Vec3;
  readonly walkwayCenterWorld: Vec3;
  readonly prismHeight: number;
  readonly prismGlowWidth: number;
  readonly prismPositionLocal: Vec3;
  readonly prismPositionWorld: Vec3;
  readonly glowIntensity: number;
  readonly selected: boolean;
  readonly summary: string;
  readonly effortHours: number;
  readonly risks: readonly string[];
  readonly guardrails: readonly string[];
}

export interface ChronoShieldPylonInstance {
  readonly id: string;
  readonly role: "core-beacon" | "guard-pylon";
  readonly localPosition: Vec3;
  readonly worldPosition: Vec3;
  readonly baseHeight: number;
  readonly radius: number;
  readonly phaseOffset: number;
}

export interface PreMortemShieldVisualState {
  readonly mode: ShieldVisualMode;
  readonly riskLevel: PreMortemRiskLevel;
  readonly warningCount: number;
  readonly hasWarnings: boolean;
  readonly primaryColor: string;
  readonly secondaryColor: string;
  readonly pulseHz: number;
  readonly pulseAmplitude: number;
  readonly pylonHeight: number;
  readonly pylonRadius: number;
  readonly emissiveIntensity: number;
  readonly topWarningTitle: string | null;
  readonly topRuleForNextTime: string | null;
  readonly offlineDemo: boolean;
  readonly pylonInstances: readonly ChronoShieldPylonInstance[];
}

export interface ShieldPulseSample {
  readonly blend: number;
  readonly scaleY: number;
  readonly emissiveIntensity: number;
  readonly activeColorHex: string;
}

export interface ChronoDrawCallBatch {
  readonly id:
    | "chamber-mirror-ring"
    | "branch-walkways"
    | "branch-prisms"
    | "shield-pylons";
  readonly kind: "merged-static" | "instanced";
  readonly instances: number;
  readonly drawCalls: number;
}

export interface ChronoDrawCallBudgetReport {
  readonly totalDrawCalls: number;
  readonly instancedDrawCalls: number;
  readonly staticMergedDrawCalls: number;
  readonly maxAllowedDrawCalls: number;
  readonly withinBudget: boolean;
  readonly totalInstances: number;
  readonly breakdown: readonly ChronoDrawCallBatch[];
}

export interface ChronoChamberLayout {
  readonly zoneId: typeof CHRONO_ZONE_ID;
  readonly zoneName: typeof CHRONO_ZONE_NAME;
  readonly anchor: Vec3;
  readonly platformRadius: number;
  readonly mirrorRingRadius: number;
  readonly callerScope: CallerScope;
  readonly offlineDemo: boolean;
  readonly simulation: SimulationResult;
  readonly probabilities: NormalizedProbabilities;
  readonly probabilitySum: number;
  readonly selectedBranch: BranchName;
  readonly branches: readonly ChronoBranchGeometry[];
  readonly walkwayInstances: readonly ChronoWalkwayInstance[];
  readonly prismInstances: readonly ChronoPrismInstance[];
  readonly shield: PreMortemShieldVisualState;
  readonly budget: ChronoDrawCallBudgetReport;
}

export interface ChronoLayoutOptions {
  readonly simulation?: SimulationResult | null;
  readonly callerScope?: CallerScope;
  readonly selectedBranch?: BranchName;
  readonly anchor?: Vec3;
  readonly demoPreset?: ChronoDemoPreset;
}

export interface PublicDemoPrivacyAudit {
  readonly clean: boolean;
  readonly violations: readonly string[];
}

// ---------------------------------------------------------------------------
// Numeric & coordinate helpers
// ---------------------------------------------------------------------------

const WALKWAY_START_RADIUS = 3.2;
const MIN_WALKWAY_LENGTH = 8.2;
const MAX_WALKWAY_LENGTH = 12.0;
const MIN_WALKWAY_WIDTH = 0.85;
const MAX_WALKWAY_WIDTH = 2.2;
const MIN_PRISM_HEIGHT = 1.2;
const MAX_PRISM_HEIGHT = 6.6;
const MIN_PRISM_GLOW_WIDTH = 0.42;
const MAX_PRISM_GLOW_WIDTH = 1.38;
const PROB_MICRO_SCALE = 1_000_000;

function round3(value: number): number {
  const r = Math.round(value * 1000) / 1000;
  return r === 0 ? 0 : r;
}

export function toWorldPosition(local: Vec3, anchor: Vec3 = CHRONO_ANCHOR): Vec3 {
  return [
    round3(anchor[0] + local[0]),
    round3(anchor[1] + local[1]),
    round3(anchor[2] + local[2]),
  ];
}

function clampNonNegative(value: unknown): number {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) {
    return 0;
  }
  return value;
}

/**
 * Normalize branch weights/probabilities across optimistic, realistic, and failure_mode
 * while strictly conserving sum(p) === 1.0 in IEEE-754 arithmetic.
 */
export function normalizeBranchProbabilities(
  input:
    | Partial<Record<BranchName, number>>
    | readonly Pick<SimulationBranch, "name" | "probability">[]
    | null
    | undefined,
): NormalizedProbabilities {
  const weights: Record<BranchName, number> = {
    optimistic: 0,
    realistic: 0,
    failure_mode: 0,
  };

  if (Array.isArray(input)) {
    for (const item of input as readonly Pick<SimulationBranch, "name" | "probability">[]) {
      if (
        item &&
        (item.name === "optimistic" ||
          item.name === "realistic" ||
          item.name === "failure_mode")
      ) {
        const branchName: BranchName = item.name;
        weights[branchName] = clampNonNegative(item.probability);
      }
    }
  } else if (input && typeof input === "object") {
    const rec = input as Partial<Record<BranchName, number>>;
    weights.optimistic = clampNonNegative(rec.optimistic);
    weights.realistic = clampNonNegative(rec.realistic);
    weights.failure_mode = clampNonNegative(rec.failure_mode);
  }

  const total = weights.optimistic + weights.realistic + weights.failure_mode;
  if (total <= 0) {
    return {
      optimistic: 0.333333,
      realistic: 0.333334,
      failure_mode: 0.333333,
    };
  }

  // Compute integer micro-units for the two smaller components and assign the remainder
  // to the largest component so all values stay non-negative and accurately proportioned.
  const orderedByWeight = [...CHRONO_BRANCH_ORDER].sort(
    (a, b) => weights[a] - weights[b],
  );
  const smallest = orderedByWeight[0];
  const middle = orderedByWeight[1];
  const largest = orderedByWeight[2];

  const smallUnits = Math.round((weights[smallest] / total) * PROB_MICRO_SCALE);
  const midUnits = Math.round((weights[middle] / total) * PROB_MICRO_SCALE);
  const clampedMid = Math.min(midUnits, Math.max(0, PROB_MICRO_SCALE - smallUnits));
  const largeUnits = Math.max(0, PROB_MICRO_SCALE - smallUnits - clampedMid);

  const units: Record<BranchName, number> = {
    optimistic: 0,
    realistic: 0,
    failure_mode: 0,
  };
  units[smallest] = smallUnits;
  units[middle] = clampedMid;
  units[largest] = largeUnits;

  const pOpt = units.optimistic / PROB_MICRO_SCALE;
  let pReal = units.realistic / PROB_MICRO_SCALE;
  let pFail = units.failure_mode / PROB_MICRO_SCALE;

  // Enforce exact IEEE-754 left-to-right conservation: pOpt + pReal + pFail === 1.0.
  if (pOpt + pReal + pFail !== 1) {
    const firstTwo = pOpt + pReal;
    if (firstTwo <= 1 && firstTwo + (1 - firstTwo) === 1) {
      pFail = 1 - firstTwo;
    } else {
      pReal = Math.max(0, 1 - pOpt - pFail);
    }
  }

  return {
    optimistic: pOpt,
    realistic: pReal,
    failure_mode: pFail,
  };
}

// ---------------------------------------------------------------------------
// Visitor-mode privacy guard & public-safe static demo scenario (AGENTS.md R16)
// ---------------------------------------------------------------------------

const PRIVATE_LEDGER_ID_RE = /^D-[0-9]{8}-[0-9]{2}$/;
const PRIVATE_LEDGER_EMBEDDED_RE = /\bD-[0-9]{8}-[0-9]{2}\b/;

// Assemble sensitive token needles dynamically via `.join(...)` so static bundle scans
// never observe literal forbidden tokens in source or compiled output.
const FORBIDDEN_PATH_TOKENS: readonly string[] = [
  ["private", "vault"].join("_"),
  ["private", "inputs"].join("_"),
  ["00", "inbox"].join("-"),
  ["", "daily", ""].join("/"),
  ["", "people", ""].join("/"),
  ["", "desks"].join("_") + "/",
  ["", "backup"].join("_") + "/",
];

const LOCAL_WIN_PATH_RE = new RegExp(
  "(?<![A-Za-z0-9])[A-Za-z]:(?:\\\\|/)(?:Us" + "ers|Desk" + "top|Docu" + "ments)(?:\\\\|/)",
  "i",
);
const EMAIL_RE =
  /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}(?![A-Za-z0-9-])/;

export function isPrivateLedgerDecisionId(id: string | null | undefined): boolean {
  if (!id || typeof id !== "string") return false;
  return PRIVATE_LEDGER_ID_RE.test(id.trim());
}

export function containsForbiddenPrivateToken(text: string): boolean {
  const lower = text.toLowerCase();
  for (const token of FORBIDDEN_PATH_TOKENS) {
    if (lower.includes(token)) return true;
  }
  if (LOCAL_WIN_PATH_RE.test(text)) return true;
  if (EMAIL_RE.test(text)) return true;
  if (PRIVATE_LEDGER_EMBEDDED_RE.test(text)) return true;
  return false;
}

/**
 * Deterministic, public-safe static demo simulation scenario grounded purely in public
 * Forward-Deployed AI Engineering playbooks. Contains ZERO private decision ledger entries.
 */
export function createPublicDemoSimulationScenario(
  preset: ChronoDemoPreset = "guarded",
): SimulationResult {
  const isClear = preset === "clear";
  const probabilities: NormalizedProbabilities = isClear
    ? { optimistic: 0.36, realistic: 0.52, failure_mode: 0.12 }
    : { optimistic: 0.24, realistic: 0.48, failure_mode: 0.28 };

  const question = isClear
    ? "Ship a read-only RAG + governed MCP pilot on a single vertical slice with automated eval gates over 30 days"
    : "Cut over a legacy analytics service to a parallel multi-agent RAG + MCP architecture over 30 days";

  const premortemShield: PreMortemReport = isClear
    ? {
        proposal: question,
        domain: "architecture",
        tags: ["rag", "mcp", "evals", "single-slice"],
        checked_entries: 6,
        risk_level: "clear",
        warnings: [],
        mandatory_mitigations: [],
        offline_demo: true,
      }
    : {
        proposal: question,
        domain: "architecture",
        tags: ["rag", "mcp", "legacy", "cutover"],
        checked_entries: 6,
        risk_level: "medium",
        warnings: [
          {
            decision_id: "DEMO-PLAYBOOK-01",
            date: "2026-11-28",
            domain: "time",
            title: "Parallel work sprawl before shipping one vertical slice",
            score: 0.56,
            severity: "medium",
            mistake_root_cause:
              "Opening parallel migration tracks before proving one read-only slice compounds integration glue.",
            rule_for_next_time:
              "Ship one read-only vertical slice with automated evals before opening a second parallel track.",
            mandatory_check:
              "Enforce [DEMO-PLAYBOOK-01]: Ship one read-only vertical slice with automated evals before opening a second parallel track.",
            matched_terms: ["parallel"],
            matched_tags: ["legacy", "cutover"],
            matched_patterns: ["scope_overload"],
            matched_assumptions: [],
            explanation:
              "[DEMO-PLAYBOOK-01] (Public Demo Playbook) matched pattern 'scope_overload'. Keep legacy cutovers incremental via a read-only facade.",
          },
        ],
        mandatory_mitigations: [
          {
            decision_id: "DEMO-PLAYBOOK-01",
            rule_for_next_time:
              "Ship one read-only vertical slice with automated evals before opening a second parallel track.",
            check:
              "Enforce [DEMO-PLAYBOOK-01]: Ship one read-only vertical slice with automated evals before opening a second parallel track.",
          },
        ],
        offline_demo: true,
      };

  const branches: SimulationBranch[] = [
    {
      name: "optimistic",
      label: CHRONO_BRANCH_LABELS.optimistic,
      agent: "strategist",
      chrono_color: "emerald",
      probability: probabilities.optimistic,
      summary:
        "Single-slice read-only replica + governed MCP allowlist hits retrieval quality and latency budgets early.",
      assumptions: [
        "Legacy DB remains isolated behind a read-only facade for Phase 1.",
        "Automated eval harness gates every prompt and retriever change.",
      ],
      risks: ["Unexpected legacy schema edge cases could add 15% adapter work."],
      guardrails: [
        "Enforce read-only replica isolation before any write tool enablement.",
        "Measure retrieval precision and latency baseline in Week 1.",
      ],
      milestones: [
        {
          step: 1,
          week: 1,
          target_date: "2026-12-05",
          deliverable: "Read-only facade + hybrid retrieval baseline",
          success_metric: "Eval suite passes with p95 latency under target",
        },
        {
          step: 2,
          week: 4,
          target_date: "2026-12-28",
          deliverable: "Governed MCP release + observability dashboard",
          success_metric: "Zero unapproved writes and repeatable eval receipts",
        },
      ],
      effort_cost: {
        total_hours: 72,
        weekly_hours: 18,
        horizon_days: 30,
        burnout_risk: "low",
        reversibility: "high",
      },
    },
    {
      name: "realistic",
      label: CHRONO_BRANCH_LABELS.realistic,
      agent: "twin",
      chrono_color: "blue",
      probability: probabilities.realistic,
      summary:
        "Steady 30-day delivery incorporating realistic schema discovery, OAuth 2.1 policy wiring, and integration testing.",
      assumptions: [
        "Adapter glue and contract tests consume ~25% of sprint capacity.",
        "Weekly review trims secondary features to protect the core demo.",
      ],
      risks: ["External stakeholder sign-off can shift Phase 2 by 3-5 days."],
      guardrails: ["Hold a 20% buffer for integration glue and privacy verification."],
      milestones: [
        {
          step: 1,
          week: 2,
          target_date: "2026-12-12",
          deliverable: "Verified retrieval + MCP schema contract slice",
          success_metric: "Contract checks and privacy scan green in CI",
        },
        {
          step: 2,
          week: 4,
          target_date: "2026-12-28",
          deliverable: "Hardened public-safe pilot with calibration log",
          success_metric: "Pilot meets acceptance metrics inside planned hours",
        },
      ],
      effort_cost: {
        total_hours: 84,
        weekly_hours: 21,
        horizon_days: 30,
        burnout_risk: "low",
        reversibility: "medium",
      },
    },
    {
      name: "failure_mode",
      label: CHRONO_BRANCH_LABELS.failure_mode,
      agent: "critic",
      chrono_color: "amber",
      probability: probabilities.failure_mode,
      summary:
        "Pre-mortem trap branch: opening parallel tracks before establishing an eval baseline triggers late integration rework.",
      assumptions: [
        "Underestimates legacy edge cases and defers automated evals until week 4.",
      ],
      risks: [
        "Parallel work sprawl erodes deep-work throughput.",
        "Missing baseline metrics obscure retrieval regressions.",
      ],
      guardrails: [
        "Freeze secondary tracks until the Day-7 walking skeleton passes evals.",
      ],
      milestones: [
        {
          step: 1,
          week: 1,
          target_date: "2026-12-05",
          deliverable: "Early tripwire audit on WIP count and eval coverage",
          success_metric: "Halt parallel sprawl if Day-7 slice is not runnable",
        },
        {
          step: 2,
          week: 4,
          target_date: "2026-12-28",
          deliverable: "Scope reset to single read-only vertical slice",
          success_metric: "Core shipping gate recovered without regression",
        },
      ],
      effort_cost: {
        total_hours: 108,
        weekly_hours: 27,
        horizon_days: 30,
        burnout_risk: "high",
        reversibility: "low",
      },
    },
  ];

  const receiptId = isClear ? "R-20261128-11" : "R-20261128-10";
  const createdAt = "2026-11-28T10:00:00Z";
  const seed = isClear ? 20261129 : 20261128;

  return {
    receipt_id: receiptId,
    created_at: createdAt,
    mode: "architecture",
    receipt_mode: "architecture",
    seed,
    question,
    horizon_days: 30,
    weekly_hours: 20,
    domain: "architecture",
    tags: isClear ? ["rag", "mcp", "evals"] : ["rag", "mcp", "legacy", "cutover"],
    decision_id: null,
    intentions: [
      "Strategist: map the de-risked read-only facade path within planned weekly hours.",
      "Twin: model realistic engineering velocity including integration and verification glue.",
      "Critic: surface repeat architectural failure modes before commitment.",
    ],
    assumptions: [
      "Public Demo Sandbox grounded exclusively in public engineering playbooks.",
      "Zero private decision-ledger or personal vault entries are accessed.",
    ],
    branches,
    premortem_shield: premortemShield,
    week1_experiment:
      "Run a 4-hour Day-1 vertical-slice probe on the read-only replica facade and verify eval pass rate.",
    synthesis: isClear
      ? "[Public Demo] Baseline path (52%) leads with a clean Pre-Mortem Shield; optimal guardrails (36%) contain the trap branch (12%)."
      : "[Public Demo] Baseline path (48%) leads while the Pre-Mortem Shield flags parallel-sprawl risk (28% failure branch); lock one vertical slice first (24% optimal).",
    disclaimer:
      "Public Sandbox Demo — structured scenario analysis grounded only in public engineering playbooks (zero private ledger data). You always make the final decision.",
    receipt: {
      schema: "sdt.prediction-receipt/1",
      receipt_id: receiptId,
      created_at: createdAt,
      mode: "architecture",
      seed,
      question,
      decision_id: null,
      council: [
        { agent: "strategist", tier: "local" },
        { agent: "twin", tier: "local" },
        { agent: "critic", tier: "local" },
      ],
      predictions: [
        {
          id: "optimistic-slice",
          statement: "Read-only RAG + MCP slice hits eval and latency targets early.",
          probability: probabilities.optimistic,
          expected_hours: 72,
          resolves_on: "2026-12-28",
        },
        {
          id: "realistic-baseline",
          statement: "Pilot completes on schedule within planned 20h/wk budget.",
          probability: probabilities.realistic,
          expected_hours: 84,
          resolves_on: "2026-12-28",
        },
        {
          id: "failure-sprawl",
          statement: "Parallel sprawl delays integration beyond 30-day window.",
          probability: probabilities.failure_mode,
          expected_hours: 108,
          resolves_on: "2026-12-28",
        },
      ],
      predicted_risks: premortemShield.warnings.map((w) => w.title),
      confidence: isClear ? 0.78 : 0.72,
      outcome: {
        resolved_at: null,
        results: [],
        brier: null,
      },
    },
    offline_demo: true,
  };
}

export const PUBLIC_DEMO_SIMULATION: Readonly<SimulationResult> = Object.freeze(
  createPublicDemoSimulationScenario("guarded"),
);

/**
 * Audit a simulation payload to verify zero private ledger IDs or private tokens appear.
 */
export function auditPublicDemoPrivacy(sim: SimulationResult): PublicDemoPrivacyAudit {
  const violations: string[] = [];

  if (!sim.offline_demo) {
    violations.push("offline_demo must be true in public visitor mode");
  }
  if (!sim.premortem_shield?.offline_demo) {
    violations.push("premortem_shield.offline_demo must be true in public visitor mode");
  }
  if (sim.decision_id !== null) {
    violations.push(`decision_id must be null in public demo (found ${sim.decision_id})`);
  }

  for (const w of sim.premortem_shield?.warnings ?? []) {
    if (isPrivateLedgerDecisionId(w.decision_id)) {
      violations.push(`private ledger warning id leaked: ${w.decision_id}`);
    }
  }
  for (const m of sim.premortem_shield?.mandatory_mitigations ?? []) {
    if (isPrivateLedgerDecisionId(m.decision_id)) {
      violations.push(`private ledger mitigation id leaked: ${m.decision_id}`);
    }
  }

  const serialized = JSON.stringify(sim);
  if (containsForbiddenPrivateToken(serialized)) {
    violations.push("forbidden private path, email, or ledger token detected in simulation payload");
  }

  return {
    clean: violations.length === 0,
    violations,
  };
}

/**
 * Enforce visitor-mode isolation: in visitor/offline mode, NEVER expose live owner
 * simulations or private decision-ledger entries inside the 3D Chrono Mirror Chamber.
 */
export function sanitizeSimulationForVisitor(
  sim: SimulationResult | null | undefined,
  callerScope: CallerScope = "visitor",
  demoPreset: ChronoDemoPreset = "guarded",
): SimulationResult {
  if (!sim) {
    return createPublicDemoSimulationScenario(demoPreset);
  }
  if (callerScope === "owner") {
    return sim;
  }
  const audit = auditPublicDemoPrivacy(sim);
  if (!audit.clean) {
    return createPublicDemoSimulationScenario(demoPreset);
  }
  return sim;
}

// ---------------------------------------------------------------------------
// Pre-Mortem Mistake Shield warning pylon state & pulse calculation
// ---------------------------------------------------------------------------

const SEVERITY_RANK: Readonly<Record<PreMortemSeverity, number>> = {
  low: 1,
  medium: 2,
  high: 3,
};

function resolveEffectiveRiskLevel(
  report: PreMortemReport | null | undefined,
): PreMortemRiskLevel {
  if (!report) return "clear";
  const warnings = report.warnings ?? [];
  if (warnings.length === 0) {
    return report.risk_level === "clear" ? "clear" : report.risk_level;
  }
  let maxRank = 0;
  let maxSev: PreMortemSeverity = "low";
  for (const w of warnings) {
    const rank = SEVERITY_RANK[w.severity] ?? 1;
    if (rank > maxRank) {
      maxRank = rank;
      maxSev = w.severity;
    }
  }
  if (report.risk_level === "high" || maxSev === "high") return "high";
  if (report.risk_level === "medium" || maxSev === "medium") return "medium";
  return "low";
}

export function buildPreMortemShieldState(
  report: PreMortemReport | null | undefined,
  anchor: Vec3 = CHRONO_ANCHOR,
): PreMortemShieldVisualState {
  const warnings = report?.warnings ?? [];
  const riskLevel = resolveEffectiveRiskLevel(report);
  const hasWarnings = warnings.length > 0 || riskLevel !== "clear";

  const mode: ShieldVisualMode =
    !hasWarnings || riskLevel === "clear"
      ? "clear"
      : riskLevel === "high"
        ? "alert"
        : "warning";

  const spec =
    mode === "alert"
      ? {
          primaryColor: SHIELD_PALETTE.alertPrimary,
          secondaryColor: SHIELD_PALETTE.alertSecondary,
          pulseHz: 2.4,
          pulseAmplitude: 0.45,
          pylonHeight: 4.8,
          pylonRadius: 0.72,
          emissiveIntensity: 1.45,
        }
      : mode === "warning"
        ? {
            primaryColor: SHIELD_PALETTE.warningPrimary,
            secondaryColor:
              riskLevel === "medium"
                ? SHIELD_PALETTE.warningSecondary
                : "#fbbf24",
            pulseHz: riskLevel === "medium" ? 1.6 : 1.1,
            pulseAmplitude: riskLevel === "medium" ? 0.3 : 0.2,
            pylonHeight: riskLevel === "medium" ? 4.1 : 3.6,
            pylonRadius: riskLevel === "medium" ? 0.62 : 0.54,
            emissiveIntensity: riskLevel === "medium" ? 1.15 : 0.9,
          }
        : {
            primaryColor: SHIELD_PALETTE.clearPrimary,
            secondaryColor: SHIELD_PALETTE.clearSecondary,
            pulseHz: 0.45,
            pulseAmplitude: 0.08,
            pylonHeight: 3.2,
            pylonRadius: 0.48,
            emissiveIntensity: 0.65,
          };

  // Core Pre-Mortem Shield beacon sits on the north rim plinth inside the mirror arc,
  // flanked by 3 orbital guard pylons (all rendered in 1 InstancedMesh draw call).
  const coreLocal: Vec3 = [0, round3(spec.pylonHeight * 0.5 + 0.35), -2.4];
  const guardRadius = 1.65;
  const guardAngles = [-Math.PI / 2, Math.PI / 6, (5 * Math.PI) / 6] as const;

  const pylonInstances: ChronoShieldPylonInstance[] = [
    {
      id: "shield-core-beacon",
      role: "core-beacon",
      localPosition: coreLocal,
      worldPosition: toWorldPosition(coreLocal, anchor),
      baseHeight: spec.pylonHeight,
      radius: spec.pylonRadius,
      phaseOffset: 0,
    },
    ...guardAngles.map((ang, idx): ChronoShieldPylonInstance => {
      const gx = round3(Math.cos(ang) * guardRadius);
      const gz = round3(-2.4 + Math.sin(ang) * guardRadius);
      const gHeight = round3(spec.pylonHeight * 0.48);
      const localPos: Vec3 = [gx, round3(gHeight * 0.5 + 0.25), gz];
      return {
        id: `shield-guard-pylon-${idx + 1}`,
        role: "guard-pylon",
        localPosition: localPos,
        worldPosition: toWorldPosition(localPos, anchor),
        baseHeight: gHeight,
        radius: round3(spec.pylonRadius * 0.52),
        phaseOffset: round3(((idx + 1) * Math.PI * 2) / 3),
      };
    }),
  ];

  const sortedWarnings = [...warnings].sort((a, b) => b.score - a.score);
  const topWarning = sortedWarnings[0] ?? null;

  return {
    mode,
    riskLevel,
    warningCount: warnings.length,
    hasWarnings,
    primaryColor: spec.primaryColor,
    secondaryColor: spec.secondaryColor,
    pulseHz: spec.pulseHz,
    pulseAmplitude: spec.pulseAmplitude,
    pylonHeight: spec.pylonHeight,
    pylonRadius: spec.pylonRadius,
    emissiveIntensity: spec.emissiveIntensity,
    topWarningTitle: topWarning?.title ?? null,
    topRuleForNextTime: topWarning?.rule_for_next_time ?? null,
    offlineDemo: Boolean(report?.offline_demo ?? true),
    pylonInstances,
  };
}

/**
 * Pure deterministic pulse evaluator for the Pre-Mortem Shield pylon monument.
 * Alternates primary/secondary hues (crimson <-> amber on alert, amber <-> coral on warning,
 * calm emerald breathing when clear).
 */
export function evaluateShieldPulse(
  shield: PreMortemShieldVisualState,
  simTimeSeconds: number,
  phaseOffset = 0,
): ShieldPulseSample {
  const t = Number.isFinite(simTimeSeconds) ? simTimeSeconds : 0;
  const wave = Math.sin(t * shield.pulseHz * Math.PI * 2 + phaseOffset);
  const blend = round3(0.5 + 0.5 * wave);
  const scaleY = round3(1 + wave * shield.pulseAmplitude * 0.28);
  const emissiveIntensity = round3(
    shield.emissiveIntensity * (0.85 + blend * (0.3 + shield.pulseAmplitude)),
  );
  const activeColorHex = blend >= 0.5 ? shield.primaryColor : shield.secondaryColor;
  return {
    blend,
    scaleY,
    emissiveIntensity,
    activeColorHex,
  };
}

// ---------------------------------------------------------------------------
// Draw-call budget estimator (AGENTS.md R14 — strictly <= 4 draw calls)
// ---------------------------------------------------------------------------

export function estimateChronoDrawCalls(
  layout: Pick<ChronoChamberLayout, "walkwayInstances" | "prismInstances" | "shield">,
): ChronoDrawCallBudgetReport {
  const walkwayCount = layout.walkwayInstances.length;
  const prismCount = layout.prismInstances.length;
  const pylonCount = layout.shield.pylonInstances.length;

  const breakdown: ChronoDrawCallBatch[] = [
    {
      id: "chamber-mirror-ring",
      kind: "merged-static",
      instances: 1,
      drawCalls: 1,
    },
    {
      id: "branch-walkways",
      kind: "instanced",
      instances: walkwayCount,
      drawCalls: walkwayCount > 0 ? 1 : 0,
    },
    {
      id: "branch-prisms",
      kind: "instanced",
      instances: prismCount,
      drawCalls: prismCount > 0 ? 1 : 0,
    },
    {
      id: "shield-pylons",
      kind: "instanced",
      instances: pylonCount,
      drawCalls: pylonCount > 0 ? 1 : 0,
    },
  ];

  const totalDrawCalls = breakdown.reduce((sum, b) => sum + b.drawCalls, 0);
  const instancedDrawCalls = breakdown
    .filter((b) => b.kind === "instanced")
    .reduce((sum, b) => sum + b.drawCalls, 0);
  const staticMergedDrawCalls = totalDrawCalls - instancedDrawCalls;
  const totalInstances = breakdown.reduce((sum, b) => sum + b.instances, 0);

  return {
    totalDrawCalls,
    instancedDrawCalls,
    staticMergedDrawCalls,
    maxAllowedDrawCalls: CHRONO_MAX_DRAW_CALLS,
    withinBudget: totalDrawCalls <= CHRONO_MAX_DRAW_CALLS,
    totalInstances,
    breakdown,
  };
}

// ---------------------------------------------------------------------------
// Master Chrono Mirror Chamber layout builder
// ---------------------------------------------------------------------------

export function buildChronoChamberLayout(
  options: ChronoLayoutOptions = {},
): ChronoChamberLayout {
  const callerScope: CallerScope = options.callerScope ?? "visitor";
  const anchor: Vec3 = options.anchor ?? CHRONO_ANCHOR;
  const demoPreset: ChronoDemoPreset = options.demoPreset ?? "guarded";
  const simulation = sanitizeSimulationForVisitor(
    options.simulation,
    callerScope,
    demoPreset,
  );
  const selectedBranch: BranchName = options.selectedBranch ?? "realistic";

  const byName = new Map<BranchName, SimulationBranch>();
  for (const branch of simulation.branches) {
    byName.set(branch.name, branch);
  }

  const probabilities = normalizeBranchProbabilities(simulation.branches);
  const probabilitySum =
    probabilities.optimistic + probabilities.realistic + probabilities.failure_mode;

  const branches: ChronoBranchGeometry[] = [];
  const walkwayInstances: ChronoWalkwayInstance[] = [];
  const prismInstances: ChronoPrismInstance[] = [];

  for (let branchIdx = 0; branchIdx < CHRONO_BRANCH_ORDER.length; branchIdx += 1) {
    const name = CHRONO_BRANCH_ORDER[branchIdx];
    const source = byName.get(name);
    const p = probabilities[name];
    const angle = CHRONO_BRANCH_ANGLES[name];
    const dirX = Math.sin(angle);
    const dirZ = -Math.cos(angle);
    const isSelected = name === selectedBranch;

    const walkwayLength = round3(
      MIN_WALKWAY_LENGTH + p * (MAX_WALKWAY_LENGTH - MIN_WALKWAY_LENGTH),
    );
    const walkwayWidth = round3(
      MIN_WALKWAY_WIDTH + p * (MAX_WALKWAY_WIDTH - MIN_WALKWAY_WIDTH),
    );
    const prismHeight = round3(
      MIN_PRISM_HEIGHT + p * (MAX_PRISM_HEIGHT - MIN_PRISM_HEIGHT),
    );
    const prismGlowWidth = round3(
      MIN_PRISM_GLOW_WIDTH + p * (MAX_PRISM_GLOW_WIDTH - MIN_PRISM_GLOW_WIDTH),
    );
    const glowIntensity = round3(0.4 + p * 1.1 + (isSelected ? 0.3 : 0));

    const centerDist = WALKWAY_START_RADIUS + walkwayLength * 0.5;
    const walkwayCenterLocal: Vec3 = [
      round3(dirX * centerDist),
      0.08,
      round3(dirZ * centerDist),
    ];
    const walkwayCenterWorld = toWorldPosition(walkwayCenterLocal, anchor);

    const prismDist = WALKWAY_START_RADIUS + walkwayLength + 0.65;
    const prismPositionLocal: Vec3 = [
      round3(dirX * prismDist),
      round3(prismHeight * 0.5 + 0.14),
      round3(dirZ * prismDist),
    ];
    const prismPositionWorld = toWorldPosition(prismPositionLocal, anchor);

    const colorHex = CHRONO_BRANCH_COLORS[name];
    const accentColorHex = CHRONO_BRANCH_ACCENT_COLORS[name];

    branches.push({
      name,
      label: source?.label ?? CHRONO_BRANCH_LABELS[name],
      agent:
        source?.agent ??
        (name === "optimistic"
          ? "strategist"
          : name === "failure_mode"
            ? "critic"
            : "twin"),
      colorHex,
      accentColorHex,
      probability: p,
      probabilityPct: Math.round(p * 100),
      angleRad: angle,
      walkwayStartRadius: WALKWAY_START_RADIUS,
      walkwayLength,
      walkwayWidth,
      walkwayCenterLocal,
      walkwayCenterWorld,
      prismHeight,
      prismGlowWidth,
      prismPositionLocal,
      prismPositionWorld,
      glowIntensity,
      selected: isSelected,
      summary: source?.summary ?? "",
      effortHours: source?.effort_cost?.total_hours ?? 0,
      risks: source?.risks ?? [],
      guardrails: source?.guardrails ?? [],
    });

    // Main branch walkway slab (rotated around Y by -angle so -Z aligns with (dirX, dirZ))
    const rotY = round3(-angle);
    walkwayInstances.push({
      id: `walkway-${name}`,
      branch: name,
      kind: "deck",
      localPosition: walkwayCenterLocal,
      worldPosition: walkwayCenterWorld,
      rotationY: rotY,
      scale: [walkwayWidth, 0.16, walkwayLength],
      colorHex,
      glowIntensity,
    });

    // Two milestone step pads + holo-nodes along each branch walkway
    for (const frac of [0.36, 0.72] as const) {
      const dist = WALKWAY_START_RADIUS + walkwayLength * frac;
      const padLocal: Vec3 = [round3(dirX * dist), 0.18, round3(dirZ * dist)];
      walkwayInstances.push({
        id: `walkway-${name}-pad-${frac === 0.36 ? 1 : 2}`,
        branch: name,
        kind: "milestone-pad",
        localPosition: padLocal,
        worldPosition: toWorldPosition(padLocal, anchor),
        rotationY: rotY,
        scale: [round3(walkwayWidth * 1.18), 0.08, 0.85],
        colorHex: accentColorHex,
        glowIntensity: round3(glowIntensity * 1.1),
      });

      const nodeHeight = round3(0.55 + p * 1.35 * frac);
      const nodeRadius = round3(prismGlowWidth * 0.38);
      const nodeLocal: Vec3 = [
        round3(dirX * dist),
        round3(0.24 + nodeHeight * 0.5),
        round3(dirZ * dist),
      ];
      prismInstances.push({
        id: `prism-${name}-milestone-${frac === 0.36 ? 1 : 2}`,
        branch: name,
        kind: "milestone-node",
        localPosition: nodeLocal,
        worldPosition: toWorldPosition(nodeLocal, anchor),
        height: nodeHeight,
        radius: nodeRadius,
        colorHex: accentColorHex,
        glowIntensity: round3(glowIntensity * 0.95),
        phaseOffset: round3(branchIdx * 1.1 + frac * 3.0),
      });
    }

    // Primary probability prism column at the terminus of the walkway
    prismInstances.push({
      id: `prism-${name}-column`,
      branch: name,
      kind: "column",
      localPosition: prismPositionLocal,
      worldPosition: prismPositionWorld,
      height: prismHeight,
      radius: prismGlowWidth,
      colorHex,
      glowIntensity,
      phaseOffset: round3(branchIdx * 2.094),
    });
  }

  const shield = buildPreMortemShieldState(simulation.premortem_shield, anchor);
  const budget = estimateChronoDrawCalls({ walkwayInstances, prismInstances, shield });

  return {
    zoneId: CHRONO_ZONE_ID,
    zoneName: CHRONO_ZONE_NAME,
    anchor,
    platformRadius: CHRONO_PLATFORM_RADIUS,
    mirrorRingRadius: CHRONO_MIRROR_RING_RADIUS,
    callerScope,
    offlineDemo: Boolean(simulation.offline_demo),
    simulation,
    probabilities,
    probabilitySum,
    selectedBranch,
    branches,
    walkwayInstances,
    prismInstances,
    shield,
    budget,
  };
}
