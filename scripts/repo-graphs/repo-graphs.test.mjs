/**
 * Automated verification suite for SDT-REPO-002 (Repo Code-Graph Extractor).
 *
 * Verifies:
 *  1. Every public original repo in repos.json has a valid sdt.repo-graph/1 JSON file and index entry.
 *  2. All 12 flagship repos have rich multi-layer graphs (>= 5 nodes, >= 4 edges, >= 2 districts).
 *  3. Forks are summary-only in index.json (no graph files).
 *  4. Running extraction twice produces byte-identical output matching committed files on disk.
 *  5. Local AST/import inspection resolves imports, calls, test shields, and skips non-public dirs.
 *  6. Zero privacy-scan findings across packages/world-data/repo-graphs and scripts/repo-graphs.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import zlib from "node:zlib";
import { describe, test } from "node:test";
import { fileURLToPath } from "node:url";
import { repoGraphSchema } from "../../packages/world-data/generated/ts/repo-graph.ts";
import { main as privacyScanMain } from "../privacy-scan.mjs";
import {
  assertGraphInvariants,
  extractAllGraphs,
  inspectLocalRepo,
  parseArgs,
  writeOrCheckOutputs,
} from "./extract-repo-graphs.mjs";

const TEST_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(TEST_DIR, "..", "..");
const REPOS_JSON = path.join(REPO_ROOT, "packages", "world-data", "repos", "repos.json");
const GRAPHS_ROOT = path.join(REPO_ROOT, "packages", "world-data", "repo-graphs");
const GRAPHS_DIR = path.join(GRAPHS_ROOT, "graphs");
const INDEX_JSON = path.join(GRAPHS_ROOT, "index.json");

const reposDoc = JSON.parse(fs.readFileSync(REPOS_JSON, "utf8"));
const originals = reposDoc.repos.filter((r) => r.kind === "original" && r.visibility === "public" && !r.anonymous);
const forks = reposDoc.repos.filter((r) => r.kind === "fork" && r.visibility === "public");
const flagships = originals.filter((r) => r.flagship);

describe("SDT-REPO-002 committed repo graphs", () => {
  test("index.json exists, has schema sdt.repo-graph-index/1, and matches counts", () => {
    assert.ok(fs.existsSync(INDEX_JSON), "index.json missing");
    const idx = JSON.parse(fs.readFileSync(INDEX_JSON, "utf8"));
    assert.equal(idx.schema, "sdt.repo-graph-index/1");
    assert.equal(idx.graph_schema, "sdt.repo-graph/1");
    assert.equal(idx.counts.originals, originals.length);
    assert.equal(idx.counts.flagships, flagships.length);
    assert.equal(idx.counts.forks_summarized, forks.length);
    assert.equal(Object.keys(idx.repos).length, originals.length);
    assert.equal(Object.keys(idx.forks).length, forks.length);
  });

  test("every public original repo in repos.json has a schema-valid sdt.repo-graph/1 JSON file under size caps", () => {
    const idx = JSON.parse(fs.readFileSync(INDEX_JSON, "utf8"));
    const graphFiles = fs.readdirSync(GRAPHS_DIR).filter((f) => f.endsWith(".json")).sort();
    assert.equal(graphFiles.length, originals.length, `expected ${originals.length} graph files, found ${graphFiles.length}`);

    const isoTimestampRe = /\b20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}/;

    for (const repo of originals) {
      const entry = idx.repos[repo.name];
      assert.ok(entry, `missing index entry for ${repo.name}`);
      assert.equal(entry.graph_file, `graphs/${repo.name}.json`);
      assert.equal(entry.flagship, Boolean(repo.flagship));

      const absFile = path.join(GRAPHS_ROOT, ...entry.graph_file.split("/"));
      assert.ok(fs.existsSync(absFile), `missing graph file for ${repo.name}`);

      const rawText = fs.readFileSync(absFile, "utf8").replace(/\r\n/g, "\n");
      assert.equal(isoTimestampRe.test(rawText), false, `${repo.name}.json must contain zero timestamps`);

      const rawBuf = Buffer.from(rawText, "utf8");
      const gzipBuf = zlib.gzipSync(rawBuf, { level: 9 });
      const parsed = JSON.parse(rawText);

      const zodRes = repoGraphSchema.safeParse(parsed);
      assert.ok(zodRes.success, `${repo.name}.json failed Zod validation: ${JSON.stringify(zodRes.error?.issues?.[0] ?? null)}`);
      assertGraphInvariants(parsed, rawBuf.length, gzipBuf.length);

      assert.equal(parsed.repo, repo.name);
      assert.equal(entry.nodes, parsed.nodes.length);
      assert.equal(entry.edges, parsed.arcs.length);
      assert.equal(entry.arcs, parsed.arcs.length);
      assert.equal(entry.districts, parsed.districts.length);
      assert.equal(entry.bytes, rawBuf.length);
      assert.equal(entry.gzip_bytes, gzipBuf.length);
    }
  });

  test("all 12 flagship repos have rich multi-layer graphs (>= 5 nodes, >= 4 edges, >= 2 districts)", () => {
    assert.equal(flagships.length, 12, `expected 12 flagship repos, found ${flagships.length}`);
    const idx = JSON.parse(fs.readFileSync(INDEX_JSON, "utf8"));

    for (const repo of flagships) {
      const entry = idx.repos[repo.name];
      assert.ok(entry, `missing flagship index entry ${repo.name}`);
      assert.equal(entry.flagship, true);
      assert.ok(entry.nodes >= 5, `${repo.name}: expected >= 5 nodes, got ${entry.nodes}`);
      assert.ok(entry.edges >= 4, `${repo.name}: expected >= 4 edges, got ${entry.edges}`);
      assert.ok(entry.districts >= 2, `${repo.name}: expected >= 2 districts, got ${entry.districts}`);
      assert.ok(entry.wall_map.layers.length >= 2, `${repo.name}: expected >= 2 wall_map layers`);
      assert.ok(entry.wall_map.entrypoints.length >= 1, `${repo.name}: expected >= 1 wall_map entrypoint`);
    }

    // SecondBrain specifically runs real local AST inspection over vendor/SecondBrain
    const sbEntry = idx.repos.SecondBrain;
    assert.equal(sbEntry.source, "local-ast");
    const sbGraph = JSON.parse(fs.readFileSync(path.join(GRAPHS_DIR, "SecondBrain.json"), "utf8"));
    const brainNode = sbGraph.nodes.find((n) => n.p === "scripts/brain.py");
    assert.ok(brainNode, "SecondBrain graph must include scripts/brain.py");
    assert.equal(brainNode.l, "python");
    assert.ok(brainNode.fn >= 5, `expected real Python functions in scripts/brain.py, got ${brainNode.fn}`);
  });

  test("forks are summary-only in index.json and never emit files in graphs/", () => {
    const idx = JSON.parse(fs.readFileSync(INDEX_JSON, "utf8"));
    for (const fork of forks) {
      assert.ok(idx.forks[fork.name], `missing fork summary for ${fork.name}`);
      assert.equal(idx.repos[fork.name], undefined, `fork ${fork.name} must not appear in index.repos`);
      assert.equal(fs.existsSync(path.join(GRAPHS_DIR, `${fork.name}.json`)), false, `fork ${fork.name} must not have a graph file`);
    }
  });
});

describe("SDT-REPO-002 determinism, local AST inspector, and privacy gate", () => {
  test("running extractor twice produces byte-identical output matching committed files", () => {
    const tmpA = fs.mkdtempSync(path.join(os.tmpdir(), "sdt-repo-graphs-a-"));
    const tmpB = fs.mkdtempSync(path.join(os.tmpdir(), "sdt-repo-graphs-b-"));
    try {
      const opts = parseArgs([]);
      const run1 = extractAllGraphs(opts);
      writeOrCheckOutputs(tmpA, run1.generatedFiles, false);

      const run2 = extractAllGraphs(opts);
      writeOrCheckOutputs(tmpB, run2.generatedFiles, false);

      assert.equal(run1.generatedFiles.size, run2.generatedFiles.size);
      for (const [rel, expected] of run1.generatedFiles.entries()) {
        const bufA = fs.readFileSync(path.join(tmpA, ...rel.split("/")), "utf8");
        const bufB = fs.readFileSync(path.join(tmpB, ...rel.split("/")), "utf8");
        const committed = fs.readFileSync(path.join(GRAPHS_ROOT, ...rel.split("/")), "utf8").replace(/\r\n/g, "\n");
        assert.equal(bufA, bufB, `run 1 vs run 2 mismatch on ${rel}`);
        assert.equal(bufA, expected, `in-memory vs written mismatch on ${rel}`);
        assert.equal(bufA, committed, `generated vs committed mismatch on ${rel}`);
      }
    } finally {
      fs.rmSync(tmpA, { recursive: true, force: true });
      fs.rmSync(tmpB, { recursive: true, force: true });
    }
  });

  test("local AST/import inspector extracts symbols, import+call arcs, test shields, and skips private folders", () => {
    const tmpRepo = fs.mkdtempSync(path.join(os.tmpdir(), "sdt-local-ast-"));
    try {
      fs.mkdirSync(path.join(tmpRepo, "src"), { recursive: true });
      fs.mkdirSync(path.join(tmpRepo, "tests"), { recursive: true });
      fs.mkdirSync(path.join(tmpRepo, ["00", "inbox"].join("-")), { recursive: true });

      fs.writeFileSync(
        path.join(tmpRepo, "src", "engine.py"),
        "class Engine:\n    pass\n\ndef compute_score(x):\n    return x * 2\n",
        "utf8",
      );
      fs.writeFileSync(
        path.join(tmpRepo, "src", "app.py"),
        "from src.engine import compute_score\n\ndef run():\n    return compute_score(21)\n",
        "utf8",
      );
      fs.writeFileSync(
        path.join(tmpRepo, "tests", "test_engine.py"),
        "from src.engine import compute_score\n\ndef test_ok():\n    assert compute_score(2) == 4\n",
        "utf8",
      );
      fs.writeFileSync(
        path.join(tmpRepo, ["00", "inbox"].join("-"), "note.md"),
        "# Private note\n",
        "utf8",
      );

      const graph = inspectLocalRepo(tmpRepo, "SyntheticRepo", "abcdef012345");
      repoGraphSchema.parse(graph);

      const engineNode = graph.nodes.find((n) => n.p === "src/engine.py");
      const appNode = graph.nodes.find((n) => n.p === "src/app.py");
      assert.ok(engineNode, "engine.py node missing");
      assert.ok(appNode, "app.py node missing");
      assert.equal(engineNode.cls, 1);
      assert.equal(engineNode.fn, 1);
      assert.ok(engineNode.top.includes("Engine"));
      assert.ok(engineNode.top.includes("compute_score"));
      assert.equal(engineNode.sh, 1, "test_engine.py should shield src/engine.py");

      assert.equal(graph.tests.files, 1);
      assert.equal(graph.tests.covered, 1);
      assert.equal(graph.tests.uncovered, 1);
      assert.equal(graph.nodes.some((n) => n.p.includes("tests/")), false, "test files must not appear as nodes");
      assert.equal(graph.nodes.some((n) => n.p.includes("inbox")), false, "private folder must be omitted");

      const arc = graph.arcs.find((a) => a.s === appNode.id && a.t === engineNode.id);
      assert.ok(arc, "expected app.py -> engine.py arc");
      assert.equal(arc.k, "ic", "expected combined import+call arc");
    } finally {
      fs.rmSync(tmpRepo, { recursive: true, force: true });
    }
  });

  test("zero privacy-scan findings across packages/world-data/repo-graphs and scripts/repo-graphs", () => {
    const logs = [];
    const code = privacyScanMain([GRAPHS_ROOT, TEST_DIR], (line) => logs.push(line));
    assert.equal(code, 0, `privacy-scan failed:\n${logs.join("\n")}`);
  });
});
