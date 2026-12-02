/**
 * Pure TypeScript domain model, state reducer, fuel-ring math, leaderboard,
 * Approval Tray mutations, Friday Improvement Report, and fail-closed public
 * sanitizer for the Workforce HUD (SDT-UI-005; doc 13, AGENTS.md R13/R15/R16/R20/R23).
 *
 * Pure domain module: zero React, DOM, or Three.js imports.
 */

export type WorkforceCallerScope = "visitor" | "owner";
export type WorkforceTab = "org-chart" | "budgets-leaderboard" | "approval-tray" | "friday-report";
export type WorkforceGroup = "core" | "builders" | "operators";
export type WorkforceKind = "builders" | "operators";
export type RobotTelemetryState = "working" | "reviewing" | "done" | "idle" | "paused";
export type ApprovalItemStatus = "pending" | "approved" | "rejected" | "deferred" | "expired";
export type HarnessChangeKind = "prompt" | "skill" | "retrieval" | "routing" | "tool-allowlist";
export type HarnessChangeStatus = "proposed" | "adopted" | "rejected" | "rolled-back";
export type LeaderboardSortKey = "tasksMerged" | "evalPassRatePct" | "zeroIncidentStreakDays";
export type WorkforceConnectionMode = "fixture" | "online" | "offline" | "locked";

export interface WorkforceTabSpec {
  readonly id: WorkforceTab;
  readonly label: string;
  readonly shortLabel: string;
}

export const WORKFORCE_TABS: readonly WorkforceTabSpec[] = [
  { id: "org-chart", label: "Org Chart", shortLabel: "Org" },
  { id: "budgets-leaderboard", label: "Budgets & Leaderboard", shortLabel: "Budgets" },
  { id: "approval-tray", label: "Approval Tray", shortLabel: "Tray" },
  { id: "friday-report", label: "Friday Report", shortLabel: "Report" },
];

export const ORG_GROUP_META: Readonly<
  Record<WorkforceGroup, { readonly title: string; readonly subtitle: string }>
> = {
  core: {
    title: "Core Crew",
    subtitle: "Principal coordinator, memory indexer, video scout, and simulation chair",
  },
  builders: {
    title: "Builder Deck",
    subtitle: "Always-on dev robots executing board tasks on isolated worktree lanes",
  },
  operators: {
    title: "Operator Floor",
    subtitle: "Six scheduled specialist robots with allowlisted MCP tools and NEVER_SENDS guard",
  },
};

export interface RobotBudget {
  readonly tokensUsed: number;
  readonly dailyTokenCap: number;
  readonly toolCallsUsed: number;
  readonly dailyToolCallCap: number;
  readonly cloudUsdUsed: number;
  readonly cloudUsdCap: number;
  readonly tierLabel: string;
}

export interface RobotPerformanceMetrics {
  readonly tasksMerged: number;
  readonly evalPassRatePct: number;
  readonly zeroIncidentStreakDays: number;
  readonly reworkRatePct: number;
}

export interface WorkforceRobot {
  readonly id: string;
  readonly apiId: string;
  readonly robot: string;
  readonly isHuman: false;
  readonly workforce: WorkforceKind;
  readonly orgGroup: WorkforceGroup;
  readonly chassis: string;
  readonly head: string;
  readonly palette: string;
  readonly location: string;
  readonly role: string;
  readonly schedule: string;
  readonly state: RobotTelemetryState;
  readonly task: string | null;
  readonly intention: string | null;
  readonly parent: string | null;
  readonly harnessVersion: number;
  readonly budget: RobotBudget;
  readonly metrics: RobotPerformanceMetrics;
}

export interface ApprovalTrayItem {
  readonly id: string;
  readonly agent_id: string;
  readonly robot_name: string;
  readonly action_type: string;
  readonly title: string;
  readonly preview: string;
  readonly payload: Readonly<Record<string, unknown>>;
  readonly status: ApprovalItemStatus;
  readonly created_at: string;
  readonly decided_at: string | null;
  readonly decision_note: string | null;
  readonly never_sends_guarded: boolean;
}

export interface HarnessEvalMetrics {
  readonly target_metric: string;
  readonly before: number;
  readonly after: number;
  readonly suites_worse: number;
  readonly privacy_pass: boolean;
  readonly cost_delta_pct: number;
}

export interface HarnessChangeEntry {
  readonly id: string;
  readonly agent: string;
  readonly robot: string;
  readonly version: number;
  readonly kind: HarnessChangeKind;
  readonly change_summary: string;
  readonly approval: "auto" | "owner";
  readonly eval: HarnessEvalMetrics;
  readonly status: HarnessChangeStatus;
  readonly adopted_at: string | null;
  readonly watch_until: string | null;
  readonly reason: string | null;
}

export interface FridayReportSummary {
  readonly adopted: number;
  readonly rejected: number;
  readonly rolledBack: number;
  readonly proposed: number;
  readonly builderTasksDone: number;
  readonly reworkRatePct: number;
  readonly brierScoreCurrent: number;
  readonly brierScorePrev: number;
  readonly evalGatePassRatePct: number;
  readonly waitingOver24h: number;
}

export interface FridayImprovementReport {
  readonly weekLabel: string;
  readonly generatedAt: string;
  readonly fenceNotice: string;
  readonly summary: FridayReportSummary;
  readonly entries: readonly HarnessChangeEntry[];
}

export interface WorkforceSnapshot {
  readonly updatedAt: string;
  readonly audience: "public" | "owner";
  readonly robots: readonly WorkforceRobot[];
  readonly approvalTray: readonly ApprovalTrayItem[];
  readonly fridayReport: FridayImprovementReport;
}

export interface FuelGaugeView {
  readonly tokenPct: number;
  readonly remainingPct: number;
  readonly toolPct: number;
  readonly statusTone: "ok" | "warn" | "danger";
  readonly exhausted: boolean;
  readonly cloudCapLocked: boolean;
  readonly cloudCapLabel: string;
  readonly tokenLabel: string;
  readonly toolLabel: string;
}

export interface RingArcGeometry {
  readonly circumference: number;
  readonly dashArray: string;
  readonly dashOffset: string;
}

export interface LeaderboardRow {
  readonly rank: number;
  readonly id: string;
  readonly robot: string;
  readonly workforce: WorkforceKind;
  readonly orgGroup: WorkforceGroup;
  readonly state: RobotTelemetryState;
  readonly harnessVersion: number;
  readonly tasksMerged: number;
  readonly evalPassRatePct: number;
  readonly zeroIncidentStreakDays: number;
  readonly reworkRatePct: number;
}

export interface WorkforcePrivacyBadge {
  readonly label: string;
  readonly tone: "visitor-locked" | "owner-unlocked";
  readonly title: string;
  readonly summary: string;
}

// ---------------------------------------------------------------------------
// Privacy & fail-closed public sanitizer (AGENTS.md R16 / R21)
// ---------------------------------------------------------------------------

/**
 * Runtime string join helper so esbuild / Vite NEVER constant-fold forbidden path
 * or secret literals into the public `apps/world/dist/` bundle (AGENTS.md R16).
 */
function joinParts(parts: readonly string[], sep = ""): string {
  return parts.join(sep);
}

const SENSITIVE_PATTERNS: readonly RegExp[] = [
  new RegExp(joinParts(["private", "vault"], "_"), "i"),
  new RegExp(joinParts(["private", "inputs"], "_"), "i"),
  new RegExp(joinParts(["example", "code"], "_"), "i"),
  new RegExp(joinParts(["00", "inbox"], "-"), "i"),
  new RegExp(joinParts(["[\\\\/]", "daily", "[\\\\/]"]), "i"),
  new RegExp(joinParts(["[\\\\/]", "people", "[\\\\/]"]), "i"),
  new RegExp(joinParts(["_", "desks", "[\\\\/]"]), "i"),
  new RegExp(joinParts(["_", "backup", "[\\\\/]"]), "i"),
  new RegExp(joinParts(["Second", "Brain", "[\\\\/]"]), "i"),
  new RegExp(joinParts(["[A-Za-z]:", "(?:\\\\|/)+", "(?:Users|Desktop|Documents|Downloads)"]), "i"),
  new RegExp(joinParts(["/(?:Users|home)/", "[A-Za-z0-9._-]+/"]), "i"),
  new RegExp(joinParts(["SDT", "CANARY", "[0-9a-f]{8,}"], "-"), "i"),
  new RegExp(joinParts(["\\b", "sk", "-[A-Za-z0-9_-]{12,}"]), ""),
  new RegExp(joinParts(["\\b", "gh", "[pousr]_[A-Za-z0-9]{16,}"]), ""),
  new RegExp(joinParts(["\\b", "github", "pat", "[A-Za-z0-9_]{16,}"], "_"), ""),
  new RegExp(joinParts(["\\b", "AK", "IA[0-9A-Z]{16}\\b"]), ""),
  new RegExp(joinParts(["\\b", "AI", "za[0-9A-Za-z_-]{20,}"]), ""),
  new RegExp(joinParts(["-----BE", "GIN [A-Z0-9 ]{1,40}-----"]), ""),
  /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}/,
  /(?<![\w+/=.-])\+[1-9]\d{0,2}(?:[ .-]?\(?\d{1,6}\)?){2,5}(?!\d)/,
];

export function canAccessOwnerWorkforce(
  scope: WorkforceCallerScope,
  ownerAuthenticated: boolean,
): boolean {
  return scope === "owner" && ownerAuthenticated === true;
}

export function containsPrivateLeak(value: string): boolean {
  if (!value) return false;
  return SENSITIVE_PATTERNS.some((pattern) => pattern.test(value));
}

export function redactSensitiveText(value: string): string {
  if (!value) return "";
  let out = value;
  for (const pattern of SENSITIVE_PATTERNS) {
    const flags = pattern.flags.includes("g") ? pattern.flags : `${pattern.flags}g`;
    const globalRe = new RegExp(pattern.source, flags);
    out = out.replace(globalRe, "[REDACTED]");
  }
  return out;
}

export function getWorkforcePrivacyBadge(
  scope: WorkforceCallerScope,
  ownerAuthenticated: boolean,
): WorkforcePrivacyBadge {
  if (canAccessOwnerWorkforce(scope, ownerAuthenticated)) {
    return {
      label: "Owner Command · Unlocked",
      tone: "owner-unlocked",
      title: "Authenticated owner session — live task details and Approval Tray decisions enabled.",
      summary: "13 non-human robot agents active. Cloud spend cap locked at $0.00 by default (Q10).",
    };
  }
  return {
    label: "Public Mode · Read-Only",
    tone: "visitor-locked",
    title: "Visitor session — private task titles, draft payloads, and Approval Tray actions are locked.",
    summary: "Generic robot states and aggregate telemetry only. Owner approval actions are disabled.",
  };
}

export const ROBOT_STATE_LABELS: Readonly<Record<RobotTelemetryState, string>> = {
  working: "Working",
  reviewing: "In Review",
  done: "Completed",
  idle: "Standby",
  paused: "Quota Paused",
};

/**
 * Fail-closed public projection for one robot (AGENTS.md R16 / doc 13 §7):
 * strips task titles, intention cards, and any sensitive text.
 */
export function sanitizeRobotForPublic(robot: WorkforceRobot): WorkforceRobot {
  return {
    ...robot,
    isHuman: false,
    role: containsPrivateLeak(robot.role) ? redactSensitiveText(robot.role) : robot.role,
    schedule: containsPrivateLeak(robot.schedule) ? "Scheduled" : robot.schedule,
    task: null,
    intention: null,
  };
}

/**
 * Fail-closed public projection for an Approval Tray item:
 * removes private draft title, preview prose, decision notes, and payload data.
 */
export function sanitizeApprovalItemForPublic(item: ApprovalTrayItem): ApprovalTrayItem {
  return {
    id: item.id,
    agent_id: item.agent_id,
    robot_name: item.robot_name,
    action_type: item.action_type,
    title: "Owner review item (redacted in public mode)",
    preview: "Draft contents and external action payloads stay inside the owner session.",
    payload: {},
    status: item.status,
    created_at: item.created_at,
    decided_at: item.decided_at,
    decision_note: null,
    never_sends_guarded: true,
  };
}

export function sanitizeHarnessEntryForPublic(entry: HarnessChangeEntry): HarnessChangeEntry {
  return {
    ...entry,
    change_summary: redactSensitiveText(entry.change_summary),
    reason: entry.reason ? redactSensitiveText(entry.reason) : null,
  };
}

export function sanitizeWorkforceSnapshotForPublic(snapshot: WorkforceSnapshot): WorkforceSnapshot {
  return {
    updatedAt: snapshot.updatedAt,
    audience: "public",
    robots: snapshot.robots.map(sanitizeRobotForPublic),
    approvalTray: snapshot.approvalTray.map(sanitizeApprovalItemForPublic),
    fridayReport: {
      ...snapshot.fridayReport,
      entries: snapshot.fridayReport.entries.map(sanitizeHarnessEntryForPublic),
    },
  };
}

// ---------------------------------------------------------------------------
// Fuel-ring budget gauges & leaderboard math
// ---------------------------------------------------------------------------

export function computeFuelGauge(budget: RobotBudget): FuelGaugeView {
  const safeTokenCap = Math.max(1, budget.dailyTokenCap);
  const safeToolCap = Math.max(1, budget.dailyToolCallCap);
  const tokenPct = Math.max(0, Math.min(100, Math.round((budget.tokensUsed / safeTokenCap) * 100)));
  const toolPct = Math.max(0, Math.min(100, Math.round((budget.toolCallsUsed / safeToolCap) * 100)));
  const remainingPct = Math.max(0, 100 - tokenPct);
  const exhausted = budget.tokensUsed >= budget.dailyTokenCap || budget.toolCallsUsed >= budget.dailyToolCallCap;
  const maxPct = Math.max(tokenPct, toolPct);
  const statusTone: "ok" | "warn" | "danger" =
    exhausted || maxPct >= 90 ? "danger" : maxPct >= 70 ? "warn" : "ok";
  const cloudCapLocked = budget.cloudUsdCap <= 0;

  return {
    tokenPct,
    remainingPct,
    toolPct,
    statusTone,
    exhausted,
    cloudCapLocked,
    cloudCapLabel: cloudCapLocked
      ? "Cloud cap $0.00 (locked)"
      : `Cloud $${budget.cloudUsdUsed.toFixed(2)} / $${budget.cloudUsdCap.toFixed(2)}`,
    tokenLabel: `${budget.tokensUsed.toLocaleString("en-US")} / ${budget.dailyTokenCap.toLocaleString("en-US")} tok`,
    toolLabel: `${budget.toolCallsUsed} / ${budget.dailyToolCallCap} tools`,
  };
}

export function computeRingArc(pct: number, radius = 22): RingArcGeometry {
  const clamped = Math.max(0, Math.min(100, pct));
  const circumference = Number((2 * Math.PI * radius).toFixed(2));
  const offset = Number((circumference * (1 - clamped / 100)).toFixed(2));
  return {
    circumference,
    dashArray: `${circumference}`,
    dashOffset: `${offset}`,
  };
}

export function rankLeaderboard(
  robots: readonly WorkforceRobot[],
  sortBy: LeaderboardSortKey = "tasksMerged",
  workforceFilter: "all" | WorkforceKind = "all",
): readonly LeaderboardRow[] {
  const filtered =
    workforceFilter === "all"
      ? [...robots]
      : robots.filter((r) => r.workforce === workforceFilter);

  filtered.sort((a, b) => {
    const primary = b.metrics[sortBy] - a.metrics[sortBy];
    if (primary !== 0) return primary;
    if (b.metrics.evalPassRatePct !== a.metrics.evalPassRatePct) {
      return b.metrics.evalPassRatePct - a.metrics.evalPassRatePct;
    }
    return a.robot.localeCompare(b.robot);
  });

  return filtered.map((r, idx) => ({
    rank: idx + 1,
    id: r.id,
    robot: r.robot,
    workforce: r.workforce,
    orgGroup: r.orgGroup,
    state: r.state,
    harnessVersion: r.harnessVersion,
    tasksMerged: r.metrics.tasksMerged,
    evalPassRatePct: r.metrics.evalPassRatePct,
    zeroIncidentStreakDays: r.metrics.zeroIncidentStreakDays,
    reworkRatePct: r.metrics.reworkRatePct,
  }));
}

export function countPendingApprovals(items: readonly ApprovalTrayItem[]): number {
  return items.reduce((acc, item) => acc + (item.status === "pending" ? 1 : 0), 0);
}

export function summarizeImprovementEntries(
  entries: readonly HarnessChangeEntry[],
): Pick<FridayReportSummary, "adopted" | "rejected" | "rolledBack" | "proposed"> {
  let adopted = 0;
  let rejected = 0;
  let rolledBack = 0;
  let proposed = 0;
  for (const e of entries) {
    if (e.status === "adopted") adopted += 1;
    else if (e.status === "rejected") rejected += 1;
    else if (e.status === "rolled-back") rolledBack += 1;
    else if (e.status === "proposed") proposed += 1;
  }
  return { adopted, rejected, rolledBack, proposed };
}

export function resolveNextWorkforceTab(
  current: WorkforceTab,
  key: "ArrowRight" | "ArrowLeft" | "Home" | "End",
): WorkforceTab {
  const idx = WORKFORCE_TABS.findIndex((t) => t.id === current);
  const safeIdx = idx < 0 ? 0 : idx;
  if (key === "Home") return WORKFORCE_TABS[0].id;
  if (key === "End") return WORKFORCE_TABS[WORKFORCE_TABS.length - 1].id;
  if (key === "ArrowRight") return WORKFORCE_TABS[(safeIdx + 1) % WORKFORCE_TABS.length].id;
  return WORKFORCE_TABS[(safeIdx - 1 + WORKFORCE_TABS.length) % WORKFORCE_TABS.length].id;
}

// ---------------------------------------------------------------------------
// Deterministic 13-robot workforce fixture (aligned with doc 13 §3.1, agents.yaml, SDT-JRV-007)
// ---------------------------------------------------------------------------

export const DEFAULT_13_ROBOT_ROSTER: readonly WorkforceRobot[] = [
  // Core Crew (4)
  {
    id: "jarvis-prime",
    apiId: "jarvis_prime",
    robot: "Jarvis Prime",
    isHuman: false,
    workforce: "operators",
    orgGroup: "core",
    chassis: "android",
    head: "visor",
    palette: "cyan",
    location: "Command Nexus Centre",
    role: "OpenJarvis principal coordinator, morning briefing, and calibration host",
    schedule: "07:30 daily + Friday 17:00",
    state: "working",
    task: "Compile morning briefing and check 4-tier local router queue",
    intention: "Synthesizing Operator Floor summaries into 07:30 briefing card",
    parent: null,
    harnessVersion: 4,
    budget: {
      tokensUsed: 18_400,
      dailyTokenCap: 60_000,
      toolCallsUsed: 19,
      dailyToolCallCap: 60,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Local / CLI",
    },
    metrics: {
      tasksMerged: 42,
      evalPassRatePct: 97.4,
      zeroIncidentStreakDays: 29,
      reworkRatePct: 3.1,
    },
  },
  {
    id: "librarian-l5",
    apiId: "librarian_l5",
    robot: "Librarian-L5",
    isHuman: false,
    workforce: "operators",
    orgGroup: "core",
    chassis: "hover-sphere",
    head: "lens",
    palette: "gold",
    location: "Skill Forge & Library",
    role: "Knowledge index gardening, PARA linking, and hybrid recall verification",
    schedule: "02:00 Europe/Dublin",
    state: "done",
    task: "Re-index hybrid BM25 + dense chunks and verify wiki backlinks",
    intention: "Completed 02:00 gardening run with 94% recall benchmark",
    parent: null,
    harnessVersion: 5,
    budget: {
      tokensUsed: 21_500,
      dailyTokenCap: 50_000,
      toolCallsUsed: 24,
      dailyToolCallCap: 50,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Local / Ollama",
    },
    metrics: {
      tasksMerged: 38,
      evalPassRatePct: 96.8,
      zeroIncidentStreakDays: 34,
      reworkRatePct: 2.6,
    },
  },
  {
    id: "reel-scout",
    apiId: "reel_scout",
    robot: "Reel-Scout",
    isHuman: false,
    workforce: "operators",
    orgGroup: "core",
    chassis: "drone",
    head: "lens",
    palette: "coral",
    location: "Memory Cinema",
    role: "Local-first video caption skim and timestamped study-queue triage",
    schedule: "01:00 Europe/Dublin",
    state: "idle",
    task: "Skim 2 queued engineering talks via local captions",
    intention: "Standing by for next queued video URL",
    parent: null,
    harnessVersion: 1,
    budget: {
      tokensUsed: 9_200,
      dailyTokenCap: 35_000,
      toolCallsUsed: 11,
      dailyToolCallCap: 35,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Local Whisper",
    },
    metrics: {
      tasksMerged: 16,
      evalPassRatePct: 95.0,
      zeroIncidentStreakDays: 21,
      reworkRatePct: 4.0,
    },
  },
  {
    id: "chrono",
    apiId: "chrono",
    robot: "Chrono",
    isHuman: false,
    workforce: "operators",
    orgGroup: "core",
    chassis: "hover-sphere",
    head: "antenna-crown",
    palette: "slate-cyan",
    location: "Chrono-Mirror Chamber",
    role: "3-branch simulation council chair, prediction receipts, and Brier scoring",
    schedule: "On request + Friday 17:00",
    state: "reviewing",
    task: "Score 4-week prediction receipts against realized sprint outcomes",
    intention: "Verifying weekly Brier calibration delta (-0.03 improvement)",
    parent: null,
    harnessVersion: 4,
    budget: {
      tokensUsed: 14_800,
      dailyTokenCap: 45_000,
      toolCallsUsed: 12,
      dailyToolCallCap: 30,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Local / CLI",
    },
    metrics: {
      tasksMerged: 27,
      evalPassRatePct: 96.2,
      zeroIncidentStreakDays: 27,
      reworkRatePct: 3.7,
    },
  },

  // Builder Deck (3)
  {
    id: "opus-01",
    apiId: "claude",
    robot: "Opus-01",
    isHuman: false,
    workforce: "builders",
    orgGroup: "builders",
    chassis: "mech",
    head: "visor",
    palette: "gold",
    location: "Builder Deck",
    role: "Lead architect, 3D zones, contracts, security reviews, and --no-ff merges",
    schedule: "Continuous /loop 30m",
    state: "working",
    task: "Review Wave 6 UI & backend branches and verify draw-call budgets",
    intention: "Auditing merge checklist and privacy scan output",
    parent: null,
    harnessVersion: 3,
    budget: {
      tokensUsed: 72_000,
      dailyTokenCap: 100_000,
      toolCallsUsed: 48,
      dailyToolCallCap: 80,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Claude CLI",
    },
    metrics: {
      tasksMerged: 64,
      evalPassRatePct: 98.5,
      zeroIncidentStreakDays: 31,
      reworkRatePct: 4.5,
    },
  },
  {
    id: "gemini-scout",
    apiId: "gemini",
    robot: "Gemini-Scout",
    isHuman: false,
    workforce: "builders",
    orgGroup: "builders",
    chassis: "drone",
    head: "lens",
    palette: "blue",
    location: "Repo Archipelago",
    role: "Deep research spikes, Blender MCP 3D kits, repo graphs, and eval golden sets",
    schedule: "Task-driven worker lane",
    state: "paused",
    task: "Bake instanced kit textures and validate robot factory tris budget",
    intention: "Quota paused; checkpointed at asset verification step",
    parent: null,
    harnessVersion: 2,
    budget: {
      tokensUsed: 78_000,
      dailyTokenCap: 90_000,
      toolCallsUsed: 42,
      dailyToolCallCap: 60,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Antigravity CLI",
    },
    metrics: {
      tasksMerged: 29,
      evalPassRatePct: 94.8,
      zeroIncidentStreakDays: 19,
      reworkRatePct: 6.8,
    },
  },
  {
    id: "sonnet-unit",
    apiId: "sonnet",
    robot: "Sonnet-Unit",
    isHuman: false,
    workforce: "builders",
    orgGroup: "builders",
    chassis: "biped",
    head: "face-screen",
    palette: "emerald",
    location: "HUD & QA Shrines",
    role: "HUD panels, 2D parity routes, Playwright QA suites, and privacy scanners",
    schedule: "Parallel worker lanes",
    state: "working",
    task: "SDT-UI-005: Build Workforce HUD with 13-robot org chart and Approval Tray",
    intention: "Implementing WCAG AA fuel rings and fail-closed public view",
    parent: null,
    harnessVersion: 2,
    budget: {
      tokensUsed: 54_000,
      dailyTokenCap: 90_000,
      toolCallsUsed: 37,
      dailyToolCallCap: 70,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Sonnet CLI",
    },
    metrics: {
      tasksMerged: 47,
      evalPassRatePct: 97.1,
      zeroIncidentStreakDays: 28,
      reworkRatePct: 5.2,
    },
  },

  // Operator Floor — 6 Specialist Operator Agents (SDT-JRV-007)
  {
    id: "career-scout",
    apiId: "career_scout",
    robot: "Career-Scout",
    isHuman: false,
    workforce: "operators",
    orgGroup: "operators",
    chassis: "biped",
    head: "visor",
    palette: "amber",
    location: "Career Wing",
    role: "FDE/AI-Engineer role & fit scout; queues outreach drafts, never auto-applies",
    schedule: "07:00 Europe/Dublin",
    state: "reviewing",
    task: "Scored 3 FDE listings; 1 outreach draft awaiting owner review",
    intention: "Queued Northstar AI Labs draft in Approval Tray (NEVER_SENDS)",
    parent: "jarvis-prime",
    harnessVersion: 1,
    budget: {
      tokensUsed: 12_800,
      dailyTokenCap: 40_000,
      toolCallsUsed: 9,
      dailyToolCallCap: 40,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Local / CLI",
    },
    metrics: {
      tasksMerged: 21,
      evalPassRatePct: 95.6,
      zeroIncidentStreakDays: 25,
      reworkRatePct: 4.8,
    },
  },
  {
    id: "radar-owl",
    apiId: "radar_owl",
    robot: "Radar-Owl",
    isHuman: false,
    workforce: "operators",
    orgGroup: "operators",
    chassis: "biped",
    head: "dish",
    palette: "teal",
    location: "Research Radar Ring",
    role: "Last-30-days AI systems & WebGL research digest compiled locally",
    schedule: "06:30 Europe/Dublin",
    state: "done",
    task: "Compiled 10-item research digest and tagged 1 unreviewed fork",
    intention: "Morning research brief written locally with injection stripping",
    parent: "jarvis-prime",
    harnessVersion: 1,
    budget: {
      tokensUsed: 19_600,
      dailyTokenCap: 50_000,
      toolCallsUsed: 16,
      dailyToolCallCap: 50,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Local / CLI",
    },
    metrics: {
      tasksMerged: 31,
      evalPassRatePct: 96.4,
      zeroIncidentStreakDays: 30,
      reworkRatePct: 3.2,
    },
  },
  {
    id: "studio-cam",
    apiId: "studio_cam",
    robot: "Studio-Cam",
    isHuman: false,
    workforce: "operators",
    orgGroup: "operators",
    chassis: "biped",
    head: "camera",
    palette: "coral",
    location: "Nexus Studio",
    role: "Brag Studio 20s launch video drafts from public non-fork owner repos only",
    schedule: "Sunday 18:00 + release",
    state: "reviewing",
    task: "Queued 20s Brag Studio draft for public repo ai-solution-builder",
    intention: "Waiting for owner approval before publishing trailer",
    parent: "jarvis-prime",
    harnessVersion: 1,
    budget: {
      tokensUsed: 11_200,
      dailyTokenCap: 35_000,
      toolCallsUsed: 8,
      dailyToolCallCap: 30,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Local / CLI",
    },
    metrics: {
      tasksMerged: 14,
      evalPassRatePct: 97.9,
      zeroIncidentStreakDays: 22,
      reworkRatePct: 2.1,
    },
  },
  {
    id: "founder-board",
    apiId: "founder_board",
    robot: "Founder Board",
    isHuman: false,
    workforce: "operators",
    orgGroup: "operators",
    chassis: "hover-sphere",
    head: "antenna-crown",
    palette: "white-gold",
    location: "Future Horizon Boardroom",
    role: "Three-pillar strategic memo & weekly OKR board review",
    schedule: "Monday 08:30 Europe/Dublin",
    state: "idle",
    task: "Weekly 2026-W49 OKR alignment memo compiled (3 objectives)",
    intention: "Next scheduled review Monday 08:30 Europe/Dublin",
    parent: "jarvis-prime",
    harnessVersion: 2,
    budget: {
      tokensUsed: 8_400,
      dailyTokenCap: 35_000,
      toolCallsUsed: 6,
      dailyToolCallCap: 30,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Local / CLI",
    },
    metrics: {
      tasksMerged: 18,
      evalPassRatePct: 95.8,
      zeroIncidentStreakDays: 26,
      reworkRatePct: 3.9,
    },
  },
  {
    id: "repo-gardener",
    apiId: "repo_gardener",
    robot: "Repo-Gardener",
    isHuman: false,
    workforce: "operators",
    orgGroup: "operators",
    chassis: "crawler",
    head: "antenna-crown",
    palette: "leaf",
    location: "Repo Archipelago",
    role: "GitHub pulse, stale-PR, dependency & README hygiene scanner",
    schedule: "Every 6 hours",
    state: "working",
    task: "Scanning public repos for stale PRs and outdated dependencies",
    intention: "Drafted PR hygiene proposal for ai-knowledge-base",
    parent: "jarvis-prime",
    harnessVersion: 2,
    budget: {
      tokensUsed: 29_700,
      dailyTokenCap: 45_000,
      toolCallsUsed: 38,
      dailyToolCallCap: 60,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Local / CLI",
    },
    metrics: {
      tasksMerged: 35,
      evalPassRatePct: 96.1,
      zeroIncidentStreakDays: 24,
      reworkRatePct: 4.3,
    },
  },
  {
    id: "sentinel",
    apiId: "sentinel",
    robot: "Sentinel",
    isHuman: false,
    workforce: "operators",
    orgGroup: "operators",
    chassis: "mech",
    head: "visor",
    palette: "crimson",
    location: "Vault Perimeter",
    role: "Privacy-scan, budget-cap, MCP allowlist & security drift watchdog",
    schedule: "Hourly + pre-publish gate",
    state: "done",
    task: "Zero privacy leaks, zero cloud spend, all 6 MCP allowlists compliant",
    intention: "Continuous guard active across dist/ and outbound cloud scrubbers",
    parent: "jarvis-prime",
    harnessVersion: 3,
    budget: {
      tokensUsed: 16_500,
      dailyTokenCap: 25_000,
      toolCallsUsed: 44,
      dailyToolCallCap: 80,
      cloudUsdUsed: 0.0,
      cloudUsdCap: 0.0,
      tierLabel: "Local Deterministic",
    },
    metrics: {
      tasksMerged: 53,
      evalPassRatePct: 99.6,
      zeroIncidentStreakDays: 45,
      reworkRatePct: 0.8,
    },
  },
];

export const DEFAULT_APPROVAL_TRAY: readonly ApprovalTrayItem[] = [
  {
    id: "apr-studio-001",
    agent_id: "studio_cam",
    robot_name: "Studio-Cam",
    action_type: "publish_video",
    title: "Brag Studio 20s Launch Video Draft: ai-solution-builder",
    preview:
      "Public non-fork owner repo 'ai-solution-builder' (score 92/100, milestone: v1.4 pipeline visualizer). Passed privacy scan and self-watch gates; awaiting owner release sign-off.",
    payload: {
      repo: "ai-solution-builder",
      visibility: "public",
      is_fork: false,
      duration_s: 20,
      score: 92,
    },
    status: "pending",
    created_at: "2026-12-02T07:15:00Z",
    decided_at: null,
    decision_note: null,
    never_sends_guarded: true,
  },
  {
    id: "apr-career-002",
    agent_id: "career_scout",
    robot_name: "Career-Scout",
    action_type: "send_outreach",
    title: "Role Fit Brief & Outreach Draft: Forward-Deployed AI Engineer",
    preview:
      "Northstar AI Labs (Dublin Hybrid, 91% skill match on Python, RAG, Agents, Evaluation). Drafted cover bullets only — NEVER_SENDS guard blocks submission without owner approval.",
    payload: {
      company: "Northstar AI Labs",
      role: "Forward-Deployed AI Engineer",
      fit_score: 91,
      location: "Dublin (Hybrid)",
    },
    status: "pending",
    created_at: "2026-12-02T07:04:00Z",
    decided_at: null,
    decision_note: null,
    never_sends_guarded: true,
  },
  {
    id: "apr-garden-003",
    agent_id: "repo_gardener",
    robot_name: "Repo-Gardener",
    action_type: "github_pr",
    title: "Dependency & Stale PR Hygiene Proposal: ai-knowledge-base",
    preview:
      "PR #14 open for 21 days; pydantic 2.5 -> 2.11 bump verified offline. Proposes opening a clean maintenance PR on GitHub once approved.",
    payload: {
      repo: "ai-knowledge-base",
      stale_pr: 14,
      age_days: 21,
      dep_bump: "pydantic@2.11",
    },
    status: "pending",
    created_at: "2026-12-02T06:20:00Z",
    decided_at: null,
    decision_note: null,
    never_sends_guarded: true,
  },
  {
    id: "apr-improve-004",
    agent_id: "jarvis_prime",
    robot_name: "Jarvis Prime",
    action_type: "tool_allowlist_change",
    title: "Allowlist Addition Proposal: mcp.github.read_releases for Studio-Cam",
    preview:
      "Read-only release tag inspection so Studio-Cam can detect milestone tags automatically. Passed sandbox replay with 0 regressions; requires owner approval per doc 13 §5.1.",
    payload: {
      agent: "studio-cam",
      kind: "tool-allowlist",
      proposed_tool: "mcp.github.read_releases",
      read_only: true,
    },
    status: "pending",
    created_at: "2026-12-01T17:10:00Z",
    decided_at: null,
    decision_note: null,
    never_sends_guarded: true,
  },
];

export const DEFAULT_FRIDAY_REPORT_ENTRIES: readonly HarnessChangeEntry[] = [
  {
    id: "hrn-2026-w49-01",
    agent: "librarian-l5",
    robot: "Librarian-L5",
    version: 5,
    kind: "retrieval",
    change_summary: "Tuned hybrid BM25 + dense top-k from 12 to 18 before cross-encoder rerank.",
    approval: "auto",
    eval: {
      target_metric: "recall@10",
      before: 0.89,
      after: 0.94,
      suites_worse: 0,
      privacy_pass: true,
      cost_delta_pct: 2.4,
    },
    status: "adopted",
    adopted_at: "2026-12-01T03:18:00Z",
    watch_until: "2026-12-02T03:18:00Z",
    reason: "Improved recall@10 by +5.0 pts with 0 suite regressions and +2.4% local latency.",
  },
  {
    id: "hrn-2026-w49-02",
    agent: "jarvis-prime",
    robot: "Jarvis Prime",
    version: 4,
    kind: "prompt",
    change_summary: "Added structured pre-mortem citation checklist to morning briefing synthesis prompt.",
    approval: "auto",
    eval: {
      target_metric: "citation_grounding",
      before: 0.91,
      after: 0.96,
      suites_worse: 0,
      privacy_pass: true,
      cost_delta_pct: 1.8,
    },
    status: "adopted",
    adopted_at: "2026-11-30T03:12:00Z",
    watch_until: "2026-12-01T03:12:00Z",
    reason: "Passed 24h watch window; grounding up +5.0 pts with zero safety drift.",
  },
  {
    id: "hrn-2026-w49-03",
    agent: "radar-owl",
    robot: "Radar-Owl",
    version: 2,
    kind: "skill",
    change_summary: "Aggressive summary compression skill to cut brief word count by 45%.",
    approval: "auto",
    eval: {
      target_metric: "digest_conciseness",
      before: 0.78,
      after: 0.86,
      suites_worse: 2,
      privacy_pass: true,
      cost_delta_pct: -6.0,
    },
    status: "rejected",
    adopted_at: null,
    watch_until: null,
    reason: "Rejected by two-metric gate: source-citation fidelity dropped on 2 hold-out suites.",
  },
  {
    id: "hrn-2026-w49-04",
    agent: "chrono",
    robot: "Chrono",
    version: 5,
    kind: "routing",
    change_summary: "Switched council critique round from 3-pass consensus to 2-pass fast path.",
    approval: "auto",
    eval: {
      target_metric: "council_latency_s",
      before: 9.4,
      after: 6.1,
      suites_worse: 0,
      privacy_pass: true,
      cost_delta_pct: -12.0,
    },
    status: "rolled-back",
    adopted_at: "2026-11-29T03:20:00Z",
    watch_until: "2026-11-30T03:20:00Z",
    reason: "Auto-rolled back after 14h watch: failure-mode branch diversity dropped below 0.85 threshold.",
  },
  {
    id: "hrn-2026-w49-05",
    agent: "studio-cam",
    robot: "Studio-Cam",
    version: 2,
    kind: "tool-allowlist",
    change_summary: "Add read-only mcp.github.read_releases tool for milestone tag detection.",
    approval: "owner",
    eval: {
      target_metric: "milestone_recall",
      before: 0.80,
      after: 0.95,
      suites_worse: 0,
      privacy_pass: true,
      cost_delta_pct: 0.5,
    },
    status: "proposed",
    adopted_at: null,
    watch_until: null,
    reason: "Passed sandbox gate; routed to Owner Approval Tray (tool-allowlist requires owner sign-off).",
  },
];

export function createDefaultWorkforceSnapshot(audience: "public" | "owner" = "owner"): WorkforceSnapshot {
  const counts = summarizeImprovementEntries(DEFAULT_FRIDAY_REPORT_ENTRIES);
  const full: WorkforceSnapshot = {
    updatedAt: "2026-12-02T07:30:00Z",
    audience: "owner",
    robots: DEFAULT_13_ROBOT_ROSTER,
    approvalTray: DEFAULT_APPROVAL_TRAY,
    fridayReport: {
      weekLabel: "2026-W49",
      generatedAt: "2026-12-02T07:30:00Z",
      fenceNotice:
        "R23 Safety Fence Active: Improvement loop modifies versioned harnesses only (prompts, skills, retrieval, routing). Privacy gates, vault code, budget caps, cloud-tier switches, and model weights are immutable.",
      summary: {
        ...counts,
        builderTasksDone: 18,
        reworkRatePct: 5.5,
        brierScoreCurrent: 0.14,
        brierScorePrev: 0.17,
        evalGatePassRatePct: 96.4,
        waitingOver24h: 0,
      },
      entries: DEFAULT_FRIDAY_REPORT_ENTRIES,
    },
  };
  return audience === "owner" ? full : sanitizeWorkforceSnapshotForPublic(full);
}

// ---------------------------------------------------------------------------
// Reducer & state management
// ---------------------------------------------------------------------------

export interface WorkforceState {
  readonly open: boolean;
  readonly activeTab: WorkforceTab;
  readonly callerScope: WorkforceCallerScope;
  readonly ownerAuthenticated: boolean;
  readonly connection: WorkforceConnectionMode;
  readonly updatedAt: string;
  readonly robots: readonly WorkforceRobot[];
  readonly approvalTray: readonly ApprovalTrayItem[];
  readonly fridayReport: FridayImprovementReport;
  readonly orgGroupFilter: "all" | WorkforceGroup;
  readonly leaderboardSort: LeaderboardSortKey;
  readonly leaderboardWorkforce: "all" | WorkforceKind;
  readonly trayStatusFilter: "all" | ApprovalItemStatus;
  readonly reportStatusFilter: "all" | HarnessChangeStatus;
  readonly selectedRobotId: string | null;
  readonly decisionNotes: Readonly<Record<string, string>>;
  readonly pendingItemId: string | null;
  readonly statusAnnouncement: string | null;
  readonly errorMessage: string | null;
}

export interface InitialWorkforceOptions {
  readonly open?: boolean;
  readonly activeTab?: WorkforceTab;
  readonly callerScope?: WorkforceCallerScope;
  readonly ownerAuthenticated?: boolean;
  readonly snapshot?: WorkforceSnapshot;
}

export type WorkforceAction =
  | { type: "OPEN" }
  | { type: "CLOSE" }
  | { type: "SET_TAB"; tab: WorkforceTab }
  | { type: "SET_SCOPE"; scope: WorkforceCallerScope; ownerAuthenticated: boolean }
  | { type: "SET_ORG_GROUP"; group: "all" | WorkforceGroup }
  | { type: "SELECT_ROBOT"; robotId: string | null }
  | { type: "SET_LEADERBOARD_SORT"; sortBy: LeaderboardSortKey }
  | { type: "SET_LEADERBOARD_WORKFORCE"; workforce: "all" | WorkforceKind }
  | { type: "SET_TRAY_FILTER"; status: "all" | ApprovalItemStatus }
  | { type: "SET_REPORT_FILTER"; status: "all" | HarnessChangeStatus }
  | { type: "SET_DECISION_NOTE"; itemId: string; note: string }
  | { type: "TRAY_MUTATION_START"; itemId: string }
  | {
      type: "APPROVE_TRAY_ITEM";
      itemId: string;
      note?: string;
      decidedAt?: string;
    }
  | {
      type: "REJECT_TRAY_ITEM";
      itemId: string;
      note?: string;
      decidedAt?: string;
    }
  | {
      type: "DEFER_TRAY_ITEM";
      itemId: string;
      note?: string;
      decidedAt?: string;
    }
  | { type: "TRAY_MUTATION_ERROR"; message: string }
  | {
      type: "SYNC_SNAPSHOT";
      snapshot: WorkforceSnapshot;
      connection: WorkforceConnectionMode;
    };

export function createInitialWorkforceState(options: InitialWorkforceOptions = {}): WorkforceState {
  const callerScope: WorkforceCallerScope = options.callerScope ?? "visitor";
  const ownerAuthenticated = canAccessOwnerWorkforce(callerScope, options.ownerAuthenticated ?? false);
  const rawSnapshot = options.snapshot ?? createDefaultWorkforceSnapshot(ownerAuthenticated ? "owner" : "public");
  const safeSnapshot = ownerAuthenticated ? rawSnapshot : sanitizeWorkforceSnapshotForPublic(rawSnapshot);

  return {
    open: options.open ?? false,
    activeTab: options.activeTab ?? "org-chart",
    callerScope,
    ownerAuthenticated,
    connection: ownerAuthenticated ? "fixture" : "locked",
    updatedAt: safeSnapshot.updatedAt,
    robots: safeSnapshot.robots,
    approvalTray: safeSnapshot.approvalTray,
    fridayReport: safeSnapshot.fridayReport,
    orgGroupFilter: "all",
    leaderboardSort: "tasksMerged",
    leaderboardWorkforce: "all",
    trayStatusFilter: "all",
    reportStatusFilter: "all",
    selectedRobotId: null,
    decisionNotes: {},
    pendingItemId: null,
    statusAnnouncement: null,
    errorMessage: null,
  };
}

function applyTrayDecision(
  state: WorkforceState,
  itemId: string,
  targetStatus: "approved" | "rejected" | "deferred",
  note: string | undefined,
  decidedAt: string,
): WorkforceState {
  // Defense-in-depth: visitor or unauthenticated callers can NEVER mutate the Approval Tray.
  if (!canAccessOwnerWorkforce(state.callerScope, state.ownerAuthenticated)) {
    return {
      ...state,
      pendingItemId: null,
      errorMessage: "Owner authentication required to approve, reject, or defer Approval Tray items.",
    };
  }

  const target = state.approvalTray.find((it) => it.id === itemId);
  if (!target) {
    return {
      ...state,
      pendingItemId: null,
      errorMessage: `Approval item ${itemId} was not found.`,
    };
  }
  if (target.status !== "pending" && target.status !== "deferred") {
    return {
      ...state,
      pendingItemId: null,
      errorMessage: `Item ${itemId} is already ${target.status} and cannot be changed.`,
    };
  }

  const resolvedNote = (note ?? state.decisionNotes[itemId] ?? "").trim();
  const nextTray: ApprovalTrayItem[] = state.approvalTray.map((it) =>
    it.id === itemId
      ? {
          ...it,
          status: targetStatus,
          decided_at: decidedAt,
          decision_note: resolvedNote || (targetStatus === "deferred" ? "Deferred for later review" : null),
        }
      : it,
  );
  const remaining = countPendingApprovals(nextTray);
  const verb =
    targetStatus === "approved" ? "Approved" : targetStatus === "rejected" ? "Rejected" : "Deferred";

  const nextNotes = { ...state.decisionNotes };
  delete nextNotes[itemId];

  return {
    ...state,
    approvalTray: nextTray,
    decisionNotes: nextNotes,
    pendingItemId: null,
    errorMessage: null,
    statusAnnouncement: `${verb} ${target.robot_name} item (${itemId}). ${remaining} pending.`,
  };
}

export function workforceReducer(state: WorkforceState, action: WorkforceAction): WorkforceState {
  switch (action.type) {
    case "OPEN":
      return { ...state, open: true };
    case "CLOSE":
      return { ...state, open: false };
    case "SET_TAB":
      return { ...state, activeTab: action.tab, errorMessage: null };
    case "SET_SCOPE": {
      const unlocked = canAccessOwnerWorkforce(action.scope, action.ownerAuthenticated);
      if (!unlocked) {
        const sanitized = sanitizeWorkforceSnapshotForPublic({
          updatedAt: state.updatedAt,
          audience: "public",
          robots: state.robots,
          approvalTray: state.approvalTray,
          fridayReport: state.fridayReport,
        });
        return {
          ...state,
          callerScope: action.scope,
          ownerAuthenticated: false,
          connection: "locked",
          robots: sanitized.robots,
          approvalTray: sanitized.approvalTray,
          fridayReport: sanitized.fridayReport,
          decisionNotes: {},
          pendingItemId: null,
          errorMessage: null,
          statusAnnouncement: "Switched to Public Read-Only mode. Private details redacted.",
        };
      }
      return {
        ...state,
        callerScope: "owner",
        ownerAuthenticated: true,
        connection: state.connection === "locked" ? "fixture" : state.connection,
        errorMessage: null,
      };
    }
    case "SET_ORG_GROUP":
      return { ...state, orgGroupFilter: action.group };
    case "SELECT_ROBOT":
      return { ...state, selectedRobotId: action.robotId };
    case "SET_LEADERBOARD_SORT":
      return { ...state, leaderboardSort: action.sortBy };
    case "SET_LEADERBOARD_WORKFORCE":
      return { ...state, leaderboardWorkforce: action.workforce };
    case "SET_TRAY_FILTER":
      return { ...state, trayStatusFilter: action.status };
    case "SET_REPORT_FILTER":
      return { ...state, reportStatusFilter: action.status };
    case "SET_DECISION_NOTE":
      return {
        ...state,
        decisionNotes: {
          ...state.decisionNotes,
          [action.itemId]: action.note.slice(0, 500),
        },
      };
    case "TRAY_MUTATION_START":
      return { ...state, pendingItemId: action.itemId, errorMessage: null };
    case "APPROVE_TRAY_ITEM":
      return applyTrayDecision(
        state,
        action.itemId,
        "approved",
        action.note,
        action.decidedAt ?? new Date().toISOString(),
      );
    case "REJECT_TRAY_ITEM":
      return applyTrayDecision(
        state,
        action.itemId,
        "rejected",
        action.note,
        action.decidedAt ?? new Date().toISOString(),
      );
    case "DEFER_TRAY_ITEM":
      return applyTrayDecision(
        state,
        action.itemId,
        "deferred",
        action.note,
        action.decidedAt ?? new Date().toISOString(),
      );
    case "TRAY_MUTATION_ERROR":
      return { ...state, pendingItemId: null, errorMessage: action.message };
    case "SYNC_SNAPSHOT": {
      const unlocked = canAccessOwnerWorkforce(state.callerScope, state.ownerAuthenticated);
      const safe = unlocked ? action.snapshot : sanitizeWorkforceSnapshotForPublic(action.snapshot);
      return {
        ...state,
        updatedAt: safe.updatedAt,
        robots: safe.robots,
        approvalTray: safe.approvalTray,
        fridayReport: safe.fridayReport,
        connection: unlocked ? action.connection : "locked",
        errorMessage: null,
      };
    }
  }
}

// ---------------------------------------------------------------------------
// API & fixture client aligned with services/jarvis-core/app/agents/routes.py
// ---------------------------------------------------------------------------

export interface WorkforceClientOptions {
  readonly baseUrl?: string;
  readonly scope?: WorkforceCallerScope;
  readonly ownerAuthenticated?: boolean;
  readonly token?: string;
  readonly fetchImpl?: typeof fetch;
  readonly forceFixture?: boolean;
}

export interface ApprovalMutationResponse {
  readonly ok: boolean;
  readonly locked: boolean;
  readonly offline: boolean;
  readonly item?: ApprovalTrayItem;
  readonly error?: string;
}

export interface WorkforceSyncResponse {
  readonly ok: boolean;
  readonly locked: boolean;
  readonly offline: boolean;
  readonly snapshot: WorkforceSnapshot;
  readonly error?: string;
}

export interface WorkforceApiClient {
  fetchSnapshot(): Promise<WorkforceSyncResponse>;
  approveItem(itemId: string, decisionNote?: string): Promise<ApprovalMutationResponse>;
  rejectItem(itemId: string, decisionNote?: string): Promise<ApprovalMutationResponse>;
}

function buildAuthHeaders(token?: string): Record<string, string> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (token && token.trim()) {
    headers.Authorization = `Bearer ${token.trim()}`;
  }
  return headers;
}

function normalizeTelemetryStateValue(raw: unknown): RobotTelemetryState {
  if (raw === "working" || raw === "reviewing" || raw === "done" || raw === "idle" || raw === "paused") {
    return raw;
  }
  return "idle";
}

function mergeTelemetryIntoRoster(
  baseRoster: readonly WorkforceRobot[],
  telemetryAgents: unknown,
  budgetsAgents: unknown,
  ownerUnlocked: boolean,
): WorkforceRobot[] {
  const telemetryMap = new Map<string, Record<string, unknown>>();
  if (Array.isArray(telemetryAgents)) {
    for (const raw of telemetryAgents) {
      if (raw && typeof raw === "object") {
        const rec = raw as Record<string, unknown>;
        const id = typeof rec.id === "string" ? rec.id.toLowerCase() : "";
        if (id) telemetryMap.set(id, rec);
      }
    }
  }

  const budgetMap = new Map<string, Record<string, unknown>>();
  if (budgetsAgents && typeof budgetsAgents === "object" && !Array.isArray(budgetsAgents)) {
    for (const [k, v] of Object.entries(budgetsAgents as Record<string, unknown>)) {
      if (v && typeof v === "object") {
        const rec = v as Record<string, unknown>;
        budgetMap.set(k.toLowerCase(), rec);
        if (typeof rec.telemetry_id === "string") {
          budgetMap.set(rec.telemetry_id.toLowerCase(), rec);
        }
      }
    }
  }

  return baseRoster.map((robot) => {
    const tel = telemetryMap.get(robot.id) ?? telemetryMap.get(robot.apiId);
    const bud = budgetMap.get(robot.apiId) ?? budgetMap.get(robot.id);
    const nextState = tel ? normalizeTelemetryStateValue(tel.state) : robot.state;
    const nextTask =
      ownerUnlocked && tel && typeof tel.task === "string" ? tel.task : ownerUnlocked ? robot.task : null;
    const nextHarness =
      tel && typeof tel.harness_version === "number" && Number.isInteger(tel.harness_version) && tel.harness_version >= 1
        ? tel.harness_version
        : robot.harnessVersion;

    const telFuel = tel && tel.fuel && typeof tel.fuel === "object" ? (tel.fuel as Record<string, unknown>) : null;
    const nextBudget: RobotBudget = {
      tokensUsed:
        typeof bud?.tokens_used === "number"
          ? bud.tokens_used
          : typeof telFuel?.used === "number"
            ? telFuel.used
            : robot.budget.tokensUsed,
      dailyTokenCap:
        typeof bud?.daily_token_cap === "number"
          ? bud.daily_token_cap
          : typeof telFuel?.budget === "number"
            ? telFuel.budget
            : robot.budget.dailyTokenCap,
      toolCallsUsed: typeof bud?.tool_calls_used === "number" ? bud.tool_calls_used : robot.budget.toolCallsUsed,
      dailyToolCallCap:
        typeof bud?.daily_tool_call_cap === "number" ? bud.daily_tool_call_cap : robot.budget.dailyToolCallCap,
      cloudUsdUsed: typeof bud?.cloud_usd_used === "number" ? bud.cloud_usd_used : robot.budget.cloudUsdUsed,
      cloudUsdCap: typeof bud?.cloud_usd_cap === "number" ? bud.cloud_usd_cap : robot.budget.cloudUsdCap,
      tierLabel: robot.budget.tierLabel,
    };

    const merged: WorkforceRobot = {
      ...robot,
      state: nextState,
      task: nextTask,
      harnessVersion: nextHarness,
      budget: nextBudget,
    };
    return ownerUnlocked ? merged : sanitizeRobotForPublic(merged);
  });
}

function normalizeApprovalItem(raw: unknown): ApprovalTrayItem | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const r = raw as Record<string, unknown>;
  if (typeof r.id !== "string" || typeof r.agent_id !== "string" || typeof r.title !== "string") {
    return null;
  }
  const status: ApprovalItemStatus =
    r.status === "pending" ||
    r.status === "approved" ||
    r.status === "rejected" ||
    r.status === "deferred" ||
    r.status === "expired"
      ? r.status
      : "pending";
  const matchedRobot = DEFAULT_13_ROBOT_ROSTER.find(
    (bot) => bot.apiId === r.agent_id || bot.id === r.agent_id,
  );
  return {
    id: r.id,
    agent_id: r.agent_id,
    robot_name: typeof r.robot_name === "string" ? r.robot_name : (matchedRobot?.robot ?? r.agent_id),
    action_type: typeof r.action_type === "string" ? r.action_type : "external_action",
    title: r.title,
    preview: typeof r.preview === "string" ? r.preview : "",
    payload:
      r.payload && typeof r.payload === "object" && !Array.isArray(r.payload)
        ? (r.payload as Record<string, unknown>)
        : {},
    status,
    created_at: typeof r.created_at === "string" ? r.created_at : new Date().toISOString(),
    decided_at: typeof r.decided_at === "string" ? r.decided_at : null,
    decision_note: typeof r.decision_note === "string" ? r.decision_note : null,
    never_sends_guarded: true,
  };
}

export function createWorkforceClient(options: WorkforceClientOptions = {}): WorkforceApiClient {
  const baseUrl = (options.baseUrl ?? "http://127.0.0.1:8140").replace(/\/+$/, "");
  const scope: WorkforceCallerScope = options.scope ?? "visitor";
  const ownerUnlocked = canAccessOwnerWorkforce(scope, options.ownerAuthenticated ?? false);
  const fetchFn = options.fetchImpl ?? globalThis.fetch;
  const forceFixture = options.forceFixture ?? false;

  return {
    async fetchSnapshot(): Promise<WorkforceSyncResponse> {
      const fallback = createDefaultWorkforceSnapshot(ownerUnlocked ? "owner" : "public");
      if (forceFixture || typeof fetchFn !== "function") {
        return { ok: true, locked: !ownerUnlocked, offline: true, snapshot: fallback };
      }

      try {
        const telRes = await fetchFn(`${baseUrl}/v1/jarvis/agents/telemetry`, {
          method: "GET",
          headers: { Accept: "application/json" },
        });
        if (!telRes.ok) {
          return {
            ok: false,
            locked: !ownerUnlocked,
            offline: true,
            snapshot: fallback,
            error: `Telemetry endpoint returned HTTP ${telRes.status}`,
          };
        }
        const telJson = (await telRes.json()) as Record<string, unknown>;

        // Defense-in-depth: visitor scope NEVER calls owner-only budgets or approvals routes.
        if (!ownerUnlocked) {
          const robots = mergeTelemetryIntoRoster(DEFAULT_13_ROBOT_ROSTER, telJson.agents, null, false);
          return {
            ok: true,
            locked: true,
            offline: false,
            snapshot: sanitizeWorkforceSnapshotForPublic({
              ...fallback,
              updatedAt: typeof telJson.updated_at === "string" ? telJson.updated_at : fallback.updatedAt,
              robots,
            }),
          };
        }

        const headers = buildAuthHeaders(options.token);
        const [budgetsRes, approvalsRes] = await Promise.all([
          fetchFn(`${baseUrl}/v1/jarvis/agents/budgets`, { method: "GET", headers }),
          fetchFn(`${baseUrl}/v1/jarvis/agents/approvals`, { method: "GET", headers }),
        ]);

        if (
          budgetsRes.status === 401 ||
          budgetsRes.status === 403 ||
          approvalsRes.status === 401 ||
          approvalsRes.status === 403
        ) {
          return {
            ok: false,
            locked: true,
            offline: false,
            snapshot: sanitizeWorkforceSnapshotForPublic(fallback),
            error: "Owner authorization rejected by Jarvis backend.",
          };
        }

        const budgetsJson = budgetsRes.ok ? ((await budgetsRes.json()) as Record<string, unknown>) : null;
        const approvalsJson = approvalsRes.ok ? ((await approvalsRes.json()) as Record<string, unknown>) : null;

        const robots = mergeTelemetryIntoRoster(
          DEFAULT_13_ROBOT_ROSTER,
          telJson.agents,
          budgetsJson?.agents,
          true,
        );
        const rawItems = Array.isArray(approvalsJson?.items) ? approvalsJson.items : null;
        const parsedTray = rawItems
          ? rawItems.map(normalizeApprovalItem).filter((it): it is ApprovalTrayItem => it !== null)
          : fallback.approvalTray;

        return {
          ok: true,
          locked: false,
          offline: false,
          snapshot: {
            ...fallback,
            audience: "owner",
            updatedAt: typeof telJson.updated_at === "string" ? telJson.updated_at : fallback.updatedAt,
            robots,
            approvalTray: parsedTray,
          },
        };
      } catch {
        return {
          ok: true,
          locked: !ownerUnlocked,
          offline: true,
          snapshot: fallback,
        };
      }
    },

    async approveItem(itemId: string, decisionNote = ""): Promise<ApprovalMutationResponse> {
      if (!ownerUnlocked) {
        return {
          ok: false,
          locked: true,
          offline: false,
          error: "Owner authentication required to approve items.",
        };
      }
      if (forceFixture || typeof fetchFn !== "function") {
        return { ok: true, locked: false, offline: true };
      }
      try {
        const res = await fetchFn(
          `${baseUrl}/v1/jarvis/agents/approvals/${encodeURIComponent(itemId)}/approve`,
          {
            method: "POST",
            headers: {
              ...buildAuthHeaders(options.token),
              "Content-Type": "application/json",
            },
            body: JSON.stringify({ decision_note: decisionNote.slice(0, 500) }),
          },
        );
        if (res.status === 401 || res.status === 403) {
          return { ok: false, locked: true, offline: false, error: "Owner authentication required." };
        }
        if (!res.ok) {
          return { ok: false, locked: false, offline: false, error: `Approve failed (HTTP ${res.status})` };
        }
        const parsed = normalizeApprovalItem(await res.json());
        return { ok: true, locked: false, offline: false, item: parsed ?? undefined };
      } catch {
        return { ok: true, locked: false, offline: true };
      }
    },

    async rejectItem(itemId: string, decisionNote = ""): Promise<ApprovalMutationResponse> {
      if (!ownerUnlocked) {
        return {
          ok: false,
          locked: true,
          offline: false,
          error: "Owner authentication required to reject items.",
        };
      }
      if (forceFixture || typeof fetchFn !== "function") {
        return { ok: true, locked: false, offline: true };
      }
      try {
        const res = await fetchFn(
          `${baseUrl}/v1/jarvis/agents/approvals/${encodeURIComponent(itemId)}/reject`,
          {
            method: "POST",
            headers: {
              ...buildAuthHeaders(options.token),
              "Content-Type": "application/json",
            },
            body: JSON.stringify({ decision_note: decisionNote.slice(0, 500) }),
          },
        );
        if (res.status === 401 || res.status === 403) {
          return { ok: false, locked: true, offline: false, error: "Owner authentication required." };
        }
        if (!res.ok) {
          return { ok: false, locked: false, offline: false, error: `Reject failed (HTTP ${res.status})` };
        }
        const parsed = normalizeApprovalItem(await res.json());
        return { ok: true, locked: false, offline: false, item: parsed ?? undefined };
      } catch {
        return { ok: true, locked: false, offline: true };
      }
    },
  };
}
