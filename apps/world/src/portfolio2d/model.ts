// Pure TypeScript view-model builder for the 2D /portfolio parity route (SDT-UI-002, AGENTS.md R13/R16).
// Transforms the public biography.json and repos.json bundles into structured sections with zero DOM/Three.js dependencies.
import type { Biography } from "../../../../packages/world-data/generated/ts/biography";
import type { Repo } from "../../../../packages/world-data/generated/ts/repo";
import type { RepoList } from "../../../../packages/world-data/generated/ts/repo-list";
import biographyJson from "../../../../packages/world-data/biography/biography.json";
import reposJson from "../../../../packages/world-data/repos/repos.json";

export type BiographyBundle = Biography;
export type RepoListBundle = RepoList;
export type PublicRepo = Repo;

export const defaultBiography = biographyJson as unknown as Biography;
export const defaultRepoList = reposJson as unknown as RepoList;

/** Human-readable group labels aligned with docs/plans/11-GITHUB-REPO-INVENTORY.md. */
export const GROUP_LABELS: Readonly<Record<string, string>> = {
  A: "Digital Twin, Memory & Portfolio",
  B: "Applied AI & Agent Systems",
  C: "Career Automation",
  D: "MSc AI Research (NCI)",
  E: "Engineering & Hardware",
  F: "Full-Stack Web Era",
  G: "Learning, DSA & CS",
  "1": "Core Vendored Stack",
  "2": "Game Dev, 3D & Embodied Agents",
  "3": "Agent Orchestration & Harnesses",
  "4": "Skill Libraries & Agent Rules",
  "5": "Design & UI Taste",
  "6": "Voice, Sound & Video",
  "7": "Knowledge Ingestion & Code Graphs",
  "8": "Career & Growth Agents",
  "9": "LLM Training & Fine-Tuning",
  "10": "Learning Library (Skill Forge)",
  unreviewed: "Recent & Uncategorised",
};

const GROUP_ORDER = [
  "A", "B", "C", "D", "E", "F", "G",
  "1", "2", "3", "4", "5", "6", "7", "8", "9", "10",
  "unreviewed",
] as const;

interface FlagshipMeta {
  readonly architectureHighlight: string;
  readonly worldPlace: string;
  readonly fallbackSummary: string;
}

/** Factual architecture highlights for the 12 curated flagship labs (docs/plans/11 & curation). */
const FLAGSHIP_META: Readonly<Record<string, FlagshipMeta>> = {
  SecondBrain: {
    architectureHighlight: "5-level PARA Markdown knowledge engine: folders, wiki index, semantic search, knowledge graph, and autonomous librarian.",
    worldPlace: "Nexus · Librarian Robot",
    fallbackSummary: "Personal AI-operated Markdown knowledge vault with brain.py CLI and structured retrieval.",
  },
  TRACE: {
    architectureHighlight: "Detect -> fix -> verify self-healing telecom network loop orchestrated by an ADK principal agent with live telemetry.",
    worldPlace: "FDE Tower · Machine Room",
    fallbackSummary: "Traffic & Resource Agentic Control Engine for autonomous anomaly detection and remediation.",
  },
  ICARE: {
    architectureHighlight: "Hierarchical ADK multi-agent system (principal -> coordinators -> child agents) built for full agent-level observability.",
    worldPlace: "NCI Spire · Agent Office",
    fallbackSummary: "Visible multi-agent architecture for autonomous driving decision pipelines.",
  },
  Sudeep_final_submission: {
    architectureHighlight: "Governed multi-format ingestion pipeline (PDF, DOCX, XLSX, PPTX, CSV, ZIP -> Markdown) with per-file confidence scores and vision captions.",
    worldPlace: "Library · Ingestion Machine",
    fallbackSummary: "Conversion-first Knowledge Hub Markdown Converter with manifest tracking and confidence scoring.",
  },
  "DSW-Local-RAG": {
    architectureHighlight: "Fully offline Tier-1 local RAG architecture pairing Ollama models with a persistent vector store, streaming chat, Python API, and CLI.",
    worldPlace: "FDE Tower · Machine Room",
    fallbackSummary: "Offline-first local LLM and retrieval-augmented generation system.",
  },
  "UniFund-Cityupstart": {
    architectureHighlight: "Agent-as-a-Service platform where personal agents level up with context, paired with Runway Studio, Agent Studio, and MCP connectors.",
    worldPlace: "Nexus · Twin Level Meter",
    fallbackSummary: "Personal finance and knowledge agent platform with context-driven levelling.",
  },
  "accessibility-auditor": {
    architectureHighlight: "Hybrid WCAG 2.1 compliance engine combining deterministic axe-core rules with an LLM semantic review layer (Express/React + AWS serverless).",
    worldPlace: "FDE Tower",
    fallbackSummary: "Scalable accessibility auditing platform pairing rule-based checks with semantic remediation.",
  },
  AI_Academy: {
    architectureHighlight: "Client/server full-stack AI education platform in TypeScript and Python with CI, structured modules, and applied project workflows.",
    worldPlace: "Industry Tower · Soliton Floor",
    fallbackSummary: "Interactive AI learning platform built for structured classes, mentorship, and applied engineering.",
  },
  "template-resume-automation": {
    architectureHighlight: "Private-by-default career workspace with role discovery, honest CV tailoring, morning jobs, and a strict human-in-the-loop never-auto-send rule.",
    worldPlace: "Career Wing · Career Robot",
    fallbackSummary: "Structured job-search automation workspace designed for international graduate roles.",
  },
  GRASP: {
    architectureHighlight: "Autonomous driving research harness combining autodrive-ai-sim (React + TypeScript + Vitest over HighwayEnv) with ADK agents.",
    worldPlace: "NCI Spire · Lab",
    fallbackSummary: "MSc research suite for interactive autonomous-driving simulation and evaluation.",
  },
  "thesis-project": {
    architectureHighlight: "Natural-language intention sharing at intersections: LLM autonomous vehicles announce intent before acting, benchmarked across seeded A/B runs.",
    worldPlace: "NCI Spire · Chrono-Mirror Demo",
    fallbackSummary: "Multi-agent LLM autonomous intersection negotiation built on HighwayEnv.",
  },
  DSA: {
    architectureHighlight: "Compute-once, replay-anywhere pattern: Python computes algorithm traces into deterministic JSON rendered as line-by-line 3D walkthroughs.",
    worldPlace: "Skill Forge · Code Realm",
    fallbackSummary: "NeetCode 150 interactive study site with step-by-step algorithm visualisations.",
  },
};

export interface ExternalLink {
  readonly label: string;
  readonly url: string;
}

export interface PortfolioStats {
  readonly totalRepos: number;
  readonly originalRepos: number;
  readonly forkedRepos: number;
  readonly flagshipCount: number;
  readonly skillCount: number;
  readonly certificationCount: number;
}

export interface HeroSection {
  readonly name: string;
  readonly headline: string;
  readonly summary: string;
  readonly location: string | null;
  readonly roles: readonly string[];
  readonly stats: PortfolioStats;
  readonly links: readonly ExternalLink[];
}

export type OdysseyStageId = "sri-chaitanya" | "amrita" | "soliton" | "nci-dublin" | "fde-ai-labs";

export interface OdysseyEntry {
  readonly id: string;
  readonly kind: "education" | "experience" | "lab";
  readonly organisation: string;
  readonly title: string;
  readonly start: string;
  readonly end: string | null;
  readonly location: string | null;
  readonly highlights: readonly string[];
}

export interface OdysseyStage {
  readonly id: OdysseyStageId;
  readonly order: number;
  readonly label: string;
  readonly subtitle: string;
  readonly period: string;
  readonly location: string;
  readonly era: "school" | "btech" | "industry" | "msc" | "fde-labs";
  readonly highlights: readonly string[];
  readonly entries: readonly OdysseyEntry[];
  readonly relatedRepoCount: number;
}

export interface LanguageShare {
  readonly name: string;
  readonly bytes: number;
  readonly percent: number;
}

export interface FlagshipProject {
  readonly name: string;
  readonly displayName: string;
  readonly group: string;
  readonly groupLabel: string;
  readonly language: string | null;
  readonly languages: readonly LanguageShare[];
  readonly url: string | null;
  readonly homepage: string | null;
  readonly stars: number;
  readonly forks: number;
  readonly createdAt: string;
  readonly pushedAt: string;
  readonly ring: number;
  readonly worldPlace: string;
  readonly summary: string;
  readonly architectureHighlight: string;
  readonly dirs: readonly string[];
  readonly keyFiles: readonly string[];
  readonly topics: readonly string[];
}

export interface PortfolioRepo {
  readonly name: string;
  readonly displayName: string;
  readonly isPeerCollab: boolean;
  readonly kind: "original" | "fork";
  readonly visibility: "public" | "private-shell";
  readonly group: string;
  readonly groupLabel: string;
  readonly flagship: boolean;
  readonly lab: "flagship" | "lite" | "shelf" | "none";
  readonly language: string | null;
  readonly languageBucket: string;
  readonly languages: readonly string[];
  readonly description: string | null;
  readonly readmeExcerpt: string | null;
  readonly url: string | null;
  readonly homepage: string | null;
  readonly upstream: string | null;
  readonly topics: readonly string[];
  readonly stars: number;
  readonly forks: number;
  readonly createdAt: string;
  readonly pushedAt: string;
  readonly archived: boolean;
  readonly ring: number;
  /** Precomputed lowercase search haystack for < 1ms instant filtering. */
  readonly searchIndex: string;
}

export interface GroupFacet {
  readonly id: string;
  readonly label: string;
  readonly count: number;
}

export interface LanguageFacet {
  readonly language: string;
  readonly count: number;
}

export interface RepoCatalogSummary {
  readonly total: number;
  readonly original: number;
  readonly fork: number;
  readonly peerCollab: number;
  readonly groups: readonly GroupFacet[];
  readonly languages: readonly LanguageFacet[];
}

export interface SkillGroupView {
  readonly group: string;
  readonly items: readonly string[];
}

export interface CertificationView {
  readonly id: string;
  readonly name: string;
  readonly issuer: string;
  readonly date: string | null;
  readonly url: string | null;
}

export interface BiographyProjectView {
  readonly id: string;
  readonly title: string;
  readonly summary: string;
  readonly tech: readonly string[];
  readonly repo: string | null;
  readonly url: string | null;
}

export interface PortfolioModel {
  readonly hero: HeroSection;
  readonly odysseyStages: readonly OdysseyStage[];
  readonly biographyMilestones: readonly OdysseyEntry[];
  readonly flagships: readonly FlagshipProject[];
  readonly biographyProjects: readonly BiographyProjectView[];
  readonly repos: readonly PortfolioRepo[];
  readonly catalog: RepoCatalogSummary;
  readonly skillGroups: readonly SkillGroupView[];
  readonly certifications: readonly CertificationView[];
  readonly externalLinks: readonly ExternalLink[];
}

export interface RepoFilterOptions {
  readonly query?: string;
  readonly group?: string | null;
  readonly language?: string | null;
  readonly kind?: "all" | "original" | "fork";
  readonly flagshipOnly?: boolean;
}

export interface PrivacyCheckResult {
  readonly ok: boolean;
  readonly violations: readonly string[];
}

const PEER_REPO_RE = /^peer-collab-\d+$/;

const FORBIDDEN_FIELD_NAMES = new Set([
  "email",
  "emails",
  "phone",
  "phonenumber",
  "mobile",
  "address",
  "street",
  "ssn",
  "passport",
  "secret",
  "secrets",
  "apikey",
  "token",
  "password",
  "credential",
  "credentials",
  "vault",
  "privatenotes",
  "personalnotes",
]);

const EMAIL_RE = /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}(?![A-Za-z0-9-])/;
const LOCAL_PATH_RE = /(?<![A-Za-z0-9])[A-Za-z]:(?:\\|\/)(?:Users|Documents and Settings|Desktop|Documents|Downloads)(?:\\|\/)/i;
const PRIVATE_DIR_RE = new RegExp(
  [
    ["private", "vault"].join("_"),
    ["private", "inputs"].join("_"),
    ["00", "inbox"].join("-"),
    `[\\\\/]${"daily"}[\\\\/]`,
    `[\\\\/]${"people"}[\\\\/]`,
  ].join("|"),
  "i",
);

export function groupLabelFor(group: string): string {
  return GROUP_LABELS[group] ?? `Group ${group}`;
}

export function isPeerCollabRepo(name: string): boolean {
  return PEER_REPO_RE.test(name);
}

function formatLanguageShares(languages: Readonly<Record<string, number>>): LanguageShare[] {
  const entries = Object.entries(languages).filter(([, bytes]) => bytes > 0);
  const total = entries.reduce((sum, [, bytes]) => sum + bytes, 0);
  if (total === 0) return [];
  return entries
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, 5)
    .map(([name, bytes]) => ({
      name,
      bytes,
      percent: Math.round((bytes / total) * 1000) / 10,
    }));
}

function toPortfolioRepo(raw: Repo): PortfolioRepo {
  const peer = isPeerCollabRepo(raw.name);
  const privateShell = raw.visibility === "private-shell";
  const scrub = peer || privateShell;

  const displayName = peer ? "Peer collaboration" : raw.name;
  const groupLabel = groupLabelFor(raw.group);
  const languageBucket = raw.language ?? "Other";
  const languages = Object.keys(raw.languages).sort((a, b) => (raw.languages[b] ?? 0) - (raw.languages[a] ?? 0) || a.localeCompare(b));

  const description = scrub ? null : raw.description;
  const readmeExcerpt = scrub ? null : raw.readme_excerpt;
  const url = scrub ? null : raw.url;
  const homepage = scrub ? null : raw.homepage;
  const upstream = scrub ? null : raw.upstream;
  const topics = scrub ? [] : [...raw.topics];

  const haystackParts = [
    raw.name,
    displayName,
    raw.language,
    languageBucket,
    ...languages,
    raw.group,
    groupLabel,
    raw.kind,
    raw.flagship ? "flagship" : null,
    ...(scrub ? [] : [description, readmeExcerpt, upstream, ...topics]),
  ];

  return {
    name: raw.name,
    displayName,
    isPeerCollab: peer,
    kind: raw.kind,
    visibility: raw.visibility,
    group: raw.group,
    groupLabel,
    flagship: scrub ? false : raw.flagship,
    lab: privateShell ? "none" : raw.lab,
    language: raw.language,
    languageBucket,
    languages,
    description,
    readmeExcerpt,
    url,
    homepage,
    upstream,
    topics,
    stars: raw.stars,
    forks: raw.forks,
    createdAt: raw.created_at,
    pushedAt: raw.pushed_at,
    archived: raw.archived,
    ring: raw.ring,
    searchIndex: haystackParts.filter(Boolean).join(" ").toLowerCase(),
  };
}

function buildFlagships(rawRepos: readonly Repo[]): FlagshipProject[] {
  const rank = new Map(Object.keys(FLAGSHIP_META).map((name, i) => [name, i]));
  return rawRepos
    .filter((r) => r.flagship && r.visibility === "public" && !isPeerCollabRepo(r.name))
    .sort((a, b) => {
      const ra = rank.get(a.name) ?? 999;
      const rb = rank.get(b.name) ?? 999;
      return ra - rb || a.name.localeCompare(b.name);
    })
    .map((r) => {
      const meta = FLAGSHIP_META[r.name];
      const groupLabel = groupLabelFor(r.group);
      const summary = r.readme_excerpt ?? r.description ?? meta?.fallbackSummary ?? `${r.name} (${groupLabel}).`;
      const architectureHighlight =
        meta?.architectureHighlight ??
        `Structured ${r.language ?? "multi-language"} architecture in ${groupLabel}.`;

      return {
        name: r.name,
        displayName: r.name,
        group: r.group,
        groupLabel,
        language: r.language,
        languages: formatLanguageShares(r.languages),
        url: r.url,
        homepage: r.homepage,
        stars: r.stars,
        forks: r.forks,
        createdAt: r.created_at,
        pushedAt: r.pushed_at,
        ring: r.ring,
        worldPlace: meta?.worldPlace ?? groupLabel,
        summary,
        architectureHighlight,
        dirs: [...r.tree.dirs],
        keyFiles: [...r.tree.key_files],
        topics: [...r.topics],
      };
    });
}

function eduToEntry(e: Biography["education"][number]): OdysseyEntry {
  return {
    id: e.id,
    kind: "education",
    organisation: e.institution,
    title: e.field ? `${e.degree} in ${e.field}` : e.degree,
    start: e.start,
    end: e.end,
    location: e.location,
    highlights: [...e.highlights],
  };
}

function expToEntry(e: Biography["experience"][number]): OdysseyEntry {
  return {
    id: e.id,
    kind: "experience",
    organisation: e.organisation,
    title: e.role,
    start: e.start,
    end: e.end,
    location: e.location,
    highlights: [...e.highlights],
  };
}

function buildOdyssey(
  biography: Biography,
  repos: readonly PortfolioRepo[],
  flagships: readonly FlagshipProject[],
): { stages: OdysseyStage[]; milestones: OdysseyEntry[] } {
  const eduEntries = biography.education.map(eduToEntry);
  const expEntries = biography.experience.map(expToEntry);
  const milestones = [...eduEntries, ...expEntries].sort(
    (a, b) => a.start.localeCompare(b.start) || a.id.localeCompare(b.id),
  );

  const eduById = new Map(eduEntries.map((e) => [e.id, e]));
  const expById = new Map(expEntries.map((e) => [e.id, e]));

  const schoolEntries = biography.education
    .filter((e) => e.era === "school")
    .map((e) => eduById.get(e.id)!)
    .sort((a, b) => a.start.localeCompare(b.start));

  const amritaEntries = [
    ...biography.education.filter((e) => e.era === "btech").map((e) => eduById.get(e.id)!),
    ...[expById.get("dr-narla-tatarao-thermal-power-station"), expById.get("edureka")].filter(
      (x): x is OdysseyEntry => Boolean(x),
    ),
  ].sort((a, b) => a.start.localeCompare(b.start));

  const solitonEntries = [
    ...biography.experience
      .filter((e) => e.id !== "dr-narla-tatarao-thermal-power-station" && e.id !== "edureka")
      .map((e) => expById.get(e.id)!),
  ].sort((a, b) => a.start.localeCompare(b.start));

  const nciEntries = biography.education
    .filter((e) => e.era === "msc")
    .map((e) => eduById.get(e.id)!)
    .sort((a, b) => a.start.localeCompare(b.start));

  const fdeFlagships = flagships.filter((f) => f.group === "A" || f.group === "B" || f.group === "C");
  const fdeEntry: OdysseyEntry = {
    id: "fde-ai-labs",
    kind: "lab",
    organisation: "FDE AI Labs & Digital Twin",
    title: biography.person.headline,
    start: "2025",
    end: null,
    location: biography.person.location ?? "Dublin, Ireland",
    highlights: [
      `Engineered ${fdeFlagships.length} applied AI & agent flagship systems including TRACE, ICARE, DSW-Local-RAG, and SecondBrain.`,
      "Built production-grade multi-agent workflows, governed Markdown ingestion, hybrid WCAG auditing, and local-first LLM tooling.",
      "Synthesised all public engineering work into the Sudeep Digital Twin 3D World and accessible 2D parity portfolio.",
    ],
  };

  const countGroups = (groups: readonly string[]) =>
    repos.filter((r) => groups.includes(r.group)).length;

  const stages: OdysseyStage[] = [
    {
      id: "sri-chaitanya",
      order: 1,
      label: "Sri Chaitanya",
      subtitle: "Secondary & Higher Secondary Foundations",
      period: "2016 – 2019",
      location: "Vijayawada, India",
      era: "school",
      highlights: schoolEntries.flatMap((e) =>
        e.highlights.length > 0 ? e.highlights.map((h) => `${e.title}: ${h}`) : [e.title],
      ),
      entries: schoolEntries,
      relatedRepoCount: 0,
    },
    {
      id: "amrita",
      order: 2,
      label: "Amrita Vishwa Vidyapeetham",
      subtitle: "B.Tech · Hardware, Full-Stack & Industrial Training",
      period: "2019 – 2023",
      location: "Coimbatore, India",
      era: "btech",
      highlights: [
        "Bachelor of Technology (First Class) with hands-on autonomous rover and quadcopter hardware builds.",
        "Full-Stack Web Developer Internship at Edureka (React, Node.js, Python, scalable web architecture).",
        "Implant training at Dr. Narla Tatarao Thermal Power Station (VTPS) strengthening systems-level engineering.",
      ],
      entries: amritaEntries,
      relatedRepoCount: countGroups(["E", "F"]),
    },
    {
      id: "soliton",
      order: 3,
      label: "Soliton Technologies",
      subtitle: solitonEntries[0]?.title ?? "Senior Project Engineer (R&D Department)",
      period: "2023 – Present",
      location: "Industry R&D",
      era: "industry",
      highlights: (solitonEntries[0]?.highlights ?? []).slice(0, 6),
      entries: solitonEntries,
      relatedRepoCount: countGroups(["B", "G"]),
    },
    {
      id: "nci-dublin",
      order: 4,
      label: "National College of Ireland (NCI Dublin)",
      subtitle: "MSc in Artificial Intelligence",
      period: "2025 – 2026",
      location: "Dublin, Ireland",
      era: "msc",
      highlights: [
        "Master of Science in Artificial Intelligence focusing on multi-agent systems, autonomous driving simulation, and generative AI.",
        "Authored GRASP (autodrive-ai-sim + ADK agents) and intersection negotiation LLM thesis experiments over HighwayEnv.",
      ],
      entries: nciEntries,
      relatedRepoCount: countGroups(["D"]),
    },
    {
      id: "fde-ai-labs",
      order: 5,
      label: "FDE AI Labs",
      subtitle: "Forward-Deployed AI Engineering & Digital Twin Systems",
      period: "2025 – 2026",
      location: biography.person.location ?? "Dublin, Ireland",
      era: "fde-labs",
      highlights: fdeEntry.highlights,
      entries: [fdeEntry],
      relatedRepoCount: countGroups(["A", "B", "C"]),
    },
  ];

  return { stages, milestones };
}

function buildCatalogSummary(repos: readonly PortfolioRepo[]): RepoCatalogSummary {
  const groupCounts = new Map<string, number>();
  const langCounts = new Map<string, number>();
  let original = 0;
  let fork = 0;
  let peerCollab = 0;

  for (const r of repos) {
    if (r.kind === "original") original++;
    else fork++;
    if (r.isPeerCollab) peerCollab++;
    groupCounts.set(r.group, (groupCounts.get(r.group) ?? 0) + 1);
    langCounts.set(r.languageBucket, (langCounts.get(r.languageBucket) ?? 0) + 1);
  }

  const orderIndex = new Map<string, number>(GROUP_ORDER.map((g, i) => [g, i]));
  const groups: GroupFacet[] = [...groupCounts.entries()]
    .sort((a, b) => (orderIndex.get(a[0]) ?? 999) - (orderIndex.get(b[0]) ?? 999) || a[0].localeCompare(b[0]))
    .map(([id, count]) => ({ id, label: groupLabelFor(id), count }));

  const languages: LanguageFacet[] = [...langCounts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([language, count]) => ({ language, count }));

  return {
    total: repos.length,
    original,
    fork,
    peerCollab,
    groups,
    languages,
  };
}

/**
 * Pure view-model builder transforming public biography.json and repos.json into the 2D /portfolio model.
 * Explicitly scrubs any private-shell or anonymised peer fields and verifies zero private/vault fields leak.
 */
export function buildPortfolioModel(
  biography: Biography = defaultBiography,
  repoList: RepoList = defaultRepoList,
): PortfolioModel {
  const repos = repoList.repos
    .map(toPortfolioRepo)
    .sort(
      (a, b) =>
        Number(b.flagship) - Number(a.flagship) ||
        b.stars - a.stars ||
        b.pushedAt.localeCompare(a.pushedAt) ||
        a.name.localeCompare(b.name),
    );

  const flagships = buildFlagships(repoList.repos);
  const catalog = buildCatalogSummary(repos);
  const { stages: odysseyStages, milestones: biographyMilestones } = buildOdyssey(biography, repos, flagships);

  const skillGroups: SkillGroupView[] = biography.skill_groups.map((g) => ({
    group: g.group,
    items: [...g.items],
  }));

  const certifications: CertificationView[] = biography.certifications.map((c) => ({
    id: c.id,
    name: c.name,
    issuer: c.issuer,
    date: c.date,
    url: c.url,
  }));

  const biographyProjects: BiographyProjectView[] = biography.projects.map((p) => ({
    id: p.id,
    title: p.title,
    summary: p.summary,
    tech: [...p.tech],
    repo: p.repo,
    url: p.url,
  }));

  const externalLinks: ExternalLink[] = biography.person.links.map((l) => ({
    label: l.label,
    url: l.url,
  }));

  const roles: string[] = [
    biography.person.headline,
    ...biography.experience
      .filter((e) => e.end === null)
      .map((e) => `${e.role} · ${e.organisation}`),
    ...biography.education
      .filter((e) => e.era === "msc")
      .map((e) => `${e.degree}${e.field ? ` in ${e.field}` : ""} · ${e.institution}`),
  ];

  const skillCount = skillGroups.reduce((sum, g) => sum + g.items.length, 0);

  const hero: HeroSection = {
    name: biography.person.name,
    headline: biography.person.headline,
    summary: biography.person.summary,
    location: biography.person.location,
    roles,
    stats: {
      totalRepos: catalog.total,
      originalRepos: catalog.original,
      forkedRepos: catalog.fork,
      flagshipCount: flagships.length,
      skillCount,
      certificationCount: certifications.length,
    },
    links: externalLinks,
  };

  return {
    hero,
    odysseyStages,
    biographyMilestones,
    flagships,
    biographyProjects,
    repos,
    catalog,
    skillGroups,
    certifications,
    externalLinks,
  };
}

/**
 * Instant multi-facet filter and word search over the full 232-repo catalog (< 1ms typical).
 * Every whitespace-separated query token must appear in the precomputed lowercase searchIndex.
 */
export function filterPortfolioRepos(
  repos: readonly PortfolioRepo[],
  options: RepoFilterOptions = {},
): PortfolioRepo[] {
  const words = (options.query ?? "").trim().toLowerCase().split(/\s+/).filter(Boolean);
  const group = options.group || null;
  const language = options.language || null;
  const kind = options.kind && options.kind !== "all" ? options.kind : null;
  const flagshipOnly = Boolean(options.flagshipOnly);

  if (!words.length && !group && !language && !kind && !flagshipOnly) {
    return [...repos];
  }

  const out: PortfolioRepo[] = [];
  for (let i = 0; i < repos.length; i++) {
    const r = repos[i];
    if (kind && r.kind !== kind) continue;
    if (group && r.group !== group) continue;
    if (language && r.languageBucket !== language) continue;
    if (flagshipOnly && !r.flagship) continue;

    let match = true;
    for (let w = 0; w < words.length; w++) {
      if (!r.searchIndex.includes(words[w])) {
        match = false;
        break;
      }
    }
    if (match) out.push(r);
  }
  return out;
}

/**
 * Recursively verifies that a built portfolio model (or arbitrary public payload) exposes zero
 * private/vault keys, emails, local filesystem paths, or leaked peer links (AGENTS.md R16).
 */
export function verifyPublicOnlyModel(value: unknown): PrivacyCheckResult {
  const violations: string[] = [];

  function walk(node: unknown, path: string): void {
    if (node === null || node === undefined) return;
    if (typeof node === "string") {
      if (EMAIL_RE.test(node)) violations.push(`email-like value at ${path}`);
      if (LOCAL_PATH_RE.test(node)) violations.push(`local-path value at ${path}`);
      if (PRIVATE_DIR_RE.test(node)) violations.push(`private-path value at ${path}`);
      return;
    }
    if (Array.isArray(node)) {
      for (let i = 0; i < node.length; i++) walk(node[i], `${path}[${i}]`);
      return;
    }
    if (typeof node === "object") {
      for (const [key, val] of Object.entries(node as Record<string, unknown>)) {
        const normalizedKey = key.toLowerCase().replace(/[^a-z0-9]/g, "");
        if (FORBIDDEN_FIELD_NAMES.has(normalizedKey)) {
          violations.push(`forbidden field "${key}" at ${path}`);
        }
        walk(val, path ? `${path}.${key}` : key);
      }
    }
  }

  walk(value, "");

  if (value && typeof value === "object" && "repos" in value && Array.isArray((value as PortfolioModel).repos)) {
    for (const r of (value as PortfolioModel).repos) {
      if (r.isPeerCollab && (r.url !== null || r.homepage !== null || r.upstream !== null)) {
        violations.push(`peer repo "${r.name}" exposed a link`);
      }
      if (r.visibility === "private-shell" && (r.url !== null || r.description !== null || r.readmeExcerpt !== null)) {
        violations.push(`private-shell repo "${r.name}" exposed private metadata`);
      }
    }
  }

  return { ok: violations.length === 0, violations };
}

export const defaultPortfolioModel: PortfolioModel = buildPortfolioModel();
