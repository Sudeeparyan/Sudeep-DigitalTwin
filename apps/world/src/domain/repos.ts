// The repo data the world draws. Today a fixture in the sdt.repo-list/1 shape (scripts/build-fixture.mjs);
// SDT-REPO-001 replaces it with packages/world-data/repos/.
import type { RepoList } from "../../../../packages/world-data/generated/ts/repo-list";
import fixture from "../data/repos.fixture.json";

export type WorldRepo = RepoList["repos"][number];

export const repoList = fixture as unknown as RepoList;

const COLOURS: Record<string, string> = {
  Python: "#3b82f6", TypeScript: "#22d3ee", JavaScript: "#facc15", "Jupyter Notebook": "#f97316",
  HTML: "#fb7185", CSS: "#a78bfa", C: "#94a3b8", "C++": "#f472b6", Rust: "#fb923c", Go: "#2dd4bf",
  Java: "#ef4444", Shell: "#84cc16", Swift: "#f43f5e", Kotlin: "#c084fc", Dart: "#38bdf8",
};

export function languageColour(language: string | null | undefined): string {
  return (language && COLOURS[language]) || "#cbd5e1";
}

/** Peer projects are anonymised in the data; show them without any name (doc 11 §5 H6). */
export function labelFor(repo: Pick<WorldRepo, "name">): string {
  return repo.name.startsWith("peer-collab-") ? "Peer collaboration" : repo.name;
}

/** The nearest islands to a point, closest first (horizontal distance). */
export function nearestRepos(repos: readonly WorldRepo[], x: number, z: number, count: number, maxDistance: number): WorldRepo[] {
  return repos
    .map((r) => ({ r, d: Math.hypot(r.position.x - x, r.position.z - z) }))
    .filter((e) => e.d <= maxDistance)
    .sort((a, b) => a.d - b.d || a.r.name.localeCompare(b.r.name))
    .slice(0, count)
    .map((e) => e.r);
}
