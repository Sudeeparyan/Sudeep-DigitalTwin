/**
 * Pure domain model, state reducer, formatters, and public-only sanitizer for
 * Owner Memory Cinema & Public Learning Log (SDT-UI-007; doc 14 §4.5, AGENTS.md R13/R16/R20/R25).
 *
 * Strictly pure TypeScript: zero React, DOM, or Three.js imports so every privacy boundary,
 * timestamp deep-link formatter, search filter, and sanitizer check runs deterministically in Vitest.
 */

export type CinemaCallerScope = "visitor" | "owner";
export type CinemaTab = "learning-log" | "owner-cinema";
export type WatchDepth = "skim" | "watch" | "deep";
export type WatchNoteStatus = "active" | "someday" | "done" | "archived";
export type CinemaConnectionMode = "idle" | "online" | "offline" | "locked";

/**
 * Owner-private frontmatter contract matching `packages/world-data/schema/watch-note.schema.json` (R20).
 * NEVER bundled into public builds or exposed to visitors (R16, R25).
 */
export interface WatchNoteFrontmatter {
  title: string;
  type: "resource";
  status: WatchNoteStatus;
  tags: string[];
  created: string;
  updated: string;
  source: string;
  source_url: string;
  video_id: string;
  channel: string;
  duration: string;
  duration_s: number;
  watched_at: string;
  intent: string;
  depth: WatchDepth;
  hero_frames: string[];
  transcript_source: string;
}

export interface WatchNoteKeyMoment {
  id: string;
  timestamp_s: number;
  timestamp: string;
  label: string;
  summary: string;
  jump_url: string;
}

export interface WatchNoteKeyframe {
  filename: string;
  timestamp_s: number;
  timestamp: string;
  caption: string;
  src?: string;
}

export interface WatchNotePacing {
  shot_count?: number;
  cuts_per_minute?: number;
  mean_shot_length?: number;
  median_shot_length?: number;
}

export interface WatchNoteHookMetrics {
  hook_pattern?: string;
  cuts_in_hook?: number;
  hook_cuts_per_min?: number;
  word_count?: number;
  words_per_sec?: number;
}

/**
 * Owner-only WatchNote card rendered inside the private Memory Cinema.
 */
export interface OwnerWatchNote {
  visibility: "owner";
  frontmatter: WatchNoteFrontmatter;
  tldr: string[];
  key_moments: WatchNoteKeyMoment[];
  keyframes: WatchNoteKeyframe[];
  concepts: string[];
  note_path?: string;
  promoted?: boolean;
  pacing?: WatchNotePacing;
  hook?: WatchNoteHookMetrics;
}

/**
 * Timestamped semantic recall result from `GET /v1/jarvis/video/recall`.
 */
export interface VideoRecallMoment {
  video_id: string;
  title: string;
  channel: string;
  note_path: string;
  timestamp_s: number;
  timestamp: string;
  url: string;
  snippet: string;
  score: number;
}

/**
 * Strictly public, opt-in curated Learning Log card (doc 14 §4.5, R16/R25).
 * Contains ONLY Sudeep's own takeaways and public reference metadata:
 * ZERO private transcripts, ZERO vault links, ZERO personal video URLs, ZERO third-party frames.
 */
export interface PublicLearningCard {
  id: string;
  visibility: "public";
  promoted: true;
  title: string;
  topic: string;
  creator: string;
  studyDate: string;
  takeaway: string;
  appliedIn: string;
  tags: readonly string[];
  referenceUrl?: string;
}

export interface PublicCardAuditResult {
  valid: boolean;
  reasons: string[];
}

export interface SanitizedLearningLogResult {
  safe: PublicLearningCard[];
  rejected: { index: number; reasons: string[] }[];
}

export interface PrivacyBoundaryBadge {
  label: string;
  tone: "visitor-locked" | "owner-unlocked";
  title: string;
  summary: string;
}

export interface CinemaTabSpec {
  id: CinemaTab;
  label: string;
  scopeNote: string;
}

export const CINEMA_TABS: readonly CinemaTabSpec[] = [
  { id: "learning-log", label: "Learning Log", scopeNote: "Public curated takeaways" },
  { id: "owner-cinema", label: "Owner Cinema", scopeNote: "Private watch vault" },
];

export const WATCH_DEPTH_OPTIONS: readonly { value: WatchDepth | "all"; label: string }[] = [
  { value: "all", label: "All depths" },
  { value: "skim", label: "Skim" },
  { value: "watch", label: "Watch" },
  { value: "deep", label: "Deep" },
];

// ---------------------------------------------------------------------------
// WatchNote schema validation (aligned with watch-note.schema.json, R20)
// ---------------------------------------------------------------------------

const ISO_DATE_RE = /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/;
const RFC3339_RE = /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})$/;
const SOURCE_URL_RE = /^(https?:\/\/[^\s]+)?$/;
const VIDEO_ID_RE = /^([A-Za-z0-9_-]{11}|[a-z0-9]+:[A-Za-z0-9_.:-]+)$/;
const YT_BARE_ID_RE = /^[A-Za-z0-9_-]{11}$/;
const DURATION_RE = /^([0-9]{2}:)?[0-9]{2}:[0-9]{2}$/;
const HERO_FRAME_RE = /^hero-[0-9]{2}\.(webp|jpg)$/;
const VALID_STATUSES = new Set<WatchNoteStatus>(["active", "someday", "done", "archived"]);
const VALID_DEPTHS = new Set<WatchDepth>(["skim", "watch", "deep"]);

export function isValidWatchNoteFrontmatter(raw: unknown): raw is WatchNoteFrontmatter {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return false;
  const fm = raw as Record<string, unknown>;

  if (typeof fm.title !== "string" || fm.title.length < 1 || fm.title.length > 300) return false;
  if (fm.type !== "resource") return false;
  if (typeof fm.status !== "string" || !VALID_STATUSES.has(fm.status as WatchNoteStatus)) return false;
  if (
    !Array.isArray(fm.tags) ||
    fm.tags.length > 20 ||
    fm.tags.some((t) => typeof t !== "string" || t.length > 40)
  ) {
    return false;
  }
  if (typeof fm.created !== "string" || !ISO_DATE_RE.test(fm.created)) return false;
  if (typeof fm.updated !== "string" || !ISO_DATE_RE.test(fm.updated)) return false;
  if (typeof fm.source !== "string" || fm.source.length < 1 || fm.source.length > 1000) return false;
  if (typeof fm.source_url !== "string" || fm.source_url.length > 1000 || !SOURCE_URL_RE.test(fm.source_url)) {
    return false;
  }
  if (typeof fm.video_id !== "string" || !VIDEO_ID_RE.test(fm.video_id)) return false;
  if (typeof fm.channel !== "string" || fm.channel.length > 200) return false;
  if (typeof fm.duration !== "string" || !DURATION_RE.test(fm.duration)) return false;
  if (typeof fm.duration_s !== "number" || !Number.isInteger(fm.duration_s) || fm.duration_s < 0) return false;
  if (typeof fm.watched_at !== "string" || !RFC3339_RE.test(fm.watched_at)) return false;
  if (typeof fm.intent !== "string" || fm.intent.length > 500) return false;
  if (typeof fm.depth !== "string" || !VALID_DEPTHS.has(fm.depth as WatchDepth)) return false;
  if (
    !Array.isArray(fm.hero_frames) ||
    fm.hero_frames.length > 6 ||
    fm.hero_frames.some((f) => typeof f !== "string" || !HERO_FRAME_RE.test(f))
  ) {
    return false;
  }
  if (typeof fm.transcript_source !== "string" || fm.transcript_source.length > 80) return false;

  return true;
}

// ---------------------------------------------------------------------------
// Timestamp formatting & ?t= jump links (doc 14 §4.4 / §4.5)
// ---------------------------------------------------------------------------

export function clampSeconds(seconds: number): number {
  if (!Number.isFinite(seconds) || seconds < 0) return 0;
  return Math.round(seconds);
}

/**
 * Formats integer seconds as `MM:SS` (under 1 hour) or `HH:MM:SS` (1 hour and above).
 */
export function formatTimestamp(seconds: number): string {
  const total = clampSeconds(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  const mm = String(minutes).padStart(2, "0");
  const ss = String(secs).padStart(2, "0");
  if (hours > 0) {
    return `${String(hours).padStart(2, "0")}:${mm}:${ss}`;
  }
  return `${mm}:${ss}`;
}

/**
 * Formats a compact `?t=<seconds>s` badge label for timestamp jump buttons (e.g. `?t=42s`).
 */
export function formatTimestampParam(seconds: number): string {
  return `?t=${clampSeconds(seconds)}s`;
}

/**
 * Parses seconds from a number, `?t=42s`, `42s`, `01:30`, or `1:02:05`.
 */
export function parseTimestampSeconds(input: string | number): number {
  if (typeof input === "number") return clampSeconds(input);
  const trimmed = input.trim();
  if (!trimmed) return 0;

  const queryMatch = trimmed.match(/(?:^|[?&])t=(\d+)s?/i);
  if (queryMatch) return clampSeconds(Number(queryMatch[1]));

  const bareSecMatch = trimmed.match(/^(\d+)s?$/i);
  if (bareSecMatch) return clampSeconds(Number(bareSecMatch[1]));

  const parts = trimmed.split(":").map((p) => Number(p));
  if ((parts.length === 2 || parts.length === 3) && parts.every((n) => Number.isFinite(n) && n >= 0)) {
    if (parts.length === 2) return clampSeconds(parts[0] * 60 + parts[1]);
    return clampSeconds(parts[0] * 3600 + parts[1] * 60 + parts[2]);
  }
  return 0;
}

/**
 * Builds a canonical `?t=<seconds>` deep link matching `services/jarvis-core/app/video/service.py`.
 * - 11-char YouTube ID -> `https://youtu.be/<id>?t=<sec>`
 * - HTTP(S) `sourceUrl` -> sets or replaces the `t` query param cleanly
 * - Local/extractor ID without URL -> `<video_id>?t=<sec>`
 */
export function buildTimestampJumpUrl(videoId: string, seconds: number, sourceUrl = ""): string {
  const sec = clampSeconds(seconds);
  const cleanId = videoId.trim();
  if (YT_BARE_ID_RE.test(cleanId)) {
    return `https://youtu.be/${cleanId}?t=${sec}`;
  }

  const trimmedUrl = sourceUrl.trim();
  if (/^https?:\/\/[^\s]+$/i.test(trimmedUrl)) {
    try {
      const parsed = new URL(trimmedUrl);
      parsed.searchParams.set("t", String(sec));
      return parsed.toString();
    } catch {
      // Fall through to videoId fallback
    }
  }

  return `${cleanId || "video"}?t=${sec}`;
}

// ---------------------------------------------------------------------------
// Strict privacy boundary guards (AGENTS.md R16 / R25)
// ---------------------------------------------------------------------------

export function canAccessOwnerCinema(scope: CinemaCallerScope, ownerAuthenticated: boolean): boolean {
  return scope === "owner" && ownerAuthenticated === true;
}

export function resolveVisibleOwnerNotes(
  scope: CinemaCallerScope,
  ownerAuthenticated: boolean,
  notes: readonly OwnerWatchNote[],
): readonly OwnerWatchNote[] {
  if (!canAccessOwnerCinema(scope, ownerAuthenticated)) return [];
  return notes.filter((n) => n.visibility === "owner" && isValidWatchNoteFrontmatter(n.frontmatter));
}

export function resolveVisibleRecallMoments(
  scope: CinemaCallerScope,
  ownerAuthenticated: boolean,
  moments: readonly VideoRecallMoment[],
): readonly VideoRecallMoment[] {
  if (!canAccessOwnerCinema(scope, ownerAuthenticated)) return [];
  return moments;
}

export function getPrivacyBoundaryBadge(
  scope: CinemaCallerScope,
  ownerAuthenticated: boolean,
): PrivacyBoundaryBadge {
  if (canAccessOwnerCinema(scope, ownerAuthenticated)) {
    return {
      label: "Owner Vault Unlocked",
      tone: "owner-unlocked",
      title: "Authenticated owner session — private WatchNotes and semantic recall enabled locally.",
      summary: "Private WatchNotes stay inside your local vault; only curated Learning Log cards are public.",
    };
  }
  return {
    label: "Public Only · Vault Locked",
    tone: "visitor-locked",
    title: "Visitor mode — Owner Memory Cinema is locked; only sanitized Public Learning Log cards are visible.",
    summary: "Curated public study takeaways only. Private watch history, transcripts, and frames are locked.",
  };
}

// ---------------------------------------------------------------------------
// Public Learning Log static data & strict public-only sanitizer (R16 / R25)
// ---------------------------------------------------------------------------

/**
 * Curated, opt-in public study cards authored in Sudeep's own words.
 * Zero private transcripts, zero vault paths, zero personal video URLs, zero third-party frames.
 */
export const PUBLIC_LEARNING_LOG: readonly PublicLearningCard[] = [
  {
    id: "ll-hybrid-rag-evals",
    visibility: "public",
    promoted: true,
    title: "Hybrid Retrieval & Reranking Evaluation Loops",
    topic: "RAG & Evals",
    creator: "Information Retrieval & Production RAG Playbooks",
    studyDate: "2026-10-14",
    takeaway:
      "Measure BM25 + dense vector recall@k and groundedness on a fixed golden set before changing chunk sizes or model tiers; cross-encoder reranking beats larger context windows on latency and precision.",
    appliedIn: "DSW-Local-RAG & Jarvis Hybrid Index",
    tags: ["rag", "evals", "reranking", "retrieval"],
    referenceUrl: "https://github.com/Sudeeparyan/Sudeep-DigitalTwin",
  },
  {
    id: "ll-mcp-governed-tools",
    visibility: "public",
    promoted: true,
    title: "Governed Tool Allowlists & Least-Privilege Agent Boundaries",
    topic: "Agent Systems",
    creator: "Model Context Protocol Specification & Agent Architecture Notes",
    studyDate: "2026-10-29",
    takeaway:
      "Separate read-only intelligence facades from mutating tools using explicit allowlists, typed contracts, and human-in-the-loop approval trays so autonomous loops stay reversible and auditable.",
    appliedIn: "OpenJarvis Router & Agent Hub",
    tags: ["mcp", "agents", "security", "governance"],
    referenceUrl: "https://modelcontextprotocol.io/specification",
  },
  {
    id: "ll-webgl-drawcall-budgets",
    visibility: "public",
    promoted: true,
    title: "Instanced Geometry & Atlas Packing Under 100 Draw Calls",
    topic: "3D WebGL",
    creator: "Real-Time WebGL & Three.js Performance Guides",
    studyDate: "2026-11-08",
    takeaway:
      "Merge static island structures, share instanced billboard atlases, and mount only a single lazy active media surface so mobile GPUs hold steady frame pacing under a strict 100 draw-call ceiling.",
    appliedIn: "Sudeep's Digital World 3D Engine",
    tags: ["threejs", "webgl", "instancing", "performance"],
    referenceUrl: "https://threejs.org/docs/",
  },
  {
    id: "ll-calibration-premortem",
    visibility: "public",
    promoted: true,
    title: "Pre-Mortem Checklists & Brier-Scored Decision Receipts",
    topic: "Engineering Systems",
    creator: "Forecasting & Systems Reliability Literature",
    studyDate: "2026-11-19",
    takeaway:
      "Writing falsifiable 3-branch forecasts with explicit failure-mode guardrails catches scope sprawl and unverified releases earlier than optimistic single-track estimates.",
    appliedIn: "Chrono-Mirror Simulator & Mistake Shield",
    tags: ["forecasting", "premortem", "reliability", "systems"],
    referenceUrl: "https://github.com/Sudeeparyan/Sudeep-DigitalTwin",
  },
];

// Build forbidden-pattern regexes without embedding literal private-vault path tokens in source.
const FORBIDDEN_PUBLIC_FIELDS = new Set([
  "transcript",
  "transcript_source",
  "hero_frames",
  "keyframes",
  "note_path",
  "watched_at",
  "source",
  "source_url",
  "video_id",
  "raw_captions",
  "vault_path",
]);

const FORBIDDEN_PUBLIC_PATTERNS: readonly { reason: string; re: RegExp }[] = [
  { reason: "private-vault-path", re: new RegExp(["private", "vault"].join("_"), "i") },
  { reason: "private-inputs-path", re: new RegExp(["private", "inputs"].join("_"), "i") },
  { reason: "inbox-path", re: new RegExp(["00", "inbox"].join("-"), "i") },
  { reason: "example-code-path", re: new RegExp(["example", "code"].join("_"), "i") },
  { reason: "desks-path", re: new RegExp(["_des", "ks[\\\\/]"].join(""), "i") },
  { reason: "backup-path", re: new RegExp(["_back", "up[\\\\/]"].join(""), "i") },
  { reason: "daily-notes-path", re: new RegExp(["[\\\\/]dai", "ly[\\\\/]"].join(""), "i") },
  { reason: "people-notes-path", re: new RegExp(["[\\\\/]peo", "ple[\\\\/]"].join(""), "i") },
  { reason: "second-brain-vault", re: new RegExp(["Second", "Brain[\\\\/]"].join(""), "i") },
  { reason: "obsidian-uri", re: /^obsidian:\/\//i },
  { reason: "local-file-uri", re: /\bfile:\/\//i },
  {
    reason: "local-windows-path",
    re: new RegExp("[A-Za-z]:(?:\\\\|/)(?:Us" + "ers|Desk" + "top|Docu" + "ments|Down" + "loads)(?:\\\\|/)", "i"),
  },
  {
    reason: "local-unix-path",
    re: new RegExp("/(?:Us" + "ers|ho" + "me)/[A-Za-z0-9._-]+/(?:Desk" + "top|Docu" + "ments|Down" + "loads|\\.ssh|\\.claude)", "i"),
  },
  { reason: "personal-video-url", re: /(?:youtube\.com\/watch|youtu\.be\/|vimeo\.com\/|loom\.com\/share)/i },
  { reason: "watch-history-marker", re: /watch-history\.json|transcript\.md|hero-\d{2}\.(?:webp|jpg)/i },
  { reason: "canary-token", re: new RegExp("SDT-" + "CANARY-[0-9a-f]{16,}", "i") },
  { reason: "api-key-shape", re: /\b(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35})\b/ },
  { reason: "pem-block", re: new RegExp("-----BEG" + "IN [A-Z0-9 ]{1,40}-----") },
  { reason: "email-address", re: /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}/ },
];

function checkTextForPublicLeaks(value: string, fieldName: string, reasons: string[]): void {
  for (const rule of FORBIDDEN_PUBLIC_PATTERNS) {
    if (rule.re.test(value)) {
      reasons.push(`${fieldName}:${rule.reason}`);
    }
  }
}

/**
 * Strictly audits a candidate Public Learning Log card against R16 & R25:
 * - Must explicitly declare `visibility: "public"` and `promoted: true`
 * - Must NOT contain any private WatchNote fields (`transcript`, `hero_frames`, `note_path`, etc.)
 * - Must NOT contain vault paths, local paths, personal video URLs, credentials, or emails
 */
export function auditPublicLearningCard(candidate: unknown): PublicCardAuditResult {
  const reasons: string[] = [];
  if (!candidate || typeof candidate !== "object" || Array.isArray(candidate)) {
    return { valid: false, reasons: ["not-an-object"] };
  }

  const obj = candidate as Record<string, unknown>;
  for (const key of Object.keys(obj)) {
    if (FORBIDDEN_PUBLIC_FIELDS.has(key)) {
      reasons.push(`forbidden-field:${key}`);
    }
  }

  if (obj.visibility !== "public") reasons.push("visibility-not-public");
  if (obj.promoted !== true) reasons.push("not-promoted");

  const requiredStrings = ["id", "title", "topic", "creator", "studyDate", "takeaway", "appliedIn"] as const;
  for (const field of requiredStrings) {
    const val = obj[field];
    if (typeof val !== "string" || !val.trim()) {
      reasons.push(`missing:${field}`);
    } else {
      checkTextForPublicLeaks(val, field, reasons);
    }
  }

  if (typeof obj.studyDate === "string" && !ISO_DATE_RE.test(obj.studyDate)) {
    reasons.push("invalid:studyDate");
  }

  if (!Array.isArray(obj.tags) || obj.tags.some((t) => typeof t !== "string")) {
    reasons.push("invalid:tags");
  } else {
    for (const tag of obj.tags) {
      checkTextForPublicLeaks(tag, "tags", reasons);
    }
  }

  if (obj.referenceUrl !== undefined) {
    if (typeof obj.referenceUrl !== "string" || !/^https:\/\/[^\s]+$/i.test(obj.referenceUrl)) {
      reasons.push("invalid:referenceUrl");
    } else {
      checkTextForPublicLeaks(obj.referenceUrl, "referenceUrl", reasons);
    }
  }

  return { valid: reasons.length === 0, reasons };
}

export function sanitizePublicLearningLog(candidates: readonly unknown[]): SanitizedLearningLogResult {
  const safe: PublicLearningCard[] = [];
  const rejected: { index: number; reasons: string[] }[] = [];

  candidates.forEach((item, index) => {
    const audit = auditPublicLearningCard(item);
    if (!audit.valid) {
      rejected.push({ index, reasons: audit.reasons });
      return;
    }
    const card = item as PublicLearningCard;
    safe.push({
      id: card.id.trim(),
      visibility: "public",
      promoted: true,
      title: card.title.trim(),
      topic: card.topic.trim(),
      creator: card.creator.trim(),
      studyDate: card.studyDate.trim(),
      takeaway: card.takeaway.trim(),
      appliedIn: card.appliedIn.trim(),
      tags: card.tags.map((t) => t.trim()).filter(Boolean),
      ...(card.referenceUrl ? { referenceUrl: card.referenceUrl.trim() } : {}),
    });
  });

  return { safe, rejected };
}

// ---------------------------------------------------------------------------
// Search & filter helpers (pure)
// ---------------------------------------------------------------------------

export function filterPublicLearningCards(
  cards: readonly PublicLearningCard[],
  query: string,
  topicFilter = "all",
): PublicLearningCard[] {
  const q = query.trim().toLowerCase();
  const topic = topicFilter.trim().toLowerCase();

  return cards.filter((card) => {
    if (topic && topic !== "all" && card.topic.toLowerCase() !== topic) {
      return false;
    }
    if (!q) return true;
    const haystack = [
      card.title,
      card.topic,
      card.creator,
      card.takeaway,
      card.appliedIn,
      ...card.tags,
    ]
      .join(" ")
      .toLowerCase();
    return haystack.includes(q);
  });
}

export function getLearningLogTopics(cards: readonly PublicLearningCard[]): string[] {
  const seen = new Set<string>();
  const topics: string[] = [];
  for (const card of cards) {
    if (!seen.has(card.topic)) {
      seen.add(card.topic);
      topics.push(card.topic);
    }
  }
  return topics;
}

export function filterOwnerWatchNotes(
  notes: readonly OwnerWatchNote[],
  query: string,
  depthFilter: WatchDepth | "all" = "all",
): OwnerWatchNote[] {
  const q = query.trim().toLowerCase();

  return notes.filter((note) => {
    if (depthFilter !== "all" && note.frontmatter.depth !== depthFilter) {
      return false;
    }
    if (!q) return true;
    const haystack = [
      note.frontmatter.title,
      note.frontmatter.channel,
      note.frontmatter.video_id,
      note.frontmatter.intent,
      ...note.frontmatter.tags,
      ...note.concepts,
      ...note.tldr,
      ...note.key_moments.flatMap((m) => [m.label, m.summary, m.timestamp]),
      ...note.keyframes.map((kf) => kf.caption),
    ]
      .join(" ")
      .toLowerCase();
    return haystack.includes(q);
  });
}

// ---------------------------------------------------------------------------
// Pure UI State & Reducer (R13)
// ---------------------------------------------------------------------------

export interface SelectedPlaybackTarget {
  videoId: string;
  title: string;
  timestamp_s: number;
  timestamp: string;
  jumpUrl: string;
  label: string;
  keyframeFilename?: string;
}

export interface IngestDraftState {
  url: string;
  intent: string;
  depth: WatchDepth;
}

export interface MemoryCinemaState {
  open: boolean;
  activeTab: CinemaTab;
  callerScope: CinemaCallerScope;
  ownerAuthenticated: boolean;
  connection: CinemaConnectionMode;
  // Public Learning Log state
  publicCards: PublicLearningCard[];
  publicQuery: string;
  publicTopic: string;
  // Owner Cinema state (always empty unless ownerAuthenticated && callerScope === "owner")
  ownerNotes: OwnerWatchNote[];
  ownerNotesLoading: boolean;
  ownerError: string | null;
  cinemaQuery: string;
  depthFilter: WatchDepth | "all";
  selectedVideoId: string | null;
  activePlayback: SelectedPlaybackTarget | null;
  recallMoments: VideoRecallMoment[];
  recallPending: boolean;
  // Quick-ingest draft (owner-only)
  ingestDraft: IngestDraftState;
  ingestPending: boolean;
  ingestMessage: string | null;
}

export interface InitialMemoryCinemaOptions {
  open?: boolean;
  activeTab?: CinemaTab;
  callerScope?: CinemaCallerScope;
  ownerAuthenticated?: boolean;
  publicCards?: readonly unknown[];
  initialNotes?: readonly OwnerWatchNote[];
  initialRecallMoments?: readonly VideoRecallMoment[];
}

export type MemoryCinemaAction =
  | { type: "OPEN" }
  | { type: "CLOSE" }
  | { type: "SET_TAB"; tab: CinemaTab }
  | { type: "SET_SCOPE"; scope: CinemaCallerScope; ownerAuthenticated: boolean }
  | { type: "SET_PUBLIC_QUERY"; query: string }
  | { type: "SET_PUBLIC_TOPIC"; topic: string }
  | { type: "SET_CINEMA_QUERY"; query: string }
  | { type: "SET_DEPTH_FILTER"; depth: WatchDepth | "all" }
  | { type: "SELECT_NOTE"; videoId: string | null }
  | { type: "SELECT_PLAYBACK"; target: SelectedPlaybackTarget | null }
  | { type: "OWNER_NOTES_LOAD_START" }
  | {
      type: "OWNER_NOTES_LOAD_DONE";
      notes: OwnerWatchNote[];
      connection: CinemaConnectionMode;
      error: string | null;
    }
  | { type: "RECALL_START" }
  | {
      type: "RECALL_DONE";
      moments: VideoRecallMoment[];
      connection: CinemaConnectionMode;
      error: string | null;
    }
  | { type: "INGEST_UPDATE_DRAFT"; patch: Partial<IngestDraftState> }
  | { type: "INGEST_START" }
  | {
      type: "INGEST_DONE";
      message: string | null;
      error: string | null;
      connection: CinemaConnectionMode;
      resetDraft?: boolean;
    };

export function createInitialMemoryCinemaState(
  options: InitialMemoryCinemaOptions = {},
): MemoryCinemaState {
  const callerScope: CinemaCallerScope = options.callerScope ?? "visitor";
  const ownerAuthenticated = callerScope === "owner" && Boolean(options.ownerAuthenticated);
  const { safe: publicCards } = sanitizePublicLearningLog(options.publicCards ?? PUBLIC_LEARNING_LOG);
  const visibleNotes = [
    ...resolveVisibleOwnerNotes(callerScope, ownerAuthenticated, options.initialNotes ?? []),
  ];
  const visibleRecall = [
    ...resolveVisibleRecallMoments(callerScope, ownerAuthenticated, options.initialRecallMoments ?? []),
  ];

  return {
    open: options.open ?? false,
    activeTab: options.activeTab ?? "learning-log",
    callerScope,
    ownerAuthenticated,
    connection: ownerAuthenticated ? "idle" : "locked",
    publicCards,
    publicQuery: "",
    publicTopic: "all",
    ownerNotes: visibleNotes,
    ownerNotesLoading: false,
    ownerError: null,
    cinemaQuery: "",
    depthFilter: "all",
    selectedVideoId: visibleNotes[0]?.frontmatter.video_id ?? null,
    activePlayback: null,
    recallMoments: visibleRecall,
    recallPending: false,
    ingestDraft: { url: "", intent: "", depth: "skim" },
    ingestPending: false,
    ingestMessage: null,
  };
}

export function memoryCinemaReducer(
  state: MemoryCinemaState,
  action: MemoryCinemaAction,
): MemoryCinemaState {
  switch (action.type) {
    case "OPEN":
      return { ...state, open: true };
    case "CLOSE":
      return { ...state, open: false };
    case "SET_TAB":
      return { ...state, activeTab: action.tab };
    case "SET_SCOPE": {
      const unlocked = canAccessOwnerCinema(action.scope, action.ownerAuthenticated);
      if (!unlocked) {
        // Immediately purge any private owner state on downgrade/lockout (R16).
        return {
          ...state,
          callerScope: "visitor",
          ownerAuthenticated: false,
          connection: "locked",
          ownerNotes: [],
          ownerNotesLoading: false,
          ownerError: null,
          selectedVideoId: null,
          activePlayback: null,
          recallMoments: [],
          recallPending: false,
          ingestPending: false,
          ingestMessage: null,
        };
      }
      return {
        ...state,
        callerScope: "owner",
        ownerAuthenticated: true,
        connection: state.connection === "locked" ? "idle" : state.connection,
      };
    }
    case "SET_PUBLIC_QUERY":
      return { ...state, publicQuery: action.query };
    case "SET_PUBLIC_TOPIC":
      return { ...state, publicTopic: action.topic };
    case "SET_CINEMA_QUERY":
      return { ...state, cinemaQuery: action.query };
    case "SET_DEPTH_FILTER":
      return { ...state, depthFilter: action.depth };
    case "SELECT_NOTE":
      return {
        ...state,
        selectedVideoId: action.videoId,
        activePlayback: null,
      };
    case "SELECT_PLAYBACK":
      return { ...state, activePlayback: action.target };
    case "OWNER_NOTES_LOAD_START":
      return { ...state, ownerNotesLoading: true, ownerError: null };
    case "OWNER_NOTES_LOAD_DONE": {
      const visible = [...resolveVisibleOwnerNotes(state.callerScope, state.ownerAuthenticated, action.notes)];
      const stillSelected = visible.some((n) => n.frontmatter.video_id === state.selectedVideoId);
      return {
        ...state,
        ownerNotesLoading: false,
        ownerNotes: visible,
        selectedVideoId: stillSelected ? state.selectedVideoId : (visible[0]?.frontmatter.video_id ?? null),
        connection: action.connection,
        ownerError: action.error,
      };
    }
    case "RECALL_START":
      return { ...state, recallPending: true, ownerError: null };
    case "RECALL_DONE": {
      const visible = [
        ...resolveVisibleRecallMoments(state.callerScope, state.ownerAuthenticated, action.moments),
      ];
      return {
        ...state,
        recallPending: false,
        recallMoments: visible,
        connection: action.connection,
        ownerError: action.error,
      };
    }
    case "INGEST_UPDATE_DRAFT":
      return {
        ...state,
        ingestDraft: { ...state.ingestDraft, ...action.patch },
        ingestMessage: null,
      };
    case "INGEST_START":
      return { ...state, ingestPending: true, ingestMessage: null, ownerError: null };
    case "INGEST_DONE":
      return {
        ...state,
        ingestPending: false,
        ingestMessage: action.message,
        ownerError: action.error,
        connection: action.connection,
        ingestDraft: action.resetDraft ? { url: "", intent: "", depth: "skim" } : state.ingestDraft,
      };
  }
}
