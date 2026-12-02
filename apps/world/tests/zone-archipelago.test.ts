import { readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { repoGraphSchema, type RepoGraph } from "../../../packages/world-data/generated/ts/repo-graph";
import type { RepoList } from "../../../packages/world-data/generated/ts/repo-list";
import {
  DIORAMA_MAX_DRAW_CALLS,
  buildDioramaLayout,
  dioramaLanguageColor,
  findOverlappingDistrictPairs,
  findOverlappingTowerPairs,
} from "../src/world/diorama/layout";
import {
  ARCHIPELAGO_COMBINED_MAX_DRAW_CALLS,
  ARCHIPELAGO_MAX_DRAW_CALLS,
  LITE_LAB_STAGING_PAD,
  PEER_COLLAB_LABEL,
  buildArchipelagoModel,
  estimateArchipelagoDrawCalls,
  safeArchipelagoLabel,
} from "../src/world/zones/archipelago/model";

const REPO_ROOT = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const GRAPHS_DIR = join(REPO_ROOT, "packages/world-data/repo-graphs/graphs");
const REPOS_JSON_PATH = join(REPO_ROOT, "packages/world-data/repos/repos.json");

function loadGraph(filename: string): RepoGraph {
  const raw = readFileSync(join(GRAPHS_DIR, filename), "utf8");
  return repoGraphSchema.parse(JSON.parse(raw));
}

function loadRepos(): RepoList {
  const raw = readFileSync(REPOS_JSON_PATH, "utf8");
  return JSON.parse(raw) as RepoList;
}

describe("Lite Lab 3D Codebase Diorama layout (SDT-WLD-004, R13/R14)", () => {
  const CORE_GRAPHS = ["SecondBrain.json", "DSW-Local-RAG.json", "Sudeep-DigitalTwin.json"] as const;

  it("produces zero overlapping towers/districts, deterministic coordinates, and <= 4 draw calls on core committed graphs", () => {
    for (const file of CORE_GRAPHS) {
      const graph = loadGraph(file);
      const layout1 = buildDioramaLayout(graph, { fitRadius: LITE_LAB_STAGING_PAD.dioramaFitRadius });
      const layout2 = buildDioramaLayout(graph, { fitRadius: LITE_LAB_STAGING_PAD.dioramaFitRadius });

      // Determinism
      expect(layout1).toEqual(layout2);
      expect(JSON.stringify(layout1)).toBe(JSON.stringify(layout2));

      // Coverage: every graph node and district is represented
      expect(layout1.towers).toHaveLength(graph.nodes.length);
      expect(layout1.districts.length).toBeGreaterThanOrEqual(graph.districts.length);
      expect(layout1.arcs).toHaveLength(graph.arcs.filter((a) => a.s !== a.t).length);

      // Zero overlaps (both district pads and module towers)
      expect(findOverlappingDistrictPairs(layout1.districts), `${file} district overlap`).toEqual([]);
      expect(findOverlappingTowerPairs(layout1.towers), `${file} tower overlap`).toEqual([]);

      // Fits cleanly inside the Lite Lab staging pad fit radius
      expect(layout1.bounds.radius).toBeLessThanOrEqual(LITE_LAB_STAGING_PAD.dioramaFitRadius + 0.01);

      // Draw call budget <= 4
      expect(layout1.drawCalls.withinBudget).toBe(true);
      expect(layout1.drawCalls.totalDrawCalls).toBeLessThanOrEqual(DIORAMA_MAX_DRAW_CALLS);
      expect(layout1.drawCalls.totalDrawCalls).toBeLessThanOrEqual(4);
    }
  });

  it("scales tower height by loc & fn, applies distinct language colours, and creates green shield halos when sh > 0", () => {
    const rag = loadGraph("DSW-Local-RAG.json");
    const ragLayout = buildDioramaLayout(rag);

    const corePy = ragLayout.towers.find((t) => t.path === "local_rag_system.py");
    const readmeMd = ragLayout.towers.find((t) => t.path === "README.md");
    expect(corePy).toBeDefined();
    expect(readmeMd).toBeDefined();
    // local_rag_system.py (1643 loc, 50 fn) must tower well above README.md (20 loc, 0 fn)
    expect(corePy!.height).toBeGreaterThan(readmeMd!.height * 2);
    expect(corePy!.color).toBe(dioramaLanguageColor("python"));
    expect(readmeMd!.color).toBe(dioramaLanguageColor("markdown"));
    expect(corePy!.color).not.toBe(readmeMd!.color);

    // Every spline connects valid tower top coordinates
    const towerIds = new Set(ragLayout.towers.map((t) => t.id));
    for (const arc of ragLayout.arcs) {
      expect(towerIds.has(arc.sourceId)).toBe(true);
      expect(towerIds.has(arc.targetId)).toBe(true);
      expect(arc.points.length).toBeGreaterThanOrEqual(3);
    }

    // Synthetic shielded graph (sh > 0) produces green shield halos and stays <= 4 draw calls
    const shieldedGraph: RepoGraph = {
      ...rag,
      nodes: rag.nodes.map((n, idx) => (idx < 3 ? { ...n, sh: idx + 1 } : n)),
      tests: { files: 2, covered: 3, uncovered: rag.nodes.length - 3 },
    };
    const shieldedLayout = buildDioramaLayout(shieldedGraph);
    expect(shieldedLayout.shields).toHaveLength(3);
    for (const halo of shieldedLayout.shields) {
      const parent = shieldedLayout.towers.find((t) => t.id === halo.nodeId)!;
      expect(halo.x).toBe(parent.x);
      expect(halo.z).toBe(parent.z);
      expect(halo.y).toBeGreaterThan(parent.topY);
      expect(["#22c55e", "#4ade80"]).toContain(halo.color);
    }
    expect(shieldedLayout.drawCalls.shieldHalos).toBe(1);
    expect(shieldedLayout.drawCalls.totalDrawCalls).toBe(4);
    expect(shieldedLayout.drawCalls.withinBudget).toBe(true);
  });

  it("handles all 97 committed repo graphs and a 450-node / 64-district / 900-arc max-cap graph with zero overlaps and <= 4 draw calls", () => {
    const graphFiles = readdirSync(GRAPHS_DIR).filter((f) => f.endsWith(".json")).sort();
    expect(graphFiles.length).toBeGreaterThanOrEqual(90);

    let shieldedRepos = 0;
    for (const file of graphFiles) {
      const graph = loadGraph(file);
      const layout = buildDioramaLayout(graph, { fitRadius: LITE_LAB_STAGING_PAD.dioramaFitRadius });
      expect(findOverlappingDistrictPairs(layout.districts), `${file} district overlap`).toEqual([]);
      expect(findOverlappingTowerPairs(layout.towers), `${file} tower overlap`).toEqual([]);
      expect(layout.drawCalls.totalDrawCalls, `${file} exceeded 4 draw calls`).toBeLessThanOrEqual(4);
      if (layout.shields.length > 0) shieldedRepos += 1;
    }
    expect(shieldedRepos).toBeGreaterThan(0);

    // Schema max-cap stress test: 64 districts, 450 nodes, 900 arcs
    const districts = Array.from({ length: 64 }, (_, i) => ({
      id: `d${i}`,
      path: i === 0 ? "." : `pkg_${i}`,
      files: 8,
    }));
    const nodes = Array.from({ length: 450 }, (_, i) => ({
      id: i === 449 ? "rd0" : `n${i}`,
      d: `d${i % 64}`,
      p: `pkg_${i % 64}/mod_${i}.ts`,
      l: i % 3 === 0 ? "typescript" : i % 3 === 1 ? "python" : "config",
      loc: 40 + (i % 500),
      fn: i % 25,
      cls: i % 4,
      top: [`sym_${i}`],
      sh: i % 10 === 0 ? 2 : 0,
      ...(i === 449 ? { rest: 12 } : {}),
    }));
    const arcs = Array.from({ length: 900 }, (_, i) => ({
      s: `n${i % 449}`,
      t: `n${(i * 7 + 13) % 449}`,
      k: (i % 3 === 0 ? "i" : i % 3 === 1 ? "c" : "ic") as "i" | "c" | "ic",
      w: 1 + (i % 4),
    }));

    const stressGraph: RepoGraph = repoGraphSchema.parse({
      schema: "sdt.repo-graph/1",
      repo: "stress-monorepo",
      engine: { name: "tree-sitter", version: "sdt-0.2.0" },
      commit: "abcdef123456",
      stats: {
        files: 450,
        src_files: 450,
        files_shown: 450,
        arcs: 900,
        arcs_shown: 900,
        truncated: false,
        langs: { typescript: 150, python: 150, config: 150 },
      },
      districts,
      nodes,
      arcs,
      tests: { files: 20, covered: 45, uncovered: 405 },
    });

    const stressLayout = buildDioramaLayout(stressGraph, { fitRadius: 7.4 });
    expect(stressLayout.towers).toHaveLength(450);
    expect(stressLayout.districts).toHaveLength(64);
    expect(findOverlappingDistrictPairs(stressLayout.districts)).toEqual([]);
    expect(findOverlappingTowerPairs(stressLayout.towers)).toEqual([]);
    expect(stressLayout.drawCalls.totalDrawCalls).toBe(4);
    expect(stressLayout.drawCalls.withinBudget).toBe(true);
  });
});

describe("Repo Archipelago model & H6/R16 peer anonymization (SDT-WLD-004)", () => {
  it("gives all 12 flagship repos portal rings matching repos.json coordinates and places Lite Lab at (36, 0, -36)", () => {
    const repoDoc = loadRepos();
    const model = buildArchipelagoModel(repoDoc.repos);

    expect(model.flagships).toHaveLength(12);
    expect(model.stagingPad.x).toBe(36);
    expect(model.stagingPad.y).toBe(0);
    expect(model.stagingPad.z).toBe(-36);

    const repoByName = new Map(repoDoc.repos.map((r) => [r.name, r]));
    for (const portal of model.flagships) {
      const src = repoByName.get(portal.repoName);
      expect(src, `missing source repo ${portal.repoName}`).toBeDefined();
      expect(src!.flagship).toBe(true);
      expect(portal.islandPosition.x).toBe(src!.position.x);
      expect(portal.islandPosition.y).toBe(src!.position.y);
      expect(portal.islandPosition.z).toBe(src!.position.z);
      expect(portal.portalCenter.x).toBe(src!.position.x);
      expect(portal.portalCenter.z).toBe(src!.position.z);
      expect(portal.portalCenter.y).toBeGreaterThan(src!.position.y);
      expect(portal.ringRadius).toBeGreaterThan(1.5);
      expect(portal.beaconHeight).toBeGreaterThan(5);
    }

    // Orbital guides cover every occupied ring in ascending radius order
    expect(model.orbitalGuides.length).toBeGreaterThanOrEqual(4);
    for (let i = 1; i < model.orbitalGuides.length; i++) {
      expect(model.orbitalGuides[i].radius).toBeGreaterThan(model.orbitalGuides[i - 1].radius);
    }
  });

  it("anonymizes every peer-collab-* repo to 'Peer collaboration' with zero leaked peer names or URLs (H6/R16)", () => {
    const repoDoc = loadRepos();
    const model = buildArchipelagoModel(repoDoc.repos);

    const peerRepos = repoDoc.repos.filter((r) => r.name.startsWith("peer-collab-"));
    expect(peerRepos.length).toBeGreaterThan(0);
    expect(model.peerCollabCount).toBe(peerRepos.length);

    for (const entry of model.labels) {
      expect(entry.displayLabel.toLowerCase()).not.toContain("peer-collab");
      if (entry.repoName.startsWith("peer-collab-")) {
        expect(entry.isPeerCollab).toBe(true);
        expect(entry.displayLabel).toBe(PEER_COLLAB_LABEL);
        expect(entry.publicUrl).toBeNull();
      }
    }

    expect(safeArchipelagoLabel("peer-collab-99")).toBe("Peer collaboration");
    expect(safeArchipelagoLabel({ name: "PEER-COLLAB-7" })).toBe("Peer collaboration");
    expect(safeArchipelagoLabel("DSW-Local-RAG")).toBe("DSW-Local-RAG");
  });

  it("enforces combined Archipelago + Diorama draw-call budget <= 7 (Archipelago <= 3, Diorama <= 4)", () => {
    const repoDoc = loadRepos();
    const model = buildArchipelagoModel(repoDoc.repos);

    for (const file of ["SecondBrain.json", "DSW-Local-RAG.json", "Sudeep-DigitalTwin.json"]) {
      const diorama = buildDioramaLayout(loadGraph(file), {
        fitRadius: LITE_LAB_STAGING_PAD.dioramaFitRadius,
      });
      const budget = estimateArchipelagoDrawCalls({
        flagshipCount: model.flagships.length,
        dioramaDrawCalls: diorama.drawCalls,
      });

      expect(budget.archipelagoDrawCalls).toBeLessThanOrEqual(ARCHIPELAGO_MAX_DRAW_CALLS);
      expect(budget.dioramaDrawCalls).toBeLessThanOrEqual(DIORAMA_MAX_DRAW_CALLS);
      expect(budget.combinedDrawCalls).toBeLessThanOrEqual(ARCHIPELAGO_COMBINED_MAX_DRAW_CALLS);
      expect(budget.combinedDrawCalls).toBeLessThanOrEqual(7);
      expect(budget.archipelagoWithinBudget).toBe(true);
      expect(budget.dioramaWithinBudget).toBe(true);
      expect(budget.combinedWithinBudget).toBe(true);
    }

    // Worst-case budget (12 flagships + diorama with pads, towers, shields, and arcs = 3 + 4 = 7)
    const worstCase = estimateArchipelagoDrawCalls({
      flagshipCount: 12,
      dioramaDrawCalls: 4,
    });
    expect(worstCase.archipelagoDrawCalls).toBe(3);
    expect(worstCase.dioramaDrawCalls).toBe(4);
    expect(worstCase.combinedDrawCalls).toBe(7);
    expect(worstCase.combinedWithinBudget).toBe(true);
  });

  it("keeps pure domain modules free of Three.js and R3F imports (AGENTS.md R13)", () => {
    const pureFiles = [
      "apps/world/src/world/diorama/layout.ts",
      "apps/world/src/world/zones/archipelago/model.ts",
    ];
    for (const rel of pureFiles) {
      const src = readFileSync(join(REPO_ROOT, rel), "utf8");
      expect(src, `${rel} must not import three`).not.toMatch(/from\s+["']three/);
      expect(src, `${rel} must not import @react-three/fiber`).not.toMatch(/from\s+["']@react-three\/fiber/);
    }
  });
});
