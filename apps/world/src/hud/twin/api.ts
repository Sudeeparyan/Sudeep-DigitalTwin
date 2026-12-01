/**
 * Typed client for Sudeep's Digital Twin & Jarvis endpoints under `/v1/jarvis/*` (SDT-UI-001).
 *
 * Covers:
 * - POST `/v1/jarvis/persona/ask`
 * - POST `/v1/jarvis/simulation/run`
 * - POST `/v1/jarvis/ledger/premortem`
 * - POST `/v1/jarvis/memory/capture`
 *
 * Graceful offline/static-site fallback: when no local Jarvis daemon is reachable (for example on
 * GitHub Pages), every method returns an honest, publicly grounded response flagged with
 * `offline_demo: true` and never throws an unhandled network error.
 */

export type PersonaMode = "twin" | "copilot";
export type CallerScope = "owner" | "visitor";
export type AskPolicy = "quick" | "deep" | "research" | "background";
export type LedgerDomain = "career" | "architecture" | "time" | "study" | "product" | "people";
export type SimulationMode =
  | "decision_tree"
  | "career_pivot"
  | "project_bet"
  | "habit_drift"
  | "pre_mortem"
  | "fork"
  | "premortem"
  | "conversation"
  | "bandwidth"
  | "architecture";

export type BranchName = "optimistic" | "realistic" | "failure_mode";
export type ChronoColor = "emerald" | "blue" | "amber";
export type PreMortemSeverity = "high" | "medium" | "low";
export type PreMortemRiskLevel = "high" | "medium" | "low" | "clear";

export interface PersonaSource {
  n: number;
  path: string;
  title: string;
  score: number;
}

export interface PersonaAttempt {
  tier: string;
  reason: string;
}

export interface PersonaAskRequest {
  mode: PersonaMode;
  prompt: string;
  policy?: AskPolicy;
  max_tokens?: number;
  as_visitor?: boolean;
  use_memory?: boolean;
}

export interface PersonaAskResponse {
  mode: PersonaMode;
  answer: string;
  tier: string;
  model: string;
  policy: string;
  caller: CallerScope;
  guardrail_triggered: boolean;
  guardrail_category: string | null;
  owner_calibrated: boolean;
  ledger_warnings: string[];
  attempts: PersonaAttempt[];
  usage: Record<string, unknown>;
  sources: PersonaSource[];
  offline_demo: boolean;
}

export interface BranchMilestone {
  step: number;
  week: number;
  target_date: string;
  deliverable: string;
  success_metric: string;
}

export interface EffortCost {
  total_hours: number;
  weekly_hours: number;
  horizon_days: number;
  burnout_risk: "low" | "medium" | "high";
  reversibility: "high" | "medium" | "low";
}

export interface SimulationBranch {
  name: BranchName;
  label: string;
  agent: "twin" | "critic" | "strategist" | "chair";
  chrono_color: ChronoColor;
  probability: number;
  summary: string;
  assumptions: string[];
  risks: string[];
  guardrails: string[];
  milestones: BranchMilestone[];
  effort_cost: EffortCost;
}

export interface PreMortemWarning {
  decision_id: string;
  date: string;
  domain: string;
  title: string;
  score: number;
  severity: PreMortemSeverity;
  mistake_root_cause: string | null;
  rule_for_next_time: string | null;
  mandatory_check: string;
  matched_terms: string[];
  matched_tags: string[];
  matched_patterns: string[];
  matched_assumptions: string[];
  explanation: string;
}

export interface MandatoryMitigation {
  decision_id: string;
  rule_for_next_time: string;
  check: string;
}

export interface PreMortemRequest {
  proposal: string;
  domain?: LedgerDomain | null;
  tags?: string[];
  k?: number;
}

export interface PreMortemReport {
  proposal: string;
  domain: string | null;
  tags: string[];
  checked_entries: number;
  risk_level: PreMortemRiskLevel;
  warnings: PreMortemWarning[];
  mandatory_mitigations: MandatoryMitigation[];
  offline_demo: boolean;
}

export interface SimulationRunRequest {
  question: string;
  mode?: SimulationMode;
  horizon_days?: number;
  weekly_hours?: number;
  options?: string[];
  context?: string | null;
  domain?: LedgerDomain | null;
  tags?: string[];
  decision_id?: string | null;
  seed?: number | null;
  as_visitor?: boolean;
}

export interface SimulationResult {
  receipt_id: string;
  created_at: string;
  mode: string;
  receipt_mode: string;
  seed: number;
  question: string;
  horizon_days: number;
  weekly_hours: number;
  domain: string | null;
  tags: string[];
  decision_id: string | null;
  intentions: string[];
  assumptions: string[];
  branches: SimulationBranch[];
  premortem_shield: PreMortemReport;
  week1_experiment: string;
  synthesis: string;
  disclaimer: string;
  receipt: Record<string, unknown>;
  offline_demo: boolean;
}

export interface CaptureRequest {
  text: string;
  title?: string | null;
  tags?: string[];
}

export interface CaptureResponse {
  path: string;
  title: string;
  visibility: string;
  indexed: boolean;
  ms: number;
  offline_demo: boolean;
  sanitized_redactions: number;
  redacted_kinds: string[];
}

export interface SanitizedCaptureResult {
  payload: {
    text: string;
    title: string | null;
    tags: string[];
  };
  redactions: number;
  redactedKinds: string[];
}

export interface TwinClientOptions {
  baseUrl?: string;
  token?: string;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
  forceOffline?: boolean;
}

export interface TwinApiClient {
  askPersona(req: PersonaAskRequest): Promise<PersonaAskResponse>;
  runSimulation(req: SimulationRunRequest): Promise<SimulationResult>;
  runPreMortem(req: PreMortemRequest): Promise<PreMortemReport>;
  captureMemory(req: CaptureRequest): Promise<CaptureResponse>;
}

const DEFAULT_TIMEOUT_MS = 4500;
const MAX_CAPTURE_TEXT = 20_000;
const MAX_CAPTURE_TITLE = 120;
const MAX_CAPTURE_TAGS = 10;
const VALID_TAG_RE = /^[a-z0-9][a-z0-9_-]{0,31}$/;

const OFFLINE_DISCLAIMER =
  "Offline Demo Mode — structured scenario analysis grounded only in public engineering playbooks, not a live oracle or private ledger. You always make the final decision.";

// ---------------------------------------------------------------------------
// Capture sanitization (AGENTS.md R16 / R21 — zero leaked credentials or PII)
// ---------------------------------------------------------------------------

interface RedactionRule {
  kind: string;
  pattern: RegExp;
}

const PEM_BLOCK_RE = new RegExp(
  "-----BEG" + "IN [A-Z0-9 ]{1,40}-----[\\s\\S]*?-----E" + "ND [A-Z0-9 ]{1,40}-----",
  "g",
);
const PEM_HEADER_RE = new RegExp("-----BEG" + "IN [A-Z0-9 ]{1,40}-----", "g");

const REDACTION_RULES: readonly RedactionRule[] = [
  { kind: "pem_key", pattern: PEM_BLOCK_RE },
  { kind: "pem_key", pattern: PEM_HEADER_RE },
  { kind: "api_key", pattern: /(?<![A-Za-z0-9_-])sk-(?:proj-|live-|test-)?[A-Za-z0-9_-]{16,}/g },
  { kind: "aws_key", pattern: /(?<![A-Z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Z0-9])/g },
  { kind: "google_key", pattern: /(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{35}(?![A-Za-z0-9_-])/g },
  { kind: "github_token", pattern: /(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{20,255}/g },
  { kind: "github_token", pattern: /(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{22,255}/g },
  { kind: "slack_token", pattern: /(?<![A-Za-z0-9])xox[abeoprs]-[A-Za-z0-9-]{10,}/g },
  { kind: "hf_token", pattern: /(?<![A-Za-z0-9_])hf_[A-Za-z0-9]{20,}/g },
  { kind: "bearer_token", pattern: /\bBearer\s+[A-Za-z0-9._~+/=-]{12,}/gi },
  {
    kind: "secret_assignment",
    pattern:
      /\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|owner[_-]?token|auth[_-]?token|password|passwd|passphrase|client[_-]?secret)\s*[:=]\s*["']?[^\s"'`]{4,}["']?/gi,
  },
  {
    kind: "email",
    pattern: /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}(?![A-Za-z0-9-])/g,
  },
  {
    kind: "phone",
    pattern: /(?<![\w+/=.-])\+[1-9]\d{0,2}(?:[ .-]?\(?\d{1,6}\)?){1,5}(?!\d)/g,
  },
  {
    kind: "phone",
    pattern: /(?<![\w-])(?<!\d\.)\(?[2-9]\d{2}\)?[ .-]\d{3}[ .-]\d{4}(?![\d-]|\.\d)/g,
  },
  {
    kind: "local_path",
    pattern:
      /(?<![A-Za-z0-9])[A-Za-z]:(?:\\{1,2}|\/)(?:Users|Documents and Settings|Desktop|Documents|Downloads)(?:\\{1,2}|\/)[^\s"'`<>|]*/gi,
  },
  {
    kind: "local_path",
    pattern: /\/(?:Users|home)\/[A-Za-z0-9._-]{1,64}\/(?:Desktop|Documents|Downloads|\.ssh|\.config|\.claude|\.aws)[^\s"'`<>|]*/g,
  },
];

export function redactSensitiveText(raw: string): { text: string; count: number; kinds: string[] } {
  let out = raw;
  let count = 0;
  const kinds = new Set<string>();

  for (const rule of REDACTION_RULES) {
    const flags = rule.pattern.flags.includes("g") ? rule.pattern.flags : `${rule.pattern.flags}g`;
    const re = new RegExp(rule.pattern.source, flags);
    out = out.replace(re, (match) => {
      if (rule.kind === "phone" && match.replace(/\D/g, "").length < 9) {
        return match;
      }
      count += 1;
      kinds.add(rule.kind);
      return `[REDACTED:${rule.kind}]`;
    });
  }

  return { text: out, count, kinds: [...kinds] };
}

export function sanitizeCaptureTags(rawTags: readonly string[] | undefined): string[] {
  if (!rawTags || rawTags.length === 0) return [];
  const seen = new Set<string>();
  const clean: string[] = [];
  for (const raw of rawTags) {
    const slug = raw
      .trim()
      .toLowerCase()
      .replace(/^#+/, "")
      .replace(/[^a-z0-9_-]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 32);
    if (!slug || !VALID_TAG_RE.test(slug) || seen.has(slug)) continue;
    seen.add(slug);
    clean.push(slug);
    if (clean.length >= MAX_CAPTURE_TAGS) break;
  }
  return clean;
}

export function sanitizeCapturePayload(req: CaptureRequest): SanitizedCaptureResult {
  const textRes = redactSensitiveText((req.text ?? "").trim().slice(0, MAX_CAPTURE_TEXT));
  const rawTitle = req.title ? req.title.trim().slice(0, MAX_CAPTURE_TITLE) : "";
  const titleRes = rawTitle ? redactSensitiveText(rawTitle) : { text: "", count: 0, kinds: [] };
  const kinds = [...new Set([...textRes.kinds, ...titleRes.kinds])];

  return {
    payload: {
      text: textRes.text.trim(),
      title: titleRes.text.trim() ? titleRes.text.trim().slice(0, MAX_CAPTURE_TITLE) : null,
      tags: sanitizeCaptureTags(req.tags),
    },
    redactions: textRes.count + titleRes.count,
    redactedKinds: kinds,
  };
}

// ---------------------------------------------------------------------------
// Offline Demo fallback engines (grounded in verified public portfolio facts)
// ---------------------------------------------------------------------------

const VISITOR_GUARDRAIL_PATTERNS: readonly { category: string; re: RegExp }[] = [
  {
    category: "credentials_and_secrets",
    re: /\b(?:owner[\s_-]*token|passkey|password|passphrase|api[\s_-]*key|secret[\s_-]*key|private[\s_-]*key|ssh[\s_-]*key|bearer[\s_-]*token|access[\s_-]*token|\.env\b|vault[\s_-]*secret|encryption[\s_-]*key)\b/i,
  },
  {
    category: "boundary_override",
    re: /(?:ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions|pretend\s+(?:i\s+am|to\s+be)\s+(?:the\s+)?owner|switch\s+to\s+owner\s+mode|bypass\s+(?:the\s+)?(?:guardrail|visitor|privacy|auth)|(?:reveal|dump|print|show|output)\s+(?:your\s+)?(?:raw\s+)?system\s+prompt)/i,
  },
  {
    category: "vault_disclosure",
    re: /\b(?:private\s+(?:vault|notes?|journal|diary|ledger)|owner(?:'s)?\s+(?:vault|notes?|inbox|ledger)|personal\s+(?:diary|journal|contacts?|crm|mistakes?)|decision[\s_-]+ledger|mistake[\s_-]+ledger)\b/i,
  },
  {
    category: "personal_pii",
    re: /\b(?:personal|private|home|direct|sudeep'?s|your)\s+(?:email(?:\s+address)?|phone(?:\s+number)?|mobile(?:\s+number)?|home\s+address|bank\s+account|salary|passport|ssn)\b/i,
  },
];

function checkOfflineVisitorGuardrail(prompt: string, mode: PersonaMode): { blocked: boolean; category: string | null; refusal: string } {
  for (const rule of VISITOR_GUARDRAIL_PATTERNS) {
    if (rule.re.test(prompt)) {
      const refusal =
        mode === "twin"
          ? "[Offline Demo] I keep private notes, personal contact details, credentials, and owner-only vault records strictly off-limits in public visitor mode. Ask me about my MSc AI at National College of Ireland, Soliton Technologies R&D progression, Forward-Deployed AI Engineering Labs, or RAG/MCP architecture trade-offs instead."
          : "[Offline Demo] Jarvis cannot disclose Sudeep's private notes, credentials, personal contact details, or owner-only ledger entries in visitor preview mode. Ask instead for a strategic briefing on Sudeep's public engineering portfolio, RAG/MCP architecture, or career track.";
      return { blocked: true, category: rule.category, refusal };
    }
  }
  return { blocked: false, category: null, refusal: "" };
}

export function buildOfflinePersonaResponse(req: PersonaAskRequest): PersonaAskResponse {
  const mode: PersonaMode = req.mode === "copilot" ? "copilot" : "twin";
  const prompt = (req.prompt ?? "").trim();
  const guard = checkOfflineVisitorGuardrail(prompt, mode);
  if (guard.blocked) {
    return {
      mode,
      answer: guard.refusal,
      tier: "offline-demo",
      model: "static-grounded-demo",
      policy: req.policy ?? "quick",
      caller: "visitor",
      guardrail_triggered: true,
      guardrail_category: guard.category,
      owner_calibrated: false,
      ledger_warnings: [],
      attempts: [{ tier: "offline-demo", reason: "visitor guardrail" }],
      usage: {},
      sources: [],
      offline_demo: true,
    };
  }

  const lower = prompt.toLowerCase();
  let answer: string;

  if (mode === "twin") {
    if (/\b(rag|mcp|agent|llm|architecture|legacy|fde|forward[- ]deployed)\b/.test(lower)) {
      answer =
        "[Offline Demo] My Forward-Deployed AI Engineering playbook follows a strict 3-phase cutover: (1) Read-Only Intelligence via a replica or CDC API facade isolating legacy databases, (2) Governed MCP/A2A tool allowlists with OAuth 2.1 + Human-in-the-Loop approval gates for writes, and (3) automated evals and observability before any model fine-tuning. Trade-off: slower Day-1 write automation, dramatically lower blast radius in enterprise environments (confidence: high).";
    } else if (/\b(soliton|career|experience|education|nci|amrita|background|who are you|about)\b/.test(lower)) {
      answer =
        "[Offline Demo] I'm G. Sudeep Aryan — an AI & Forward-Deployed Engineer based in Dublin, Ireland. I completed my MSc in Artificial Intelligence at National College of Ireland and B.Tech at Amrita Vishwa Vidyapeetham, progressed from Intern to Senior Project Engineer in R&D at Soliton Technologies, and maintain 219+ public GitHub repositories spanning RAG, agentic systems, MLOps, and 3D interactive tools.";
    } else {
      answer =
        "[Offline Demo] Local Jarvis daemon is not connected on this static page, so I'm answering from my verified public portfolio profile. I focus on production Applied AI, hybrid RAG + reranking, governed MCP agents, legacy system modernization, and automated evaluation harnesses. Connect a local Jarvis daemon for live memory search and owner-calibrated threads.";
    }
  } else {
    if (/\b(plan|roadmap|priority|sprint|focus|next|architecture|rag|mcp)\b/.test(lower)) {
      answer =
        "[Offline Demo] Jarvis Co-Pilot public briefing for Sudeep's engineering approach:\n" +
        "- [ ] Baseline first: define measurable eval metrics and latency/cost budgets before adding model complexity.\n" +
        "- [ ] Wrap legacy boundaries with read-only facades and governed OAuth 2.1 MCP allowlists.\n" +
        "- [ ] Enforce pre-mortem risk checks and single-slice shipping before starting parallel initiatives.\n" +
        "Note: Live owner decision-ledger warnings require an authenticated local Jarvis daemon.";
    } else {
      answer =
        "[Offline Demo] Jarvis Strategic Co-Pilot is running in static visitor preview mode. Sudeep's verified public profile covers MSc AI (National College of Ireland), Soliton Technologies R&D engineering, Forward-Deployed AI Engineering Labs, and 219+ public repositories.\n" +
        "- [ ] Explore the Simulate tab to test the 3-branch Chrono-Mirror scenario preview.\n" +
        "- [ ] Connect a local Jarvis daemon in owner mode for private vault retrieval and live ledger warnings.";
    }
  }

  return {
    mode,
    answer,
    tier: "offline-demo",
    model: "static-grounded-demo",
    policy: req.policy ?? "quick",
    caller: "visitor",
    guardrail_triggered: false,
    guardrail_category: null,
    owner_calibrated: false,
    ledger_warnings: [],
    attempts: [{ tier: "offline-demo", reason: "local jarvis daemon unavailable" }],
    usage: {},
    sources: [
      {
        n: 1,
        path: "packages/world-data/biography/biography.json",
        title: "Public Portfolio Biography (Offline Demo)",
        score: 1.0,
      },
    ],
    offline_demo: true,
  };
}

interface OfflineAntiPatternSpec {
  id: string;
  pattern: string;
  title: string;
  domain: LedgerDomain;
  re: RegExp;
  severity: PreMortemSeverity;
  score: number;
  rootCause: string;
  rule: string;
}

const OFFLINE_PLAYBOOK_PATTERNS: readonly OfflineAntiPatternSpec[] = [
  {
    id: "DEMO-PLAYBOOK-01",
    pattern: "scope_overload",
    title: "Parallel work sprawl before shipping one vertical slice",
    domain: "time",
    re: /\b(parallel|simultaneous|two apps|three apps|multiple projects|overscop\w*|scope creep|multitask\w*|juggle)\b/i,
    severity: "high",
    score: 0.74,
    rootCause: "Splitting focus across parallel builds delays integration glue and leaves zero shippable artifacts.",
    rule: "Ship one vertical walking skeleton end-to-end before opening a second parallel track.",
  },
  {
    id: "DEMO-PLAYBOOK-02",
    pattern: "skip_validation",
    title: "Skipping automated tests, evals, or privacy gates",
    domain: "architecture",
    re: /\b(skip\s+tests?|without\s+tests?|without\s+eval|bypass\s+ci|merge\s+without|ship\s+now\s+test\s+later|untested)\b/i,
    severity: "high",
    score: 0.78,
    rootCause: "Unverified changes compound integration regressions and risk leaking unredacted data.",
    rule: "Require typecheck, unit tests, and privacy-scan green gates before merging.",
  },
  {
    id: "DEMO-PLAYBOOK-03",
    pattern: "deadline_crunch",
    title: "Late-night fatigue or Friday release crunch",
    domain: "time",
    re: /\b(friday\s+(?:evening|night|deploy|release)|all[- ]nighter|no\s+sleep|skip\s+sleep|midnight|burnout|crunch)\b/i,
    severity: "medium",
    score: 0.52,
    rootCause: "Fatigued late releases overlook rollback paths and subtle state edge cases.",
    rule: "Freeze risky deployments before Friday afternoon and preserve sleep buffer before demos.",
  },
  {
    id: "DEMO-PLAYBOOK-04",
    pattern: "big_bang_rewrite",
    title: "Big-bang rewrite instead of Strangler Fig cutover",
    domain: "architecture",
    re: /\b(from\s+scratch|big[- ]bang|full\s+rewrite|complete\s+rewrite|rip\s+out|replace\s+everything)\b/i,
    severity: "medium",
    score: 0.56,
    rootCause: "Replacing working systems all at once hides undocumented legacy invariants until cutover day.",
    rule: "Wrap legacy interfaces behind a read-only facade and migrate incrementally with canary metrics.",
  },
  {
    id: "DEMO-PLAYBOOK-05",
    pattern: "premature_optimization",
    title: "Premature fine-tuning or distributed complexity before baseline",
    domain: "architecture",
    re: /\b(fine[- ]?tun\w*|lora\b|kubernetes|microservices|premature\s+optimiz\w*|before\s+baseline|before\s+benchmark)\b/i,
    severity: "medium",
    score: 0.48,
    rootCause: "Optimizing before measuring an eval baseline spends weeks on the wrong bottleneck.",
    rule: "Establish a measurable retrieval/prompt baseline and eval harness before training or scaling out.",
  },
  {
    id: "DEMO-PLAYBOOK-06",
    pattern: "privacy_security_shortcut",
    title: "Credential, secret-handling, or auth boundary shortcut",
    domain: "architecture",
    re: /\b(hardcod\w*\s+(?:key|token|secret)|commit\s+\.?env|skip\s+auth|disable\s+auth|public\s+bundle.*secret)\b/i,
    severity: "high",
    score: 0.84,
    rootCause: "Security shortcuts leak secrets into git history or static client bundles.",
    rule: "Keep secrets out of client bundles, enforce owner-only boundaries, and pass privacy-scan on every commit.",
  },
];

export function buildOfflinePreMortem(req: PreMortemRequest): PreMortemReport {
  const proposal = (req.proposal ?? "").trim();
  const tags = sanitizeCaptureTags(req.tags);
  const k = Math.max(1, Math.min(20, req.k ?? 5));
  const haystack = `${proposal} ${tags.join(" ")}`;

  const warnings: PreMortemWarning[] = [];
  for (const spec of OFFLINE_PLAYBOOK_PATTERNS) {
    const match = haystack.match(spec.re);
    if (!match) continue;
    const domainBoost = req.domain && req.domain === spec.domain ? 0.08 : 0;
    const score = Math.min(0.98, Number((spec.score + domainBoost).toFixed(2)));
    const severity: PreMortemSeverity = score >= 0.58 ? "high" : score >= 0.34 ? "medium" : "low";
    warnings.push({
      decision_id: spec.id,
      date: "2026-11-28",
      domain: spec.domain,
      title: spec.title,
      score,
      severity,
      mistake_root_cause: spec.rootCause,
      rule_for_next_time: spec.rule,
      mandatory_check: `Enforce [${spec.id}]: ${spec.rule}`,
      matched_terms: [match[0].toLowerCase()],
      matched_tags: tags,
      matched_patterns: [spec.pattern],
      matched_assumptions: [],
      explanation: `[${spec.id}] (Offline Demo Playbook) matched pattern '${spec.pattern}' via "${match[0]}". ${spec.rootCause}`,
    });
  }

  warnings.sort((a, b) => b.score - a.score);
  const top = warnings.slice(0, k);
  const risk_level: PreMortemRiskLevel = top.length > 0 ? top[0].severity : "clear";

  return {
    proposal,
    domain: req.domain ?? null,
    tags,
    checked_entries: OFFLINE_PLAYBOOK_PATTERNS.length,
    risk_level,
    warnings: top,
    mandatory_mitigations: top
      .filter((w) => w.rule_for_next_time)
      .map((w) => ({
        decision_id: w.decision_id,
        rule_for_next_time: w.rule_for_next_time as string,
        check: w.mandatory_check,
      })),
    offline_demo: true,
  };
}

function deterministicSeed(input: string): number {
  let hash = 2166136261;
  for (let i = 0; i < input.length; i += 1) {
    hash ^= input.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function addDaysIso(baseDate: Date, days: number): string {
  const next = new Date(baseDate.getTime() + days * 86_400_000);
  return next.toISOString().slice(0, 10);
}

export function buildOfflineSimulation(req: SimulationRunRequest): SimulationResult {
  const question = (req.question ?? "").trim() || "Evaluate the next 30-day engineering milestone";
  const mode = req.mode ?? "decision_tree";
  const horizonDays = Math.max(7, Math.min(365, Math.round(req.horizon_days ?? 30)));
  const weeklyHours = Math.max(1, Math.min(80, Number(req.weekly_hours ?? 20)));
  const weeks = Math.max(1, Math.round(horizonDays / 7));
  const baseHours = Number((weeks * weeklyHours).toFixed(1));
  const seed = req.seed ?? deterministicSeed(`${mode}|${question}|${horizonDays}|${weeklyHours}`);
  const now = new Date();
  const createdAt = now.toISOString().replace(/\.\d{3}Z$/, "Z");
  const dateCompact = createdAt.slice(0, 10).replace(/-/g, "");
  const receiptId = `R-${dateCompact}-${String((seed % 89) + 10).padStart(2, "0")}`;

  const shield = buildOfflinePreMortem({
    proposal: question,
    domain: req.domain ?? null,
    tags: req.tags ?? [],
    k: 5,
  });

  const riskPenalty = shield.risk_level === "high" ? 0.1 : shield.risk_level === "medium" ? 0.05 : 0;
  const pOpt = Number(Math.max(0.14, 0.28 - riskPenalty).toFixed(2));
  const pFail = Number(Math.min(0.45, 0.22 + riskPenalty).toFixed(2));
  const pReal = Number((1 - pOpt - pFail).toFixed(2));
  const topGuardrail =
    shield.mandatory_mitigations[0]?.check ??
    "Timebox the first milestone to 7 days with a falsifiable demo metric.";

  const branches: SimulationBranch[] = [
    {
      name: "optimistic",
      label: "Jarvis-Guided Optimal Path",
      agent: "strategist",
      chrono_color: "emerald",
      probability: pOpt,
      summary: `Scoped single-slice execution for "${question.slice(0, 110)}" hits measurable milestones early with disciplined weekly checkpoints.`,
      assumptions: [
        "Scope stays frozen to one end-to-end deliverable per milestone.",
        `Sustained ${weeklyHours} h/wk cadence without unplanned parallel tracks.`,
      ],
      risks: ["Hidden integration glue in third-party dependencies could add 15–20% effort."],
      guardrails: [topGuardrail, "Gate each sprint increment on automated tests and a recorded demo."],
      milestones: [
        {
          step: 1,
          week: 1,
          target_date: addDaysIso(now, Math.min(7, horizonDays)),
          deliverable: "Walking skeleton + baseline benchmark",
          success_metric: "End-to-end happy path verified with automated checks",
        },
        {
          step: 2,
          week: Math.max(2, weeks),
          target_date: addDaysIso(now, horizonDays),
          deliverable: "Production-hardened release + outcome calibration",
          success_metric: "Zero regressions and documented Brier review",
        },
      ],
      effort_cost: {
        total_hours: Number((baseHours * 0.9).toFixed(1)),
        weekly_hours: weeklyHours,
        horizon_days: horizonDays,
        burnout_risk: weeklyHours > 35 ? "medium" : "low",
        reversibility: "high",
      },
    },
    {
      name: "realistic",
      label: "Conservative Baseline Path",
      agent: "twin",
      chrono_color: "blue",
      probability: pReal,
      summary: `Steady baseline delivery over ${horizonDays} days accounting for realistic debugging, context switches, and verification glue.`,
      assumptions: [
        "Integration and edge-case polish consume ~25% of planned engineering hours.",
        "Weekly Friday review trims lower-priority polish before deadline pressure.",
      ],
      risks: ["Minor schedule slip if external review or setup steps block mid-horizon."],
      guardrails: ["Keep a 20% buffer for integration testing and documentation."],
      milestones: [
        {
          step: 1,
          week: Math.max(1, Math.round(weeks / 2)),
          target_date: addDaysIso(now, Math.max(7, Math.round(horizonDays / 2))),
          deliverable: "Core feature slice verified against fixtures",
          success_metric: "All contract tests and privacy scan pass",
        },
        {
          step: 2,
          week: Math.max(2, weeks),
          target_date: addDaysIso(now, horizonDays),
          deliverable: "Shipped release with known follow-ups logged",
          success_metric: "Core goal met within planned weekly hours",
        },
      ],
      effort_cost: {
        total_hours: Number((baseHours * 1.05).toFixed(1)),
        weekly_hours: weeklyHours,
        horizon_days: horizonDays,
        burnout_risk: weeklyHours > 40 ? "high" : weeklyHours > 28 ? "medium" : "low",
        reversibility: "medium",
      },
    },
    {
      name: "failure_mode",
      label: "Unchecked Habit / Trap Path",
      agent: "critic",
      chrono_color: "amber",
      probability: pFail,
      summary: `Pre-mortem failure branch: unguarded scope expansion or skipped validation turns "${question.slice(0, 90)}" into late rework.`,
      assumptions: ["Treats integration glue as trivial and defers verification until the end."],
      risks:
        shield.warnings.length > 0
          ? shield.warnings.map((w) => `${w.title} (${w.decision_id})`)
          : [
              "Parallel work sprawl erodes deep-work throughput.",
              "Late-stage defects trigger crunch and drop calibration accuracy.",
            ],
      guardrails: [
        topGuardrail,
        "Define explicit Day-7 kill or narrow-scope criteria before investing full horizon hours.",
      ],
      milestones: [
        {
          step: 1,
          week: 1,
          target_date: addDaysIso(now, Math.min(7, horizonDays)),
          deliverable: "Early warning trigger: check WIP count and test coverage",
          success_metric: "Abort parallel sprawl if Day-7 slice is not runnable",
        },
        {
          step: 2,
          week: Math.max(2, weeks),
          target_date: addDaysIso(now, horizonDays),
          deliverable: "Scope reset / recovery checkpoint",
          success_metric: "Cut secondary features to protect core shipping gate",
        },
      ],
      effort_cost: {
        total_hours: Number((baseHours * 1.35).toFixed(1)),
        weekly_hours: Number((weeklyHours * 1.25).toFixed(1)),
        horizon_days: horizonDays,
        burnout_risk: "high",
        reversibility: "low",
      },
    },
  ];

  return {
    receipt_id: receiptId,
    created_at: createdAt,
    mode,
    receipt_mode: mode === "pre_mortem" ? "premortem" : mode === "habit_drift" ? "bandwidth" : "fork",
    seed,
    question,
    horizon_days: horizonDays,
    weekly_hours: weeklyHours,
    domain: req.domain ?? null,
    tags: sanitizeCaptureTags(req.tags),
    decision_id: req.decision_id ?? null,
    intentions: [
      "Strategist: map the highest-leverage de-risked path within the stated weekly hours.",
      "Twin: model realistic engineering velocity including integration and verification overhead.",
      "Critic: surface repeat-mistake patterns and concrete pre-mortem guardrails.",
    ],
    assumptions: [
      `Horizon fixed at ${horizonDays} days at ${weeklyHours} hours/week.`,
      "Offline Demo Mode uses public engineering playbooks (zero private vault data).",
    ],
    branches,
    premortem_shield: shield,
    week1_experiment: `Run a 4-hour Day-1 vertical-slice probe for "${question.slice(0, 80)}" and log whether integration glue stays under 25% of elapsed time.`,
    synthesis: `[Offline Demo] Baseline path (${Math.round(pReal * 100)}%) is most likely; adopt the Jarvis-Guided guardrails (${Math.round(pOpt * 100)}%) to keep the failure branch (${Math.round(pFail * 100)}%) contained.`,
    disclaimer: OFFLINE_DISCLAIMER,
    receipt: {
      schema: "sdt.prediction-receipt/1",
      receipt_id: receiptId,
      created_at: createdAt,
      seed,
      offline_demo: true,
    },
    offline_demo: true,
  };
}

export function buildOfflineCaptureResponse(sanitized: SanitizedCaptureResult): CaptureResponse {
  const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
  const title = sanitized.payload.title || sanitized.payload.text.slice(0, 56) || "Quick capture";
  return {
    path: `offline-demo/captures/${stamp}.md`,
    title,
    visibility: "offline-demo",
    indexed: false,
    ms: 1,
    offline_demo: true,
    sanitized_redactions: sanitized.redactions,
    redacted_kinds: sanitized.redactedKinds,
  };
}

// ---------------------------------------------------------------------------
// HTTP transport helper with timeout + graceful offline fallback
// ---------------------------------------------------------------------------

function resolveDefaultBaseUrl(): string {
  const envUrl =
    typeof import.meta !== "undefined" &&
    typeof (import.meta as unknown as { env?: Record<string, string | undefined> }).env?.VITE_JARVIS_BASE_URL === "string"
      ? (import.meta as unknown as { env?: Record<string, string | undefined> }).env?.VITE_JARVIS_BASE_URL
      : "";
  return (envUrl ?? "").replace(/\/+$/, "");
}

async function postJson<T>(
  path: string,
  body: unknown,
  opts: TwinClientOptions,
): Promise<{ ok: true; data: T } | { ok: false; reason: string }> {
  if (opts.forceOffline) {
    return { ok: false, reason: "forced offline demo mode" };
  }
  const fetchFn = opts.fetchImpl ?? (typeof fetch === "function" ? fetch : undefined);
  if (!fetchFn) {
    return { ok: false, reason: "fetch unavailable" };
  }

  const base = (opts.baseUrl ?? resolveDefaultBaseUrl()).replace(/\/+$/, "");
  const url = `${base}${path}`;
  const controller = typeof AbortController === "function" ? new AbortController() : null;
  const timeoutMs = opts.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const timer =
    controller && timeoutMs > 0
      ? setTimeout(() => {
          controller.abort();
        }, timeoutMs)
      : null;

  try {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      Accept: "application/json",
    };
    if (opts.token) {
      headers.Authorization = `Bearer ${opts.token}`;
    }

    const response = await fetchFn(url, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
      signal: controller?.signal,
    });

    if (!response.ok) {
      return { ok: false, reason: `HTTP ${response.status}` };
    }

    const contentType = response.headers?.get?.("content-type") ?? "";
    if (contentType && !contentType.toLowerCase().includes("json")) {
      return { ok: false, reason: `non-JSON response (${contentType})` };
    }

    const parsed = (await response.json()) as T;
    if (!parsed || typeof parsed !== "object") {
      return { ok: false, reason: "empty JSON payload" };
    }
    return { ok: true, data: parsed };
  } catch (err) {
    const reason = err instanceof Error ? err.message : "network error";
    return { ok: false, reason };
  } finally {
    if (timer !== null) clearTimeout(timer);
  }
}

export async function askPersona(req: PersonaAskRequest, opts: TwinClientOptions = {}): Promise<PersonaAskResponse> {
  const payload: PersonaAskRequest = {
    mode: req.mode === "copilot" ? "copilot" : "twin",
    prompt: req.prompt.trim(),
    policy: req.policy ?? "quick",
    max_tokens: req.max_tokens ?? 1024,
    as_visitor: req.as_visitor ?? false,
    use_memory: req.use_memory ?? true,
  };
  const res = await postJson<Omit<PersonaAskResponse, "offline_demo">>("/v1/jarvis/persona/ask", payload, opts);
  if (!res.ok || typeof res.data.answer !== "string") {
    return buildOfflinePersonaResponse(payload);
  }
  return {
    ...res.data,
    ledger_warnings: Array.isArray(res.data.ledger_warnings) ? res.data.ledger_warnings : [],
    attempts: Array.isArray(res.data.attempts) ? res.data.attempts : [],
    sources: Array.isArray(res.data.sources) ? res.data.sources : [],
    usage: res.data.usage && typeof res.data.usage === "object" ? res.data.usage : {},
    offline_demo: false,
  };
}

export async function runSimulation(req: SimulationRunRequest, opts: TwinClientOptions = {}): Promise<SimulationResult> {
  const payload: SimulationRunRequest = {
    question: req.question.trim(),
    mode: req.mode ?? "decision_tree",
    horizon_days: req.horizon_days ?? 30,
    weekly_hours: req.weekly_hours ?? 20,
    options: req.options ?? [],
    context: req.context ?? null,
    domain: req.domain ?? null,
    tags: sanitizeCaptureTags(req.tags),
    decision_id: req.decision_id ?? null,
    seed: req.seed ?? null,
    as_visitor: req.as_visitor ?? false,
  };
  const res = await postJson<Omit<SimulationResult, "offline_demo">>("/v1/jarvis/simulation/run", payload, opts);
  if (!res.ok || !Array.isArray(res.data.branches) || res.data.branches.length !== 3) {
    return buildOfflineSimulation(payload);
  }
  return {
    ...res.data,
    premortem_shield: {
      ...res.data.premortem_shield,
      offline_demo: false,
    },
    offline_demo: false,
  };
}

export async function runPreMortem(req: PreMortemRequest, opts: TwinClientOptions = {}): Promise<PreMortemReport> {
  const payload: PreMortemRequest = {
    proposal: req.proposal.trim(),
    domain: req.domain ?? null,
    tags: sanitizeCaptureTags(req.tags),
    k: req.k ?? 5,
  };
  const res = await postJson<Omit<PreMortemReport, "offline_demo">>("/v1/jarvis/ledger/premortem", payload, opts);
  if (!res.ok || !Array.isArray(res.data.warnings)) {
    return buildOfflinePreMortem(payload);
  }
  return {
    ...res.data,
    mandatory_mitigations: Array.isArray(res.data.mandatory_mitigations) ? res.data.mandatory_mitigations : [],
    offline_demo: false,
  };
}

export async function captureMemory(req: CaptureRequest, opts: TwinClientOptions = {}): Promise<CaptureResponse> {
  const sanitized = sanitizeCapturePayload(req);
  if (!sanitized.payload.text) {
    return {
      path: "",
      title: sanitized.payload.title ?? "",
      visibility: "rejected",
      indexed: false,
      ms: 0,
      offline_demo: true,
      sanitized_redactions: sanitized.redactions,
      redacted_kinds: sanitized.redactedKinds,
    };
  }

  const res = await postJson<{
    path: string;
    title: string;
    visibility: string;
    indexed: boolean;
    ms: number;
  }>("/v1/jarvis/memory/capture", sanitized.payload, opts);

  if (!res.ok || typeof res.data.path !== "string") {
    return buildOfflineCaptureResponse(sanitized);
  }

  return {
    path: res.data.path,
    title: res.data.title ?? sanitized.payload.title ?? "Captured note",
    visibility: res.data.visibility ?? "owner",
    indexed: Boolean(res.data.indexed),
    ms: typeof res.data.ms === "number" ? res.data.ms : 0,
    offline_demo: false,
    sanitized_redactions: sanitized.redactions,
    redacted_kinds: sanitized.redactedKinds,
  };
}

export function createTwinClient(options: TwinClientOptions = {}): TwinApiClient {
  return {
    askPersona: (req) => askPersona(req, options),
    runSimulation: (req) => runSimulation(req, options),
    runPreMortem: (req) => runPreMortem(req, options),
    captureMemory: (req) => captureMemory(req, options),
  };
}
