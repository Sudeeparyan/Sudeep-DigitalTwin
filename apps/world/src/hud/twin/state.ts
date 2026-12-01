/**
 * Pure domain state, reducer, parsers, and formatters for the Twin HUD (SDT-UI-001, AGENTS.md R13).
 *
 * Strictly pure TypeScript: zero React, DOM, or Three.js imports so every transition, 3-branch
 * simulation card, Mistake Shield warning badge, and quick-capture queue rule can be verified
 * deterministically in Vitest.
 */

import {
  sanitizeCaptureTags,
  type BranchMilestone,
  type BranchName,
  type CallerScope,
  type CaptureResponse,
  type ChronoColor,
  type LedgerDomain,
  type PersonaAskResponse,
  type PersonaMode,
  type PersonaSource,
  type PreMortemReport,
  type PreMortemRiskLevel,
  type PreMortemSeverity,
  type PreMortemWarning,
  type SimulationBranch,
  type SimulationMode,
  type SimulationResult,
} from "./api";

export type TwinTab = "chat" | "simulate" | "capture";
export type ConnectionMode = "checking" | "online" | "offline_demo";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  mode: PersonaMode;
  content: string;
  timestamp: string;
  caller?: CallerScope;
  tier?: string;
  model?: string;
  offlineDemo?: boolean;
  guardrailTriggered?: boolean;
  guardrailCategory?: string | null;
  ledgerWarnings?: string[];
  sources?: PersonaSource[];
}

export interface SimulationFormState {
  question: string;
  mode: SimulationMode;
  horizonDays: number;
  weeklyHours: number;
  domain: LedgerDomain | "";
}

export interface CaptureDraftState {
  title: string;
  text: string;
  tagsInput: string;
}

export type CaptureItemStatus = "pending" | "synced" | "offline_demo" | "rejected";

export interface CaptureQueueItem {
  id: string;
  title: string;
  text: string;
  tags: string[];
  status: CaptureItemStatus;
  createdAt: string;
  path: string;
  offlineDemo: boolean;
  redactionCount: number;
  redactedKinds: string[];
}

export interface TwinHudState {
  open: boolean;
  activeTab: TwinTab;
  mode: PersonaMode;
  callerScope: CallerScope;
  connection: ConnectionMode;
  threads: Record<PersonaMode, ChatMessage[]>;
  chatDraft: string;
  chatPending: boolean;
  simulationForm: SimulationFormState;
  simulationPending: boolean;
  simulationResult: SimulationResult | null;
  selectedBranch: BranchName;
  premortemPending: boolean;
  premortemReport: PreMortemReport | null;
  captureDraft: CaptureDraftState;
  capturePending: boolean;
  captureQueue: CaptureQueueItem[];
}

export interface InitialTwinStateOptions {
  open?: boolean;
  activeTab?: TwinTab;
  mode?: PersonaMode;
  callerScope?: CallerScope;
}

export interface FormattedBranchCard {
  name: BranchName;
  label: string;
  agentLabel: string;
  tone: ChronoColor;
  probabilityValue: number;
  probabilityPct: string;
  effortLabel: string;
  burnoutLabel: string;
  burnoutTone: "ok" | "warn" | "danger";
  reversibilityLabel: string;
  summary: string;
  assumptions: string[];
  risks: string[];
  guardrails: string[];
  milestones: BranchMilestone[];
}

export interface FormattedShieldWarning {
  decisionId: string;
  date: string;
  domain: string;
  title: string;
  severity: PreMortemSeverity;
  severityLabel: string;
  badgeTone: "danger" | "warn" | "info";
  scorePct: string;
  rootCause: string | null;
  ruleForNextTime: string | null;
  mandatoryCheck: string;
  explanation: string;
  matchedPatterns: string[];
  matchedTags: string[];
}

export interface FormattedShieldSummary {
  riskLevel: PreMortemRiskLevel;
  badgeLabel: string;
  badgeTone: "danger" | "warn" | "info" | "ok";
  checkedEntries: number;
  offlineDemo: boolean;
  warnings: FormattedShieldWarning[];
  mandatoryMitigations: { decisionId: string; rule: string; check: string }[];
}

export type TwinAction =
  | { type: "OPEN" }
  | { type: "CLOSE" }
  | { type: "TOGGLE_OPEN" }
  | { type: "SET_TAB"; tab: TwinTab }
  | { type: "SET_MODE"; mode: PersonaMode }
  | { type: "TOGGLE_MODE" }
  | { type: "SET_CALLER_SCOPE"; scope: CallerScope }
  | { type: "SET_CHAT_DRAFT"; text: string }
  | { type: "CHAT_SUBMIT_START"; id: string; prompt: string; timestamp: string }
  | { type: "CHAT_SUBMIT_SUCCESS"; id: string; response: PersonaAskResponse; timestamp: string }
  | { type: "CHAT_CLEAR_THREAD"; mode?: PersonaMode }
  | { type: "SIM_UPDATE_FORM"; patch: Partial<SimulationFormState> }
  | { type: "SIM_RUN_START" }
  | { type: "SIM_RUN_SUCCESS"; result: SimulationResult }
  | { type: "SIM_SELECT_BRANCH"; branch: BranchName }
  | { type: "PREMORTEM_START" }
  | { type: "PREMORTEM_SUCCESS"; report: PreMortemReport }
  | { type: "CAPTURE_UPDATE_DRAFT"; patch: Partial<CaptureDraftState> }
  | { type: "CAPTURE_START"; item: CaptureQueueItem }
  | { type: "CAPTURE_COMPLETE"; id: string; response: CaptureResponse }
  | { type: "CAPTURE_DISMISS_ITEM"; id: string };

export const TWIN_TABS: readonly { id: TwinTab; label: string; description: string }[] = [
  { id: "chat", label: "Chat", description: "Switch between first-person Sudeep Twin and Jarvis Co-Pilot" },
  { id: "simulate", label: "Simulate", description: "3-branch Chrono-Mirror timeline and Pre-Mortem Mistake Shield" },
  { id: "capture", label: "Capture", description: "One-tap sanitized Knowledge Vault note capture" },
];

export const SIMULATION_MODE_OPTIONS: readonly { value: SimulationMode; label: string }[] = [
  { value: "decision_tree", label: "Decision Tree" },
  { value: "career_pivot", label: "Career Pivot" },
  { value: "project_bet", label: "Project Bet" },
  { value: "habit_drift", label: "Weekly Bandwidth" },
  { value: "pre_mortem", label: "Pre-Mortem Shield" },
];

export const LEDGER_DOMAIN_OPTIONS: readonly { value: LedgerDomain | ""; label: string }[] = [
  { value: "", label: "Auto domain" },
  { value: "architecture", label: "Architecture" },
  { value: "career", label: "Career" },
  { value: "product", label: "Product" },
  { value: "time", label: "Time & Focus" },
  { value: "study", label: "Study" },
  { value: "people", label: "People" },
];

const BRANCH_ORDER: Record<BranchName, number> = {
  optimistic: 0,
  realistic: 1,
  failure_mode: 2,
};

const AGENT_LABELS: Record<SimulationBranch["agent"], string> = {
  strategist: "Jarvis Strategist",
  twin: "Realistic Sudeep Twin",
  critic: "Pre-Mortem Critic",
  chair: "Council Chair",
};

const DEFAULT_BRANCH_COLOR: Record<BranchName, ChronoColor> = {
  optimistic: "emerald",
  realistic: "blue",
  failure_mode: "amber",
};

const DEFAULT_BRANCH_LABEL: Record<BranchName, string> = {
  optimistic: "Jarvis-Guided Optimal Path",
  realistic: "Conservative Baseline Path",
  failure_mode: "Unchecked Habit / Trap Path",
};

export function createInitialTwinState(opts: InitialTwinStateOptions = {}): TwinHudState {
  return {
    open: opts.open ?? false,
    activeTab: opts.activeTab ?? "chat",
    mode: opts.mode ?? "twin",
    callerScope: opts.callerScope ?? "visitor",
    connection: "checking",
    threads: {
      twin: [],
      copilot: [],
    },
    chatDraft: "",
    chatPending: false,
    simulationForm: {
      question: "",
      mode: "decision_tree",
      horizonDays: 30,
      weeklyHours: 20,
      domain: "",
    },
    simulationPending: false,
    simulationResult: null,
    selectedBranch: "realistic",
    premortemPending: false,
    premortemReport: null,
    captureDraft: {
      title: "",
      text: "",
      tagsInput: "",
    },
    capturePending: false,
    captureQueue: [],
  };
}

export function getActiveThread(state: TwinHudState): ChatMessage[] {
  return state.threads[state.mode];
}

export function getCallerBadge(scope: CallerScope): { label: string; tone: "owner" | "visitor"; title: string } {
  if (scope === "owner") {
    return {
      label: "Owner Mode",
      tone: "owner",
      title: "Authenticated loopback owner session with private vault and decision-ledger access",
    };
  }
  return {
    label: "Visitor Mode",
    tone: "visitor",
    title: "Read-only public portfolio scope; private vault notes and credentials are strictly isolated",
  };
}

export function getModeBadge(mode: PersonaMode): { label: string; voice: string; summary: string } {
  if (mode === "copilot") {
    return {
      label: "Jarvis Co-Pilot",
      voice: "3rd-person strategist",
      summary: "Action checklists, grounded citations, and pre-mortem accountability",
    };
  }
  return {
    label: "Sudeep Twin",
    voice: "1st-person twin",
    summary: "Direct engineering trade-offs grounded in Sudeep's public portfolio",
  };
}

export function parseTagInput(raw: string): string[] {
  if (!raw.trim()) return [];
  return sanitizeCaptureTags(raw.split(/[\s,]+/));
}

export function parseSimulationResult(raw: unknown): SimulationResult | null {
  if (!raw || typeof raw !== "object") return null;
  const obj = raw as Record<string, unknown>;
  if (typeof obj.question !== "string" || !Array.isArray(obj.branches) || obj.branches.length !== 3) {
    return null;
  }

  const normalizedBranches: SimulationBranch[] = [];
  for (const item of obj.branches) {
    if (!item || typeof item !== "object") return null;
    const b = item as Record<string, unknown>;
    const name = b.name;
    if (name !== "optimistic" && name !== "realistic" && name !== "failure_mode") {
      return null;
    }
    const probRaw = typeof b.probability === "number" && Number.isFinite(b.probability) ? b.probability : 0.33;
    const probability = Math.max(0.01, Math.min(0.99, probRaw));
    const color =
      b.chrono_color === "emerald" || b.chrono_color === "blue" || b.chrono_color === "amber"
        ? b.chrono_color
        : DEFAULT_BRANCH_COLOR[name];
    const agent =
      b.agent === "twin" || b.agent === "critic" || b.agent === "strategist" || b.agent === "chair"
        ? b.agent
        : name === "optimistic"
          ? "strategist"
          : name === "failure_mode"
            ? "critic"
            : "twin";

    const effortRaw = (b.effort_cost && typeof b.effort_cost === "object" ? b.effort_cost : {}) as Record<string, unknown>;
    const burnout_risk: "low" | "medium" | "high" =
      effortRaw.burnout_risk === "low" || effortRaw.burnout_risk === "medium" || effortRaw.burnout_risk === "high"
        ? effortRaw.burnout_risk
        : "medium";
    const reversibility: "high" | "medium" | "low" =
      effortRaw.reversibility === "high" || effortRaw.reversibility === "medium" || effortRaw.reversibility === "low"
        ? effortRaw.reversibility
        : "medium";
    const effort_cost = {
      total_hours: typeof effortRaw.total_hours === "number" && Number.isFinite(effortRaw.total_hours) ? Math.max(0, effortRaw.total_hours) : 0,
      weekly_hours: typeof effortRaw.weekly_hours === "number" && Number.isFinite(effortRaw.weekly_hours) ? Math.max(0, effortRaw.weekly_hours) : 20,
      horizon_days: typeof effortRaw.horizon_days === "number" && Number.isFinite(effortRaw.horizon_days) ? Math.max(1, Math.round(effortRaw.horizon_days)) : 30,
      burnout_risk,
      reversibility,
    };

    const milestones: BranchMilestone[] = Array.isArray(b.milestones)
      ? b.milestones
          .filter((m): m is Record<string, unknown> => Boolean(m && typeof m === "object"))
          .map((m, idx) => ({
            step: typeof m.step === "number" ? m.step : idx + 1,
            week: typeof m.week === "number" ? m.week : idx + 1,
            target_date: typeof m.target_date === "string" ? m.target_date : "",
            deliverable: typeof m.deliverable === "string" ? m.deliverable : "",
            success_metric: typeof m.success_metric === "string" ? m.success_metric : "",
          }))
      : [];

    normalizedBranches.push({
      name,
      label: typeof b.label === "string" && b.label.trim() ? b.label.trim() : DEFAULT_BRANCH_LABEL[name],
      agent,
      chrono_color: color,
      probability,
      summary: typeof b.summary === "string" ? b.summary : "",
      assumptions: Array.isArray(b.assumptions) ? b.assumptions.filter((x): x is string => typeof x === "string") : [],
      risks: Array.isArray(b.risks) ? b.risks.filter((x): x is string => typeof x === "string") : [],
      guardrails: Array.isArray(b.guardrails) ? b.guardrails.filter((x): x is string => typeof x === "string") : [],
      milestones,
      effort_cost,
    });
  }

  const uniqueNames = new Set(normalizedBranches.map((b) => b.name));
  if (uniqueNames.size !== 3) return null;
  normalizedBranches.sort((a, b) => BRANCH_ORDER[a.name] - BRANCH_ORDER[b.name]);

  const rawShield = (obj.premortem_shield && typeof obj.premortem_shield === "object"
    ? obj.premortem_shield
    : null) as Partial<PreMortemReport> | null;

  const premortem_shield: PreMortemReport = {
    proposal: typeof rawShield?.proposal === "string" ? rawShield.proposal : obj.question,
    domain: typeof rawShield?.domain === "string" ? rawShield.domain : null,
    tags: Array.isArray(rawShield?.tags) ? rawShield.tags.filter((x): x is string => typeof x === "string") : [],
    checked_entries: typeof rawShield?.checked_entries === "number" ? rawShield.checked_entries : 0,
    risk_level:
      rawShield?.risk_level === "high" ||
      rawShield?.risk_level === "medium" ||
      rawShield?.risk_level === "low" ||
      rawShield?.risk_level === "clear"
        ? rawShield.risk_level
        : "clear",
    warnings: Array.isArray(rawShield?.warnings) ? (rawShield.warnings as PreMortemWarning[]) : [],
    mandatory_mitigations: Array.isArray(rawShield?.mandatory_mitigations) ? rawShield.mandatory_mitigations : [],
    offline_demo: Boolean(rawShield?.offline_demo ?? obj.offline_demo),
  };

  return {
    receipt_id: typeof obj.receipt_id === "string" ? obj.receipt_id : "R-00000000-00",
    created_at: typeof obj.created_at === "string" ? obj.created_at : "",
    mode: typeof obj.mode === "string" ? obj.mode : "decision_tree",
    receipt_mode: typeof obj.receipt_mode === "string" ? obj.receipt_mode : "fork",
    seed: typeof obj.seed === "number" && Number.isFinite(obj.seed) ? obj.seed : 0,
    question: obj.question,
    horizon_days: typeof obj.horizon_days === "number" ? obj.horizon_days : 30,
    weekly_hours: typeof obj.weekly_hours === "number" ? obj.weekly_hours : 20,
    domain: typeof obj.domain === "string" ? obj.domain : null,
    tags: Array.isArray(obj.tags) ? obj.tags.filter((x): x is string => typeof x === "string") : [],
    decision_id: typeof obj.decision_id === "string" ? obj.decision_id : null,
    intentions: Array.isArray(obj.intentions) ? obj.intentions.filter((x): x is string => typeof x === "string") : [],
    assumptions: Array.isArray(obj.assumptions) ? obj.assumptions.filter((x): x is string => typeof x === "string") : [],
    branches: normalizedBranches,
    premortem_shield,
    week1_experiment: typeof obj.week1_experiment === "string" ? obj.week1_experiment : "",
    synthesis: typeof obj.synthesis === "string" ? obj.synthesis : "",
    disclaimer: typeof obj.disclaimer === "string" ? obj.disclaimer : "",
    receipt: obj.receipt && typeof obj.receipt === "object" ? (obj.receipt as Record<string, unknown>) : {},
    offline_demo: Boolean(obj.offline_demo),
  };
}

export function formatBranchCard(branch: SimulationBranch): FormattedBranchCard {
  const pct = Math.round(branch.probability * 100);
  const burnout = branch.effort_cost.burnout_risk;
  const burnoutTone = burnout === "high" ? "danger" : burnout === "medium" ? "warn" : "ok";
  return {
    name: branch.name,
    label: branch.label,
    agentLabel: AGENT_LABELS[branch.agent] ?? branch.agent,
    tone: branch.chrono_color ?? DEFAULT_BRANCH_COLOR[branch.name],
    probabilityValue: pct,
    probabilityPct: `${pct}%`,
    effortLabel: `${Math.round(branch.effort_cost.total_hours)}h total · ${branch.effort_cost.weekly_hours}h/wk`,
    burnoutLabel: `Burnout: ${burnout}`,
    burnoutTone,
    reversibilityLabel: `Reversibility: ${branch.effort_cost.reversibility}`,
    summary: branch.summary,
    assumptions: branch.assumptions,
    risks: branch.risks,
    guardrails: branch.guardrails,
    milestones: branch.milestones,
  };
}

export function formatSimulationBranches(result: SimulationResult | null): FormattedBranchCard[] {
  if (!result) return [];
  return [...result.branches]
    .sort((a, b) => BRANCH_ORDER[a.name] - BRANCH_ORDER[b.name])
    .map(formatBranchCard);
}

export function formatShieldWarnings(report: PreMortemReport | null): FormattedShieldSummary | null {
  if (!report) return null;

  const badgeMeta: Record<PreMortemRiskLevel, { label: string; tone: "danger" | "warn" | "info" | "ok" }> = {
    high: { label: "HIGH RISK", tone: "danger" },
    medium: { label: "MEDIUM RISK", tone: "warn" },
    low: { label: "LOW RISK", tone: "info" },
    clear: { label: "CLEAR", tone: "ok" },
  };

  const severityMeta: Record<PreMortemSeverity, { label: string; tone: "danger" | "warn" | "info" }> = {
    high: { label: "High", tone: "danger" },
    medium: { label: "Medium", tone: "warn" },
    low: { label: "Low", tone: "info" },
  };

  const warnings: FormattedShieldWarning[] = [...report.warnings]
    .sort((a, b) => b.score - a.score)
    .map((w) => ({
      decisionId: w.decision_id,
      date: w.date,
      domain: w.domain,
      title: w.title,
      severity: w.severity,
      severityLabel: severityMeta[w.severity].label,
      badgeTone: severityMeta[w.severity].tone,
      scorePct: `${Math.round(Math.max(0, Math.min(1, w.score)) * 100)}%`,
      rootCause: w.mistake_root_cause,
      ruleForNextTime: w.rule_for_next_time,
      mandatoryCheck: w.mandatory_check,
      explanation: w.explanation,
      matchedPatterns: w.matched_patterns ?? [],
      matchedTags: w.matched_tags ?? [],
    }));

  const meta = badgeMeta[report.risk_level] ?? badgeMeta.clear;
  return {
    riskLevel: report.risk_level,
    badgeLabel: meta.label,
    badgeTone: meta.tone,
    checkedEntries: report.checked_entries,
    offlineDemo: Boolean(report.offline_demo),
    warnings,
    mandatoryMitigations: (report.mandatory_mitigations ?? []).map((m) => ({
      decisionId: m.decision_id,
      rule: m.rule_for_next_time,
      check: m.check,
    })),
  };
}

export function twinReducer(state: TwinHudState, action: TwinAction): TwinHudState {
  switch (action.type) {
    case "OPEN":
      return { ...state, open: true };
    case "CLOSE":
      return { ...state, open: false };
    case "TOGGLE_OPEN":
      return { ...state, open: !state.open };
    case "SET_TAB":
      return { ...state, activeTab: action.tab };
    case "SET_MODE":
      return { ...state, mode: action.mode };
    case "TOGGLE_MODE":
      return { ...state, mode: state.mode === "twin" ? "copilot" : "twin" };
    case "SET_CALLER_SCOPE":
      return { ...state, callerScope: action.scope };
    case "SET_CHAT_DRAFT":
      return { ...state, chatDraft: action.text };
    case "CHAT_SUBMIT_START": {
      const userMsg: ChatMessage = {
        id: action.id,
        role: "user",
        mode: state.mode,
        content: action.prompt,
        timestamp: action.timestamp,
      };
      return {
        ...state,
        chatDraft: "",
        chatPending: true,
        threads: {
          ...state.threads,
          [state.mode]: [...state.threads[state.mode], userMsg],
        },
      };
    }
    case "CHAT_SUBMIT_SUCCESS": {
      const targetMode = action.response.mode;
      const assistantMsg: ChatMessage = {
        id: action.id,
        role: "assistant",
        mode: targetMode,
        content: action.response.answer,
        timestamp: action.timestamp,
        caller: action.response.caller,
        tier: action.response.tier,
        model: action.response.model,
        offlineDemo: action.response.offline_demo,
        guardrailTriggered: action.response.guardrail_triggered,
        guardrailCategory: action.response.guardrail_category,
        ledgerWarnings: action.response.ledger_warnings,
        sources: action.response.sources,
      };
      return {
        ...state,
        chatPending: false,
        callerScope: action.response.caller,
        connection: action.response.offline_demo ? "offline_demo" : "online",
        threads: {
          ...state.threads,
          [targetMode]: [...state.threads[targetMode], assistantMsg],
        },
      };
    }
    case "CHAT_CLEAR_THREAD": {
      const target = action.mode ?? state.mode;
      return {
        ...state,
        threads: {
          ...state.threads,
          [target]: [],
        },
      };
    }
    case "SIM_UPDATE_FORM":
      return {
        ...state,
        simulationForm: {
          ...state.simulationForm,
          ...action.patch,
        },
      };
    case "SIM_RUN_START":
      return { ...state, simulationPending: true };
    case "SIM_RUN_SUCCESS": {
      const normalized = parseSimulationResult(action.result) ?? action.result;
      return {
        ...state,
        simulationPending: false,
        simulationResult: normalized,
        premortemReport: normalized.premortem_shield,
        selectedBranch: "realistic",
        connection: normalized.offline_demo ? "offline_demo" : "online",
      };
    }
    case "SIM_SELECT_BRANCH":
      return { ...state, selectedBranch: action.branch };
    case "PREMORTEM_START":
      return { ...state, premortemPending: true };
    case "PREMORTEM_SUCCESS":
      return {
        ...state,
        premortemPending: false,
        premortemReport: action.report,
        connection: action.report.offline_demo ? "offline_demo" : "online",
      };
    case "CAPTURE_UPDATE_DRAFT":
      return {
        ...state,
        captureDraft: {
          ...state.captureDraft,
          ...action.patch,
        },
      };
    case "CAPTURE_START":
      return {
        ...state,
        capturePending: true,
        captureDraft: { title: "", text: "", tagsInput: "" },
        captureQueue: [action.item, ...state.captureQueue].slice(0, 20),
      };
    case "CAPTURE_COMPLETE": {
      const status: CaptureItemStatus =
        action.response.visibility === "rejected"
          ? "rejected"
          : action.response.offline_demo
            ? "offline_demo"
            : "synced";
      return {
        ...state,
        capturePending: false,
        connection: action.response.offline_demo ? "offline_demo" : "online",
        captureQueue: state.captureQueue.map((item) =>
          item.id === action.id
            ? {
                ...item,
                status,
                path: action.response.path,
                title: action.response.title || item.title,
                offlineDemo: action.response.offline_demo,
                redactionCount: action.response.sanitized_redactions,
                redactedKinds: action.response.redacted_kinds,
              }
            : item,
        ),
      };
    }
    case "CAPTURE_DISMISS_ITEM":
      return {
        ...state,
        captureQueue: state.captureQueue.filter((item) => item.id !== action.id),
      };
    default:
      return state;
  }
}
