// Builds src/data/repos.fixture.json from PUBLIC repos only, in the sdt.repo-list/1 contract shape, until
// SDT-REPO-001 syncs packages/world-data/repos/. Needs `gh` (logged in) and `uv` (reads the curation YAML).
//
// Privacy (R16, doc 11 §5 H6): repos the curation marks `anonymous` (peer projects) are renamed to
// peer-collab-<n> and lose their links, so no peer name ships in the app.
//
//   npm run -w @sdt/world fixture
import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { layoutIslands } from "../src/domain/layout.ts";

const APP = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const ROOT = resolve(APP, "..", "..");
const OWNER = "Sudeeparyan";

const run = (cmd, args) => execFileSync(cmd, args, { encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });

const curation = JSON.parse(
  run("uv", ["run", "--quiet", "--no-project", "--with", "pyyaml==6.0.3", "python", "-I", "-c",
    "import json,sys,yaml; print(json.dumps(yaml.safe_load(open(sys.argv[1], encoding='utf-8'))))",
    join(ROOT, "packages", "world-data", "curation", "repos.curation.yaml")]),
);
const byName = new Map(curation.entries.map((e) => [e.name, e]));

const listed = JSON.parse(
  run("gh", ["repo", "list", OWNER, "--visibility", "public", "--limit", "1000", "--json",
    "name,isFork,primaryLanguage,stargazerCount,forkCount,createdAt,pushedAt,isArchived,url,parent"]),
);

let peers = 0;
const repos = listed
  .sort((a, b) => a.createdAt.localeCompare(b.createdAt) || a.name.localeCompare(b.name))
  .map((r) => {
    const c = byName.get(r.name);
    const anonymous = Boolean(c?.anonymous);
    const name = anonymous ? `peer-collab-${++peers}` : r.name;
    const group = c?.group ?? "unreviewed";
    const flagship = Boolean(c?.flagship);
    return {
      name,
      kind: r.isFork ? "fork" : "original",
      visibility: "public",
      description: null,
      url: anonymous ? null : r.url,
      homepage: null,
      language: r.primaryLanguage?.name ?? null,
      languages: {},
      topics: [],
      stars: r.stargazerCount,
      forks: r.forkCount,
      created_at: r.createdAt,
      pushed_at: r.pushedAt,
      archived: r.isArchived,
      upstream: anonymous || !r.parent ? null : `${r.parent.owner.login}/${r.parent.name}`,
      group,
      flagship,
      lab: flagship ? "flagship" : group === "10" ? "shelf" : "lite",
      tree: { dirs: [], key_files: [] },
      readme_excerpt: null,
    };
  });

const places = layoutIslands(repos);
const out = {
  schema: "sdt.repo-list/1",
  owner: OWNER,
  count: repos.length,
  repos: repos.map((r) => {
    const p = places.get(r.name);
    return { ...r, position: { x: p.x, y: p.y, z: p.z }, ring: p.ring };
  }),
};
const target = join(APP, "src", "data", "repos.fixture.json");
writeFileSync(target, `${JSON.stringify(out, null, 1)}\n`, "utf8");
console.log(`fixture: ${out.count} public repos (${peers} peer projects anonymised, ` +
  `${repos.filter((r) => r.group === "unreviewed").length} unreviewed) -> src/data/repos.fixture.json`);
