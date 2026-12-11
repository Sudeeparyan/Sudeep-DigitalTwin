# 15 — Agent Hub: Every Agent and Skill in One Place

> Owner request (2026-11-29): *"I want to use this also https://github.com/vercel-labs/skills … need to create a agent hub using all the stored content."*
> Decision: [ADR-016](10-ARCHITECTURE-DECISIONS.md). Rule: `AGENTS.md` R26. Tasks: `SDT-HUB-001`…`004` (§10).

---

## 1. The Idea

Everything this project has stored that makes an agent useful (skills, agent definitions, routing rules, the robot roster) goes into **one catalog**. The catalog is checked automatically, shows which robot uses which skill, and hands skills out with the open [`skills` CLI](https://github.com/vercel-labs/skills) (`npx skills`).

```mermaid
flowchart LR
    subgraph Stored["Stored in this repo"]
        A[".agents/skills<br/>skill packs"]
        B[".claude/skills<br/>/watch, /brag-slim"]
        C["Robot roster (13 §3)<br/>+ SKILL_ROUTER areas"]
    end
    X["New skill from the internet<br/>(skills.sh, any repo)"] --> G{"Intake gate<br/>(SDT-HUB-002)<br/>+ owner approval"}
    G -->|pinned commit + hash| A
    A --> H["Agent Hub catalog<br/>catalog.json + docs/AGENT_HUB.md"]
    B --> H
    C --> H
    H --> U1["Claude Code · Antigravity<br/>(skills CLI / router paths)"]
    H --> U2["Jarvis operator robots<br/>loadouts (SDT-HUB-003)"]
    H --> U3["World: Agent Office skill wall<br/>+ 2D /hub (SDT-HUB-004)"]
```

---

## 2. What Is Stored Today (measured 2026-11-29)

| Stored content | Count | Where |
|---|---:|---|
| Installable skills (`SKILL.md`) | 93 | 91 in `.agents/skills/` (8 packs), 2 in `.claude/skills/` (2 of them did not load before `SDT-HUB-001`) |
| SecondBrain originals | 9 | `vendor/SecondBrain/.claude/skills/` (byte-identical to `.agents/skills/secondbrain/`; the hub counts each once) |
| Agent definition files | 1 | `librarian.md` (vendored copy + hub copy). `CLAUDE.md` names `.claude/agents/sonnet-worker.md`, which does not exist yet (`SDT-HUB-003`) |
| Routing table | 18 task areas (with `HUB`) | `.agents/SKILL_ROUTER.md` |
| Robot roster | 13 robots | [13 §3.1](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) |
| Forks with licence verdicts | 124 | `packages/world-data/curation/` (read-only references; copying follows [ADR-014](10-ARCHITECTURE-DECISIONS.md)) |

The first run of the real CLI against this repo found **two stored skills that no tool could load** (invalid YAML): `blender-director` (duplicate `role` key, from upstream) and `sdt-ship` (unquoted colon, ours). Both are fixed in `SDT-HUB-001`, and the hub's checks now fail on any such file.

**Measured by the catalog** (2026-11-29, after `SDT-HUB-002` added the search-only `find-skills`): 94 skills; 49 carried by at least one robot; 21 not portable; 13 ship helper scripts; 7 work only inside this repo. The live browsable index is [AGENT_HUB.md](../AGENT_HUB.md), and the `/hub` page shows the same data.

---

## 3. `vercel-labs/skills`: What We Use and How

**What it is:** a package manager for agent skills (MIT, Vercel Labs). It installs `SKILL.md` folders from a GitHub repo, URL or local path into 75+ coding agents, and records them in a project lock file `skills-lock.json` with the source **commit** and a **content hash**. Pinned here: **v1.9.1**, commit `e7fd0e9e52f0`, npm integrity `sha512-apCGOld13FyVhv3282T/PmDKdtaH/UI5idOGvzAfhOEsFu5lR5ih+oaYk8QbruH8Zyxh2DgBJORnnmOpz5s1Rw==`. Needs Node ≥ 22.20 (this PC has 24). A read-only clone is in `example_code/skills/vercel-skills/`.

| CLI command | Hub use |
|---|---|
| `add <source> --list` | Preview a source; CI uses it on our own repo to prove the CLI sees exactly the catalog's skills |
| `add <source> --skill <name>` | Project-scope install, only through the intake gate (§5) |
| `use <source>@<skill>` | Hand a robot one skill as a prompt **without installing** it (loadouts, §7) |
| `check` | Weekly: upstream changes and local edits of installed skills (exit 1 when any) |
| `find <words>` | Discovery on skills.sh, only when the owner asks (`Q21`) |

**Safety settings, always (R26):**
- `DISABLE_TELEMETRY=1` and `DO_NOT_TRACK=1`. By default the CLI sends anonymous usage events and asks skills.sh for security audits of public sources.
- **Project scope only.** Never `-g` / `--global`, never `--all`, never `-y` on a source that has not passed the intake gate.
- The CLI's bundled **`find-skills` skill is not copied as is**: it tells agents to run `npx skills add <skill> -g -y` (global, no confirmation). An adapted version may be added by `SDT-HUB-002`: search and propose only, never install.
- The version is pinned (`skills@1.9.1`); an upgrade is a reviewed change.

---

## 4. The Catalog (`SDT-HUB-001`)

| Part | What |
|---|---|
| `tools/agent-hub/packs.json` | Hand-written provenance: for every skill folder, the upstream repo, commit, licence, and licence file |
| `tools/agent-hub/agents.json` | Hand-written robot loadouts: each robot's role, workforce, status (`active` / `planned`), skills, and the tasks that build it |
| `tools/agent-hub/hub.py` | `build` (and `build --check`), `audit`, `search`, `show`, `robot`, `cli-check` (compares with `npx skills … --list`) |
| `packages/world-data/schema/agent-hub.schema.json` | Contract `sdt.agent-hub/1` (R20) |
| `packages/world-data/agent-hub/catalog.json` | Generated, deterministic, from **git-tracked files only** (untracked or private files can never appear) |
| `docs/AGENT_HUB.md` | Generated browsable index for GitHub |

Per skill the catalog records: name, description, path, pack, origin (`upstream`, `sdt`, `owner`), source + commit + licence, the task areas that route to it, the robots that carry it, whether it ships helper scripts, whether it is **portable** (no `../` references; 21 skills are not), and whether it is repo-specific.

**Audit rules (CI fails on any):** frontmatter is valid YAML with unique keys, a `name` and a `description`; names are unique; every `SKILL_ROUTER.md` path and every loadout skill exists; every skill folder with third-party content carries its licence (and `NOTICE`) **inside the folder**, so a single-skill install keeps it; no Claude Code hooks, plugin manifests or binary files; the catalog is not stale.

---

## 5. Intake Gate for New Skills (`SDT-HUB-002`)

Skills are instructions that an agent will follow, sometimes with scripts. Installing one from the internet is a supply-chain decision, so:

1. **Fetch into quarantine** (`_desks/hub-quarantine/`, git-ignored): clone at a fixed commit; nothing is executed.
2. **Licence:** allowed only if ADR-014 allows copying (MIT, Apache-2.0, BSD, CC0 or the owner's own work); the licence file must exist.
3. **Static scan:** valid frontmatter; no hooks or plugin manifests; no binaries; every script listed; flags for network calls, global installs, `curl | sh`, credential access, "ignore previous instructions" and similar text; secret-shaped strings.
4. **Report** with the flagged lines.
5. **Owner approval** in the approval tray (ADR-011: new tools and data sources always need the owner).
6. **Adopt:** copy into `.agents/skills/<pack>/` (licence inside the folder), add to `packs.json`, record commit + hash, rebuild the catalog.

**As built (`SDT-HUB-002`, `tools/agent-hub/intake.py`):** `fetch` / `scan` / `adopt` / `updates`. Step 5 is enforced by requiring a **real console** (the Windows console API, not just `isatty`, which also says yes to the null device) and the owner typing the report's 8-character code; the code changes if any file changes after review. This stops background and scripted agents; it cannot stop someone who controls your own terminal. The weekly check also runs as `.github/workflows/hub-updates.yml`.

**Extended by [16 §5](16-REPO-RADAR.md) (`SDT-HUB-006`, 2026-12-11):** batches adopted with one owner code, per-skill reports, mirrored-skill paths, nested skills kept apart, NOTICE carried, rename, exclude, line-exact accepted hits shown to the owner, and media files allowed only when their bytes match their extension (the audit's binary rule follows the same check).

**Updates:** Repo-Gardener runs the update check weekly. An upstream change is treated as a new intake (new content from outside), never auto-adopted; the improvement loop's automatic path (R23) covers only skill text this project authored.

---

## 6. Publishing: Your Repo Is a Skill Source

Because this repo is public, **anyone** can already run `npx skills add Sudeeparyan/Sudeep-DigitalTwin`. The hub makes that safe and honest:

- Every third-party skill folder carries its licence inside it.
- Skills that only work inside this project (`/watch`, `/brag-slim`, the four `sdt-*` skills) are marked `metadata.internal: true`: the CLI hides them from outside discovery (our own installs set `INSTALL_INTERNAL_SKILLS=1`).
- Non-portable skills are labelled in the catalog.
- Whether to **promote** your repo as a skill collection (skills.sh listing, README badge) is your call (`Q20`, default: no).

---

## 7. Robots and Their Loadouts

A loadout is the set of stored skills a robot works with. v1 (hand-written in `agents.json`, from 13 §3.1 and the router):

| Robot | Agent | Loadout (examples) | Status |
|---|---|---|---|
| Opus-01 | `claude` lead | triage, to-spec, tdd, sdt-review, sdt-ship | active |
| Sonnet-Unit | `sonnet` workers | tdd, implement, sdt-qa, sdt-ship | active |
| Gemini-Scout | `gemini` | blender-director, rigging, research | planned (owner starts it) |
| Librarian-L5 | memory | capture, organize-inbox, recall, semantic-search, knowledge-graph | planned in Jarvis (`SDT-JRV-002`) |
| Reel-Scout | video memory | watch | active as `/watch`; schedule in `SDT-JRV-012` |
| Studio-Cam | content | brag-slim, yt-* showcase | `/brag-slim` active; schedule in `SDT-JRV-012` |
| Radar-Owl | research radar | last30days, research | planned (`SDT-JRV-007`) |
| Career-Scout | career | linkedin skills (drafts only) | planned |
| Founder Board | founder | founder-board and founder pack | planned |
| Sentinel | privacy and security | sdt-security-audit, sdt-review | planned |
| Repo-Gardener | repos + hub updates | knowledge-graph, domain-modeling | planned |
| Chrono | simulation chair | founder-board, grilling | planned (`SDT-SIM-003`) |
| Jarvis Prime | principal | recall, grill-me | planned (`SDT-JRV-001`) |

The full lists live in `agents.json` and in `docs/AGENT_HUB.md`. At dispatch time, Jarvis resolves a robot's loadout from the catalog and passes each skill with `skills use` (nothing installed), with the owner-only rules of R22.

---

## 8. In the World

The Agent Office (`SDT-WLD-007`, [13 §7](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)) gets a **skill wall**: one tile per skill, grouped by pack; walking up to a robot lights its loadout; a robot gains a trim level when its harness version rises (13 §3.2). The same data drives a 2D `/hub` page (`SDT-HUB-004`) with search and "which robot knows this". Both read only the public catalog; owner-only knowledge never enters it.

---

## 9. Questions for You

| ID | Question | Default if unanswered |
|---|---|---|
| **Q20** | Promote this repo as a public skill collection (README badge, skills.sh listing)? | No. Licences are kept either way, repo-only skills stay hidden |
| **Q21** | May agents run `npx skills find` (sends search words to skills.sh)? | Only when you ask; generic words only, telemetry off |

---

## 10. Tasks

| ID | Agent | Needs | Pts | Deliverable and "Done when" |
|---|---|---|---:|---|
| **`SDT-HUB-001`** | `claude` | `SDT-RES-004`, `SDT-OPS-008`, `SDT-DATA-001` | 5 | Fix the 2 broken skills; licences into third-party skill folders; internal flags; `agent-hub` contract; `hub.py` (build / audit / search / show / robot / cli-check) with tests; `packs.json`, `agents.json`; generated `catalog.json` + `docs/AGENT_HUB.md`; CI. **Done when:** audit and `build --check` pass in CI; the pinned CLI lists exactly the catalog's installable skills; every router path and loadout skill resolves |
| **`SDT-HUB-002`** | `claude` (high: supply-chain security) | `SDT-HUB-001` | 5 | Intake gate (§5), weekly update check, adapted `find-skills`, `skills-lock.json` for CLI-installed sources. **Done when:** a fixture skill with a hook, a binary, a global-install line or an injection line is rejected with the reason; a clean fixture reaches the approval step and nothing is adopted without approval. **Done 2026-11-29** ([result](../results/SDT-HUB-002.md)) |
| **`SDT-HUB-003`** | `claude` | `SDT-HUB-001`, `SDT-JRV-001` | 3 | Builder agent definitions (`.claude/agents/sonnet-worker.md` and a low-tier worker) and Jarvis loadout dispatch with `skills use`. **Done when:** a dispatched robot gets exactly its loadout, offline test |
| **`SDT-HUB-004`** | `sonnet` | `SDT-HUB-001`, `SDT-WLD-001` | 3 | 2D `/hub` route and the Agent Office skill wall data layer. **Done when:** E2E at 3 viewports; search finds a skill and shows its robots. **Done 2026-11-29** ([result](../results/SDT-HUB-004.md)): `apps/world/src/hub/`, `/hub` + `#hub`; the in-world wall renders from `wallTiles()` with `SDT-WLD-007` |
