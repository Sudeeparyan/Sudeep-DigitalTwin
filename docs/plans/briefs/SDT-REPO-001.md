# Task Brief — `SDT-REPO-001`: Sync All GitHub Repos into `packages/world-data/repos/`

- **Task ID:** `SDT-REPO-001`
- **Milestone:** `SDT-M1`
- **Assigned Agent:** `gemini`
- **Prerequisite:** `SDT-DATA-001` merged (`IMPLEMENTATION: ON`)
- **Allowed `touches`:** `scripts/sync-github-repos.mjs`, `packages/world-data/repos/`

---

## Goal
Fetch and index all public GitHub repositories for `Sudeeparyan` (219 as of 2026-11-28) plus optional owner-approved private repo shells into `packages/world-data/repos/`, conforming to the `SDT-DATA-001` schema.

## Steps
1. Read optional owner PAT strictly from `.env` (never bundle or ship `.env` or raw private code; private repos emit title + stack shell only).
2. Classify all repos by the groups of [11-GITHUB-REPO-INVENTORY.md](../11-GITHUB-REPO-INVENTORY.md) (read from `packages/world-data/curation/repos.curation.yaml` once `SDT-DATA-003` lands; new repos get `unreviewed`) and compute deterministic 3D sky-archipelago coordinates ordered by creation date. Learning-library forks become Skill Forge shelves, not islands. Private repos appear only if approved in `Q12`.
3. Extract a lightweight file-tree summary (top-level directories and key files) plus README excerpt per public repo to power the lazily generated 3D **Lite Labs** (`SDT-WLD-004`).
4. Validate output against the generated `packages/world-data` Zod schema.

## Verification ("Done when")
- Schema-valid entry exists for every public repository (219+ verified).
- Running `node scripts/sync-github-repos.mjs` twice on unchanged GitHub state produces byte-identical output.
- Zero `.env` secrets or private code appear in `packages/world-data/repos/`.
