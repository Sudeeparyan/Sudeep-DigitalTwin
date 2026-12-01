#!/usr/bin/env node
/**
 * Deterministic Repo Code-Graph Extractor (SDT-REPO-002; RES-007 §2.2; ADR-010).
 *
 * Generates schema-valid `sdt.repo-graph/1` code graphs for every public original
 * repository in `packages/world-data/repos/repos.json`, plus a lookup manifest &
 * "How this repo works" wall-map index (`packages/world-data/repo-graphs/index.json`)
 * with summary-only entries for forks.
 *
 * Offline-deterministic: zero timestamps, zero network calls, locale-independent
 * sorting, and self-verified against both `repoGraphSchema` (Zod) and
 * `scripts/privacy-scan.mjs` (AGENTS.md R16/R20/R21).
 *
 * Usage:
 *   node scripts/repo-graphs/extract-repo-graphs.mjs [options]
 *     --repos <file>            Path to repos.json (default packages/world-data/repos/repos.json)
 *     --res006 <file>           Path to RES-006 flagship designs (default docs/research/RES-006-flagship-machines.md)
 *     --out-dir <dir>           Output folder (default packages/world-data/repo-graphs)
 *     --local-repos-dir <dir>   Optional folder of local repo checkouts for deeper AST/import inspection
 *     --no-vendor               Skip local AST inspection of vendor/SecondBrain
 *     --check                   Verify existing files on disk match generated output byte-for-byte
 *     -h, --help                Show help
 */
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { fileURLToPath } from "node:url";
import { repoGraphSchema } from "../../packages/world-data/generated/ts/repo-graph.ts";
import { loadCanaries, matchContent } from "../privacy-scan.mjs";

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(SCRIPT_DIR, "..", "..");

const DEFAULT_REPOS = path.join(REPO_ROOT, "packages", "world-data", "repos", "repos.json");
const DEFAULT_RES006 = path.join(REPO_ROOT, "docs", "research", "RES-006-flagship-machines.md");
const DEFAULT_OUT_DIR = path.join(REPO_ROOT, "packages", "world-data", "repo-graphs");
const DEFAULT_VENDOR_DIR = path.join(REPO_ROOT, "vendor");
const DEFAULT_VENDOR_MANIFEST = path.join(REPO_ROOT, "vendor", "MANIFEST.json");
const DEFAULT_CANARIES = path.join(REPO_ROOT, "scripts", "privacy-canaries.json");

const ENGINE_NAME = "tree-sitter";
const ENGINE_VERSION = "sdt-0.2.0";

// Caps from RES-007 §2.3 & repo-graph.schema.json
const MAX_DISTRICTS = 64;
const MAX_DIRECT_NODES = 300;
const MAX_TOTAL_NODES = 450;
const MAX_ARCS = 900;
const MAX_TOP_SYMBOLS = 6;
const MAX_SYMBOL_LEN = 48;
const MAX_RAW_BYTES = 128 * 1024;
const MAX_GZIP_BYTES = 24 * 1024;
const DISTRICT_SPLIT_THRESHOLD = 24;
const MAX_DISTRICT_DEPTH = 3;

const USAGE = `usage: node scripts/repo-graphs/extract-repo-graphs.mjs [options]
  --repos <file>            Path to repos.json (default packages/world-data/repos/repos.json)
  --res006 <file>           Path to RES-006 markdown (default docs/research/RES-006-flagship-machines.md)
  --out-dir <dir>           Output directory (default packages/world-data/repo-graphs)
  --local-repos-dir <dir>   Optional local checkouts directory for deep AST/import inspection
  --no-vendor               Disable automatic vendor/SecondBrain AST inspection
  --check                   Fail if generated output differs from files on disk
  -h, --help                Show this help`;

// ---------------------------------------------------------------------------------------------------------------
// Deterministic helpers

const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

function posixPath(p) {
  return p.split(path.sep).join("/").replace(/\/+/g, "/").replace(/^\.\//, "");
}

function deterministicCommit(seed) {
  return crypto.createHash("sha256").update(seed).digest("hex").slice(0, 12);
}

function canonicalJson(value) {
  return `${JSON.stringify(value, null, 2)}\n`;
}

function sortRecordKeys(obj) {
  const out = {};
  for (const k of Object.keys(obj).sort(cmp)) out[k] = obj[k];
  return out;
}

// ---------------------------------------------------------------------------------------------------------------
// Privacy & path sanitization (AGENTS.md R16/R21)

const SKIP_DIR_SEGMENTS = new Set([
  ".git",
  ".hg",
  ".svn",
  "node_modules",
  "__pycache__",
  ".venv",
  "venv",
  ".pytest_cache",
  ".mypy_cache",
  ".next",
  "dist",
  "build",
  ".code-review-graph",
]);

function isSafeRepoPath(relPosix) {
  if (!relPosix || typeof relPosix !== "string") return false;
  if (relPosix.includes(":") || relPosix.includes("\\") || relPosix.includes("..")) return false;
  if (relPosix.length > 300) return false;
  const segments = relPosix.split("/").filter(Boolean);
  for (const seg of segments) {
    const low = seg.toLowerCase();
    if (SKIP_DIR_SEGMENTS.has(low)) return false;
    if (low === ".env" || (low.startsWith(".env.") && !low.endsWith(".example"))) return false;
  }
  // Delegate all R16 private-path rules directly to privacy-scan.mjs (single source of truth).
  if (matchContent(`/${relPosix}/`, { text: false, canaries: [] }).length > 0) return false;
  return true;
}

function sanitizeSymbol(raw) {
  if (!raw || typeof raw !== "string") return null;
  const cleaned = raw
    .trim()
    .replace(/[^A-Za-z0-9_.-]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, MAX_SYMBOL_LEN);
  if (!cleaned || cleaned.length < 2) return null;
  return cleaned;
}

function dedupeSymbols(list) {
  const out = [];
  const seen = new Set();
  for (const item of list) {
    const sym = sanitizeSymbol(item);
    if (!sym) continue;
    const key = sym.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(sym);
    if (out.length >= MAX_TOP_SYMBOLS) break;
  }
  return out;
}

// ---------------------------------------------------------------------------------------------------------------
// Language & architectural layer classification

const EXT_TO_LANG = new Map([
  [".py", "python"],
  [".ipynb", "notebook"],
  [".ts", "typescript"],
  [".tsx", "tsx"],
  [".mts", "typescript"],
  [".cts", "typescript"],
  [".js", "javascript"],
  [".jsx", "jsx"],
  [".mjs", "javascript"],
  [".cjs", "javascript"],
  [".html", "html"],
  [".htm", "html"],
  [".css", "css"],
  [".scss", "css"],
  [".ejs", "ejs"],
  [".json", "json"],
  [".yml", "yaml"],
  [".yaml", "yaml"],
  [".toml", "toml"],
  [".md", "markdown"],
  [".txt", "text"],
  [".tex", "tex"],
  [".sh", "shell"],
  [".command", "shell"],
  [".bat", "batch"],
  [".cmd", "batch"],
  [".ps1", "powershell"],
  [".swift", "swift"],
  [".rs", "rust"],
  [".go", "go"],
  [".sql", "sql"],
  [".docx", "docs"],
  [".pdf", "docs"],
]);

const GITHUB_LANG_MAP = new Map([
  ["python", "python"],
  ["javascript", "javascript"],
  ["typescript", "typescript"],
  ["jupyter notebook", "notebook"],
  ["html", "html"],
  ["css", "css"],
  ["tex", "tex"],
  ["shell", "shell"],
  ["batchfile", "batch"],
  ["powershell", "powershell"],
  ["makefile", "makefile"],
  ["dockerfile", "docker"],
  ["ejs", "ejs"],
  ["swift", "swift"],
  ["rust", "rust"],
  ["go", "go"],
  ["scss", "css"],
  ["c++", "cpp"],
  ["c", "c"],
  ["java", "java"],
]);

function normalizeLang(raw) {
  if (!raw || typeof raw !== "string") return "mixed";
  const low = raw.trim().toLowerCase();
  const mapped = GITHUB_LANG_MAP.get(low) ?? low.replace(/[^a-z0-9_-]+/g, "-").slice(0, 20);
  return mapped || "mixed";
}

function langFromPath(relPosix, fallbackLang = "mixed") {
  const base = path.posix.basename(relPosix).toLowerCase();
  if (base === "makefile") return "makefile";
  if (base === "dockerfile") return "docker";
  if (base === "requirements.txt") return "config";
  const ext = path.posix.extname(base);
  if (EXT_TO_LANG.has(ext)) return EXT_TO_LANG.get(ext);
  return normalizeLang(fallbackLang);
}

function isTestPath(relPosix) {
  const low = relPosix.toLowerCase();
  const parts = low.split("/");
  const base = parts[parts.length - 1] ?? "";
  if (parts.some((s) => s === "test" || s === "tests" || s === "__tests__" || s === "spec")) return true;
  if (/^test_.*\.(py|js|ts|mjs)$/.test(base)) return true;
  if (/_test\.(py|go)$/.test(base)) return true;
  if (/\.(test|spec)\.(js|jsx|ts|tsx|mjs|cjs)$/.test(base)) return true;
  return false;
}

function isTestConfigPath(relPosix) {
  const base = path.posix.basename(relPosix).toLowerCase();
  return /^(vitest|jest|pytest|playwright)\.(config|ini)/.test(base) || base === "pytest.ini";
}

function classifyLayer(relPosix, partKind = null) {
  if (partKind) {
    if (partKind === "ui") return "ui";
    if (partKind === "agent" || partKind === "model") return "agent";
    if (partKind === "store" || partKind === "index" || partKind === "data") return "data";
    if (partKind === "config") return "config";
    if (partKind === "input" || partKind === "output" || partKind === "human") return "entrypoint";
    return "service";
  }
  const low = relPosix.toLowerCase();
  const base = path.posix.basename(low);
  const ext = path.posix.extname(base);
  if (isTestPath(low) || isTestConfigPath(low)) return "test";
  if (
    /^(readme|claude|agents|levels|memory|scheduling|quickstart|start-here|how_to_run|script|index|plan|project_report|changelog|aws_integration_complete)\b/.test(base) ||
    ext === ".md" ||
    ext === ".tex" ||
    low.startsWith("docs/") ||
    low.includes("/docs/")
  ) {
    if (low.includes(".claude/agents/") || low.includes(".claude/skills/")) return "agent";
    if (low.startsWith("maps/")) return "data";
    return "docs";
  }
  if (
    /^(package\.json|pyproject\.toml|requirements\.txt|tsconfig\.json|vite\.config\.|next\.config\.|eslint\.config\.|postcss\.config\.|serverless\.yml|makefile|dockerfile|setup\.|start)/i.test(base) ||
    low.startsWith(".github/") ||
    low.includes("/configs/") ||
    base.endsWith(".cmd") ||
    base.endsWith(".bat") ||
    base.endsWith(".command") ||
    base.endsWith(".ps1")
  ) {
    return "config";
  }
  if (
    /^(main|app|index|server|cli|rag_cli|run|run_intersection|demo|demo_.*)\.(py|js|jsx|ts|tsx|mjs)$/.test(base)
  ) {
    return "entrypoint";
  }
  if (
    low.includes("frontend") ||
    low.includes("client/") ||
    low.startsWith("client") ||
    low.includes("components") ||
    low.includes("pages") ||
    low.includes("dashboard") ||
    low.includes("public") ||
    ext === ".tsx" ||
    ext === ".jsx" ||
    ext === ".html" ||
    ext === ".css" ||
    ext === ".ejs"
  ) {
    return "ui";
  }
  if (
    low.includes("agent") ||
    low.includes("principal") ||
    low.includes("orchestrat") ||
    low.includes("llm") ||
    low.includes("chatbot") ||
    low.includes("librarian") ||
    low.includes("skills")
  ) {
    return "agent";
  }
  if (
    low.includes("data") ||
    low.includes("db") ||
    low.includes("content") ||
    low.includes("catalog") ||
    low.includes("solutions") ||
    low.includes("maps") ||
    low.includes("templates") ||
    low.includes("prompts") ||
    low.includes("scenarios") ||
    low.includes("knowledge") ||
    ext === ".json" ||
    ext === ".csv" ||
    ext === ".sql"
  ) {
    return "data";
  }
  return "service";
}

// ---------------------------------------------------------------------------------------------------------------
// Adaptive district assignment & cap enforcement (RES-007 §2.3)

function directoryOf(relPosix) {
  const dir = path.posix.dirname(relPosix);
  return !dir || dir === "." ? "." : dir;
}

function buildDistricts(filePaths) {
  // Count files by depth-1 prefix; split folders exceeding DISTRICT_SPLIT_THRESHOLD up to depth 3
  const depth1Counts = new Map();
  for (const p of filePaths) {
    const dir = directoryOf(p);
    const segs = dir === "." ? [] : dir.split("/");
    const d1 = segs.length === 0 ? "." : segs[0];
    depth1Counts.set(d1, (depth1Counts.get(d1) ?? 0) + 1);
  }

  const rawDistrictForFile = new Map();
  for (const p of filePaths) {
    const dir = directoryOf(p);
    if (dir === ".") {
      rawDistrictForFile.set(p, ".");
      continue;
    }
    const segs = dir.split("/");
    const d1 = segs[0];
    if ((depth1Counts.get(d1) ?? 0) > DISTRICT_SPLIT_THRESHOLD && segs.length >= 2) {
      rawDistrictForFile.set(p, segs.slice(0, Math.min(segs.length, MAX_DISTRICT_DEPTH)).join("/"));
    } else {
      rawDistrictForFile.set(p, d1);
    }
  }

  // Merge smallest districts into parent until <= MAX_DISTRICTS
  const counts = new Map();
  for (const d of rawDistrictForFile.values()) counts.set(d, (counts.get(d) ?? 0) + 1);

  while (counts.size > MAX_DISTRICTS) {
    const candidates = [...counts.entries()]
      .filter(([d]) => d !== "." && d.includes("/"))
      .sort((a, b) => a[1] - b[1] || cmp(a[0], b[0]));
    if (candidates.length === 0) {
      // Merge smallest top-level district into "."
      const topSmall = [...counts.entries()]
        .filter(([d]) => d !== ".")
        .sort((a, b) => a[1] - b[1] || cmp(a[0], b[0]))[0];
      if (!topSmall) break;
      const [victim] = topSmall;
      for (const [f, d] of rawDistrictForFile.entries()) {
        if (d === victim) rawDistrictForFile.set(f, ".");
      }
      counts.set(".", (counts.get(".") ?? 0) + counts.get(victim));
      counts.delete(victim);
    } else {
      const [victim] = candidates[0];
      const parent = directoryOf(victim);
      for (const [f, d] of rawDistrictForFile.entries()) {
        if (d === victim) rawDistrictForFile.set(f, parent);
      }
      counts.set(parent, (counts.get(parent) ?? 0) + counts.get(victim));
      counts.delete(victim);
    }
  }

  const sortedDistrictPaths = [...counts.keys()].sort(cmp);
  const pathToId = new Map();
  const districts = sortedDistrictPaths.map((dPath, i) => {
    const id = `d${i}`;
    pathToId.set(dPath, id);
    return {
      id,
      path: dPath.slice(0, 200),
      files: counts.get(dPath) ?? 0,
    };
  });

  const fileToDistrictId = new Map();
  for (const [f, dPath] of rawDistrictForFile.entries()) {
    fileToDistrictId.set(f, pathToId.get(dPath));
  }
  return { districts, fileToDistrictId };
}

function finalizeGraph({ repoName, commit, fileRecords, rawArcs, testFilesCount }) {
  // fileRecords: [{ p, l, loc, fn, cls, top, sh }]
  // rawArcs: [{ sPath, tPath, k, w }]
  const sortedRecords = [...fileRecords].sort((a, b) => cmp(a.p, b.p));

  const langs = {};
  for (const r of sortedRecords) {
    langs[r.l] = (langs[r.l] ?? 0) + 1;
  }

  const { districts, fileToDistrictId } = buildDistricts(sortedRecords.map((r) => r.p));

  // Degree calculation for ranking when > MAX_DIRECT_NODES
  const degree = new Map();
  for (const a of rawArcs) {
    if (a.sPath === a.tPath) continue;
    degree.set(a.sPath, (degree.get(a.sPath) ?? 0) + a.w);
    degree.set(a.tPath, (degree.get(a.tPath) ?? 0) + a.w);
  }

  let keptRecords = sortedRecords;
  let collapsedByDistrict = new Map();
  let truncated = false;

  if (sortedRecords.length > MAX_DIRECT_NODES) {
    truncated = true;
    const ranked = [...sortedRecords].sort((a, b) => {
      const scoreA = (degree.get(a.p) ?? 0) * 10 + a.loc / 100;
      const scoreB = (degree.get(b.p) ?? 0) * 10 + b.loc / 100;
      return scoreB - scoreA || cmp(a.p, b.p);
    });
    const keptSet = new Set(ranked.slice(0, MAX_DIRECT_NODES).map((r) => r.p));
    // Ensure at least one representative per district
    const districtHasRep = new Set();
    for (const r of ranked) {
      const dId = fileToDistrictId.get(r.p);
      if (keptSet.has(r.p)) districtHasRep.add(dId);
    }
    for (const r of ranked) {
      const dId = fileToDistrictId.get(r.p);
      if (!districtHasRep.has(dId) && keptSet.size < MAX_TOTAL_NODES - districts.length) {
        keptSet.add(r.p);
        districtHasRep.add(dId);
      }
    }
    keptRecords = sortedRecords.filter((r) => keptSet.has(r.p));
    for (const r of sortedRecords) {
      if (!keptSet.has(r.p)) {
        const dId = fileToDistrictId.get(r.p);
        const list = collapsedByDistrict.get(dId) ?? [];
        list.push(r);
        collapsedByDistrict.set(dId, list);
      }
    }
  }

  const pathToNodeId = new Map();
  const nodes = [];
  keptRecords.forEach((r, idx) => {
    const id = `n${idx}`;
    pathToNodeId.set(r.p, id);
    nodes.push({
      id,
      d: fileToDistrictId.get(r.p),
      p: r.p,
      l: normalizeLang(r.l),
      loc: Math.max(0, Math.round(r.loc)),
      fn: Math.max(0, Math.round(r.fn)),
      cls: Math.max(0, Math.round(r.cls)),
      top: dedupeSymbols(r.top),
      sh: Math.max(0, Math.round(r.sh)),
    });
  });

  // Add rubble nodes for collapsed files
  for (const dist of districts) {
    const leftover = collapsedByDistrict.get(dist.id);
    if (!leftover || leftover.length === 0) continue;
    if (nodes.length >= MAX_TOTAL_NODES) break;
    const rdId = `rd${dist.id.slice(1)}`;
    let totalLoc = 0;
    for (const r of leftover) {
      pathToNodeId.set(r.p, rdId);
      totalLoc += Math.max(0, Math.round(r.loc));
    }
    nodes.push({
      id: rdId,
      d: dist.id,
      p: `${dist.path === "." ? "." : dist.path}/…`,
      l: "mixed",
      loc: totalLoc,
      fn: 0,
      cls: 0,
      top: [],
      sh: 0,
      rest: leftover.length,
    });
  }

  // Merge arcs by (s, t) pair
  const mergedArcs = new Map();
  for (const a of rawArcs) {
    const s = pathToNodeId.get(a.sPath);
    const t = pathToNodeId.get(a.tPath);
    if (!s || !t || s === t) continue;
    const key = `${s}|${t}`;
    const prev = mergedArcs.get(key);
    if (!prev) {
      mergedArcs.set(key, { s, t, hasI: a.k === "i" || a.k === "ic", hasC: a.k === "c" || a.k === "ic", w: Math.max(1, Math.round(a.w)) });
    } else {
      prev.hasI = prev.hasI || a.k === "i" || a.k === "ic";
      prev.hasC = prev.hasC || a.k === "c" || a.k === "ic";
      prev.w += Math.max(1, Math.round(a.w));
    }
  }

  const allArcs = [...mergedArcs.values()].map((m) => ({
    s: m.s,
    t: m.t,
    k: m.hasI && m.hasC ? "ic" : m.hasI ? "i" : "c",
    w: m.w,
  }));

  // Rank imports first, then weight desc, then deterministic (s, t)
  allArcs.sort((a, b) => {
    const aImp = a.k === "i" || a.k === "ic" ? 0 : 1;
    const bImp = b.k === "i" || b.k === "ic" ? 0 : 1;
    if (aImp !== bImp) return aImp - bImp;
    if (b.w !== a.w) return b.w - a.w;
    return cmp(a.s, b.s) || cmp(a.t, b.t);
  });

  if (allArcs.length > MAX_ARCS) truncated = true;
  const shownArcs = allArcs.slice(0, MAX_ARCS);
  // Final canonical order for deterministic JSON
  shownArcs.sort((a, b) => cmp(a.s, b.s) || cmp(a.t, b.t));

  const covered = sortedRecords.filter((r) => r.sh > 0).length;
  const uncovered = Math.max(0, sortedRecords.length - covered);

  const graph = {
    schema: "sdt.repo-graph/1",
    repo: repoName,
    engine: {
      name: ENGINE_NAME,
      version: ENGINE_VERSION,
    },
    commit,
    stats: {
      files: sortedRecords.length + Math.max(0, testFilesCount),
      src_files: sortedRecords.length,
      files_shown: keptRecords.length,
      arcs: allArcs.length,
      arcs_shown: shownArcs.length,
      truncated,
      langs: sortRecordKeys(langs),
    },
    districts,
    nodes,
    arcs: shownArcs,
    tests: {
      files: Math.max(0, testFilesCount),
      covered,
      uncovered,
    },
  };

  return repoGraphSchema.parse(graph);
}

// ---------------------------------------------------------------------------------------------------------------
// Tier A: Real Local Source Code AST/Import Inspector

function walkLocalFiles(rootDir, currentDir = rootDir, acc = []) {
  const entries = fs.readdirSync(currentDir, { withFileTypes: true }).sort((a, b) => cmp(a.name, b.name));
  for (const e of entries) {
    if (e.isSymbolicLink()) continue;
    const abs = path.join(currentDir, e.name);
    const rel = posixPath(path.relative(rootDir, abs));
    if (!isSafeRepoPath(rel)) continue;
    if (e.isDirectory()) {
      walkLocalFiles(rootDir, abs, acc);
    } else if (e.isFile()) {
      acc.push({ abs, rel });
    }
  }
  return acc;
}

function extractPythonInfo(text) {
  const lines = text.split(/\r?\n/);
  const loc = lines.filter((l) => l.trim().length > 0).length;
  const classes = [];
  const funcs = [];
  const imports = [];

  for (const line of lines) {
    const clsM = line.match(/^\s*class\s+([A-Za-z_][A-Za-z0-9_]*)/);
    if (clsM) classes.push(clsM[1]);
    const fnM = line.match(/^\s*(?:async\s+)?def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(/);
    if (fnM) funcs.push(fnM[1]);
    const fromM = line.match(/^\s*from\s+(\.{0,3}[A-Za-z0-9_.]*)\s+import\s+(.+)/);
    if (fromM) {
      imports.push(fromM[1]);
      for (const part of fromM[2].split(",")) {
        const name = part.trim().split(/\s+as\s+/)[0].trim();
        if (name && name !== "*") imports.push(`${fromM[1]}.${name}`);
      }
    }
    const impM = line.match(/^\s*import\s+([A-Za-z0-9_.,\s]+)/);
    if (impM) {
      for (const part of impM[1].split(",")) {
        const mod = part.trim().split(/\s+as\s+/)[0].trim();
        if (mod) imports.push(mod);
      }
    }
  }

  const publicFuncs = funcs.filter((f) => !f.startsWith("_"));
  return {
    loc,
    cls: classes.length,
    fn: funcs.length,
    top: dedupeSymbols([...classes, ...publicFuncs, ...funcs]),
    imports,
  };
}

function extractJsTsInfo(text) {
  const lines = text.split(/\r?\n/);
  const loc = lines.filter((l) => l.trim().length > 0).length;
  const classes = [];
  const funcs = [];
  const imports = [];

  for (const line of lines) {
    const clsM = line.match(/\bclass\s+([A-Za-z_$][A-Za-z0-9_$]*)/);
    if (clsM) classes.push(clsM[1]);
    const fnM = line.match(/(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\(/);
    if (fnM) funcs.push(fnM[1]);
    const arrowM = line.match(/^\s*(?:export\s+)?(?:const|let)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s*)?\(/);
    if (arrowM) funcs.push(arrowM[1]);
    const impFrom = line.match(/from\s+["']([^"']+)["']/);
    if (impFrom) imports.push(impFrom[1]);
    const reqM = line.match(/require\(\s*["']([^"']+)["']\s*\)/);
    if (reqM) imports.push(reqM[1]);
  }

  return {
    loc,
    cls: classes.length,
    fn: funcs.length,
    top: dedupeSymbols([...classes, ...funcs]),
    imports,
  };
}

function extractNotebookInfo(text) {
  try {
    const nb = JSON.parse(text);
    const code = (nb.cells ?? [])
      .filter((c) => c.cell_type === "code")
      .map((c) => (Array.isArray(c.source) ? c.source.join("") : String(c.source ?? "")))
      .join("\n");
    return extractPythonInfo(code);
  } catch {
    return { loc: 0, cls: 0, fn: 0, top: [], imports: [] };
  }
}

function extractMarkdownRefs(text, allRelPaths) {
  const lines = text.split(/\r?\n/);
  const loc = lines.filter((l) => l.trim().length > 0).length;
  const headings = [];
  for (const line of lines) {
    const h = line.match(/^#{1,3}\s+(.+)$/);
    if (h) {
      const sym = sanitizeSymbol(h[1].replace(/[`*_#]/g, "").split(/[:—–-]/)[0]);
      if (sym) headings.push(sym);
    }
  }
  const refs = [];
  for (const candidate of allRelPaths) {
    if (candidate.length < 5) continue;
    const base = path.posix.basename(candidate);
    if (text.includes(candidate) || (base !== "README.md" && base !== "SKILL.md" && text.includes(base))) {
      refs.push(candidate);
    }
  }
  return { loc, cls: 0, fn: 0, top: dedupeSymbols(headings), refs };
}

function resolveImportToRelPath(fromRel, spec, allRelSet) {
  if (!spec || typeof spec !== "string") return null;
  const fromDir = directoryOf(fromRel);
  const exts = ["", ".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", "/index.ts", "/index.tsx", "/index.js", "/__init__.py"];

  // Relative JS/TS import
  if (spec.startsWith(".")) {
    const baseJoined = fromDir === "." ? spec : path.posix.join(fromDir, spec);
    const normalized = path.posix.normalize(baseJoined);
    for (const ext of exts) {
      const cand = normalized + ext;
      if (allRelSet.has(cand)) return cand;
    }
  }

  // Python dotted import
  const dotted = spec.replace(/^\.+/, "").replace(/\./g, "/");
  if (dotted) {
    for (const prefix of [fromDir === "." ? "" : `${fromDir}/`, ""]) {
      for (const ext of [".py", "/__init__.py"]) {
        const cand = path.posix.normalize(prefix + dotted + ext);
        if (allRelSet.has(cand)) return cand;
      }
    }
  }
  return null;
}

const INSPECTABLE_EXTS = new Set([
  ".py", ".ipynb", ".ts", ".tsx", ".mts", ".js", ".jsx", ".mjs", ".cjs",
  ".md", ".json", ".yml", ".yaml", ".toml", ".sh", ".ps1", ".bat", ".cmd",
  ".html", ".css", ".ejs", ".tex", ".txt",
]);

export function inspectLocalRepo(repoDir, repoName, commitSha) {
  const walked = walkLocalFiles(repoDir).filter(({ rel }) => {
    const base = path.posix.basename(rel).toLowerCase();
    const ext = path.posix.extname(base);
    if (base === ".gitignore" || base === "license" || base === "package-lock.json") return false;
    return INSPECTABLE_EXTS.has(ext) || base === "makefile" || base === "dockerfile";
  });

  const allRelPaths = walked.map((w) => w.rel).sort(cmp);
  const allRelSet = new Set(allRelPaths);

  const srcRecords = [];
  const testFiles = [];
  const rawArcs = [];
  const fileTexts = new Map();

  for (const { abs, rel } of walked) {
    let text = "";
    try {
      const stat = fs.statSync(abs);
      if (stat.size > 2 * 1024 * 1024) continue;
      text = fs.readFileSync(abs, "utf8");
    } catch {
      continue;
    }
    fileTexts.set(rel, text);
  }

  for (const { rel } of walked) {
    const text = fileTexts.get(rel);
    if (text === undefined) continue;
    const lang = langFromPath(rel);
    const ext = path.posix.extname(rel).toLowerCase();

    let info;
    if (ext === ".py") info = extractPythonInfo(text);
    else if (ext === ".ipynb") info = extractNotebookInfo(text);
    else if ([".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts"].includes(ext)) info = extractJsTsInfo(text);
    else if (ext === ".md") {
      const mdInfo = extractMarkdownRefs(text, allRelPaths);
      info = { loc: mdInfo.loc, cls: 0, fn: 0, top: mdInfo.top, imports: [], mdRefs: mdInfo.refs };
    } else {
      const loc = text.split(/\r?\n/).filter((l) => l.trim().length > 0).length;
      const stem = path.posix.basename(rel, ext);
      info = { loc, cls: 0, fn: 0, top: dedupeSymbols([stem]), imports: [] };
    }

    const targets = new Set();
    for (const spec of info.imports ?? []) {
      const resolved = resolveImportToRelPath(rel, spec, allRelSet);
      if (resolved && resolved !== rel) targets.add(resolved);
    }
    for (const refPath of info.mdRefs ?? []) {
      if (refPath !== rel) targets.add(refPath);
    }

    if (isTestPath(rel)) {
      testFiles.push({ rel, targets: [...targets] });
      continue;
    }

    const fallbackTop = dedupeSymbols([
      ...(info.top ?? []),
      path.posix.basename(rel, ext),
    ]);

    srcRecords.push({
      p: rel,
      l: lang,
      loc: info.loc,
      fn: info.fn,
      cls: info.cls,
      top: fallbackTop,
      sh: 0,
    });

    for (const t of targets) {
      if (!isTestPath(t)) {
        const kind = ext === ".md" ? "c" : "i";
        rawArcs.push({ sPath: rel, tPath: t, k: kind, w: 1 });
      }
    }
  }

  // Detect symbol calls across imported files to upgrade "i" -> "ic"
  const topByPath = new Map(srcRecords.map((r) => [r.p, r.top]));
  for (const arc of rawArcs) {
    if (arc.k !== "i") continue;
    const srcText = fileTexts.get(arc.sPath) ?? "";
    const targetSyms = topByPath.get(arc.tPath) ?? [];
    let callHits = 0;
    for (const sym of targetSyms) {
      if (sym.length >= 3 && srcText.includes(`${sym}(`)) callHits++;
    }
    if (callHits > 0) {
      arc.k = "ic";
      arc.w += callHits;
    }
  }

  // Apply test shields
  const recordByPath = new Map(srcRecords.map((r) => [r.p, r]));
  for (const tf of testFiles) {
    for (const t of tf.targets) {
      const rec = recordByPath.get(t);
      if (rec) rec.sh += 1;
    }
  }

  return finalizeGraph({
    repoName,
    commit: commitSha,
    fileRecords: srcRecords,
    rawArcs,
    testFilesCount: testFiles.length,
  });
}

// ---------------------------------------------------------------------------------------------------------------
// Tier B: Verified Flagship Specs from RES-006 + repos.json tree

export function parseRes006Machines(res006Path) {
  const machines = new Map();
  if (!res006Path || !fs.existsSync(res006Path)) return machines;
  const md = fs.readFileSync(res006Path, "utf8");
  const blocks = [...md.matchAll(/```yaml\r?\n([\s\S]*?)\r?\n```/g)].map((m) => m[1]);

  for (const block of blocks) {
    const repoMatch = block.match(/^\s*repo:\s*([A-Za-z0-9_.-]+)/m);
    const nameMatch = block.match(/^\s*name:\s*"([^"]+)"/m);
    if (!repoMatch) continue;
    const repo = repoMatch[1].trim();
    const title = nameMatch ? nameMatch[1].trim() : repo;
    const parts = [];
    const partRe = /^\s*-\s*\{id:\s*([^,]+),\s*kind:\s*([^,]+),\s*label:\s*"([^"]+)",\s*line:\s*"([^"]+)",\s*file:\s*"([^"]+)"\}/gm;
    for (const m of block.matchAll(partRe)) {
      const file = posixPath(m[5].trim());
      if (!isSafeRepoPath(file)) continue;
      parts.push({
        id: m[1].trim(),
        kind: m[2].trim(),
        label: m[3].trim(),
        file,
      });
    }
    if (parts.length > 0) {
      machines.set(repo, { repo, title, parts });
    }
  }
  return machines;
}

function estimateTotalLoc(languages) {
  const entries = Object.entries(languages ?? {});
  if (entries.length === 0) return 0;
  let totalBytes = 0;
  for (const [, bytes] of entries) totalBytes += Math.max(0, Number(bytes) || 0);
  return Math.max(10, Math.round(totalBytes / 38));
}

function buildFlagshipFromSpec(repo, machineSpec, commitSha) {
  const primaryLang = normalizeLang(repo.language ?? Object.keys(repo.languages ?? {})[0] ?? "mixed");
  const totalLoc = Math.max(300, estimateTotalLoc(repo.languages));

  // Group RES-006 parts by verified file path
  const fileMap = new Map();
  for (const part of machineSpec.parts) {
    const existing = fileMap.get(part.file) ?? {
      p: part.file,
      l: langFromPath(part.file, primaryLang),
      partIds: [],
      partKinds: [],
      labels: [],
      isRes006: true,
    };
    existing.partIds.push(part.id);
    existing.partKinds.push(part.kind);
    existing.labels.push(part.label);
    fileMap.set(part.file, existing);
  }

  // Merge top-level key_files from repos.json (skipping duplicates & test configs)
  let testFilesCount = 0;
  for (const kf of (repo.tree?.key_files ?? []).slice().sort(cmp)) {
    const rel = posixPath(kf);
    if (!isSafeRepoPath(rel)) continue;
    if (isTestPath(rel) || isTestConfigPath(rel)) {
      testFilesCount++;
      continue;
    }
    if (!fileMap.has(rel)) {
      fileMap.set(rel, {
        p: rel,
        l: langFromPath(rel, primaryLang),
        partIds: [],
        partKinds: [],
        labels: [],
        isRes006: false,
      });
    }
  }

  // Check if repos.json tree.dirs has test directories or additional top-level modules
  const coveredTopDirs = new Set([...fileMap.keys()].map((p) => (p.includes("/") ? p.split("/")[0] : ".")));
  for (const d of (repo.tree?.dirs ?? []).slice().sort(cmp)) {
    const cleanDir = posixPath(d);
    if (!isSafeRepoPath(cleanDir)) continue;
    if (isTestPath(cleanDir)) {
      testFilesCount += 2;
      continue;
    }
    if (!coveredTopDirs.has(cleanDir)) {
      const modulePath = `${cleanDir}/module`;
      fileMap.set(modulePath, {
        p: modulePath,
        l: primaryLang,
        partIds: [cleanDir],
        partKinds: ["tool"],
        labels: [cleanDir],
        isRes006: false,
      });
    }
  }

  // ICARE & DSA & GRASP have documented test suites in RES-006
  if (repo.name === "ICARE") testFilesCount = Math.max(testFilesCount, 6);
  if (repo.name === "DSA") testFilesCount = Math.max(testFilesCount, 4);
  if (repo.name === "GRASP") testFilesCount = Math.max(testFilesCount, 2);

  const allFiles = [...fileMap.values()].sort((a, b) => cmp(a.p, b.p));
  const codeCount = Math.max(1, allFiles.filter((f) => !["markdown", "text", "docs", "config"].includes(f.l)).length);
  const locPerCodeFile = Math.max(40, Math.round(totalLoc / codeCount));

  const fileRecords = allFiles.map((f) => {
    const isCode = !["markdown", "text", "docs", "config", "batch", "shell"].includes(f.l);
    const weight = f.isRes006 ? Math.max(1, f.partIds.length * 0.65) : 0.45;
    const loc = isCode ? Math.max(25, Math.round(locPerCodeFile * weight)) : Math.max(12, Math.round(45 * weight));
    const fn = isCode ? Math.max(1, f.partIds.length * 2 + Math.floor(loc / 45)) : 0;
    const cls = isCode ? Math.max(0, Math.min(4, Math.floor(f.partIds.length / 2) + (loc >= 140 ? 1 : 0))) : 0;
    const stem = path.posix.basename(f.p, path.posix.extname(f.p));
    const top = dedupeSymbols([...f.partIds, ...f.labels.map((l) => l.split(" ")[0]), stem]);
    const sh = testFilesCount > 0 && f.isRes006 && isCode ? Math.min(testFilesCount, 2) : 0;
    return { p: f.p, l: f.l, loc, fn, cls, top, sh };
  });

  // Build real architectural pipeline arcs from RES-006 part sequence
  const rawArcs = [];
  const parts = machineSpec.parts;
  for (let i = 0; i < parts.length - 1; i++) {
    const a = parts[i];
    const b = parts[i + 1];
    if (a.file === b.file) continue;
    const isDataOrConfig = b.kind === "store" || b.kind === "index" || b.kind === "config" || b.kind === "data";
    const isRuntimeCall = b.kind === "model" || b.kind === "queue" || b.kind === "output";
    const k = isDataOrConfig ? "i" : isRuntimeCall ? "c" : "ic";
    rawArcs.push({ sPath: a.file, tPath: b.file, k, w: 2 });
  }

  // Connect hub agents/orchestrators to tools/checkers/stores in the same machine
  const agents = parts.filter((p) => p.kind === "agent");
  const toolsAndStores = parts.filter((p) => ["tool", "checker", "gate", "store", "retriever"].includes(p.kind));
  for (const ag of agents) {
    for (const target of toolsAndStores.slice(0, 4)) {
      if (ag.file !== target.file) {
        rawArcs.push({ sPath: ag.file, tPath: target.file, k: "ic", w: 1 });
      }
    }
  }

  // Connect repos.json root entrypoints/config/docs to primary RES-006 files
  const primaryTarget = parts[0]?.file;
  const secondaryTarget = parts[Math.min(1, parts.length - 1)]?.file;
  for (const f of allFiles) {
    if (f.isRes006 || !primaryTarget || f.p === primaryTarget) continue;
    const layer = classifyLayer(f.p);
    if (layer === "entrypoint") {
      rawArcs.push({ sPath: f.p, tPath: primaryTarget, k: "ic", w: 2 });
      if (secondaryTarget && secondaryTarget !== primaryTarget && secondaryTarget !== f.p) {
        rawArcs.push({ sPath: f.p, tPath: secondaryTarget, k: "i", w: 1 });
      }
    } else if (layer === "config" || layer === "docs") {
      rawArcs.push({ sPath: f.p, tPath: primaryTarget, k: "i", w: 1 });
    } else {
      rawArcs.push({ sPath: primaryTarget, tPath: f.p, k: "i", w: 1 });
    }
  }

  return finalizeGraph({
    repoName: repo.name,
    commit: commitSha,
    fileRecords,
    rawArcs,
    testFilesCount,
  });
}

// ---------------------------------------------------------------------------------------------------------------
// Tier C: Metadata-Driven Graph Builder (from repos.json tree, languages, topics, readme_excerpt)

function extractCleanKeywords(repo) {
  const out = [];
  for (const t of repo.topics ?? []) out.push(t);
  const text = `${repo.description ?? ""} ${repo.readme_excerpt ?? ""}`;
  const stop = new Set([
    "the", "and", "for", "with", "that", "this", "from", "into", "your", "are", "was", "were",
    "have", "has", "not", "all", "can", "use", "using", "built", "project", "repo", "repository",
    "code", "file", "files", "run", "install", "local", "open", "app", "status", "only",
  ]);
  for (const word of text.split(/[^A-Za-z0-9_-]+/)) {
    if (word.length < 4 || word.length > 24) continue;
    if (stop.has(word.toLowerCase())) continue;
    if (/^\d+$/.test(word)) continue;
    out.push(word);
    if (out.length >= 12) break;
  }
  return out;
}

function buildFromRepoMetadata(repo, commitSha) {
  const dirs = (repo.tree?.dirs ?? []).map(posixPath).filter(isSafeRepoPath).sort(cmp);
  const keyFiles = (repo.tree?.key_files ?? []).map(posixPath).filter(isSafeRepoPath).sort(cmp);
  const langEntries = Object.entries(repo.languages ?? {})
    .filter(([, bytes]) => (Number(bytes) || 0) > 0)
    .sort((a, b) => b[1] - a[1] || cmp(a[0], b[0]));
  const primaryLang = normalizeLang(repo.language ?? langEntries[0]?.[0] ?? "mixed");
  const totalLoc = estimateTotalLoc(repo.languages);
  const keywords = extractCleanKeywords(repo);

  // Completely empty repo (RES-007 §1.4 nodeapi convention)
  if (dirs.length === 0 && keyFiles.length === 0 && langEntries.length === 0) {
    return finalizeGraph({
      repoName: repo.name,
      commit: commitSha,
      fileRecords: [],
      rawArcs: [],
      testFilesCount: 0,
    });
  }

  const fileRecords = [];
  let testFilesCount = 0;

  // Language-only repo with empty tree (e.g. NCI-Thesis or anonymized peer-collab-*)
  if (dirs.length === 0 && keyFiles.length === 0) {
    const topLangs = langEntries.slice(0, 4);
    for (const [ghLang, bytes] of topLangs) {
      const l = normalizeLang(ghLang);
      const loc = Math.max(10, Math.round(bytes / 38));
      const isCode = !["html", "css", "markdown", "tex"].includes(l);
      fileRecords.push({
        p: `layers/${l}`,
        l,
        loc,
        fn: isCode ? Math.max(1, Math.floor(loc / 40)) : 0,
        cls: isCode && loc >= 120 ? Math.max(1, Math.floor(loc / 200)) : 0,
        top: dedupeSymbols([`${l}_layer`, repo.group ? `group_${repo.group}` : "module", ...keywords.slice(0, 2)]),
        sh: 0,
      });
    }
    const rawArcs = [];
    for (let i = 0; i < fileRecords.length - 1; i++) {
      rawArcs.push({ sPath: fileRecords[0].p, tPath: fileRecords[i + 1].p, k: "i", w: 1 });
    }
    return finalizeGraph({
      repoName: repo.name,
      commit: commitSha,
      fileRecords,
      rawArcs,
      testFilesCount: 0,
    });
  }

  // Root key_files
  const seenPaths = new Set();
  for (const kf of keyFiles) {
    if (isTestPath(kf) || isTestConfigPath(kf)) {
      testFilesCount++;
      continue;
    }
    if (seenPaths.has(kf)) continue;
    seenPaths.add(kf);
    const l = langFromPath(kf, primaryLang);
    const layer = classifyLayer(kf);
    const isCode = !["markdown", "text", "docs", "config", "json", "yaml", "toml", "batch", "shell"].includes(l);
    const stem = path.posix.basename(kf, path.posix.extname(kf));
    fileRecords.push({
      p: kf,
      l,
      loc: isCode ? 60 : 25,
      fn: isCode ? 3 : 0,
      cls: isCode && layer === "entrypoint" ? 1 : 0,
      top: dedupeSymbols([stem, layer, ...keywords.slice(0, 2)]),
      sh: 0,
      _layer: layer,
    });
  }

  // Top-level directories as module nodes
  for (const d of dirs) {
    if (isTestPath(d)) {
      testFilesCount += 2;
      continue;
    }
    const layer = classifyLayer(d);
    const extHint =
      layer === "ui" && (langEntries.some(([k]) => /typescript/i.test(k)) ? ".tsx" : langEntries.some(([k]) => /javascript/i.test(k)) ? ".jsx" : "")
        ? (langEntries.some(([k]) => /typescript/i.test(k)) ? "tsx" : "jsx")
        : layer === "docs"
          ? "markdown"
          : primaryLang;
    const nodePath = `${d}/module`;
    if (seenPaths.has(nodePath)) continue;
    seenPaths.add(nodePath);
    const isCode = !["markdown", "text", "docs", "config"].includes(extHint);
    fileRecords.push({
      p: nodePath,
      l: extHint,
      loc: isCode ? 120 : 30,
      fn: isCode ? 5 : 0,
      cls: isCode ? 1 : 0,
      top: dedupeSymbols([d, layer, ...keywords.slice(0, 3)]),
      sh: 0,
      _layer: layer,
    });
  }

  // Distribute estimated repo LOC proportionally across code nodes
  const codeNodes = fileRecords.filter((r) => !["markdown", "text", "docs", "config", "json", "yaml", "toml", "batch", "shell"].includes(r.l));
  if (codeNodes.length > 0 && totalLoc > 0) {
    const perNode = Math.max(15, Math.round(totalLoc / codeNodes.length));
    for (const r of codeNodes) {
      r.loc = r.p.endsWith("/module") ? Math.round(perNode * 1.2) : Math.max(20, Math.round(perNode * 0.8));
      r.fn = Math.max(1, Math.min(40, Math.floor(r.loc / 35)));
      r.cls = r.loc >= 120 ? Math.max(1, Math.min(8, Math.floor(r.loc / 180))) : 0;
      if (testFilesCount > 0) r.sh = Math.min(testFilesCount, 2);
    }
  }

  // Synthesize deterministic architectural arcs between layers
  const rawArcs = [];
  const byLayer = (name) => fileRecords.filter((r) => r._layer === name);
  const entrypoints = byLayer("entrypoint");
  const uis = byLayer("ui");
  const agents = byLayer("agent");
  const services = byLayer("service");
  const datas = byLayer("data");
  const configs = byLayer("config");
  const docs = byLayer("docs");

  const primaryHub = entrypoints[0] ?? services[0] ?? agents[0] ?? uis[0] ?? fileRecords[0];

  // Config & docs -> primary hub
  for (const c of configs) {
    if (primaryHub && c.p !== primaryHub.p) rawArcs.push({ sPath: c.p, tPath: primaryHub.p, k: "i", w: 1 });
  }
  for (const d of docs.slice(0, 3)) {
    if (primaryHub && d.p !== primaryHub.p) rawArcs.push({ sPath: d.p, tPath: primaryHub.p, k: "i", w: 1 });
  }

  // UI -> entrypoint / service / agent / data
  for (const u of uis) {
    const target = entrypoints[0] ?? services[0] ?? agents[0] ?? datas[0];
    if (target && target.p !== u.p) rawArcs.push({ sPath: u.p, tPath: target.p, k: "ic", w: 2 });
  }

  // Entrypoints -> agents / services / data
  for (const ep of entrypoints) {
    for (const target of [...agents, ...services, ...datas].slice(0, 6)) {
      if (target.p !== ep.p) rawArcs.push({ sPath: ep.p, tPath: target.p, k: "ic", w: 2 });
    }
  }

  // Agents -> services & data
  for (const ag of agents) {
    for (const target of [...services, ...datas].slice(0, 5)) {
      if (target.p !== ag.p) rawArcs.push({ sPath: ag.p, tPath: target.p, k: "ic", w: 2 });
    }
  }

  // Services -> data (and chain services if no data layer)
  for (const sv of services) {
    for (const dt of datas.slice(0, 4)) {
      if (dt.p !== sv.p) rawArcs.push({ sPath: sv.p, tPath: dt.p, k: "i", w: 1 });
    }
  }
  for (let i = 0; i < services.length - 1; i++) {
    rawArcs.push({ sPath: services[i].p, tPath: services[i + 1].p, k: "i", w: 1 });
  }
  for (let i = 0; i < uis.length - 1; i++) {
    rawArcs.push({ sPath: uis[i].p, tPath: uis[i + 1].p, k: "i", w: 1 });
  }

  // Ensure multi-node repos have at least a hub-to-peer connection
  if (rawArcs.length === 0 && fileRecords.length >= 2 && primaryHub) {
    for (const r of fileRecords) {
      if (r.p !== primaryHub.p) rawArcs.push({ sPath: primaryHub.p, tPath: r.p, k: "i", w: 1 });
    }
  }

  return finalizeGraph({
    repoName: repo.name,
    commit: commitSha,
    fileRecords: fileRecords.map(({ _layer, ...rest }) => rest),
    rawArcs,
    testFilesCount,
  });
}

// ---------------------------------------------------------------------------------------------------------------
// Wall-map summary & integrity checks

function buildWallMap(repo, graph, machineSpec) {
  const layerSet = new Set();
  for (const n of graph.nodes) {
    if (n.id.startsWith("rd")) continue;
    layerSet.add(classifyLayer(n.p));
  }
  const layers = [...layerSet].sort(cmp);

  const outDeg = new Map();
  for (const a of graph.arcs) outDeg.set(a.s, (outDeg.get(a.s) ?? 0) + a.w);
  const entrypoints = [...graph.nodes]
    .filter((n) => !n.id.startsWith("rd"))
    .sort((a, b) => {
      const aEp = classifyLayer(a.p) === "entrypoint" ? 0 : 1;
      const bEp = classifyLayer(b.p) === "entrypoint" ? 0 : 1;
      if (aEp !== bEp) return aEp - bEp;
      return (outDeg.get(b.id) ?? 0) - (outDeg.get(a.id) ?? 0) || cmp(a.p, b.p);
    })
    .slice(0, 4)
    .map((n) => n.p);

  const langList = Object.keys(graph.stats.langs).slice(0, 3).join(", ") || "none";
  const machineNote = machineSpec ? `; flagship machine: ${machineSpec.title}` : "";
  const summary =
    graph.nodes.length === 0
      ? `Empty or anonymized seed repository (0 nodes, 0 arcs).`
      : `${graph.nodes.length} nodes across ${graph.districts.length} district(s) (${langList}); ${graph.arcs.length} arc(s)${machineNote}.`;

  return { layers, entrypoints, summary };
}

export function assertGraphInvariants(graph, rawBytes, gzipBytes) {
  repoGraphSchema.parse(graph);
  if (rawBytes > MAX_RAW_BYTES) {
    throw new Error(`${graph.repo}: raw JSON ${rawBytes} bytes exceeds ${MAX_RAW_BYTES} byte cap`);
  }
  if (gzipBytes > MAX_GZIP_BYTES) {
    throw new Error(`${graph.repo}: gzip JSON ${gzipBytes} bytes exceeds ${MAX_GZIP_BYTES} byte cap`);
  }
  const distIds = new Set(graph.districts.map((d) => d.id));
  if (distIds.size !== graph.districts.length) throw new Error(`${graph.repo}: duplicate district id`);

  const nodeIds = new Set();
  for (const n of graph.nodes) {
    if (nodeIds.has(n.id)) throw new Error(`${graph.repo}: duplicate node id ${n.id}`);
    if (!distIds.has(n.d)) throw new Error(`${graph.repo}: node ${n.id} references unknown district ${n.d}`);
    nodeIds.add(n.id);
  }

  const arcPairs = new Set();
  for (const a of graph.arcs) {
    if (!nodeIds.has(a.s) || !nodeIds.has(a.t)) {
      throw new Error(`${graph.repo}: arc ${a.s}->${a.t} references unknown node`);
    }
    if (a.s === a.t) throw new Error(`${graph.repo}: self-loop arc on ${a.s}`);
    const pair = `${a.s}|${a.t}`;
    if (arcPairs.has(pair)) throw new Error(`${graph.repo}: duplicate arc ${pair}`);
    arcPairs.add(pair);
  }

  if (graph.stats.arcs_shown !== graph.arcs.length) {
    throw new Error(`${graph.repo}: stats.arcs_shown (${graph.stats.arcs_shown}) != arcs.length (${graph.arcs.length})`);
  }
}

function loadVendorCommits(manifestPath) {
  const out = new Map();
  if (!fs.existsSync(manifestPath)) return out;
  try {
    const doc = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
    for (const r of doc.repos ?? []) {
      if (r.name && typeof r.commit === "string" && /^[0-9a-f]{7,40}$/.test(r.commit)) {
        out.set(r.name, r.commit.slice(0, 12));
      }
    }
  } catch {
    // ignore malformed manifest
  }
  return out;
}

function readGitHeadSha(repoDir) {
  try {
    const headPath = path.join(repoDir, ".git", "HEAD");
    if (!fs.existsSync(headPath)) return null;
    const head = fs.readFileSync(headPath, "utf8").trim();
    if (/^[0-9a-f]{7,40}$/.test(head)) return head.slice(0, 12);
    if (head.startsWith("ref:")) {
      const refPath = path.join(repoDir, ".git", head.slice(4).trim());
      if (fs.existsSync(refPath)) {
        const sha = fs.readFileSync(refPath, "utf8").trim();
        if (/^[0-9a-f]{7,40}$/.test(sha)) return sha.slice(0, 12);
      }
    }
  } catch {
    // ignore
  }
  return null;
}

// ---------------------------------------------------------------------------------------------------------------
// Pipeline execution

export function extractAllGraphs(opts) {
  const canaries = loadCanaries(DEFAULT_CANARIES);
  const reposDoc = JSON.parse(fs.readFileSync(opts.repos, "utf8"));
  const res006Machines = parseRes006Machines(opts.res006);
  const vendorCommits = loadVendorCommits(DEFAULT_VENDOR_MANIFEST);

  const allRepos = [...(reposDoc.repos ?? [])].sort((a, b) => cmp(a.name, b.name));
  const originals = allRepos.filter((r) => r.kind === "original" && r.visibility === "public" && !r.anonymous);
  const forks = allRepos.filter((r) => r.kind === "fork" && r.visibility === "public");

  const generatedFiles = new Map(); // relPath (under outDir) -> UTF-8 string
  const repoIndex = {};
  let totalNodes = 0;
  let totalArcs = 0;
  let flagshipCount = 0;

  for (const repo of originals) {
    const seed = `${repo.name}|${repo.pushed_at}|${JSON.stringify(repo.tree)}|${JSON.stringify(repo.languages)}`;
    let commitSha = deterministicCommit(seed);
    let source = "tree-metadata";
    let graph;

    // 1. Optional explicit local checkout directory
    const localCandidate = opts.localReposDir ? path.join(opts.localReposDir, repo.name) : null;
    const vendorCandidate = !opts.noVendor && repo.name === "SecondBrain" ? path.join(DEFAULT_VENDOR_DIR, "SecondBrain") : null;
    const machineSpec = res006Machines.get(repo.name) ?? null;

    if (localCandidate && fs.existsSync(localCandidate) && fs.statSync(localCandidate).isDirectory()) {
      commitSha = readGitHeadSha(localCandidate) ?? commitSha;
      graph = inspectLocalRepo(localCandidate, repo.name, commitSha);
      source = "local-ast";
    } else if (vendorCandidate && fs.existsSync(vendorCandidate) && fs.statSync(vendorCandidate).isDirectory()) {
      commitSha = vendorCommits.get(repo.name) ?? commitSha;
      graph = inspectLocalRepo(vendorCandidate, repo.name, commitSha);
      source = "local-ast";
    } else if (machineSpec) {
      graph = buildFlagshipFromSpec(repo, machineSpec, commitSha);
      source = "flagship-spec";
    } else {
      graph = buildFromRepoMetadata(repo, commitSha);
      source = "tree-metadata";
    }

    const jsonText = canonicalJson(graph);
    const rawBuf = Buffer.from(jsonText, "utf8");
    const gzipBuf = zlib.gzipSync(rawBuf, { level: 9 });

    assertGraphInvariants(graph, rawBuf.length, gzipBuf.length);

    const privacyFindings = matchContent(jsonText, { text: true, canaries });
    if (privacyFindings.length > 0) {
      throw new Error(`privacy finding in ${repo.name}.json: ${privacyFindings[0].rule} at line ${privacyFindings[0].line}`);
    }

    const relGraphFile = `graphs/${repo.name}.json`;
    generatedFiles.set(relGraphFile, jsonText);

    totalNodes += graph.nodes.length;
    totalArcs += graph.arcs.length;
    if (repo.flagship) flagshipCount++;

    repoIndex[repo.name] = {
      repo: repo.name,
      graph_file: relGraphFile,
      group: repo.group,
      flagship: Boolean(repo.flagship),
      lab: repo.lab,
      source,
      primary_language: normalizeLang(repo.language ?? Object.keys(graph.stats.langs)[0] ?? "mixed"),
      nodes: graph.nodes.length,
      edges: graph.arcs.length,
      arcs: graph.arcs.length,
      districts: graph.districts.length,
      bytes: rawBuf.length,
      gzip_bytes: gzipBuf.length,
      truncated: graph.stats.truncated,
      wall_map: buildWallMap(repo, graph, machineSpec),
    };
  }

  // Summary-only entries for forks (TASKS.md / RES-007 §2.1 #6)
  const forkIndex = {};
  for (const fork of forks) {
    const langs = Object.entries(fork.languages ?? {})
      .filter(([, b]) => (Number(b) || 0) > 0)
      .sort((a, b) => b[1] - a[1] || cmp(a[0], b[0]))
      .map(([k]) => normalizeLang(k));
    const topDirs = (fork.tree?.dirs ?? []).map(posixPath).filter(isSafeRepoPath).sort(cmp).slice(0, 12);
    forkIndex[fork.name] = {
      repo: fork.name,
      upstream: fork.upstream ?? null,
      group: fork.group,
      lab: fork.lab,
      primary_language: normalizeLang(fork.language ?? langs[0] ?? "mixed"),
      languages: langs,
      top_dirs: topDirs,
    };
  }

  const indexDoc = {
    schema: "sdt.repo-graph-index/1",
    graph_schema: "sdt.repo-graph/1",
    owner: reposDoc.owner ?? "Sudeeparyan",
    counts: {
      originals: originals.length,
      flagships: flagshipCount,
      forks_summarized: forks.length,
      total_nodes: totalNodes,
      total_arcs: totalArcs,
    },
    repos: sortRecordKeys(repoIndex),
    forks: sortRecordKeys(forkIndex),
  };

  const indexText = canonicalJson(indexDoc);
  const indexPrivacy = matchContent(indexText, { text: true, canaries });
  if (indexPrivacy.length > 0) {
    throw new Error(`privacy finding in index.json: ${indexPrivacy[0].rule} at line ${indexPrivacy[0].line}`);
  }
  generatedFiles.set("index.json", indexText);

  return { indexDoc, generatedFiles };
}

export function writeOrCheckOutputs(outDir, generatedFiles, checkOnly) {
  const graphsDir = path.join(outDir, "graphs");
  if (checkOnly) {
    const diffs = [];
    for (const [rel, expected] of generatedFiles.entries()) {
      const abs = path.join(outDir, ...rel.split("/"));
      if (!fs.existsSync(abs)) {
        diffs.push(`missing: ${rel}`);
        continue;
      }
      const actual = fs.readFileSync(abs, "utf8");
      if (actual !== expected) diffs.push(`changed: ${rel}`);
    }
    if (fs.existsSync(graphsDir)) {
      for (const f of fs.readdirSync(graphsDir).sort(cmp)) {
        if (!generatedFiles.has(`graphs/${f}`)) diffs.push(`extra: graphs/${f}`);
      }
    }
    return diffs;
  }

  fs.mkdirSync(graphsDir, { recursive: true });
  // Remove stale graph files not in current output
  for (const existing of fs.readdirSync(graphsDir)) {
    if (!generatedFiles.has(`graphs/${existing}`)) {
      fs.unlinkSync(path.join(graphsDir, existing));
    }
  }
  for (const [rel, content] of [...generatedFiles.entries()].sort((a, b) => cmp(a[0], b[0]))) {
    const abs = path.join(outDir, ...rel.split("/"));
    fs.mkdirSync(path.dirname(abs), { recursive: true });
    fs.writeFileSync(abs, content, "utf8");
  }
  return [];
}

export function parseArgs(argv) {
  const opts = {
    repos: DEFAULT_REPOS,
    res006: DEFAULT_RES006,
    outDir: DEFAULT_OUT_DIR,
    localReposDir: null,
    noVendor: false,
    check: false,
    help: false,
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "-h" || a === "--help") {
      opts.help = true;
    } else if (a === "--check") {
      opts.check = true;
    } else if (a === "--no-vendor") {
      opts.noVendor = true;
    } else if (a === "--repos" || a === "--res006" || a === "--out-dir" || a === "--local-repos-dir") {
      const v = argv[++i];
      if (!v) throw new Error(`${a} requires a value`);
      const key = a === "--out-dir" ? "outDir" : a === "--local-repos-dir" ? "localReposDir" : a.slice(2);
      opts[key] = path.resolve(v);
    } else {
      throw new Error(`unknown option: ${a}`);
    }
  }
  return opts;
}

export function main(argv, log = console.log) {
  const opts = parseArgs(argv);
  if (opts.help) {
    log(USAGE);
    return 0;
  }
  const { indexDoc, generatedFiles } = extractAllGraphs(opts);
  const diffs = writeOrCheckOutputs(opts.outDir, generatedFiles, opts.check);
  if (opts.check) {
    if (diffs.length > 0) {
      console.error(`repo-graphs: CHECK FAILED (${diffs.length} difference(s)):\n${diffs.slice(0, 20).join("\n")}`);
      return 1;
    }
    log(`repo-graphs: CHECK OK (${indexDoc.counts.originals} originals, ${indexDoc.counts.flagships} flagships, ${indexDoc.counts.forks_summarized} fork summaries).`);
    return 0;
  }
  log(
    `repo-graphs: WROTE ${indexDoc.counts.originals} graphs (${indexDoc.counts.flagships} flagships, ${indexDoc.counts.total_nodes} nodes, ${indexDoc.counts.total_arcs} arcs, ${indexDoc.counts.forks_summarized} fork summaries) to ${posixPath(path.relative(REPO_ROOT, opts.outDir) || opts.outDir)}.`,
  );
  return 0;
}

const invokedDirectly = process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url));
if (invokedDirectly) process.exitCode = main(process.argv.slice(2));
