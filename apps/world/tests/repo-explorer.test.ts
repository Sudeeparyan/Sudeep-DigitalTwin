import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { WorldRepo } from "../src/domain/repos";
import { analyzeFiles } from "../src/hud/theme/antiSlop";
import {
  RepoExplorerPanel,
  buildRepoInspectorDetail,
  computeIslandCoordinates,
  computeTeleportTarget,
  containsPrivateLeak,
  createInitialRepoExplorerState,
  createRepoSearchIndex,
  defaultPublicRepos,
  defaultRepoGraphIndex,
  redactSensitiveText,
  repoExplorerReducer,
  resolveNextRepoIndex,
  searchRepoIndex,
} from "../src/hud/RepoExplorer";

const TEST_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_EXPLORER_DIR = path.resolve(TEST_DIR, "../src/hud/RepoExplorer");

function makeSyntheticRepos(count: number): WorldRepo[] {
  const languages = ["Python", "TypeScript", "JavaScript", "Rust", "Go", "Jupyter Notebook"];
  const groups = ["A", "B", "C", "D", "E", "F", "G", "3", "7", "10"];
  const out: WorldRepo[] = [];

  for (let i = 0; i < count; i += 1) {
    const lang = languages[i % languages.length];
    const group = groups[i % groups.length];
    const angle = (i / Math.max(1, count)) * Math.PI * 2;
    const radius = 45 + (i % 5) * 14;
    out.push({
      name: `synthetic-agent-lab-${String(i + 1).padStart(3, "0")}`,
      kind: i % 3 === 0 ? "fork" : "original",
      visibility: "public",
      description: `Deterministic benchmark repository #${i + 1} for ${lang} retrieval and telemetry pipelines.`,
      url: `https://github.com/Sudeeparyan/synthetic-agent-lab-${String(i + 1).padStart(3, "0")}`,
      homepage: i % 4 === 0 ? `https://demo.example.org/lab-${i + 1}` : null,
      language: lang,
      languages: { [lang]: 12000 + i * 100 },
      topics: ["rag", "agents", lang.toLowerCase().replace(/\s+/g, "-"), `bench-${i % 7}`],
      stars: (i * 7) % 120,
      forks: i % 15,
      created_at: `2025-01-${String((i % 28) + 1).padStart(2, "0")}T10:00:00Z`,
      pushed_at: `2026-0${(i % 9) + 1}-${String((i % 28) + 1).padStart(2, "0")}T12:00:00Z`,
      archived: false,
      upstream: i % 3 === 0 ? `upstream/lab-${i + 1}` : null,
      group,
      flagship: i < 3,
      lab: i < 3 ? "flagship" : "lite",
      position: {
        x: Math.round(Math.cos(angle) * radius * 100) / 100,
        y: Math.round((4 + (i % 4) * 2.5) * 100) / 100,
        z: Math.round(Math.sin(angle) * radius * 100) / 100,
      },
      ring: i % 6,
      tree: {
        dirs: ["src", "tests"],
        key_files: ["README.md", "package.json"],
      },
      readme_excerpt: `Benchmark lab ${i + 1} focusing on ${lang} agent evaluation.`,
    });
  }
  return out;
}

describe("SDT-UI-003 Repo Explorer search index & < 16 ms benchmark (250+ repos)", () => {
  it("indexes all 232 live public repos + graph summaries and searches 262 repos in < 16 ms", () => {
    const liveIndex = createRepoSearchIndex(defaultPublicRepos, defaultRepoGraphIndex);
    expect(liveIndex.totalCount).toBeGreaterThanOrEqual(232);
    expect(liveIndex.flagshipCount).toBe(12);
    // 97 graphs in repo-graphs/index.json minus 12 anonymised peer-collab-* repos = 85 public graph-backed repos
    expect(liveIndex.graphBackedCount).toBe(85);

    // Combine all 232 live repos with 30 synthetic repos = 262 repos (> 250 benchmark target)
    const benchmarkRepos: WorldRepo[] = [...defaultPublicRepos, ...makeSyntheticRepos(30)];
    expect(benchmarkRepos.length).toBeGreaterThanOrEqual(250);

    const benchIndex = createRepoSearchIndex(benchmarkRepos, defaultRepoGraphIndex);
    expect(benchIndex.totalCount).toBe(benchmarkRepos.length);

    const queries = [
      { text: "DSW-Local-RAG", expectedName: "DSW-Local-RAG" },
      { text: "dswrag", expectedName: "DSW-Local-RAG" }, // fuzzy subsequence
      { text: "SecondBrain", expectedName: "SecondBrain" },
      { text: "pytohn rag", expectedName: "DSW-Local-RAG" }, // 1-edit typo + token
      { text: "Applied AI", expectedName: "DSW-Local-RAG" }, // cluster label match
      { text: "synthetic-agent-lab-025", expectedName: "synthetic-agent-lab-025" },
      { text: "telemetry", expectedName: "synthetic-agent-lab-001" },
    ];

    for (const q of queries) {
      const t0 = performance.now();
      const res = searchRepoIndex(benchIndex, { text: q.text });
      const wallMs = performance.now() - t0;

      expect(res.totalMatched).toBeGreaterThan(0);
      expect(res.items.some((r) => r.id === q.expectedName)).toBe(true);
      expect(res.elapsedMs).toBeLessThan(16);
      expect(wallMs).toBeLessThan(16);
    }
  });

  it("combines cluster chips, primary language filter, and kind filter accurately", () => {
    const index = createRepoSearchIndex(defaultPublicRepos, defaultRepoGraphIndex);

    // Cluster chips always begin with All and Flagships, followed by all distinct clusters
    expect(index.clusterChips[0].id).toBe("all");
    expect(index.clusterChips[0].count).toBe(index.totalCount);
    expect(index.clusterChips[1].id).toBe("flagships");
    expect(index.clusterChips[1].count).toBe(12);
    expect(index.clusterChips.length).toBeGreaterThanOrEqual(10);

    // Flagships filter
    const flagships = searchRepoIndex(index, { cluster: "flagships" });
    expect(flagships.totalMatched).toBe(12);
    expect(flagships.items.every((r) => r.flagship)).toBe(true);

    // Cluster B (Applied AI & Agents) + Python combined filter
    const clusterBPython = searchRepoIndex(index, {
      cluster: "B",
      language: "Python",
    });
    expect(clusterBPython.totalMatched).toBeGreaterThan(0);
    expect(clusterBPython.items.every((r) => r.cluster.id === "B")).toBe(true);
    expect(clusterBPython.items.every((r) => r.language === "Python")).toBe(true);

    // Originals-only + TypeScript
    const origTs = searchRepoIndex(index, {
      kind: "original",
      language: "TypeScript",
    });
    expect(origTs.totalMatched).toBeGreaterThan(0);
    expect(origTs.items.every((r) => r.kind === "original" && r.language === "TypeScript")).toBe(true);

    // Impossible filter + query returns 0 cleanly
    const none = searchRepoIndex(index, {
      cluster: "flagships",
      text: "nonexistent-xyz-999999",
    });
    expect(none.totalMatched).toBe(0);
    expect(none.items).toEqual([]);
  });

  it("sorts deterministically across Flagships First, Stars, Recently Updated, and A–Z", () => {
    const index = createRepoSearchIndex(defaultPublicRepos, defaultRepoGraphIndex);

    // 1. Flagships First: all 12 flagships appear before any non-flagship
    const flagshipFirst = searchRepoIndex(index, { sortBy: "flagships-first" });
    const firstNonFlagship = flagshipFirst.items.findIndex((r) => !r.flagship);
    expect(firstNonFlagship).toBe(12);
    expect(flagshipFirst.items.slice(0, 12).every((r) => r.flagship)).toBe(true);

    // 2. Stars descending
    const byStars = searchRepoIndex(index, { sortBy: "stars" });
    for (let i = 1; i < byStars.items.length; i += 1) {
      expect(byStars.items[i - 1].stars).toBeGreaterThanOrEqual(byStars.items[i].stars);
    }

    // 3. Recently Updated descending
    const byUpdated = searchRepoIndex(index, { sortBy: "recently-updated" });
    for (let i = 1; i < byUpdated.items.length; i += 1) {
      const prevMs = Date.parse(byUpdated.items[i - 1].pushedAt);
      const currMs = Date.parse(byUpdated.items[i].pushedAt);
      expect(prevMs).toBeGreaterThanOrEqual(currMs);
    }

    // 4. A–Z ascending
    const byName = searchRepoIndex(index, { sortBy: "name-asc" });
    for (let i = 1; i < byName.items.length; i += 1) {
      const cmp = byName.items[i - 1].displayLabel.localeCompare(byName.items[i].displayLabel);
      expect(cmp).toBeLessThanOrEqual(0);
    }
  });
});

describe("SDT-UI-003 inspector detail payload, graph summary & 3D teleport coordinates", () => {
  it("hydrates inspector detail with GitHub URL, graph summary, island coordinates, and teleport target", () => {
    const ragRaw = defaultPublicRepos.find((r) => r.name === "DSW-Local-RAG");
    expect(ragRaw).toBeDefined();

    const detail = buildRepoInspectorDetail(ragRaw!, defaultRepoGraphIndex);
    expect(detail).not.toBeNull();
    expect(detail!.displayLabel).toBe("DSW-Local-RAG");
    expect(detail!.flagship).toBe(true);
    expect(detail!.githubUrl).toBe("https://github.com/Sudeeparyan/DSW-Local-RAG");
    expect(detail!.cluster.id).toBe("B");
    expect(detail!.cluster.label).toBe("Applied AI & Agents");
    expect(detail!.language).toBe("Python");
    expect(detail!.canOpenDiorama).toBe(true);

    // Graph summary populated from packages/world-data/repo-graphs/index.json
    expect(detail!.graphSummary).not.toBeNull();
    expect(detail!.graphSummary!.nodes).toBeGreaterThan(0);
    expect(detail!.graphSummary!.edges).toBeGreaterThan(0);
    expect(detail!.graphSummary!.districts).toBeGreaterThan(0);
    expect(detail!.graphSummary!.layers.length).toBeGreaterThan(0);

    // Island coordinates & teleport target math
    const coords = computeIslandCoordinates(ragRaw!);
    expect(detail!.islandCoordinates).toEqual(coords);
    expect(Number.isFinite(coords.x)).toBe(true);
    expect(Number.isFinite(coords.y)).toBe(true);
    expect(Number.isFinite(coords.z)).toBe(true);
    expect(coords.radius).toBeGreaterThan(1);

    const teleport = computeTeleportTarget(ragRaw!);
    expect(detail!.teleportTarget).toEqual(teleport);
    // Landing point stays close to the island center (on deck rim) and slightly above y
    const horizDist = Math.hypot(teleport.x - coords.x, teleport.z - coords.z);
    expect(horizDist).toBeGreaterThan(0.5);
    expect(horizDist).toBeLessThanOrEqual(coords.radius);
    expect(teleport.y).toBeCloseTo(coords.y + 0.45, 2);
    expect(teleport.lookAt.x).toBe(coords.x);
    expect(teleport.lookAt.z).toBe(coords.z);
    expect(Number.isFinite(teleport.heading)).toBe(true);

    // Live demo link preserved when present in catalog
    const withHomepage = defaultPublicRepos.find(
      (r) => r.homepage && r.homepage.startsWith("https://") && !r.name.startsWith("peer-collab-"),
    );
    expect(withHomepage).toBeDefined();
    const withDemoDetail = buildRepoInspectorDetail(withHomepage!, defaultRepoGraphIndex);
    expect(withDemoDetail!.liveDemoUrl).toBe(withHomepage!.homepage);
  });

  it("handles keyboard navigation index stepping and pure reducer transitions", () => {
    expect(resolveNextRepoIndex(-1, 5, "ArrowDown")).toBe(0);
    expect(resolveNextRepoIndex(0, 5, "ArrowDown")).toBe(1);
    expect(resolveNextRepoIndex(4, 5, "ArrowDown")).toBe(0);
    expect(resolveNextRepoIndex(0, 5, "ArrowUp")).toBe(4);
    expect(resolveNextRepoIndex(3, 5, "Home")).toBe(0);
    expect(resolveNextRepoIndex(1, 5, "End")).toBe(4);
    expect(resolveNextRepoIndex(0, 0, "ArrowDown")).toBe(-1);

    let state = createInitialRepoExplorerState({ open: true });
    state = repoExplorerReducer(state, { type: "SET_QUERY", query: "rag" });
    state = repoExplorerReducer(state, { type: "SET_CLUSTER", cluster: "B" });
    state = repoExplorerReducer(state, { type: "SET_LANGUAGE", language: "Python" });
    state = repoExplorerReducer(state, { type: "SET_SORT", sortBy: "stars" });
    state = repoExplorerReducer(state, { type: "SELECT_REPO", repoId: "DSW-Local-RAG" });
    expect(state.query).toBe("rag");
    expect(state.cluster).toBe("B");
    expect(state.language).toBe("Python");
    expect(state.sortBy).toBe("stars");
    expect(state.selectedRepoId).toBe("DSW-Local-RAG");

    state = repoExplorerReducer(state, { type: "RESET_FILTERS" });
    expect(state.query).toBe("");
    expect(state.cluster).toBe("all");
    expect(state.language).toBe("all");
    expect(state.sortBy).toBe("flagships-first");

    state = repoExplorerReducer(state, { type: "CLOSE" });
    expect(state.open).toBe(false);
  });
});

describe("SDT-UI-003 public-only guarantee, SSR ARIA render & anti-slop gate (R16/R21)", () => {
  it("excludes private-shell repos, anonymises peer-collab repos, and redacts sensitive leaks", () => {
    const secretVault = ["private", "vault"].join("_") + "/SecondBrain/secret.md";
    const secretEmail = ["owner.private", "example.invalid"].join("@");
    const secretCanary = ["SDT", "CANARY", "0123456789abcdef"].join("-");

    expect(containsPrivateLeak(secretVault)).toBe(true);
    expect(containsPrivateLeak(secretEmail)).toBe(true);
    expect(containsPrivateLeak(secretCanary)).toBe(true);
    expect(redactSensitiveText(`Leak ${secretVault} ${secretEmail}`)).not.toContain(secretVault);
    expect(redactSensitiveText(`Leak ${secretVault} ${secretEmail}`)).not.toContain(secretEmail);

    const basePublic = defaultPublicRepos[0];
    const contaminatedList: WorldRepo[] = [
      {
        ...basePublic,
        name: "top-secret-private-shell",
        visibility: "private-shell",
        description: `Confidential ${secretVault} owned by ${secretEmail}`,
      },
      {
        ...basePublic,
        name: "contaminated-public-demo",
        visibility: "public",
        description: `Public demo accidentally mentioning ${secretVault}, ${secretEmail}, and ${secretCanary}`,
        url: "https://github.com/Sudeeparyan/contaminated-public-demo",
        homepage: "https://demo.example.org/app",
        flagship: true,
      },
      ...defaultPublicRepos.filter((r) => r.name.startsWith("peer-collab-")).slice(0, 2),
    ];

    const index = createRepoSearchIndex(contaminatedList, defaultRepoGraphIndex);
    // Private-shell repo MUST be completely excluded
    expect(index.byId.has("top-secret-private-shell")).toBe(false);
    expect(index.totalCount).toBe(3);

    // Peer-collab repos MUST be anonymised
    const peers = index.records.filter((r) => r.detail.isPeerCollab);
    expect(peers).toHaveLength(2);
    for (const peer of peers) {
      expect(peer.detail.displayLabel).toBe("Peer collaboration");
      expect(peer.detail.githubUrl).toBeNull();
      expect(peer.detail.liveDemoUrl).toBeNull();
    }

    // Rendered HTML MUST contain zero leaks
    const html = renderToStaticMarkup(
      createElement(RepoExplorerPanel, {
        open: true,
        repos: contaminatedList,
        initialSelectedRepo: "contaminated-public-demo",
      }),
    );
    expect(html).not.toContain("top-secret-private-shell");
    expect(html).not.toContain(secretVault);
    expect(html).not.toContain(secretEmail);
    expect(html).not.toContain(secretCanary);
  });

  it("renders accessible drawer, search input, filter chips, listbox, and inspector with proper ARIA roles", () => {
    const html = renderToStaticMarkup(
      createElement(RepoExplorerPanel, {
        open: true,
        variant: "drawer",
        initialSelectedRepo: "DSW-Local-RAG",
      }),
    );

    // Modal dialog & landmarks
    expect(html).toContain('role="dialog"');
    expect(html).toContain('aria-modal="true"');
    expect(html).toContain("Floating GitHub Archipelago Explorer");
    expect(html).toContain("Public Catalog Only");
    expect(html).toContain("232 Public Repos");
    expect(html).toContain("12 Flagships");

    // Search input, selects & cluster chips
    expect(html).toContain('data-testid="repo-search-input"');
    expect(html).toContain('type="search"');
    expect(html).toContain('data-testid="repo-language-select"');
    expect(html).toContain('data-testid="repo-sort-select"');
    expect(html).toContain('role="group"');
    expect(html).toContain('aria-label="Filter repositories by cluster"');
    expect(html).toContain('data-cluster-chip="all"');
    expect(html).toContain('data-cluster-chip="flagships"');
    expect(html).toContain('role="status"');

    // Listbox & options
    expect(html).toContain('role="listbox"');
    expect(html).toContain('role="option"');
    expect(html).toContain('aria-selected="true"');

    // Inspector panel, graph summary, teleport & diorama buttons, GitHub link
    expect(html).toContain('data-testid="repo-inspector"');
    expect(html).toContain("DSW-Local-RAG");
    expect(html).toContain("Teleport to Island");
    expect(html).toContain("Open Lite Lab Diorama");
    expect(html).toContain("View on GitHub");
    expect(html).toContain('data-testid="repo-graph-summary"');
    expect(html).toContain('data-testid="repo-island-coords"');
    expect(html).toContain('aria-label="Close Repo Explorer"');

    // Closed drawer renders launcher button and hides dialog
    const closedHtml = renderToStaticMarkup(
      createElement(RepoExplorerPanel, {
        open: false,
        variant: "drawer",
        showLauncher: true,
      }),
    );
    expect(closedHtml).not.toContain('role="dialog"');
    expect(closedHtml).toContain('data-testid="repo-explorer-launcher"');
    expect(closedHtml).toContain("Repo Explorer");

    // Embedded variant renders region (not modal dialog) without close button
    const embeddedHtml = renderToStaticMarkup(
      createElement(RepoExplorerPanel, {
        variant: "embedded",
        initialSelectedRepo: "SecondBrain",
      }),
    );
    expect(embeddedHtml).toContain('role="region"');
    expect(embeddedHtml).not.toContain('role="dialog"');
    expect(embeddedHtml).toContain("SecondBrain");
  });

  it("passes the SDT-UI-006 static anti-slop gate with 0 errors across all RepoExplorer files", () => {
    const filenames = ["model.ts", "RepoExplorerPanel.tsx", "repo-explorer.css", "index.ts"];
    const inputs = filenames.map((name) => ({
      file: `apps/world/src/hud/RepoExplorer/${name}`,
      content: fs.readFileSync(path.join(REPO_EXPLORER_DIR, name), "utf8"),
    }));
    const report = analyzeFiles(inputs);
    expect(report.findings).toEqual([]);
    expect(report.passed).toBe(true);
    expect(report.errorCount).toBe(0);
  });
});
