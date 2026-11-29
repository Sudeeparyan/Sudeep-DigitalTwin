// Pure Agent Hub data layer (docs/plans/15 §8): search and filters for the 2D /hub page, and the tile
// layout the in-world skill wall will use (SDT-WLD-007). Reads only the public catalog.
import type { AgentHub } from "../../../../packages/world-data/generated/ts/agent-hub";
import catalogJson from "../../../../packages/world-data/agent-hub/catalog.json";

export type Skill = AgentHub["skills"][number];
export type Robot = AgentHub["agents"][number];

export const catalog = catalogJson as unknown as AgentHub;

export const REPO_URL = "https://github.com/Sudeeparyan/Sudeep-DigitalTwin";

export interface Filters {
  query?: string;
  robot?: string | null;
  pack?: string | null;
}

/** Every query word must appear in the name, description, areas or a robot's name. */
export function filterSkills(skills: readonly Skill[], robots: readonly Robot[], f: Filters): Skill[] {
  const words = (f.query ?? "").toLowerCase().split(/\s+/).filter(Boolean);
  const robotName = new Map(robots.map((r) => [r.id, r.robot.toLowerCase()]));
  return skills.filter((s) => {
    if (f.pack && s.pack !== f.pack) return false;
    if (f.robot && !s.robots.includes(f.robot)) return false;
    const haystack = [s.name, s.description, ...s.areas, ...s.robots.map((id) => `${id} ${robotName.get(id) ?? ""}`)]
      .join(" ")
      .toLowerCase();
    return words.every((w) => haystack.includes(w));
  });
}

export function packsOf(skills: readonly Skill[]): { pack: string; count: number }[] {
  const counts = new Map<string, number>();
  for (const s of skills) counts.set(s.pack, (counts.get(s.pack) ?? 0) + 1);
  return [...counts].map(([pack, count]) => ({ pack, count })).sort((a, b) => a.pack.localeCompare(b.pack));
}

/** The command that hands one skill to an agent without installing it (telemetry off, R26). */
export function useCommand(skill: Pick<Skill, "name">): string {
  const { package: pkg, version } = catalog.skills_cli;
  return `DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 npx ${pkg}@${version} use . --skill ${skill.name}`;
}

export const sourceUrl = (skill: Pick<Skill, "path">) => `${REPO_URL}/blob/main/${skill.path}`;

export interface WallTile {
  skill: string;
  pack: string;
  col: number;
  row: number;
  robots: string[];
}

/** One column block per pack, `rows` tiles tall, with a one-column gap between packs. Deterministic. */
export function wallTiles(skills: readonly Skill[], rows = 6): WallTile[] {
  const tiles: WallTile[] = [];
  let col = 0;
  for (const { pack } of packsOf(skills)) {
    const members = skills.filter((s) => s.pack === pack).sort((a, b) => a.name.localeCompare(b.name));
    members.forEach((s, i) => tiles.push({ skill: s.name, pack, col: col + Math.floor(i / rows), row: i % rows, robots: [...s.robots] }));
    col += Math.ceil(members.length / rows) + 1;
  }
  return tiles;
}
