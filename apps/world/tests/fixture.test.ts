import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { repoListSchema } from "../../../packages/world-data/generated/ts/repo-list";
import fixtureText from "../src/data/repos.fixture.json?raw";
import { labelFor, nearestRepos, repoList } from "../src/domain/repos";

const APP = join(dirname(fileURLToPath(import.meta.url)), "..");

describe("repo fixture", () => {
  it("matches the sdt.repo-list/1 contract", () => {
    const result = repoListSchema.safeParse(JSON.parse(fixtureText));
    expect(result.success, JSON.stringify(result.success ? null : result.error.issues.slice(0, 3))).toBe(true);
  });

  it("counts every repo, all public, and none twice", () => {
    expect(repoList.count).toBe(repoList.repos.length);
    expect(repoList.count).toBeGreaterThanOrEqual(219);
    expect(repoList.repos.every((r) => r.visibility === "public")).toBe(true);
    expect(new Set(repoList.repos.map((r) => r.name)).size).toBe(repoList.repos.length);
  });

  it("carries no peer's name (doc 11 §5 H6): peer projects are anonymised", () => {
    expect(fixtureText.toLowerCase()).not.toMatch(/vinay|diwaker|masthan|mukesh|prabha|pradeep/);
    const peers = repoList.repos.filter((r) => r.name.startsWith("peer-collab-"));
    expect(peers.length).toBeGreaterThan(0);
    for (const p of peers) {
      expect(p.url).toBeNull();
      expect(p.upstream).toBeNull();
      expect(labelFor(p)).toBe("Peer collaboration");
    }
  });

  it("finds the islands nearest to a point", () => {
    const first = repoList.repos[0];
    const near = nearestRepos(repoList.repos, first.position.x, first.position.z, 3, 30);
    expect(near[0].name).toBe(first.name);
    expect(near.length).toBeLessThanOrEqual(3);
  });
});

describe("avatar assets", () => {
  it("every shipped avatar file has an approved licence row with its hash (R15, R19)", () => {
    const rows = JSON.parse(readFileSync(join(APP, "public/avatars/licences.json"), "utf8"));
    expect(rows.map((r: { path: string }) => r.path).sort()).toEqual([
      "avatars/look-a.vrm",
      "avatars/look-b.vrm",
      "avatars/motion.json",
      "avatars/sudeep.vrm",
    ]);
    for (const row of rows) {
      const data = readFileSync(join(APP, "public", row.path));
      const bytes = row.path.endsWith(".json") ? Buffer.from(data.toString("utf8").replace(/\r\n/g, "\n")) : data;
      expect(createHash("sha256").update(bytes).digest("hex"), row.path).toBe(row.sha256);
      expect(["CC0-1.0", "Owner-Authored"]).toContain(row.licence);
    }
  });
});
