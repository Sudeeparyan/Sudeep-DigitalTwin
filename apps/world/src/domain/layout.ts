// Pure world layout (no three.js): the Command Nexus blockout and where every repo island floats.
// Deterministic: the same repo list always gives the same positions (docs/plans/01 §1-2).

export const PLAZA_RADIUS = 18;
export const WORLD_BOUND = 170;
export const SPAWN = { x: 0, z: 12, heading: Math.PI }; // facing north (-z), toward the core

export interface Circle { x: number; z: number; r: number; top: number }

export const CORE: Circle = { x: 0, z: 0, r: 2.2, top: 6 };

/** Five robot desk pads on a ring around the core (13 §7: Builder deck; empty until SDT-AVT-002). */
export const DESK_PADS: Circle[] = [0, 1, 2, 3, 4].map((i) => {
  const a = -Math.PI / 2 + (i * 2 * Math.PI) / 5; // first pad due north
  return { x: round2(Math.cos(a) * 9), z: round2(Math.sin(a) * 9), r: 0.9, top: 1.1 };
});

/** Portal ring placeholders on the plaza edge, one per outer zone (01 §1). */
export const PORTALS = [
  { id: "z2-odyssey", label: "Career Odyssey", angle: (3 * Math.PI) / 4 },
  { id: "z3-archipelago", label: "GitHub Sky-Archipelago", angle: -Math.PI / 4 },
  { id: "z4-forge", label: "Skill Forge", angle: 0 },
  { id: "z5-horizon", label: "Future Horizon", angle: -Math.PI / 2 },
].map((p) => ({ ...p, x: round2(Math.cos(p.angle) * 16), z: round2(Math.sin(p.angle) * 16) }));

export interface RepoLike {
  name: string;
  kind: "original" | "fork";
  group: string;
  stars: number;
  created_at: string;
  flagship: boolean;
}

export interface Island {
  x: number;
  y: number;
  z: number;
  ring: number;
  /** Visual radius in metres. */
  r: number;
}

/**
 * Ring by doc 11 group: your own work close in (flagship groups first), forks further out, learning
 * forks (group 10) and unreviewed repos on the outside.
 */
export function ringFor(repo: Pick<RepoLike, "group" | "kind">): number {
  const originals: Record<string, number> = { A: 0, B: 1, C: 1, D: 2, E: 3, F: 3, G: 3 };
  if (repo.group in originals) return originals[repo.group];
  const fork = Number(repo.group);
  if (Number.isInteger(fork) && fork >= 1 && fork <= 10) return fork <= 3 ? 4 : fork <= 6 ? 5 : fork <= 9 ? 6 : 7;
  return repo.kind === "original" ? 3 : 8; // unreviewed
}

export const ringRadius = (ring: number) => 32 + ring * 13;

export function islandRadius(repo: Pick<RepoLike, "stars" | "group" | "flagship">): number {
  const base = repo.group === "10" ? 0.7 : 1.0;
  const starred = Math.min(1.0, Math.log10(1 + Math.max(0, repo.stars)) * 0.6);
  return round2(base + starred + (repo.flagship ? 0.9 : 0));
}

/** FNV-1a, so a repo keeps its height and jitter however the list grows. */
export function hash32(text: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

const unit = (name: string, salt: string) => (hash32(`${salt}:${name}`) % 10000) / 10000;

/**
 * Positions for all repos: grouped into rings, spread evenly by creation date inside a ring (stable
 * order: created_at, then name), with small seeded jitter in radius, angle and height.
 */
export function layoutIslands<T extends RepoLike>(repos: readonly T[]): Map<string, Island> {
  const rings = new Map<number, T[]>();
  for (const repo of repos) {
    const ring = ringFor(repo);
    if (!rings.has(ring)) rings.set(ring, []);
    rings.get(ring)!.push(repo);
  }
  const out = new Map<string, Island>();
  for (const [ring, members] of [...rings].sort((a, b) => a[0] - b[0])) {
    members.sort((a, b) => a.created_at.localeCompare(b.created_at) || a.name.localeCompare(b.name));
    const step = (2 * Math.PI) / members.length;
    const offset = ring * 0.7; // rings do not line up
    members.forEach((repo, i) => {
      const angle = offset + i * step + (unit(repo.name, "a") - 0.5) * step * 0.25;
      const radius = ringRadius(ring) + (unit(repo.name, "r") - 0.5) * 4;
      // Alternate high and low inside a ring so neighbours never overlap on screen.
      const y = 2 + ring * 1.3 + (i % 3) * 3.2 + (unit(repo.name, "y") - 0.5) * 1.6;
      out.set(repo.name, {
        x: round2(Math.cos(angle) * radius),
        y: round2(y),
        z: round2(Math.sin(angle) * radius),
        ring: Math.min(ring, 9),
        r: islandRadius(repo),
      });
    });
  }
  return out;
}

function round2(v: number): number {
  const r = Math.round(v * 100) / 100;
  return r === 0 ? 0 : r; // no -0 in data files
}
