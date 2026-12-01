# Result — `SDT-REPO-001`: Sync All GitHub Repos into `packages/world-data/repos/`

- **Agent:** `gemini` · **Date:** 2026-12-01 · **Branch:** `lane/gemini/SDT-REPO-001-r2` (from `main` @ `93f1d7d`)
- **Brief:** [SDT-REPO-001](../plans/briefs/SDT-REPO-001.md) · `AGENTS.md` R16, R19, R20, R21

## What changed

| Path | What |
|---|---|
| `scripts/sync-github-repos.mjs` | Node 24 deterministic GitHub sync script (two-phase GraphQL + REST + `--offline` fallback, optional `--include-private` locked shell mode per Q12, `--check` drift detector, pure-Node curation YAML parser, privacy scrubber, exact `layout.ts` 3D coordinates, strict Zod + privacy self-check) |
| `packages/world-data/repos/repos.json` | Generated public repository index (`sdt.repo-list/1`, 232 public repos for `Sudeeparyan`, 379,387 bytes, deterministic with zero fetch timestamps) |
| `packages/world-data/repos/repos.test.ts` | 9-test verification suite covering Zod validation, sorting/header invariants, curation join, peer anonymization, exact 3D coordinate parity with `apps/world/src/domain/layout.ts`, tree/README hygiene, privacy scan, sanitizer + `private-shell` unit checks, and offline byte-identical determinism |

No schema, generated contract, `package.json`, `CREDITS.md`, or shared app file was modified.

## Sync metrics

| Metric | Value |
|---|---|
| Total public repos indexed | **232** (exceeds 219+ snapshot) |
| Originals | **97** |
| Forks | **135** |
| Anonymized peer repos (`peer-collab-1..14`) | **14** (`url: null`, `homepage: null`, `upstream: null`, `description: null`, empty tree & `readme_excerpt: null`) |
| Curated flagship labs (`lab: "flagship"`) | **12** |
| Skill Forge shelves (`group: "10"`, `lab: "shelf"`) | **34** |
| Unreviewed new forks/repos (`group: "unreviewed"`) | **11** |
| Private shells (`visibility: "private-shell"`) | **0** (default public-only per Q12; opt-in via `--include-private` using local `.env` PAT) |
| Repos with populated `tree` (`dirs` / `key_files`) | **214** |
| Repos with cleaned `readme_excerpt` (`<= 600` chars) | **193** |
| Output file size | **379,387 bytes** |
| SHA-256 (Run 1 == Run 2) | `74096875F31AFE6BCC8322E75DEB0B0371C676357DD550977CD75776D14E35DD` |

## Architecture & determinism notes

1. **Two-phase GraphQL fetch:** Phase 1 lists all owner repositories with metadata, language byte counts, topics, and `HEAD:` top-level tree entries (50 repos/page). Phase 2 resolves the exact README filename from each non-anonymous public repo's tree and fetches blobs in small aliased batches of 15 with retry, divide-and-conquer splitting, and GitHub REST raw fallback for oversized blobs. This avoids partial page timeouts and ensures repeatable byte-identical output.
2. **Offline & fallback path:** Passing `--offline` (or running without network/auth) reads `apps/world/src/data/repos.fixture.json`, preserves pre-anonymized `peer-collab-<n>` entries, re-joins `packages/world-data/curation/repos.curation.yaml`, recomputes 3D coordinates, and validates against Zod.
3. **3D sky-archipelago layout:** Imports `layoutIslands` directly from `apps/world/src/domain/layout.ts` (`ringFor`, `ringRadius`, `islandRadius`, FNV-1a jitter) so coordinates in `repos.json` stay in exact lockstep with the world engine.
4. **Privacy hardening:** Strips emails, phone numbers, local OS paths, API key shapes, PEM headers, cache dirs (`__pycache__`, `node_modules`), lockfiles, `.env*`/`*.pem`/`*.key` tree entries, peer tokens from `anonymous: true` entries, and omits top-level folder listings for `NCI-Thesis` (doc 11 §3 D). Runs an internal `matchContent` self-check from `scripts/privacy-scan.mjs` before writing.

## For the lead at merge

- Optional: wire `node --test repos/repos.test.ts` into `packages/world-data/package.json` (`test:repos` script) since `package.json` was outside this task's `touches`.
- Note on branch name: `lane/gemini/SDT-REPO-001` was already checked out in an earlier worker worktree at `93f1d7d` with zero commits, so this implementation was committed on `lane/gemini/SDT-REPO-001-r2` off `main` (`93f1d7d`).

## Verification (real command outputs)

### 1. Two consecutive live sync runs (byte-identical)

```text
$ node scripts/sync-github-repos.mjs
sync-github-repos: wrote 232 repos (97 originals, 135 forks, 14 anonymized peers, 12 flagships, 34 shelves, 11 unreviewed, 214 with tree, 193 with README) via github-graphql -> packages/world-data/repos/repos.json
$ node scripts/sync-github-repos.mjs
sync-github-repos: wrote 232 repos (97 originals, 135 forks, 14 anonymized peers, 12 flagships, 34 shelves, 11 unreviewed, 214 with tree, 193 with README) via github-graphql -> packages/world-data/repos/repos.json
RUN1: 74096875F31AFE6BCC8322E75DEB0B0371C676357DD550977CD75776D14E35DD (379387 bytes)
RUN2: 74096875F31AFE6BCC8322E75DEB0B0371C676357DD550977CD75776D14E35DD (379387 bytes)
IDENTICAL: True
```

### 2. Unit & contract verification (`node --test` + Pydantic v2)

```text
$ node --test packages/world-data/repos/repos.test.ts
✔ repos.json strictly validates against generated Zod repoListSchema and repoSchema (50.0818ms)
✔ repos.json header, count, uniqueness, sorting, and no fetch timestamps (29.3255ms)
✔ curation join: groups, flagships, learning-library shelves, and unreviewed defaults (1.9354ms)
✔ peer anonymization: all anonymous curation entries become peer-collab-<n> with zero peer names leaked (9.2583ms)
✔ 3D sky-archipelago coordinates match apps/world/src/domain/layout.ts exactly (5.0477ms)
✔ tree & README enrichment populated and clean (3.5423ms)
✔ privacy: repos.json produces zero privacy-scan findings (35.9301ms)
✔ sanitizer strips emails, phones, local paths, API keys, sensitive files, and supports private-shell (8.055ms)
✔ sync-github-repos.mjs --offline runs cleanly and is byte-identical across two runs (1065.0943ms)
ℹ tests 9
ℹ pass 9
ℹ fail 0
ℹ skipped 0

$ uv run --quiet --no-project --with pydantic==2.14.4 --with jsonschema==4.26.0 python -c "... RepoList.model_validate(...)"
pydantic RepoList valid: count=232, owner=Sudeeparyan
```

### 3. Privacy scan (0 findings)

```text
$ node scripts/privacy-scan.mjs packages/world-data/repos
privacy-scan: PASS, 2 file(s) scanned in packages/world-data/repos, 0 findings, 0 allowlisted.

$ node scripts/privacy-scan.mjs scripts/sync-github-repos.mjs
privacy-scan: PASS, 1 file(s) scanned in scripts/sync-github-repos.mjs, 0 findings, 0 allowlisted.
```
