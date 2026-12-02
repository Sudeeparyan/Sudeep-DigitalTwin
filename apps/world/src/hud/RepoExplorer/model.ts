/**
 * Pure TypeScript search index, cluster/language filter engine, inspector builder,
 * teleport coordinate math, and public-only privacy guard for the Repo Explorer HUD
 * (SDT-UI-003; docs/plans/01-3D-WORLD-ZONES-AND-230-REPOS.md, AGENTS.md R13/R16/R21).
 *
 * Pure domain module: zero React, DOM, or Three.js imports.
 */

import repoGraphsIndexJson from "../../../../../packages/world-data/repo-graphs/index.json";
import { islandRadius } from "../../domain/layout";
import { labelFor, languageColour, repoList, type WorldRepo } from "../../domain/repos";

export type RepoSortKey = "flagships-first" | "stars" | "recently-updated" | "name-asc";
export type RepoKindFilter = "all" | "original" | "fork";

export interface RepoSortOption {
  readonly value: RepoSortKey;
  readonly label: string;
}

export const REPO_SORT_OPTIONS: readonly RepoSortOption[] = [
  { value: "flagships-first", label: "Flagships First" },
  { value: "stars", label: "Stars" },
  { value: "recently-updated", label: "Recently Updated" },
  { value: "name-asc", label: "A–Z" },
];

/** Human-readable cluster labels aligned with docs/plans/11-GITHUB-REPO-INVENTORY.md. */
export const CLUSTER_LABELS: Readonly<Record<string, string>> = {
  A: "Digital Twin & Memory",
  B: "Applied AI & Agents",
  C: "Career Automation",
  D: "MSc AI Research",
  E: "Engineering & Hardware",
  F: "Full-Stack Web",
  G: "DSA & Core CS",
  "1": "Core Vendored Stack",
  "2": "3D & Embodied Agents",
  "3": "Agent Orchestration",
  "4": "Skill Libraries & Rules",
  "5": "Design & UI Craft",
  "6": "Voice, Sound & Video",
  "7": "Ingestion & Code Graphs",
  "8": "Career & Growth Agents",
  "9": "LLM Training & Fine-Tuning",
  "10": "Learning Library",
  unreviewed: "Recent & Uncategorised",
};

const CLUSTER_ORDER: readonly string[] = [
  "A", "B", "C", "D", "E", "F", "G",
  "1", "2", "3", "4", "5", "6", "7", "8", "9", "10",
  "unreviewed",
];

const CLUSTER_ORDER_INDEX = new Map<string, number>(
  CLUSTER_ORDER.map((id, idx) => [id, idx]),
);

export const LAB_LABELS: Readonly<Record<WorldRepo["lab"], string>> = {
  flagship: "Flagship Lab",
  lite: "Lite Lab",
  shelf: "Skill Forge Shelf",
  none: "Archipelago Island",
};

export interface RepoGraphIndexEntry {
  readonly repo: string;
  readonly graph_file: string;
  readonly group: string;
  readonly flagship: boolean;
  readonly lab: string;
  readonly source: string;
  readonly primary_language: string;
  readonly nodes: number;
  readonly edges: number;
  readonly arcs: number;
  readonly districts: number;
  readonly bytes: number;
  readonly gzip_bytes: number;
  readonly truncated: boolean;
  readonly wall_map?: {
    readonly layers: readonly string[];
    readonly entrypoints: readonly string[];
    readonly summary: string;
  };
}

export type RepoGraphIndexMap = Readonly<Record<string, RepoGraphIndexEntry>>;

interface RawGraphIndexFile {
  readonly repos?: Record<string, RepoGraphIndexEntry>;
}

export const defaultRepoGraphIndex: RepoGraphIndexMap =
  ((repoGraphsIndexJson as unknown as RawGraphIndexFile).repos ?? {}) as RepoGraphIndexMap;

export const defaultPublicRepos: readonly WorldRepo[] = repoList.repos;

export interface RepoGraphSummary {
  readonly nodes: number;
  readonly edges: number;
  readonly arcs: number;
  readonly districts: number;
  readonly primaryLanguage: string;
  readonly layers: readonly string[];
  readonly entrypoints: readonly string[];
  readonly summary: string;
  readonly graphFile: string;
}

export interface RepoLanguageShare {
  readonly name: string;
  readonly bytes: number;
  readonly pct: number;
}

export interface RepoIslandCoordinates {
  readonly x: number;
  readonly y: number;
  readonly z: number;
  readonly ring: number;
  readonly radius: number;
}

export interface RepoTeleportTarget {
  readonly x: number;
  readonly y: number;
  readonly z: number;
  readonly heading: number;
  readonly lookAt: {
    readonly x: number;
    readonly y: number;
    readonly z: number;
  };
}

export interface RepoInspectorDetail {
  readonly id: string;
  readonly name: string;
  readonly displayLabel: string;
  readonly isPeerCollab: boolean;
  readonly kind: WorldRepo["kind"];
  readonly visibility: "public";
  readonly description: string;
  readonly readmeExcerpt: string | null;
  readonly githubUrl: string | null;
  readonly liveDemoUrl: string | null;
  readonly cluster: {
    readonly id: string;
    readonly label: string;
    readonly ring: number;
  };
  readonly language: string | null;
  readonly languageColor: string;
  readonly languages: readonly RepoLanguageShare[];
  readonly topics: readonly string[];
  readonly stars: number;
  readonly forks: number;
  readonly archived: boolean;
  readonly flagship: boolean;
  readonly lab: WorldRepo["lab"];
  readonly labLabel: string;
  readonly createdAt: string;
  readonly pushedAt: string;
  readonly tree: {
    readonly dirs: readonly string[];
    readonly keyFiles: readonly string[];
  };
  readonly graphSummary: RepoGraphSummary | null;
  readonly position: {
    readonly x: number;
    readonly y: number;
    readonly z: number;
  };
  readonly islandCoordinates: RepoIslandCoordinates;
  readonly teleportTarget: RepoTeleportTarget;
  readonly canOpenDiorama: boolean;
}

export interface RepoClusterChip {
  readonly id: string;
  readonly label: string;
  readonly count: number;
}

export interface RepoLanguageOption {
  readonly name: string;
  readonly count: number;
}

export interface IndexedRepoRecord {
  readonly detail: RepoInspectorDetail;
  readonly pushedAtMs: number;
  readonly nameLower: string;
  readonly displayLabelLower: string;
  readonly descriptionLower: string;
  readonly clusterIdLower: string;
  readonly clusterLabelLower: string;
  readonly languageLower: string;
  readonly allLanguagesLower: string;
  readonly topicsLower: readonly string[];
  readonly readmeLower: string;
  readonly searchTokens: readonly string[];
  readonly nameTokens: readonly string[];
}

export interface RepoSearchIndex {
  readonly records: readonly IndexedRepoRecord[];
  readonly byId: ReadonlyMap<string, IndexedRepoRecord>;
  readonly clusterChips: readonly RepoClusterChip[];
  readonly languages: readonly RepoLanguageOption[];
  readonly totalCount: number;
  readonly flagshipCount: number;
  readonly originalCount: number;
  readonly forkCount: number;
  readonly graphBackedCount: number;
}

export interface RepoSearchQuery {
  readonly text?: string;
  readonly cluster?: string;
  readonly language?: string;
  readonly kind?: RepoKindFilter;
  readonly sortBy?: RepoSortKey;
}

export interface RepoSearchHit {
  readonly detail: RepoInspectorDetail;
  readonly score: number;
}

export interface RepoSearchResult {
  readonly items: readonly RepoInspectorDetail[];
  readonly hits: readonly RepoSearchHit[];
  readonly totalMatched: number;
  readonly totalIndexed: number;
  readonly elapsedMs: number;
}

// ---------------------------------------------------------------------------
// Esbuild-safe privacy & public-only sanitizer (AGENTS.md R16 / R21)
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

function sanitizeHttpsUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  const trimmed = url.trim();
  if (!/^https:\/\/[^\s]+$/i.test(trimmed)) return null;
  if (containsPrivateLeak(trimmed)) return null;
  return trimmed;
}

export function isPublicRepo(repo: Pick<WorldRepo, "visibility">): boolean {
  return repo.visibility === "public";
}

export function isPeerCollabName(name: string): boolean {
  return name.trim().toLowerCase().startsWith("peer-collab-");
}

export function getClusterLabel(clusterId: string): string {
  return CLUSTER_LABELS[clusterId] ?? `Cluster ${clusterId}`;
}

// ---------------------------------------------------------------------------
// 3D Island coordinates & teleport target calculation
// ---------------------------------------------------------------------------

function round2(v: number): number {
  const r = Math.round(v * 100) / 100;
  return r === 0 ? 0 : r;
}

export function computeIslandCoordinates(repo: WorldRepo): RepoIslandCoordinates {
  return {
    x: round2(repo.position.x),
    y: round2(repo.position.y),
    z: round2(repo.position.z),
    ring: repo.ring,
    radius: islandRadius(repo),
  };
}

/**
 * Computes a safe landing coordinate on the island deck facing the island center/beacon.
 * Pure deterministic math (zero Three.js imports).
 */
export function computeTeleportTarget(repo: WorldRepo): RepoTeleportTarget {
  const cx = round2(repo.position.x);
  const cy = round2(repo.position.y);
  const cz = round2(repo.position.z);
  const r = islandRadius(repo);
  const standOff = Math.min(Math.max(r * 0.45, 0.65), 1.6);

  const distFromOrigin = Math.hypot(cx, cz);
  const dirX = distFromOrigin > 0.001 ? cx / distFromOrigin : 0;
  const dirZ = distFromOrigin > 0.001 ? cz / distFromOrigin : -1;

  // Stand on the Nexus-facing rim of the island looking inward toward the island beacon.
  const x = round2(cx - dirX * standOff);
  const y = round2(cy + 0.45);
  const z = round2(cz - dirZ * standOff);
  const heading = round2(Math.atan2(cx - x, cz - z));

  return {
    x,
    y,
    z,
    heading,
    lookAt: {
      x: cx,
      y: round2(cy + 1.2),
      z: cz,
    },
  };
}

function buildLanguageBreakdown(languages: Readonly<Record<string, number>>): readonly RepoLanguageShare[] {
  const entries = Object.entries(languages).filter(([, bytes]) => bytes > 0);
  if (entries.length === 0) return [];
  const totalBytes = entries.reduce((sum, [, bytes]) => sum + bytes, 0);
  return entries
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, 6)
    .map(([name, bytes]) => ({
      name,
      bytes,
      pct: totalBytes > 0 ? Math.max(1, Math.round((bytes / totalBytes) * 100)) : 0,
    }));
}

function buildGraphSummary(entry: RepoGraphIndexEntry | undefined): RepoGraphSummary | null {
  if (!entry) return null;
  const layers = (entry.wall_map?.layers ?? []).map((item) => redactSensitiveText(item));
  const entrypoints = (entry.wall_map?.entrypoints ?? []).map((item) => redactSensitiveText(item));
  const fallbackSummary = `${entry.nodes} nodes across ${entry.districts} district(s); ${entry.edges} edge(s).`;
  return {
    nodes: entry.nodes,
    edges: entry.edges,
    arcs: entry.arcs,
    districts: entry.districts,
    primaryLanguage: entry.primary_language,
    layers,
    entrypoints,
    summary: redactSensitiveText(entry.wall_map?.summary ?? fallbackSummary),
    graphFile: entry.graph_file,
  };
}

export function buildRepoInspectorDetail(
  repo: WorldRepo,
  graphIndex: RepoGraphIndexMap = defaultRepoGraphIndex,
): RepoInspectorDetail | null {
  if (!isPublicRepo(repo)) return null;

  const isPeerCollab = isPeerCollabName(repo.name);
  const displayLabel = labelFor(repo);
  const clusterId = repo.group;
  const clusterLabel = getClusterLabel(clusterId);

  const rawDesc = repo.description ? redactSensitiveText(repo.description.trim()) : "";
  const description =
    rawDesc ||
    (isPeerCollab
      ? `Anonymised peer collaboration repository in ${clusterLabel}.`
      : `${repo.kind === "fork" ? "Curated open-source fork" : "Public repository"} in ${clusterLabel}.`);

  const rawExcerpt = repo.readme_excerpt ? redactSensitiveText(repo.readme_excerpt.trim()) : null;
  const readmeExcerpt =
    rawExcerpt && rawExcerpt.toLowerCase() !== description.toLowerCase() ? rawExcerpt : null;

  const topics = repo.topics
    .map((topic) => redactSensitiveText(topic.trim()))
    .filter((topic) => topic.length > 0 && !topic.includes("[REDACTED]"));

  const islandCoordinates = computeIslandCoordinates(repo);
  const teleportTarget = computeTeleportTarget(repo);
  const graphSummary = isPeerCollab ? null : buildGraphSummary(graphIndex[repo.name]);

  return {
    id: repo.name,
    name: isPeerCollab ? displayLabel : repo.name,
    displayLabel,
    isPeerCollab,
    kind: repo.kind,
    visibility: "public",
    description,
    readmeExcerpt,
    githubUrl: isPeerCollab ? null : sanitizeHttpsUrl(repo.url),
    liveDemoUrl: isPeerCollab ? null : sanitizeHttpsUrl(repo.homepage),
    cluster: {
      id: clusterId,
      label: clusterLabel,
      ring: repo.ring,
    },
    language: repo.language ?? null,
    languageColor: languageColour(repo.language),
    languages: buildLanguageBreakdown(repo.languages),
    topics,
    stars: repo.stars,
    forks: repo.forks,
    archived: repo.archived,
    flagship: repo.flagship,
    lab: repo.lab,
    labLabel: LAB_LABELS[repo.lab],
    createdAt: repo.created_at,
    pushedAt: repo.pushed_at,
    tree: {
      dirs: repo.tree.dirs.map((d) => redactSensitiveText(d)),
      keyFiles: repo.tree.key_files.map((f) => redactSensitiveText(f)),
    },
    graphSummary,
    position: {
      x: islandCoordinates.x,
      y: islandCoordinates.y,
      z: islandCoordinates.z,
    },
    islandCoordinates,
    teleportTarget,
    canOpenDiorama: Boolean(graphSummary) || repo.lab === "flagship" || repo.lab === "lite",
  };
}

// ---------------------------------------------------------------------------
// Pre-indexed sub-millisecond search engine (< 16 ms over 250+ repos)
// ---------------------------------------------------------------------------

function tokenize(text: string): string[] {
  if (!text) return [];
  const raw = text.toLowerCase().split(/[^a-z0-9+#.]+/);
  const out: string[] = [];
  for (let i = 0; i < raw.length; i += 1) {
    const token = raw[i];
    if (token.length > 0) out.push(token);
  }
  return out;
}

/** Ordered subsequence match (e.g. "dswrag" -> "dsw-local-rag") with zero allocations. */
function subsequenceScore(query: string, target: string): number {
  if (query.length < 2 || query.length > target.length) return 0;
  let qi = 0;
  let firstHit = -1;
  let lastHit = -1;
  let consecutive = 0;
  for (let ti = 0; ti < target.length && qi < query.length; ti += 1) {
    if (target.charCodeAt(ti) === query.charCodeAt(qi)) {
      if (firstHit === -1) firstHit = ti;
      if (lastHit === ti - 1) consecutive += 1;
      lastHit = ti;
      qi += 1;
    }
  }
  if (qi !== query.length) return 0;
  const span = Math.max(1, lastHit - firstHit + 1);
  const density = query.length / span;
  return Math.round(14 + density * 16 + Math.min(consecutive, 6) * 2);
}

/** Allocation-free check whether two strings are within edit distance 1 (single insert/delete/sub/transpose). */
function isWithinEditDistance1(a: string, b: string): boolean {
  const la = a.length;
  const lb = b.length;
  if (la < 4 || lb < 4) return false;
  if (Math.abs(la - lb) > 1) return false;
  if (a === b) return true;

  let i = 0;
  let j = 0;
  let edits = 0;
  while (i < la && j < lb) {
    if (a.charCodeAt(i) === b.charCodeAt(j)) {
      i += 1;
      j += 1;
      continue;
    }
    edits += 1;
    if (edits > 1) return false;
    // Adjacent transposition (e.g., "pytohn" <-> "python")
    if (
      la === lb &&
      i + 1 < la &&
      a.charCodeAt(i) === b.charCodeAt(j + 1) &&
      a.charCodeAt(i + 1) === b.charCodeAt(j)
    ) {
      i += 2;
      j += 2;
    } else if (la > lb) {
      i += 1;
    } else if (lb > la) {
      j += 1;
    } else {
      i += 1;
      j += 1;
    }
  }
  if (i < la || j < lb) edits += 1;
  return edits <= 1;
}

export function createRepoSearchIndex(
  repos: readonly WorldRepo[] = defaultPublicRepos,
  graphIndex: RepoGraphIndexMap = defaultRepoGraphIndex,
): RepoSearchIndex {
  const records: IndexedRepoRecord[] = [];
  const byId = new Map<string, IndexedRepoRecord>();
  const clusterCounts = new Map<string, number>();
  const languageCounts = new Map<string, number>();

  let flagshipCount = 0;
  let originalCount = 0;
  let forkCount = 0;
  let graphBackedCount = 0;

  for (let i = 0; i < repos.length; i += 1) {
    const detail = buildRepoInspectorDetail(repos[i], graphIndex);
    if (!detail) continue;

    if (detail.flagship) flagshipCount += 1;
    if (detail.kind === "original") originalCount += 1;
    else forkCount += 1;
    if (detail.graphSummary) graphBackedCount += 1;

    clusterCounts.set(detail.cluster.id, (clusterCounts.get(detail.cluster.id) ?? 0) + 1);
    if (detail.language) {
      languageCounts.set(detail.language, (languageCounts.get(detail.language) ?? 0) + 1);
    }

    const nameLower = detail.name.toLowerCase();
    const displayLabelLower = detail.displayLabel.toLowerCase();
    const descriptionLower = detail.description.toLowerCase();
    const clusterIdLower = detail.cluster.id.toLowerCase();
    const clusterLabelLower = detail.cluster.label.toLowerCase();
    const languageLower = (detail.language ?? "").toLowerCase();
    const allLanguagesLower = detail.languages.map((l) => l.name.toLowerCase()).join(" ");
    const topicsLower = detail.topics.map((t) => t.toLowerCase());
    const readmeLower = (detail.readmeExcerpt ?? "").toLowerCase();

    const nameTokens = [...new Set([...tokenize(nameLower), ...tokenize(displayLabelLower)])];
    const searchTokens = [
      ...new Set([
        ...nameTokens,
        ...tokenize(languageLower),
        ...tokenize(allLanguagesLower),
        ...tokenize(clusterLabelLower),
        ...topicsLower.flatMap((t) => tokenize(t)),
        ...tokenize(descriptionLower),
      ]),
    ];

    const parsedPush = Date.parse(detail.pushedAt);
    const record: IndexedRepoRecord = {
      detail,
      pushedAtMs: Number.isNaN(parsedPush) ? 0 : parsedPush,
      nameLower,
      displayLabelLower,
      descriptionLower,
      clusterIdLower,
      clusterLabelLower,
      languageLower,
      allLanguagesLower,
      topicsLower,
      readmeLower,
      searchTokens,
      nameTokens,
    };

    records.push(record);
    byId.set(detail.id, record);
  }

  const distinctClusters: RepoClusterChip[] = [...clusterCounts.entries()]
    .sort((a, b) => {
      const oa = CLUSTER_ORDER_INDEX.get(a[0]) ?? 999;
      const ob = CLUSTER_ORDER_INDEX.get(b[0]) ?? 999;
      return oa - ob || a[0].localeCompare(b[0]);
    })
    .map(([id, count]) => ({
      id,
      label: getClusterLabel(id),
      count,
    }));

  const clusterChips: RepoClusterChip[] = [
    { id: "all", label: "All", count: records.length },
    { id: "flagships", label: "Flagships", count: flagshipCount },
    ...distinctClusters,
  ];

  const languages: RepoLanguageOption[] = [...languageCounts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([name, count]) => ({ name, count }));

  return {
    records,
    byId,
    clusterChips,
    languages,
    totalCount: records.length,
    flagshipCount,
    originalCount,
    forkCount,
    graphBackedCount,
  };
}

function scoreRecordForQuery(
  rec: IndexedRepoRecord,
  normalizedQuery: string,
  queryTokens: readonly string[],
): number {
  if (!normalizedQuery) return 1;

  let totalScore = 0;

  // Full-phrase boosts
  if (rec.nameLower === normalizedQuery || rec.displayLabelLower === normalizedQuery) {
    totalScore += 1000;
  } else if (
    rec.nameLower.startsWith(normalizedQuery) ||
    rec.displayLabelLower.startsWith(normalizedQuery)
  ) {
    totalScore += 500;
  } else if (
    rec.nameLower.includes(normalizedQuery) ||
    rec.displayLabelLower.includes(normalizedQuery)
  ) {
    totalScore += 300;
  }

  // Every query token must match either directly or via fuzzy tolerance.
  for (let i = 0; i < queryTokens.length; i += 1) {
    const token = queryTokens[i];
    let tokenScore = 0;

    if (rec.nameLower === token || rec.displayLabelLower === token) {
      tokenScore = 240;
    } else if (rec.nameTokens.includes(token)) {
      tokenScore = 150;
    } else if (rec.nameLower.includes(token) || rec.displayLabelLower.includes(token)) {
      tokenScore = 95;
    } else if (rec.languageLower === token || rec.clusterIdLower === token) {
      tokenScore = 80;
    } else if (rec.topicsLower.some((t) => t === token || t.includes(token))) {
      tokenScore = 70;
    } else if (rec.clusterLabelLower.includes(token) || rec.allLanguagesLower.includes(token)) {
      tokenScore = 55;
    } else if (rec.descriptionLower.includes(token) || rec.readmeLower.includes(token)) {
      tokenScore = 35;
    } else {
      // Fuzzy fallback: ordered subsequence on name, or 1-edit typo on key tokens
      const sub = subsequenceScore(token, rec.nameLower);
      if (sub > 0) {
        tokenScore = sub;
      } else if (token.length >= 4) {
        for (let k = 0; k < rec.searchTokens.length; k += 1) {
          if (isWithinEditDistance1(token, rec.searchTokens[k])) {
            tokenScore = 22;
            break;
          }
        }
      }
    }

    if (tokenScore === 0) return 0;
    totalScore += tokenScore;
  }

  return totalScore;
}

function nowMs(): number {
  return typeof performance !== "undefined" && typeof performance.now === "function"
    ? performance.now()
    : Date.now();
}

export function searchRepoIndex(
  index: RepoSearchIndex,
  query: RepoSearchQuery = {},
): RepoSearchResult {
  const start = nowMs();

  const rawText = (query.text ?? "").trim();
  const normalizedQuery = rawText.toLowerCase();
  const queryTokens = tokenize(normalizedQuery);
  const cluster = query.cluster ?? "all";
  const language = query.language ?? "all";
  const kind = query.kind ?? "all";
  const sortBy: RepoSortKey = query.sortBy ?? "flagships-first";

  const matched: { rec: IndexedRepoRecord; score: number }[] = [];

  for (let i = 0; i < index.records.length; i += 1) {
    const rec = index.records[i];
    const d = rec.detail;

    if (cluster === "flagships") {
      if (!d.flagship) continue;
    } else if (cluster !== "all") {
      if (d.cluster.id !== cluster) continue;
    }

    if (language !== "all") {
      if (d.language !== language) continue;
    }

    if (kind !== "all") {
      if (d.kind !== kind) continue;
    }

    const score = scoreRecordForQuery(rec, normalizedQuery, queryTokens);
    if (score > 0) {
      matched.push({ rec, score });
    }
  }

  matched.sort((a, b) => {
    const da = a.rec.detail;
    const db = b.rec.detail;

    if (sortBy === "flagships-first") {
      if (da.flagship !== db.flagship) return da.flagship ? -1 : 1;
      if (normalizedQuery && a.score !== b.score) return b.score - a.score;
      if (da.stars !== db.stars) return db.stars - da.stars;
      if (a.rec.pushedAtMs !== b.rec.pushedAtMs) return b.rec.pushedAtMs - a.rec.pushedAtMs;
      return da.displayLabel.localeCompare(db.displayLabel);
    }

    if (sortBy === "stars") {
      if (da.stars !== db.stars) return db.stars - da.stars;
      if (da.flagship !== db.flagship) return da.flagship ? -1 : 1;
      if (normalizedQuery && a.score !== b.score) return b.score - a.score;
      return da.displayLabel.localeCompare(db.displayLabel);
    }

    if (sortBy === "recently-updated") {
      if (a.rec.pushedAtMs !== b.rec.pushedAtMs) return b.rec.pushedAtMs - a.rec.pushedAtMs;
      if (da.stars !== db.stars) return db.stars - da.stars;
      return da.displayLabel.localeCompare(db.displayLabel);
    }

    // name-asc (A–Z)
    return da.displayLabel.localeCompare(db.displayLabel) || da.id.localeCompare(db.id);
  });

  const hits: RepoSearchHit[] = new Array(matched.length);
  const items: RepoInspectorDetail[] = new Array(matched.length);
  for (let i = 0; i < matched.length; i += 1) {
    hits[i] = { detail: matched[i].rec.detail, score: matched[i].score };
    items[i] = matched[i].rec.detail;
  }

  const elapsedMs = Math.max(0, Math.round((nowMs() - start) * 1000) / 1000);

  return {
    items,
    hits,
    totalMatched: items.length,
    totalIndexed: index.totalCount,
    elapsedMs,
  };
}

// ---------------------------------------------------------------------------
// Pure UI state reducer & keyboard navigation helpers
// ---------------------------------------------------------------------------

export interface RepoExplorerState {
  readonly open: boolean;
  readonly query: string;
  readonly cluster: string;
  readonly language: string;
  readonly kind: RepoKindFilter;
  readonly sortBy: RepoSortKey;
  readonly selectedRepoId: string | null;
}

export interface InitialRepoExplorerOptions {
  readonly open?: boolean;
  readonly query?: string;
  readonly cluster?: string;
  readonly language?: string;
  readonly kind?: RepoKindFilter;
  readonly sortBy?: RepoSortKey;
  readonly selectedRepoId?: string | null;
}

export type RepoExplorerAction =
  | { type: "OPEN" }
  | { type: "CLOSE" }
  | { type: "SET_QUERY"; query: string }
  | { type: "SET_CLUSTER"; cluster: string }
  | { type: "SET_LANGUAGE"; language: string }
  | { type: "SET_KIND"; kind: RepoKindFilter }
  | { type: "SET_SORT"; sortBy: RepoSortKey }
  | { type: "SELECT_REPO"; repoId: string | null }
  | { type: "RESET_FILTERS" };

export function createInitialRepoExplorerState(
  options: InitialRepoExplorerOptions = {},
): RepoExplorerState {
  return {
    open: options.open ?? false,
    query: options.query ?? "",
    cluster: options.cluster ?? "all",
    language: options.language ?? "all",
    kind: options.kind ?? "all",
    sortBy: options.sortBy ?? "flagships-first",
    selectedRepoId: options.selectedRepoId ?? null,
  };
}

export function repoExplorerReducer(
  state: RepoExplorerState,
  action: RepoExplorerAction,
): RepoExplorerState {
  switch (action.type) {
    case "OPEN":
      return { ...state, open: true };
    case "CLOSE":
      return { ...state, open: false };
    case "SET_QUERY":
      return { ...state, query: action.query };
    case "SET_CLUSTER":
      return { ...state, cluster: action.cluster };
    case "SET_LANGUAGE":
      return { ...state, language: action.language };
    case "SET_KIND":
      return { ...state, kind: action.kind };
    case "SET_SORT":
      return { ...state, sortBy: action.sortBy };
    case "SELECT_REPO":
      return { ...state, selectedRepoId: action.repoId };
    case "RESET_FILTERS":
      return {
        ...state,
        query: "",
        cluster: "all",
        language: "all",
        kind: "all",
        sortBy: "flagships-first",
      };
    default:
      return state;
  }
}

export function resolveNextRepoIndex(
  currentIndex: number,
  total: number,
  key: "ArrowDown" | "ArrowUp" | "Home" | "End",
): number {
  if (total <= 0) return -1;
  if (key === "Home") return 0;
  if (key === "End") return total - 1;
  if (key === "ArrowDown") {
    return currentIndex < 0 ? 0 : (currentIndex + 1) % total;
  }
  return currentIndex <= 0 ? total - 1 : currentIndex - 1;
}

export function formatShortDate(iso: string): string {
  if (!iso || iso.length < 10) return "—";
  return iso.slice(0, 10);
}

/** Stable CSS-safe token for primary language color dot without inline styles. */
export function languageSlug(language: string | null | undefined): string {
  if (!language) return "other";
  const slug = language
    .toLowerCase()
    .replace(/\+\+/g, "pp")
    .replace(/#/g, "sharp")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return slug || "other";
}
