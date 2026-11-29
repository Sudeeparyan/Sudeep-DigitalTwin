import { describe, expect, it } from "vitest";
import { agentHubSchema } from "../../../packages/world-data/generated/ts/agent-hub";
import { catalog, filterSkills, packsOf, sourceUrl, useCommand, wallTiles } from "../src/hub/data";
import { isHubRoute } from "../src/route";

const { skills, agents } = catalog;

describe("agent hub data", () => {
  it("uses a catalog that matches the contract", () => {
    expect(agentHubSchema.safeParse(catalog).success).toBe(true);
  });

  it("searches names, descriptions and robot names with every word required", () => {
    expect(filterSkills(skills, agents, { query: "second brain search" }).map((s) => s.name)).toContain("recall");
    expect(filterSkills(skills, agents, { query: "Reel-Scout" }).map((s) => s.name)).toEqual(["watch"]);
    expect(filterSkills(skills, agents, { query: "zzzz-nothing" })).toEqual([]);
  });

  it("filters by robot and pack", () => {
    const librarian = agents.find((a) => a.id === "librarian")!;
    expect(filterSkills(skills, agents, { robot: "librarian" }).map((s) => s.name).sort()).toEqual([...librarian.skills].sort());
    const video = filterSkills(skills, agents, { pack: "video" }).map((s) => s.name);
    expect(video.sort()).toEqual(["brag-slim", "watch"]);
    expect(packsOf(skills).reduce((n, p) => n + p.count, 0)).toBe(skills.length);
  });

  it("builds a pinned, telemetry-off use command and a source link", () => {
    expect(useCommand({ name: "tdd" })).toBe("DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 npx skills@1.9.1 use . --skill tdd");
    expect(sourceUrl(skills[0])).toMatch(/^https:\/\/github\.com\/Sudeeparyan\/Sudeep-DigitalTwin\/blob\/main\/\./);
  });

  it("lays out a deterministic skill wall with one tile per skill and no overlaps", () => {
    const tiles = wallTiles(skills);
    expect(tiles).toHaveLength(skills.length);
    expect(new Set(tiles.map((t) => `${t.col},${t.row}`)).size).toBe(tiles.length);
    expect(wallTiles([...skills].reverse())).toEqual(tiles);
    expect(Math.max(...tiles.map((t) => t.row))).toBeLessThan(6);
  });

  it("recognises the hub route on a server path or a static-host hash", () => {
    expect(isHubRoute("/hub", "")).toBe(true);
    expect(isHubRoute("/Sudeep-DigitalTwin/hub/", "")).toBe(true);
    expect(isHubRoute("/", "#hub")).toBe(true);
    expect(isHubRoute("/", "#/hub")).toBe(true);
    expect(isHubRoute("/", "")).toBe(false);
    expect(isHubRoute("/github", "")).toBe(false);
  });
});
