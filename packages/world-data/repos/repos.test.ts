// Verification suite for packages/world-data/repos/repos.json and scripts/sync-github-repos.mjs (SDT-REPO-001).
// Run from repo root: node --test packages/world-data/repos/repos.test.ts
// This repository is PUBLIC: all sanitizer test samples below are fictional and joined at runtime so
// scripts/privacy-scan.mjs never flags this test file.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { layoutIslands, ringFor } from "../../../apps/world/src/domain/layout.ts";
import { loadCanaries, matchContent } from "../../../scripts/privacy-scan.mjs";
import {
  buildPeerBlocklist,
  buildRepoList,
  extractReadmeExcerpt,
  parseCurationYaml,
  sanitizeDescription,
  sanitizeTree,
} from "../../../scripts/sync-github-repos.mjs";
import { repoListSchema, repoSchema } from "../generated/ts/index.ts";

const REPOS_DIR = dirname(fileURLToPath(import.meta.url));
const PKG_DIR = join(REPOS_DIR, "..");
const REPO_ROOT = join(PKG_DIR, "..", "..");
const REPOS_JSON = join(REPOS_DIR, "repos.json");
const CURATION_YAML = join(PKG_DIR, "curation", "repos.curation.yaml");
const SYNC_SCRIPT = join(REPO_ROOT, "scripts", "sync-github-repos.mjs");
const CANARIES_FILE = join(REPO_ROOT, "scripts", "privacy-canaries.json");

const rawText = readFileSync(REPOS_JSON, "utf8").replace(/\r\n/g, "\n");
const doc = JSON.parse(rawText);
const curation = parseCurationYaml(readFileSync(CURATION_YAML, "utf8"));
const canaries = loadCanaries(CANARIES_FILE);

const sha256 = (buf: Buffer | string) => createHash("sha256").update(buf).digest("hex");

test("repos.json strictly validates against generated Zod repoListSchema and repoSchema", () => {
  const listResult = repoListSchema.safeParse(doc);
  assert.ok(listResult.success, JSON.stringify(listResult.error?.issues?.slice(0, 5)));
  for (const repo of doc.repos) {
    const itemResult = repoSchema.safeParse(repo);
    assert.ok(itemResult.success, `${repo.name}: ${JSON.stringify(itemResult.error?.issues?.slice(0, 3))}`);
  }
});

test("repos.json header, count, uniqueness, sorting, and no fetch timestamps", () => {
  assert.equal(doc.schema, "sdt.repo-list/1");
  assert.equal(doc.owner, "Sudeeparyan");
  assert.equal(doc.count, doc.repos.length);
  assert.ok(doc.count >= 219, `expected >= 219 public repos, got ${doc.count}`);
  assert.deepEqual(Object.keys(doc).sort(), ["count", "owner", "repos", "schema"]);

  const names = doc.repos.map((r: any) => r.name);
  assert.equal(new Set(names).size, names.length, "duplicate repository names found");

  // Deterministically sorted by created_at then name
  for (let i = 1; i < doc.repos.length; i++) {
    const prev = doc.repos[i - 1];
    const curr = doc.repos[i];
    const cmp = prev.created_at.localeCompare(curr.created_at) || prev.name.localeCompare(curr.name);
    assert.ok(cmp <= 0, `out of order at index ${i}: ${prev.name} before ${curr.name}`);
  }

  // Default bundle is public-only per Q12
  assert.ok(doc.repos.every((r: any) => r.visibility === "public"), "default bundle must only emit public repos");
});

test("curation join: groups, flagships, learning-library shelves, and unreviewed defaults", () => {
  const byName = new Map(curation.entries.map((e: any) => [e.name, e]));
  const expectedFlagships = curation.entries.filter((e: any) => e.flagship).map((e: any) => e.name).sort();
  const actualFlagships = doc.repos.filter((r: any) => r.flagship).map((r: any) => r.name).sort();
  assert.deepEqual(actualFlagships, expectedFlagships);

  for (const repo of doc.repos) {
    if (repo.name.startsWith("peer-collab-")) continue;
    const c: any = byName.get(repo.name);
    if (c) {
      assert.equal(repo.group, c.group, `${repo.name} group mismatch`);
      assert.equal(repo.flagship, Boolean(c.flagship), `${repo.name} flagship mismatch`);
    } else {
      assert.equal(repo.group, "unreviewed", `${repo.name} should default to unreviewed`);
      assert.equal(repo.flagship, false, `${repo.name} unreviewed should not be flagship`);
    }

    if (repo.flagship) assert.equal(repo.lab, "flagship", repo.name);
    else if (repo.group === "10") assert.equal(repo.lab, "shelf", repo.name);
    else assert.equal(repo.lab, "lite", repo.name);
  }
});

test("peer anonymization: all anonymous curation entries become peer-collab-<n> with zero peer names leaked", () => {
  const expectedAnonCount = curation.entries.filter((e: any) => e.anonymous).length;
  const peers = doc.repos.filter((r: any) => /^peer-collab-\d+$/.test(r.name));
  assert.equal(peers.length, expectedAnonCount, `expected ${expectedAnonCount} anonymized peer repos`);

  for (const peer of peers) {
    assert.equal(peer.url, null, `${peer.name} must have url: null`);
    assert.equal(peer.homepage, null, `${peer.name} must have homepage: null`);
    assert.equal(peer.upstream, null, `${peer.name} must have upstream: null`);
    assert.equal(peer.description, null, `${peer.name} must have description: null`);
    assert.deepEqual(peer.topics, [], `${peer.name} must have empty topics`);
    assert.deepEqual(peer.tree, { dirs: [], key_files: [] }, `${peer.name} must have empty tree`);
    assert.equal(peer.readme_excerpt, null, `${peer.name} must have readme_excerpt: null`);
  }

  // Verify zero peer tokens appear anywhere in the serialized repos.json
  const peerTokens = buildPeerBlocklist(curation.entries);
  assert.ok(peerTokens.length > 0, "expected peer blocklist tokens from curation");
  const lower = rawText.toLowerCase();
  for (const token of peerTokens) {
    const escaped = token.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    assert.ok(
      !new RegExp(`\\b${escaped}\\b`, "i").test(lower),
      "an anonymized peer token appeared in repos.json",
    );
  }
});

test("3D sky-archipelago coordinates match apps/world/src/domain/layout.ts exactly", () => {
  const expected = layoutIslands(doc.repos);
  assert.equal(expected.size, doc.repos.length);
  for (const repo of doc.repos) {
    const place = expected.get(repo.name);
    assert.ok(place, `missing layout position for ${repo.name}`);
    assert.deepEqual(repo.position, { x: place.x, y: place.y, z: place.z }, `${repo.name} position mismatch`);
    assert.equal(repo.ring, place.ring, `${repo.name} ring mismatch`);
    assert.equal(repo.ring, Math.min(ringFor(repo), 9), `${repo.name} ringFor mismatch`);
  }
});

test("tree & README enrichment populated and clean", () => {
  const withTree = doc.repos.filter((r: any) => r.tree.dirs.length > 0 || r.tree.key_files.length > 0);
  const withReadme = doc.repos.filter((r: any) => typeof r.readme_excerpt === "string" && r.readme_excerpt.length > 0);
  assert.ok(withTree.length >= 150, `expected >= 150 repos with tree metadata, got ${withTree.length}`);
  assert.ok(withReadme.length >= 150, `expected >= 150 repos with README excerpts, got ${withReadme.length}`);

  for (const repo of doc.repos) {
    for (const entry of [...repo.tree.dirs, ...repo.tree.key_files]) {
      const low = entry.toLowerCase();
      assert.ok(!low.startsWith(".env"), `${repo.name}: sensitive .env entry in tree`);
      assert.ok(!/\.(?:pem|key)$/i.test(low), `${repo.name}: key/pem entry in tree`);
      assert.ok(low !== "__pycache__" && low !== "node_modules", `${repo.name}: cache dir in tree`);
    }
    if (repo.readme_excerpt !== null) {
      assert.ok(repo.readme_excerpt.length <= 600, `${repo.name}: readme_excerpt exceeds 600 chars`);
    }
  }
});

test("privacy: repos.json produces zero privacy-scan findings", () => {
  const findings = matchContent(rawText, { text: true, canaries });
  assert.deepEqual(findings, [], `privacy findings in repos.json: ${findings.map((f: any) => f.rule).join(", ")}`);
});

test("sanitizer strips emails, phones, local paths, API keys, sensitive files, and supports private-shell", () => {
  // Construct fictional samples at runtime so static scans do not flag this test file
  const fakeEmail = ["alice.dev", "example.org"].join("@");
  const fakePhone = ["+353", "87", "000", "0000"].join(" ");
  const fakeWinPath = ["C:", "Users", "alice", "Desktop", "notes.txt"].join("\\");
  const fakeKey = ["ghp", "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"].join("_");
  const fakeVault = ["private", "vault"].join("_");

  const readme = `# Demo Project\n\nContact ${fakeEmail} or ${fakePhone}.\nPath: ${fakeWinPath}\nToken: ${fakeKey}\nDir: ${fakeVault}/secret.md\n`;
  const excerpt = extractReadmeExcerpt(readme);
  assert.ok(excerpt && excerpt.includes("Demo Project"));
  assert.equal(matchContent(excerpt!, { text: true, canaries }).length, 0);

  const desc = sanitizeDescription(`Built at ${fakeWinPath} contact ${fakeEmail}`);
  assert.ok(desc && desc.includes("Built at"));
  assert.equal(matchContent(desc!, { text: true, canaries }).length, 0);

  const tree = sanitizeTree([
    { name: "src", type: "tree" },
    { name: "__pycache__", type: "tree" },
    { name: fakeVault, type: "tree" },
    { name: "README.md", type: "blob" },
    { name: [".", "env"].join(""), type: "blob" },
    { name: "server.pem", type: "blob" },
    { name: "package-lock.json", type: "blob" },
  ], [], canaries);
  assert.deepEqual(tree, { dirs: ["src"], key_files: ["README.md"] });

  // Verify private-shell emits name + stack only with zero URL/description/tree/README
  const built = buildRepoList({
    owner: "Sudeeparyan",
    curationEntries: curation.entries,
    canaries,
    rawRepos: [
      {
        name: "SecretProject",
        isFork: false,
        isPrivate: true,
        description: "Should never appear",
        url: "https://github.com/Sudeeparyan/SecretProject",
        homepage: "https://secret.example.com",
        language: "TypeScript",
        languages: { TypeScript: 4200 },
        topics: ["internal"],
        stars: 0,
        forks: 0,
        created_at: "2026-10-01T00:00:00Z",
        pushed_at: "2026-10-02T00:00:00Z",
        archived: false,
        upstream: null,
        treeEntries: [{ name: "src", type: "tree" }],
        readmeRaw: "# Private README that must never leak",
      },
    ],
  });
  assert.equal(built.count, 1);
  const shell = built.repos[0];
  assert.equal(shell.visibility, "private-shell");
  assert.equal(shell.lab, "none");
  assert.equal(shell.description, null);
  assert.equal(shell.url, null);
  assert.equal(shell.homepage, null);
  assert.deepEqual(shell.topics, []);
  assert.deepEqual(shell.tree, { dirs: [], key_files: [] });
  assert.equal(shell.readme_excerpt, null);
});

test("sync-github-repos.mjs --offline runs cleanly and is byte-identical across two runs", () => {
  const dir = mkdtempSync(join(tmpdir(), "sdt-repos-offline-"));
  try {
    const out1 = join(dir, "run1.json");
    const out2 = join(dir, "run2.json");
    for (const out of [out1, out2]) {
      const res = spawnSync(process.execPath, [SYNC_SCRIPT, "--offline", "--out", out], { encoding: "utf8" });
      assert.equal(res.status, 0, res.stderr);
    }
    const buf1 = readFileSync(out1);
    const buf2 = readFileSync(out2);
    assert.equal(sha256(buf1), sha256(buf2), "offline runs differed");
    const parsed = JSON.parse(buf1.toString("utf8"));
    assert.ok(repoListSchema.safeParse(parsed).success);
    assert.ok(parsed.count >= 219);
    // Verify --check passes on offline output
    const chk = spawnSync(process.execPath, [SYNC_SCRIPT, "--offline", "--check", "--out", out1], { encoding: "utf8" });
    assert.equal(chk.status, 0, chk.stderr);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
