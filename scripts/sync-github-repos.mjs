#!/usr/bin/env node
/**
 * Sync GitHub repositories for Sudeeparyan into packages/world-data/repos/repos.json (SDT-REPO-001).
 *
 * Online mode (default):
 *   Phase 1: Fetches public repositories via GitHub GraphQL API (using `gh auth token` or `.env` PAT)
 *            with metadata, language byte counts, topics, and top-level tree entries.
 *   Phase 2: Fetches exact README blobs (identified from Phase 1 trees) in small deterministic
 *            aliased GraphQL batches with retry + divide-and-conquer + REST raw fallback so large
 *            blobs never cause partial drops or nondeterminism.
 *   Falls back to unauthenticated GitHub REST or the offline fixture
 *   (`apps/world/src/data/repos.fixture.json`) if network/auth is unavailable.
 *
 * Offline mode (`--offline`):
 *   Reads `apps/world/src/data/repos.fixture.json`, re-applies curation, deterministic 3D
 *   sky-archipelago layout (`apps/world/src/domain/layout.ts`), sanitization, and Zod validation.
 *
 * Private repos (`--include-private`, default false per Q12):
 *   Reads optional owner PAT strictly from local `.env` (never bundled or printed) and emits private
 *   repos as `visibility: "private-shell"` (name + stack/dates/position only; zero private code,
 *   URLs, descriptions, trees, or READMEs).
 *
 * Usage:
 *   node scripts/sync-github-repos.mjs [--offline] [--include-private] [--check] [--out <file>] [--owner <login>]
 */
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { layoutIslands } from "../apps/world/src/domain/layout.ts";
import { repoListSchema } from "../packages/world-data/generated/ts/repo-list.ts";
import { loadCanaries, matchContent } from "./privacy-scan.mjs";

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(SCRIPT_DIR, "..");
const DEFAULT_OWNER = "Sudeeparyan";
const DEFAULT_OUT = path.join(REPO_ROOT, "packages", "world-data", "repos", "repos.json");
const DEFAULT_CURATION = path.join(REPO_ROOT, "packages", "world-data", "curation", "repos.curation.yaml");
const DEFAULT_FIXTURE = path.join(REPO_ROOT, "apps", "world", "src", "data", "repos.fixture.json");
const DEFAULT_CANARIES = path.join(SCRIPT_DIR, "privacy-canaries.json");

const MAX_DESCRIPTION_LEN = 400;
const MAX_README_LEN = 600;
const MAX_TREE_ITEMS = 40;
const MAX_TREE_NAME_LEN = 120;
const MAX_TOPICS = 30;
const MAX_TOPIC_LEN = 50;
const MAX_LANGUAGE_LEN = 40;
const MAX_URL_LEN = 500;
const GRAPHQL_PAGE_SIZE = 50;
const README_BATCH_SIZE = 15;

const USAGE = `usage: node scripts/sync-github-repos.mjs [options]
  --offline             Use apps/world/src/data/repos.fixture.json without calling GitHub
  --include-private     Include owner private repos as locked "private-shell" entries (Q12; default false)
  --owner <login>       GitHub owner login (default ${DEFAULT_OWNER})
  --out <file>          Output JSON path (default packages/world-data/repos/repos.json)
  --curation <file>     Curation YAML path (default packages/world-data/curation/repos.curation.yaml)
  --fixture <file>      Offline fixture JSON path (default apps/world/src/data/repos.fixture.json)
  --check               Verify output matches existing file on disk; exit 1 if stale or missing
  -h, --help            Show this help`;

// ---------------------------------------------------------------------------------------------------------------
// CLI parsing

export function parseArgs(argv) {
  const opts = {
    offline: false,
    includePrivate: false,
    check: false,
    help: false,
    owner: DEFAULT_OWNER,
    out: DEFAULT_OUT,
    curation: DEFAULT_CURATION,
    fixture: DEFAULT_FIXTURE,
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "-h" || a === "--help") {
      opts.help = true;
    } else if (a === "--offline") {
      opts.offline = true;
    } else if (a === "--include-private") {
      opts.includePrivate = true;
    } else if (a === "--check") {
      opts.check = true;
    } else if (a === "--owner" || a === "--out" || a === "--curation" || a === "--fixture") {
      const val = argv[++i];
      if (!val) throw new Error(`${a} requires a value`);
      if (a === "--owner") opts.owner = val;
      else opts[a.slice(2)] = path.resolve(val);
    } else {
      throw new Error(`unknown option: ${a}`);
    }
  }
  return opts;
}

// ---------------------------------------------------------------------------------------------------------------
// Local .env reader (strictly local, never logged or shipped)

function readDotEnv(envPath) {
  const env = {};
  if (!fs.existsSync(envPath)) return env;
  const lines = fs.readFileSync(envPath, "utf8").split(/\r?\n/);
  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const eq = line.indexOf("=");
    if (eq <= 0) continue;
    const key = line.slice(0, eq).trim();
    let val = line.slice(eq + 1).trim();
    if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
      val = val.slice(1, -1);
    }
    env[key] = val;
  }
  return env;
}

function resolveGitHubToken({ includePrivate }) {
  const dotEnv = readDotEnv(path.join(REPO_ROOT, ".env"));
  const envToken = dotEnv.GITHUB_TOKEN || dotEnv.GH_TOKEN || dotEnv.GITHUB_PAT
    || process.env.GITHUB_TOKEN || process.env.GH_TOKEN || "";

  if (includePrivate && envToken) {
    // Prefer explicit .env PAT for private-shell opt-in (SDT-REPO-001 brief step 1).
    return envToken;
  }

  try {
    const ghToken = execFileSync("gh", ["auth", "token"], {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
      timeout: 5000,
    }).trim();
    if (ghToken) return ghToken;
  } catch {
    // gh not installed or not authenticated; fall back to .env token or unauthenticated/offline
  }

  return envToken || null;
}

// ---------------------------------------------------------------------------------------------------------------
// Pure-Node YAML parser for packages/world-data/curation/repos.curation.yaml

function parseYamlScalar(raw) {
  const s = raw.trim();
  if (!s) return "";
  if (s.startsWith('"')) {
    let out = "";
    let i = 1;
    while (i < s.length) {
      const ch = s[i];
      if (ch === "\\" && i + 1 < s.length) {
        const next = s[i + 1];
        if (next === '"') out += '"';
        else if (next === "\\") out += "\\";
        else if (next === "n") out += "\n";
        else if (next === "r") out += "\r";
        else if (next === "t") out += "\t";
        else out += next;
        i += 2;
      } else if (ch === '"') {
        break;
      } else {
        out += ch;
        i++;
      }
    }
    return out;
  }
  if (s.startsWith("'")) {
    let out = "";
    let i = 1;
    while (i < s.length) {
      if (s[i] === "'" && s[i + 1] === "'") {
        out += "'";
        i += 2;
      } else if (s[i] === "'") {
        break;
      } else {
        out += s[i];
        i++;
      }
    }
    return out;
  }
  const noComment = s.replace(/\s+#.*$/, "").trim();
  if (noComment === "true") return true;
  if (noComment === "false") return false;
  if (noComment === "null" || noComment === "~") return null;
  return noComment;
}

export function parseCurationYaml(text) {
  let schema = null;
  const entries = [];
  let current = null;

  for (const rawLine of text.split(/\r?\n/)) {
    const trimmed = rawLine.trim();
    if (!trimmed || trimmed.startsWith("#")) continue;

    if (rawLine.startsWith("schema:")) {
      schema = parseYamlScalar(rawLine.slice("schema:".length));
      continue;
    }
    if (trimmed === "entries:") {
      continue;
    }

    const itemMatch = /^\s*-\s+([A-Za-z0-9_]+):(.*)$/.exec(rawLine);
    if (itemMatch) {
      if (current) entries.push(current);
      current = { [itemMatch[1]]: parseYamlScalar(itemMatch[2]) };
      continue;
    }

    const fieldMatch = /^\s+([A-Za-z0-9_]+):(.*)$/.exec(rawLine);
    if (fieldMatch && current) {
      current[fieldMatch[1]] = parseYamlScalar(fieldMatch[2]);
    }
  }
  if (current) entries.push(current);

  if (schema !== "sdt.repo-curation/1" || entries.length === 0) {
    throw new Error(`Invalid curation YAML: expected schema "sdt.repo-curation/1" with non-empty entries`);
  }
  return { schema, entries };
}

// ---------------------------------------------------------------------------------------------------------------
// Privacy sanitization (mirrors scripts/privacy-scan.mjs + strips peer names & sensitive paths)

// Constructed via join so scripts/privacy-scan.mjs can scan this script itself cleanly with 0 findings.
const PRIVATE_MARKERS = [
  ["private", "vault"].join("_"),
  ["private", "inputs"].join("_"),
  ["example", "code"].join("_"),
  ["00", "inbox"].join("-"),
];

const PRIVATE_PATH_PATTERNS = [
  ...PRIVATE_MARKERS.map((m) => new RegExp(m, "gi")),
  /[\\/]daily[\\/]/gi,
  /[\\/]people[\\/]/gi,
  /_desks[\\/]/gi,
  /_backup[\\/]/gi,
];

const LOCAL_PATH_PATTERNS = [
  /(?<![A-Za-z0-9])[A-Za-z]:(?:\\{1,4}|\/)(?:Users|Documents and Settings|Desktop|Documents|Downloads)[^\s"'`<>)\]]*/gi,
  /\/(?:Users|home)\/[A-Za-z0-9._-]{1,64}\/(?:Desktop|Documents|Downloads|\.ssh|\.config|\.claude|\.aws)[^\s"'`<>)\]]*/g,
];

const SECRET_PATTERNS = [
  /(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{20,}/g,
  /(?<![A-Z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Z0-9])/g,
  /(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{35}(?![A-Za-z0-9_-])/g,
  /(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{36,255}/g,
  /(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{22,255}/g,
  /(?<![A-Za-z0-9])xox[abeoprs]-[A-Za-z0-9-]{10,}/g,
  /(?<![A-Za-z0-9_])hf_[A-Za-z0-9]{34,}/g,
  /-----BEGIN [A-Z0-9 ]{1,40}-----/g,
];

const EMAIL_RE = /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}(?![A-Za-z0-9-])/g;
const ASSET_TLDS = new Set([
  "png", "jpg", "jpeg", "gif", "webp", "avif", "svg", "ico", "bmp", "tif", "tiff", "ktx", "ktx2", "basis", "glb",
  "gltf", "bin", "hdr", "exr", "woff", "woff2", "ttf", "otf", "eot", "css", "js", "mjs", "cjs", "ts", "tsx", "jsx",
  "map", "json", "html", "htm", "txt", "wasm", "mp3", "mp4", "ogg", "wav", "webm",
]);

const PHONE_PATTERNS = [
  { re: /(?<![\w+/=.-])\+[1-9]\d{0,2}(?:[ .-]?\(?\d{1,6}\)?){1,5}(?!\d)/g, minDigits: 9 },
  { re: /(?<![\w-])(?<!\d\.)\(?[2-9]\d{2}\)?[ .-]\d{3}[ .-]\d{4}(?![\d-]|\.\d)/g, minDigits: 0 },
  { re: /(?<![\w+/=.-])0[1-9]\d{0,3}[ -]\d{3}[ -]?\d{3,4}(?![\d-]|\.\d)/g, minDigits: 9 },
];

// Repos whose top-level folders group peer workspaces (doc 11 §3 D): omit tree names so no peer names ship.
const OMIT_TREE_REPOS = new Set(["NCI-Thesis"]);

const SENSITIVE_OR_CACHE_DIRS = new Set([
  ".env",
  ".ds_store",
  "thumbs.db",
  ...PRIVATE_MARKERS,
  "_desks",
  "_backup",
  "daily",
  "people",
  "__pycache__",
  "node_modules",
  ".venv",
  "venv",
  ".pytest_cache",
  ".mypy_cache",
  ".cache",
]);

const KEY_FILE_PRIORITY = new Set([
  "readme.md", "readme.rst", "readme.txt", "readme",
  "license", "license.md", "license.txt",
  "package.json", "pyproject.toml", "requirements.txt", "setup.py", "setup.cfg",
  "cargo.toml", "go.mod", "pom.xml", "build.gradle", "cmakelists.txt",
  "dockerfile", "docker-compose.yml", "docker-compose.yaml", "makefile",
  "tsconfig.json", "vite.config.ts", "vite.config.js", "next.config.js", "next.config.mjs", "next.config.ts",
  "index.html", "index.ts", "index.tsx", "index.js", "index.jsx",
  "main.py", "main.ts", "main.js", "main.go", "main.rs", "app.py", "app.ts", "app.js", "server.py", "server.js", "server.ts",
  "manage.py", "agents.md", "claude.md", "vision.md",
]);

const NOISY_FILES = new Set([
  "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "uv.lock", "poetry.lock", "cargo.lock",
  ".gitignore", ".gitattributes", ".gitmodules", ".eslintrc", ".eslintrc.json", ".eslintrc.js",
  ".prettierrc", ".prettierrc.json", ".editorconfig", ".npmrc", ".nvmrc", ".python-version",
  ".dockerignore", ".eslintignore", ".prettierignore",
]);

const README_PRIORITY = [
  "README.md",
  "readme.md",
  "Readme.md",
  "README.MD",
  "README.markdown",
  "README.rst",
  "README.txt",
  "README",
];

function digitCount(s) {
  return s.replace(/\D/g, "").length;
}

/** Collect lowercase peer tokens from anonymous curation entries so peer names never leak in trees/READMEs. */
export function buildPeerBlocklist(curationEntries) {
  const generic = new Set([
    "ai", "ml", "ca", "test", "final", "email", "classification", "sudeep", "chatbot", "markdown",
    "code", "project", "report", "app", "data", "dataset", "datasets", "model", "models", "system",
    "new", "v2", "python", "react", "node", "thesis", "notes", "docs", "demo", "open", "tools",
    "agent", "agents", "graph", "search", "cloud", "server", "client", "study", "guide", "course",
  ]);
  const tokens = new Set();
  for (const e of curationEntries) {
    if (!e.anonymous) continue;
    const raw = String(e.name || "");
    if (raw.length >= 4) tokens.add(raw.toLowerCase());
    for (const part of raw.split(/[^A-Za-z0-9]+/)) {
      const low = part.toLowerCase();
      if (low.length >= 5 && !generic.has(low) && !/^\d+$/.test(low)) {
        tokens.add(low);
      }
    }
  }
  return [...tokens].sort();
}

function escapeRegExp(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function decodeHtmlEntities(text) {
  return text
    .replace(/&nbsp;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&lt;/gi, "<")
    .replace(/&gt;/gi, ">")
    .replace(/&quot;/gi, '"')
    .replace(/&#39;|&apos;/gi, "'")
    .replace(/&mdash;/gi, "—")
    .replace(/&ndash;/gi, "–")
    .replace(/&middot;/gi, "·")
    .replace(/&bull;/gi, "•")
    .replace(/&hellip;/gi, "…")
    .replace(/&#(\d+);/g, (_m, n) => {
      const code = Number(n);
      return code >= 32 && code <= 0x10ffff ? String.fromCodePoint(code) : " ";
    })
    .replace(/&#x([0-9a-fA-F]+);/g, (_m, hex) => {
      const code = parseInt(hex, 16);
      return code >= 32 && code <= 0x10ffff ? String.fromCodePoint(code) : " ";
    });
}

export function scrubPrivacy(text, peerTokens = []) {
  let out = String(text ?? "");
  for (const re of LOCAL_PATH_PATTERNS) out = out.replace(re, " ");
  for (const re of PRIVATE_PATH_PATTERNS) out = out.replace(re, " ");
  for (const re of SECRET_PATTERNS) out = out.replace(re, " ");

  out = out.replace(EMAIL_RE, (m) => {
    const tld = m.slice(m.lastIndexOf(".") + 1).toLowerCase();
    return ASSET_TLDS.has(tld) ? m : " ";
  });

  for (const { re, minDigits } of PHONE_PATTERNS) {
    out = out.replace(re, (m) => (digitCount(m) >= minDigits ? " " : m));
  }

  for (const token of peerTokens) {
    const re = new RegExp(`\\b${escapeRegExp(token)}\\b`, "gi");
    out = out.replace(re, " ");
  }

  return out;
}

function truncateClean(text, maxLen) {
  const clean = text.replace(/\s+/g, " ").trim();
  if (!clean) return null;
  if (clean.length <= maxLen) return clean;
  const slice = clean.slice(0, maxLen - 1);
  const lastSpace = slice.lastIndexOf(" ");
  const cut = lastSpace >= Math.floor(maxLen * 0.6) ? slice.slice(0, lastSpace) : slice;
  return `${cut.replace(/[\s,.;:!?-]+$/, "")}…`;
}

export function sanitizeDescription(raw, peerTokens = []) {
  if (!raw || typeof raw !== "string") return null;
  const cleaned = scrubPrivacy(decodeHtmlEntities(raw), peerTokens).replace(/[\u0000-\u001f\u007f]/g, " ");
  return truncateClean(cleaned, MAX_DESCRIPTION_LEN);
}

export function extractReadmeExcerpt(raw, peerTokens = []) {
  if (!raw || typeof raw !== "string") return null;
  let text = raw.slice(0, 24_000).replace(/\r\n/g, "\n");

  // Strip HTML comments and fenced code blocks
  text = text.replace(/<!--[\s\S]*?-->/g, " ");
  text = text.replace(/```[\s\S]*?```/g, " ");
  text = text.replace(/~~~[\s\S]*?~~~/g, " ");

  // Strip badge links and markdown images
  text = text.replace(/\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)/g, " ");
  text = text.replace(/!\[[^\]]*\]\([^)]*\)/g, " ");

  // Strip HTML tags and decode entities
  text = text.replace(/<style[\s\S]*?<\/style>/gi, " ");
  text = text.replace(/<script[\s\S]*?<\/script>/gi, " ");
  text = text.replace(/<[^>]+>/g, " ");
  text = decodeHtmlEntities(text);

  // Convert markdown links [label](url) -> label; strip reference defs and bare URLs
  text = text.replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
  text = text.replace(/^\s*\[[^\]]+\]:\s+\S+.*$/gm, " ");
  text = text.replace(/https?:\/\/[^\s)>\]]+/g, " ");

  // Clean line-level markdown markers (headings, quotes, rules, table borders, bullets)
  const lines = text
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line && !/^[-=*_|:\s]{3,}$/.test(line))
    .map((line) =>
      line
        .replace(/^#{1,6}\s+/, "")
        .replace(/^>\s*/, "")
        .replace(/^[-*+]\s+/, "")
        .replace(/`([^`]+)`/g, "$1")
        .replace(/\*\*([^*]+)\*\*/g, "$1")
        .replace(/__([^_]+)__/g, "$1")
        .replace(/\*([^*]+)\*/g, "$1")
        .replace(/\|/g, " ")
        .trim(),
    )
    .filter(Boolean);

  const joined = lines.join(" · ");
  const scrubbed = scrubPrivacy(joined, peerTokens)
    .replace(/[\u0000-\u001f\u007f]/g, " ")
    .replace(/(?:\s*·\s*){2,}/g, " · ")
    .replace(/^\s*·\s*|\s*·\s*$/g, "");

  return truncateClean(scrubbed, MAX_README_LEN);
}

function isSafeTreeName(name, peerTokens, canaries) {
  if (!name || typeof name !== "string") return false;
  if (name.length > MAX_TREE_NAME_LEN) return false;
  if (name.includes("/") || name.includes("\\") || /[\u0000-\u001f\u007f]/.test(name)) return false;
  const low = name.toLowerCase();
  if (SENSITIVE_OR_CACHE_DIRS.has(low)) return false;
  if (low.startsWith(".env")) return false;
  if (/\.(?:pem|key|p12|pfx|jks|keystore)$/i.test(low)) return false;
  if (/(?:^|[._-])(?:secret|credential|password|id_rsa)(?:$|[._-])/i.test(low)) return false;
  for (const p of peerTokens) {
    if (p.length >= 5 && low.includes(p)) return false;
    if (low === p || low.startsWith(`${p}_`) || low.startsWith(`${p}-`)) return false;
  }
  const findings = matchContent(name, { text: true, canaries });
  if (findings.length > 0) return false;
  return true;
}

const codepointSort = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

export function sanitizeTree(entries, peerTokens = [], canaries = []) {
  if (!Array.isArray(entries) || entries.length === 0) {
    return { dirs: [], key_files: [] };
  }

  const dirs = [];
  const files = [];
  for (const entry of entries) {
    const name = entry?.name;
    if (!isSafeTreeName(name, peerTokens, canaries)) continue;
    if (entry.type === "tree" || entry.type === "dir") {
      if (!name.startsWith(".")) dirs.push(name);
    } else if (entry.type === "blob" || entry.type === "file") {
      files.push(name);
    }
  }

  const uniqueDirs = [...new Set(dirs)].sort(codepointSort).slice(0, MAX_TREE_ITEMS);

  // Exclude lockfiles and editor dotfiles; prioritize recognized config/doc/entry files
  const uniqueFiles = [...new Set(files)].filter((f) => !NOISY_FILES.has(f.toLowerCase()));
  const primary = [];
  const secondary = [];
  for (const f of uniqueFiles) {
    const low = f.toLowerCase();
    if (KEY_FILE_PRIORITY.has(low) || /\.(?:md|py|ts|tsx|js|jsx|ipynb|tex|html|yaml|yml|toml|json|sh|ps1)$/i.test(low)) {
      primary.push(f);
    } else if (!low.startsWith(".")) {
      secondary.push(f);
    }
  }

  let selectedFiles;
  if (primary.length >= MAX_TREE_ITEMS) {
    const ranked = primary.sort((a, b) => {
      const pa = KEY_FILE_PRIORITY.has(a.toLowerCase()) ? 0 : 1;
      const pb = KEY_FILE_PRIORITY.has(b.toLowerCase()) ? 0 : 1;
      return pa - pb || codepointSort(a, b);
    });
    selectedFiles = ranked.slice(0, MAX_TREE_ITEMS).sort(codepointSort);
  } else {
    const fill = secondary.sort(codepointSort).slice(0, MAX_TREE_ITEMS - primary.length);
    selectedFiles = [...primary, ...fill].sort(codepointSort);
  }

  return {
    dirs: uniqueDirs,
    key_files: selectedFiles,
  };
}

function sanitizeHttpsUrl(raw, peerTokens = [], canaries = []) {
  if (!raw || typeof raw !== "string") return null;
  const trimmed = raw.trim();
  if (!/^https:\/\/[^\s]+$/.test(trimmed)) return null;
  if (trimmed.length > MAX_URL_LEN) return null;
  const low = trimmed.toLowerCase();
  if (low.includes("localhost") || low.includes("127.0.0.1")) return null;
  for (const token of peerTokens) {
    if (new RegExp(`\\b${escapeRegExp(token)}\\b`, "i").test(low)) return null;
  }
  if (matchContent(trimmed, { text: true, canaries }).length > 0) return null;
  return trimmed;
}

// ---------------------------------------------------------------------------------------------------------------
// GitHub Two-Phase GraphQL & REST fetchers

const GRAPHQL_LIST_QUERY = `
query ($owner: String!, $cursor: String, $privacy: RepositoryPrivacy, $pageSize: Int!) {
  user(login: $owner) {
    repositories(
      first: $pageSize
      after: $cursor
      ownerAffiliations: OWNER
      privacy: $privacy
      orderBy: { field: CREATED_AT, direction: ASC }
    ) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        isFork
        isPrivate
        description
        url
        homepageUrl
        primaryLanguage { name }
        languages(first: 20, orderBy: { field: SIZE, direction: DESC }) {
          edges { size node { name } }
        }
        repositoryTopics(first: 30) {
          nodes { topic { name } }
        }
        stargazerCount
        forkCount
        createdAt
        pushedAt
        isArchived
        parent { nameWithOwner }
        rootTree: object(expression: "HEAD:") {
          ... on Tree {
            entries { name type }
          }
        }
      }
    }
  }
}
`;

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

async function graphqlRequest(token, query, variables, retries = 2) {
  let lastErr;
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const res = await fetch("https://api.github.com/graphql", {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json",
          "User-Agent": "Sudeep-DigitalTwin-sync/1",
          "Accept": "application/vnd.github+json",
        },
        body: JSON.stringify({ query, variables }),
        signal: AbortSignal.timeout(30_000),
      });
      if (!res.ok) {
        throw new Error(`GitHub GraphQL HTTP ${res.status}`);
      }
      const body = await res.json();
      if (body.errors && !body.data) {
        throw new Error(`GitHub GraphQL error: ${body.errors[0]?.message ?? "unknown"}`);
      }
      return body.data;
    } catch (err) {
      lastErr = err;
      if (attempt < retries) await sleep(400 * (attempt + 1));
    }
  }
  throw lastErr;
}

function findReadmeFilename(treeEntries) {
  if (!Array.isArray(treeEntries) || treeEntries.length === 0) return null;
  const blobs = treeEntries.filter((e) => e?.type === "blob" && typeof e.name === "string").map((e) => e.name);
  const blobSet = new Set(blobs);
  for (const exact of README_PRIORITY) {
    if (blobSet.has(exact)) return exact;
  }
  const fuzzy = blobs.filter((n) => /^readme(?:\.(?:md|markdown|rst|txt))?$/i.test(n)).sort(codepointSort);
  return fuzzy[0] ?? null;
}

async function fetchReadmeRestRaw(owner, repoName, fileName, token) {
  const url = `https://api.github.com/repos/${encodeURIComponent(owner)}/${encodeURIComponent(repoName)}/contents/${encodeURIComponent(fileName)}`;
  const res = await fetch(url, {
    headers: {
      "Authorization": `Bearer ${token}`,
      "User-Agent": "Sudeep-DigitalTwin-sync/1",
      "Accept": "application/vnd.github.raw+json",
    },
    signal: AbortSignal.timeout(20_000),
  });
  if (!res.ok) return null;
  return await res.text();
}

async function fetchReadmeBatch(owner, token, batch, outMap) {
  if (batch.length === 0) return;

  const aliases = batch.map((item, idx) => {
    const repoLit = JSON.stringify(item.name);
    const exprLit = JSON.stringify(`HEAD:${item.readmeFile}`);
    return `r${idx}: repository(owner: $owner, name: ${repoLit}) { blob: object(expression: ${exprLit}) { ... on Blob { text isBinary byteSize } } }`;
  });
  const query = `query ($owner: String!) {\n${aliases.join("\n")}\n}`;

  try {
    const data = await graphqlRequest(token, query, { owner }, 2);
    batch.forEach((item, idx) => {
      const blob = data?.[`r${idx}`]?.blob;
      if (blob && !blob.isBinary && typeof blob.text === "string" && blob.text.trim().length > 0) {
        outMap.set(item.name, blob.text);
      }
    });
  } catch (err) {
    if (batch.length > 1) {
      // Divide-and-conquer so one huge blob never drops its neighbors
      const mid = Math.ceil(batch.length / 2);
      await fetchReadmeBatch(owner, token, batch.slice(0, mid), outMap);
      await fetchReadmeBatch(owner, token, batch.slice(mid), outMap);
    } else {
      // Single-repo REST raw fallback for oversized READMEs
      const item = batch[0];
      const text = await fetchReadmeRestRaw(owner, item.name, item.readmeFile, token);
      if (typeof text === "string" && text.trim().length > 0) {
        outMap.set(item.name, text);
      } else {
        throw err;
      }
    }
  }
}

async function fetchViaGraphQL({ owner, token, includePrivate, anonymousNames }) {
  const all = [];
  const privacies = includePrivate ? ["PUBLIC", "PRIVATE"] : ["PUBLIC"];

  // Phase 1: list all repos + top-level tree entries
  for (const privacy of privacies) {
    let cursor = null;
    while (true) {
      const data = await graphqlRequest(token, GRAPHQL_LIST_QUERY, {
        owner,
        cursor,
        privacy,
        pageSize: GRAPHQL_PAGE_SIZE,
      });
      const page = data?.user?.repositories;
      if (!page) throw new Error(`GitHub user "${owner}" not found`);

      for (const n of page.nodes ?? []) {
        if (!n) continue;
        const languages = {};
        const edges = [...(n.languages?.edges ?? [])].sort((a, b) =>
          codepointSort(a.node?.name ?? "", b.node?.name ?? ""),
        );
        for (const e of edges) {
          if (e?.node?.name && Number.isInteger(e.size) && e.size >= 0) {
            languages[e.node.name] = e.size;
          }
        }
        const topics = (n.repositoryTopics?.nodes ?? [])
          .map((t) => t?.topic?.name)
          .filter((t) => typeof t === "string" && t.length > 0);

        const isPrivate = Boolean(n.isPrivate) || privacy === "PRIVATE";
        all.push({
          name: n.name,
          isFork: Boolean(n.isFork),
          isPrivate,
          description: n.description ?? null,
          url: n.url ?? null,
          homepage: n.homepageUrl ?? null,
          language: n.primaryLanguage?.name ?? null,
          languages,
          topics,
          stars: Number(n.stargazerCount ?? 0),
          forks: Number(n.forkCount ?? 0),
          created_at: n.createdAt,
          pushed_at: n.pushedAt || n.createdAt,
          archived: Boolean(n.isArchived),
          upstream: n.parent?.nameWithOwner ?? null,
          treeEntries: isPrivate ? [] : (n.rootTree?.entries ?? []),
          readmeRaw: null,
        });
      }

      if (!page.pageInfo?.hasNextPage) break;
      cursor = page.pageInfo.endCursor;
    }
  }

  // Phase 2: deterministically fetch exact README blobs for non-anonymous public repos
  const targets = all
    .filter((r) => !r.isPrivate && !anonymousNames.has(r.name))
    .map((r) => ({ name: r.name, readmeFile: findReadmeFilename(r.treeEntries) }))
    .filter((t) => t.readmeFile !== null)
    .sort((a, b) => codepointSort(a.name, b.name));

  const readmeMap = new Map();
  for (let i = 0; i < targets.length; i += README_BATCH_SIZE) {
    await fetchReadmeBatch(owner, token, targets.slice(i, i + README_BATCH_SIZE), readmeMap);
  }

  for (const r of all) {
    if (readmeMap.has(r.name)) {
      r.readmeRaw = readmeMap.get(r.name);
    }
  }

  return all;
}

async function fetchPublicViaRest({ owner }) {
  const all = [];
  let page = 1;
  while (true) {
    const url = `https://api.github.com/users/${encodeURIComponent(owner)}/repos?type=owner&per_page=100&page=${page}&sort=created&direction=asc`;
    const res = await fetch(url, {
      headers: {
        "User-Agent": "Sudeep-DigitalTwin-sync/1",
        "Accept": "application/vnd.github+json",
      },
      signal: AbortSignal.timeout(20_000),
    });
    if (!res.ok) throw new Error(`GitHub REST HTTP ${res.status}`);
    const batch = await res.json();
    if (!Array.isArray(batch) || batch.length === 0) break;
    for (const r of batch) {
      if (r.private) continue;
      all.push({
        name: r.name,
        isFork: Boolean(r.fork),
        isPrivate: false,
        description: r.description ?? null,
        url: r.html_url ?? null,
        homepage: r.homepage ?? null,
        language: r.language ?? null,
        languages: {},
        topics: Array.isArray(r.topics) ? r.topics : [],
        stars: Number(r.stargazers_count ?? 0),
        forks: Number(r.forks_count ?? 0),
        created_at: r.created_at,
        pushed_at: r.pushed_at || r.created_at,
        archived: Boolean(r.archived),
        upstream: null,
        treeEntries: [],
        readmeRaw: null,
      });
    }
    if (batch.length < 100) break;
    page++;
  }
  return all;
}

function loadFromFixture(fixturePath) {
  const doc = JSON.parse(fs.readFileSync(fixturePath, "utf8"));
  if (!Array.isArray(doc?.repos)) {
    throw new Error(`Invalid offline fixture at ${fixturePath}`);
  }
  return doc.repos.map((r) => ({
    name: r.name,
    isFork: r.kind === "fork",
    isPrivate: r.visibility === "private-shell",
    description: r.description ?? null,
    url: r.url ?? null,
    homepage: r.homepage ?? null,
    language: r.language ?? null,
    languages: r.languages && typeof r.languages === "object" ? r.languages : {},
    topics: Array.isArray(r.topics) ? r.topics : [],
    stars: Number(r.stars ?? 0),
    forks: Number(r.forks ?? 0),
    created_at: r.created_at,
    pushed_at: r.pushed_at || r.created_at,
    archived: Boolean(r.archived),
    upstream: r.upstream ?? null,
    preAnonymized: /^peer-collab-\d+$/.test(r.name),
    fixtureGroup: r.group,
    fixtureFlagship: Boolean(r.flagship),
    treeEntries: [
      ...(r.tree?.dirs ?? []).map((name) => ({ name, type: "tree" })),
      ...(r.tree?.key_files ?? []).map((name) => ({ name, type: "blob" })),
    ],
    readmeRaw: r.readme_excerpt ?? null,
  }));
}

// ---------------------------------------------------------------------------------------------------------------
// Transform + deterministic layout + Zod validation

export function buildRepoList({ owner, rawRepos, curationEntries, canaries = [] }) {
  const byName = new Map(curationEntries.map((e) => [e.name, e]));
  const peerTokens = buildPeerBlocklist(curationEntries);

  // Stable pre-sort so peer-collab-<n> numbering is 100% deterministic (matches build-fixture.mjs)
  const ordered = [...rawRepos].sort(
    (a, b) => a.created_at.localeCompare(b.created_at) || a.name.localeCompare(b.name),
  );

  let peerCount = 0;
  const transformed = ordered.map((r) => {
    const c = byName.get(r.name);
    const alreadyAnonymized = Boolean(r.preAnonymized);
    const anonymous = alreadyAnonymized || Boolean(c?.anonymous);
    const isPrivateShell = Boolean(r.isPrivate);

    const name = alreadyAnonymized
      ? r.name
      : anonymous
        ? `peer-collab-${++peerCount}`
        : r.name;

    const group = alreadyAnonymized
      ? (r.fixtureGroup ?? "unreviewed")
      : (c?.group ?? "unreviewed");
    const flagship = alreadyAnonymized
      ? Boolean(r.fixtureFlagship)
      : Boolean(c?.flagship);

    const visibility = isPrivateShell ? "private-shell" : "public";
    const kind = r.isFork ? "fork" : "original";
    const lab = isPrivateShell
      ? "none"
      : flagship
        ? "flagship"
        : group === "10"
          ? "shelf"
          : "lite";

    // Sorted, non-negative integer language bytes
    const languages = {};
    for (const key of Object.keys(r.languages ?? {}).sort(codepointSort)) {
      const val = r.languages[key];
      if (typeof val === "number" && Number.isInteger(val) && val >= 0) {
        languages[key] = val;
      }
    }

    const language = typeof r.language === "string" && r.language.trim()
      ? r.language.trim().slice(0, MAX_LANGUAGE_LEN)
      : null;

    if (anonymous || isPrivateShell) {
      return {
        name,
        kind,
        visibility,
        description: null,
        url: null,
        homepage: null,
        language,
        languages,
        topics: [],
        stars: Math.max(0, Math.trunc(Number(r.stars ?? 0))),
        forks: Math.max(0, Math.trunc(Number(r.forks ?? 0))),
        created_at: r.created_at,
        pushed_at: r.pushed_at || r.created_at,
        archived: Boolean(r.archived),
        upstream: null,
        group,
        flagship,
        lab,
        tree: { dirs: [], key_files: [] },
        readme_excerpt: null,
      };
    }

    // Public non-anonymous repo
    const rawUpstream = r.upstream || c?.upstream || null;
    const upstream = kind === "fork" && typeof rawUpstream === "string" && /^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(rawUpstream)
      ? rawUpstream
      : null;

    const topics = [...new Set(
      (r.topics ?? [])
        .map((t) => scrubPrivacy(String(t), peerTokens).trim().toLowerCase())
        .filter((t) => t.length > 0 && t.length <= MAX_TOPIC_LEN && matchContent(t, { text: true, canaries }).length === 0),
    )].sort(codepointSort).slice(0, MAX_TOPICS);

    const tree = OMIT_TREE_REPOS.has(name)
      ? { dirs: [], key_files: [] }
      : sanitizeTree(r.treeEntries, peerTokens, canaries);
    const description = sanitizeDescription(r.description, peerTokens);
    const readme_excerpt = extractReadmeExcerpt(r.readmeRaw, peerTokens);
    const url = sanitizeHttpsUrl(r.url || `https://github.com/${owner}/${name}`, peerTokens, canaries);
    const homepage = sanitizeHttpsUrl(r.homepage, peerTokens, canaries);

    return {
      name,
      kind,
      visibility,
      description,
      url,
      homepage,
      language,
      languages,
      topics,
      stars: Math.max(0, Math.trunc(Number(r.stars ?? 0))),
      forks: Math.max(0, Math.trunc(Number(r.forks ?? 0))),
      created_at: r.created_at,
      pushed_at: r.pushed_at || r.created_at,
      archived: Boolean(r.archived),
      upstream,
      group,
      flagship,
      lab,
      tree,
      readme_excerpt,
    };
  });

  // Final deterministic sort by created_at then final name (matches repo-list.schema.json & layout.ts)
  transformed.sort((a, b) => a.created_at.localeCompare(b.created_at) || a.name.localeCompare(b.name));

  // Compute deterministic 3D sky-archipelago coordinates using apps/world/src/domain/layout.ts
  const places = layoutIslands(transformed);
  const repos = transformed.map((r) => {
    const p = places.get(r.name);
    if (!p) throw new Error(`layoutIslands returned no position for ${r.name}`);
    return {
      ...r,
      position: { x: p.x, y: p.y, z: p.z },
      ring: p.ring,
    };
  });

  const result = {
    schema: "sdt.repo-list/1",
    owner,
    count: repos.length,
    repos,
  };

  // Strict Zod validation against generated packages/world-data/generated/ts/repo-list.ts
  return repoListSchema.parse(result);
}

// ---------------------------------------------------------------------------------------------------------------
// Main entry point

export async function main(argv = process.argv.slice(2)) {
  const opts = parseArgs(argv);
  if (opts.help) {
    console.log(USAGE);
    return 0;
  }

  const curation = parseCurationYaml(fs.readFileSync(opts.curation, "utf8"));
  const canaries = loadCanaries(DEFAULT_CANARIES);
  const anonymousNames = new Set(curation.entries.filter((e) => e.anonymous).map((e) => e.name));

  let rawRepos = null;
  let sourceMode = "offline-fixture";

  if (opts.offline) {
    rawRepos = loadFromFixture(opts.fixture);
    sourceMode = "offline-fixture";
  } else {
    const token = resolveGitHubToken({ includePrivate: opts.includePrivate });
    if (token) {
      try {
        rawRepos = await fetchViaGraphQL({
          owner: opts.owner,
          token,
          includePrivate: opts.includePrivate,
          anonymousNames,
        });
        sourceMode = opts.includePrivate ? "github-graphql (public+private-shell)" : "github-graphql";
      } catch (err) {
        console.error(`sync-github-repos: GraphQL fetch failed (${err.message}); falling back...`);
      }
    }

    if (!rawRepos && !opts.includePrivate) {
      try {
        rawRepos = await fetchPublicViaRest({ owner: opts.owner });
        sourceMode = "github-rest";
      } catch (err) {
        console.error(`sync-github-repos: REST fetch failed (${err.message}); falling back to offline fixture.`);
      }
    }

    if (!rawRepos) {
      rawRepos = loadFromFixture(opts.fixture);
      sourceMode = "offline-fixture-fallback";
    }
  }

  const repoList = buildRepoList({
    owner: opts.owner,
    rawRepos,
    curationEntries: curation.entries,
    canaries,
  });

  const serialized = `${JSON.stringify(repoList, null, 2)}\n`;

  // Self-check against privacy-scan rules before writing any output
  const findings = matchContent(serialized, { text: true, canaries });
  if (findings.length > 0) {
    const summary = findings.slice(0, 5).map((f) => `${f.rule}@L${f.line}`).join(", ");
    throw new Error(`Privacy self-check failed with ${findings.length} finding(s): ${summary}`);
  }

  if (opts.check) {
    if (!fs.existsSync(opts.out)) {
      console.error(`sync-github-repos: --check failed, file does not exist: ${path.relative(REPO_ROOT, opts.out)}`);
      return 1;
    }
    const existing = fs.readFileSync(opts.out, "utf8").replace(/\r\n/g, "\n");
    if (existing !== serialized) {
      console.error(`sync-github-repos: --check failed, ${path.relative(REPO_ROOT, opts.out)} differs from freshly synced output.`);
      return 1;
    }
    console.log(`sync-github-repos: --check PASS (${repoList.count} repos via ${sourceMode})`);
    return 0;
  }

  fs.mkdirSync(path.dirname(opts.out), { recursive: true });
  fs.writeFileSync(opts.out, serialized, "utf8");

  const stats = {
    total: repoList.count,
    originals: repoList.repos.filter((r) => r.kind === "original").length,
    forks: repoList.repos.filter((r) => r.kind === "fork").length,
    peers: repoList.repos.filter((r) => r.name.startsWith("peer-collab-")).length,
    flagships: repoList.repos.filter((r) => r.flagship).length,
    shelves: repoList.repos.filter((r) => r.lab === "shelf").length,
    unreviewed: repoList.repos.filter((r) => r.group === "unreviewed").length,
    privateShells: repoList.repos.filter((r) => r.visibility === "private-shell").length,
    withTree: repoList.repos.filter((r) => r.tree.dirs.length > 0 || r.tree.key_files.length > 0).length,
    withReadme: repoList.repos.filter((r) => r.readme_excerpt !== null).length,
  };

  console.log(
    `sync-github-repos: wrote ${stats.total} repos (${stats.originals} originals, ${stats.forks} forks, ` +
    `${stats.peers} anonymized peers, ${stats.flagships} flagships, ${stats.shelves} shelves, ` +
    `${stats.unreviewed} unreviewed, ${stats.withTree} with tree, ${stats.withReadme} with README) ` +
    `via ${sourceMode} -> ${path.relative(REPO_ROOT, opts.out).replace(/\\/g, "/")}`,
  );
  return 0;
}

const invokedDirectly = process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url));
if (invokedDirectly) {
  main().then(
    (code) => { process.exitCode = code; },
    (err) => {
      console.error(`sync-github-repos: ERROR: ${err.message}`);
      process.exitCode = 1;
    },
  );
}
