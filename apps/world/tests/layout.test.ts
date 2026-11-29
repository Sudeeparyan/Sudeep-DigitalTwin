import { describe, expect, it } from "vitest";
import { DESK_PADS, islandRadius, layoutIslands, PLAZA_RADIUS, PORTALS, ringFor, SPAWN, WORLD_BOUND } from "../src/domain/layout";
import { COLLIDERS } from "../src/domain/physics";
import { repoList } from "../src/domain/repos";

describe("island layout", () => {
  const places = layoutIslands(repoList.repos);

  it("is deterministic and independent of input order", () => {
    const again = layoutIslands([...repoList.repos].reverse());
    for (const repo of repoList.repos) expect(again.get(repo.name)).toEqual(places.get(repo.name));
  });

  it("matches the positions stored in the fixture (not stale)", () => {
    for (const repo of repoList.repos) {
      const p = places.get(repo.name)!;
      expect({ ...repo.position, ring: repo.ring }, repo.name).toEqual({ x: p.x, y: p.y, z: p.z, ring: p.ring });
    }
  });

  it("keeps every island clear of the plaza and inside the world", () => {
    for (const repo of repoList.repos) {
      const d = Math.hypot(repo.position.x, repo.position.z);
      expect(d - islandRadius(repo), repo.name).toBeGreaterThan(PLAZA_RADIUS + 6);
      expect(d, repo.name).toBeLessThan(WORLD_BOUND);
    }
  });

  it("never overlaps two islands", () => {
    const list = repoList.repos;
    const clashes: string[] = [];
    for (let i = 0; i < list.length; i++) {
      for (let j = i + 1; j < list.length; j++) {
        const a = list[i], b = list[j];
        const flat = Math.hypot(a.position.x - b.position.x, a.position.z - b.position.z);
        const dy = Math.abs(a.position.y - b.position.y);
        // Overlap only if both horizontally close and at nearly the same height.
        if (flat < islandRadius(a) + islandRadius(b) && dy < 1.5) clashes.push(`${a.name} / ${b.name}`);
      }
    }
    expect(clashes).toEqual([]);
  });

  it("puts original work closer in than forks", () => {
    expect(ringFor({ group: "A", kind: "original" })).toBeLessThan(ringFor({ group: "1", kind: "fork" }));
    expect(ringFor({ group: "10", kind: "fork" })).toBeGreaterThan(ringFor({ group: "1", kind: "fork" }));
  });
});

describe("nexus blockout", () => {
  it("has five desk pads and four portals inside the plaza, none on the spawn point", () => {
    expect(DESK_PADS).toHaveLength(5);
    expect(PORTALS).toHaveLength(4);
    for (const p of [...DESK_PADS, ...PORTALS]) expect(Math.hypot(p.x, p.z)).toBeLessThan(PLAZA_RADIUS);
    for (const c of COLLIDERS) expect(Math.hypot(c.x - SPAWN.x, c.z - SPAWN.z)).toBeGreaterThan(c.r + 0.5);
  });
});
