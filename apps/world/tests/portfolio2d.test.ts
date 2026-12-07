import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { biographySchema } from "../../../packages/world-data/generated/ts/biography";
import { repoListSchema } from "../../../packages/world-data/generated/ts/repo-list";
import {
  buildPortfolioModel,
  defaultBiography,
  defaultPortfolioModel,
  defaultRepoList,
  filterPortfolioRepos,
  handlePortfolioAnchorClick,
  PORTFOLIO_IN_PAGE_ANCHORS,
  PortfolioPage,
  verifyPublicOnlyModel,
} from "../src/portfolio2d";

const TESTS_DIR = dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = join(TESTS_DIR, "..", "..", "..");
const CURATION_PATH = join(REPO_ROOT, "packages", "world-data", "curation", "repos.curation.yaml");

function extractAnonymousPeerTokens(yamlText: string): string[] {
  const generic = new Set([
    "ai", "ml", "ca", "test", "final", "email", "classification", "sudeep", "chatbot", "markdown",
    "code", "project", "report", "app", "data", "dataset", "datasets", "model", "models", "system",
    "new", "v2", "python", "react", "node", "thesis", "notes", "docs", "demo", "open", "tools",
    "agent", "agents", "graph", "search", "cloud", "server", "client", "study", "guide", "course",
  ]);
  const tokens = new Set<string>();
  const blocks = yamlText.split(/^\s*-\s+kind:/m).slice(1);
  for (const block of blocks) {
    if (!/\banonymous:\s*true\b/.test(block)) continue;
    const nameMatch = block.match(/\bname:\s*"([^"]+)"/);
    if (!nameMatch) continue;
    const raw = nameMatch[1];
    if (raw.length >= 4) tokens.add(raw.toLowerCase());
    for (const part of raw.split(/[^A-Za-z0-9]+/)) {
      const lower = part.toLowerCase();
      if (lower.length >= 5 && !generic.has(lower) && !/^\d+$/.test(lower)) {
        tokens.add(lower);
      }
    }
  }
  return [...tokens].sort();
}

describe("2D /portfolio parity model (SDT-UI-002)", () => {
  it("loads public biography.json and repos.json that strictly match their contracts", () => {
    expect(biographySchema.safeParse(defaultBiography).success).toBe(true);
    expect(repoListSchema.safeParse(defaultRepoList).success).toBe(true);
    expect(defaultRepoList.count).toBe(232);
    expect(defaultRepoList.repos).toHaveLength(232);
  });

  it("maps every biography milestone and builds the 5-stage Career Odyssey timeline in order", () => {
    const model = buildPortfolioModel(defaultBiography, defaultRepoList);

    expect(model.odysseyStages.map((s) => s.id)).toEqual([
      "sri-chaitanya",
      "amrita",
      "soliton",
      "nci-dublin",
      "fde-ai-labs",
    ]);
    expect(model.odysseyStages.map((s) => s.order)).toEqual([1, 2, 3, 4, 5]);
    expect(model.odysseyStages[0].label).toContain("Sri Chaitanya");
    expect(model.odysseyStages[1].label).toContain("Amrita");
    expect(model.odysseyStages[2].label).toContain("Soliton");
    expect(model.odysseyStages[3].label).toContain("NCI Dublin");
    expect(model.odysseyStages[4].label).toContain("FDE AI Labs");

    const expectedMilestoneIds = [
      ...defaultBiography.education.map((e) => e.id),
      ...defaultBiography.experience.map((e) => e.id),
    ].sort();
    expect(model.biographyMilestones.map((m) => m.id).sort()).toEqual(expectedMilestoneIds);

    const stageEntryIds = model.odysseyStages.flatMap((s) => s.entries.map((e) => e.id));
    for (const id of expectedMilestoneIds) {
      expect(stageEntryIds).toContain(id);
    }
  });

  it("exposes all 12 flagship projects with architecture highlights and public links", () => {
    const expectedFlagships = defaultRepoList.repos
      .filter((r) => r.flagship)
      .map((r) => r.name)
      .sort();

    expect(expectedFlagships).toHaveLength(12);
    expect(defaultPortfolioModel.flagships).toHaveLength(12);
    expect(defaultPortfolioModel.flagships.map((f) => f.name).sort()).toEqual(expectedFlagships);

    for (const flagship of defaultPortfolioModel.flagships) {
      expect(flagship.architectureHighlight.length).toBeGreaterThan(25);
      expect(flagship.summary.length).toBeGreaterThan(10);
      expect(flagship.groupLabel.length).toBeGreaterThan(3);
      expect(flagship.url).toMatch(/^https:\/\/github\.com\/Sudeeparyan\//);
    }
  });

  it("supports filtering and searching across all 232 repos by group, language, kind, and query", () => {
    const { repos, catalog } = defaultPortfolioModel;
    expect(repos).toHaveLength(232);
    expect(catalog.total).toBe(232);
    expect(catalog.original + catalog.fork).toBe(232);

    expect(filterPortfolioRepos(repos, {})).toHaveLength(232);
    expect(filterPortfolioRepos(repos, { kind: "original" })).toHaveLength(catalog.original);
    expect(filterPortfolioRepos(repos, { kind: "fork" })).toHaveLength(catalog.fork);
    expect(filterPortfolioRepos(repos, { flagshipOnly: true })).toHaveLength(12);

    // Facet counts must sum to 232
    expect(catalog.groups.reduce((sum, g) => sum + g.count, 0)).toBe(232);
    expect(catalog.languages.reduce((sum, l) => sum + l.count, 0)).toBe(232);

    // Group filter parity
    for (const g of catalog.groups) {
      expect(filterPortfolioRepos(repos, { group: g.id })).toHaveLength(g.count);
    }

    // Language filter parity (including null -> "Other")
    for (const l of catalog.languages) {
      expect(filterPortfolioRepos(repos, { language: l.language })).toHaveLength(l.count);
    }

    // Multi-word search + combined filters
    const traceMatches = filterPortfolioRepos(repos, { query: "telecom agentic", kind: "original", language: "Python" });
    expect(traceMatches.map((r) => r.name)).toContain("TRACE");

    const jarvisMatches = filterPortfolioRepos(repos, { query: "OpenJarvis", kind: "fork" });
    expect(jarvisMatches.map((r) => r.name)).toContain("OpenJarvis");

    expect(filterPortfolioRepos(repos, { query: "definitely-not-a-repo-xyz-999" })).toEqual([]);
  });

  it("anonymises all peer collaboration repos with url === null and zero leaked peer names", () => {
    const peers = defaultPortfolioModel.repos.filter((r) => r.isPeerCollab);
    expect(peers.length).toBeGreaterThan(0);
    expect(peers).toHaveLength(defaultPortfolioModel.catalog.peerCollab);

    for (const peer of peers) {
      expect(peer.name).toMatch(/^peer-collab-\d+$/);
      expect(peer.displayName).toBe("Peer collaboration");
      expect(peer.url).toBeNull();
      expect(peer.homepage).toBeNull();
      expect(peer.upstream).toBeNull();
      expect(peer.description).toBeNull();
      expect(peer.readmeExcerpt).toBeNull();
      expect(peer.topics).toEqual([]);
      expect(peer.flagship).toBe(false);
    }

    const peerTokens = extractAnonymousPeerTokens(readFileSync(CURATION_PATH, "utf8"));
    expect(peerTokens.length).toBeGreaterThan(0);
    const serializedRepos = JSON.stringify({
      repos: defaultPortfolioModel.repos,
      flagships: defaultPortfolioModel.flagships,
    }).toLowerCase();
    for (const token of peerTokens) {
      const escaped = token.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      expect(new RegExp(`\\b${escaped}\\b`, "i").test(serializedRepos)).toBe(false);
    }
  });

  it("exposes zero private/vault fields and scrubs private-shell records", () => {
    const audit = verifyPublicOnlyModel(defaultPortfolioModel);
    expect(audit).toEqual({ ok: true, violations: [] });

    // Synthetic negative checks (constructed dynamically so static privacy-scan stays clean)
    const fakeEmail = ["person", "example.org"].join("@");
    const fakeWinPath = ["C:", "Users", "demo", "Desktop", "file.txt"].join("\\");
    const badCheck = verifyPublicOnlyModel({
      email: fakeEmail,
      note: fakeWinPath,
    });
    expect(badCheck.ok).toBe(false);
    expect(badCheck.violations.length).toBeGreaterThanOrEqual(2);

    // Private-shell repo passed into buildPortfolioModel is scrubbed down to stack-only shell
    const syntheticList = {
      ...defaultRepoList,
      count: 1,
      repos: [
        {
          ...defaultRepoList.repos[0],
          name: "PrivateShellDemo",
          visibility: "private-shell" as const,
          description: "Should never appear",
          url: "https://github.com/Sudeeparyan/PrivateShellDemo",
          homepage: "https://private.example.org",
          topics: ["secret-topic"],
          readme_excerpt: "Should never appear",
          flagship: true,
        },
      ],
    };
    const shellModel = buildPortfolioModel(defaultBiography, syntheticList);
    expect(shellModel.flagships).toHaveLength(0);
    expect(shellModel.repos[0].url).toBeNull();
    expect(shellModel.repos[0].description).toBeNull();
    expect(shellModel.repos[0].readmeExcerpt).toBeNull();
    expect(shellModel.repos[0].topics).toEqual([]);
    expect(verifyPublicOnlyModel(shellModel).ok).toBe(true);
  });

  it("executes instant search across all 232 repos well under 10ms", () => {
    const { repos } = defaultPortfolioModel;
    // Warm up JIT once
    filterPortfolioRepos(repos, { query: "python agent" });

    const queries = [
      { query: "agent" },
      { query: "python rag", kind: "original" as const },
      { query: "typescript", group: "B" },
      { query: "mcp server", kind: "fork" as const },
      { query: "highwayenv intersection" },
    ];

    for (const q of queries) {
      const start = performance.now();
      const hits = filterPortfolioRepos(repos, q);
      const elapsedMs = performance.now() - start;
      expect(elapsedMs).toBeLessThan(10);
      expect(Array.isArray(hits)).toBe(true);
    }
  });

  it("preserves full parity for skills, certifications, showcase builds, and external links", () => {
    expect(defaultPortfolioModel.skillGroups).toHaveLength(defaultBiography.skill_groups.length);
    expect(defaultPortfolioModel.certifications).toHaveLength(defaultBiography.certifications.length);
    expect(defaultPortfolioModel.biographyProjects).toHaveLength(defaultBiography.projects.length);
    expect(defaultPortfolioModel.externalLinks).toEqual(defaultBiography.person.links);
    expect(defaultPortfolioModel.hero.name).toBe(defaultBiography.person.name);
    expect(defaultPortfolioModel.hero.headline).toBe(defaultBiography.person.headline);
  });

  it("renders semantic, accessible HTML landmarks and navigation links via SSR", () => {
    const html = renderToStaticMarkup(createElement(PortfolioPage, { model: defaultPortfolioModel }));

    // Landmarks & heading structure
    expect(html).toContain("<header");
    expect(html).toContain("<nav");
    expect(html).toContain("<main");
    expect(html).toContain("<footer");
    expect(html.match(/<h1\b/g)?.length).toBe(1);
    expect(html.match(/<h2\b/g)?.length).toBeGreaterThanOrEqual(5);

    // Top navigation links
    expect(html).toContain("Enter 3D World");
    expect(html).toContain("Agent Hub");
    expect(html).toContain('href="#hub"');
    expect(html).toContain('href="#odyssey"');
    expect(html).toContain('href="#flagships"');
    expect(html).toContain('href="#catalog"');
    expect(html).toContain('href="#skills"');
    expect(html).toContain('href="#links"');

    // Content parity spot checks
    expect(html).toContain("Sri Chaitanya");
    expect(html).toContain("Amrita Vishwa Vidyapeetham");
    expect(html).toContain("Soliton Technologies");
    expect(html).toContain("NCI Dublin");
    expect(html).toContain("FDE AI Labs");
    expect(html).toContain("Showing 232 of 232 public repositories");
    for (const flagship of defaultPortfolioModel.flagships) {
      expect(html).toContain(flagship.name);
    }
  });

  it("intercepts in-page section and skip-link anchors without mutating location.hash", () => {
    const expectedIds = ["portfolio-main", "odyssey", "flagships", "catalog", "skills", "links"];
    expect([...PORTFOLIO_IN_PAGE_ANCHORS]).toEqual(expectedIds);

    for (const id of expectedIds) {
      const preventDefault = vi.fn();
      const scrollIntoView = vi.fn();
      const focus = vi.fn();
      const mockDoc = {
        getElementById: vi.fn((lookupId: string) =>
          lookupId === id ? ({ scrollIntoView, focus } as unknown as HTMLElement) : null,
        ),
      };

      const handled = handlePortfolioAnchorClick({ preventDefault }, id, mockDoc);
      expect(handled).toBe(true);
      expect(preventDefault).toHaveBeenCalledTimes(1);
      expect(mockDoc.getElementById).toHaveBeenCalledWith(id);
      expect(scrollIntoView).toHaveBeenCalledWith({ behavior: "smooth" });
      if (id === "portfolio-main") {
        expect(focus).toHaveBeenCalledTimes(1);
      } else {
        expect(focus).not.toHaveBeenCalled();
      }
    }

    // Route hashes like #hub must NOT be intercepted
    const preventHub = vi.fn();
    const mockDocHub = { getElementById: vi.fn(() => null) };
    expect(handlePortfolioAnchorClick({ preventDefault: preventHub }, "hub", mockDocHub)).toBe(false);
    expect(preventHub).not.toHaveBeenCalled();
    expect(mockDocHub.getElementById).not.toHaveBeenCalled();
  });
});
