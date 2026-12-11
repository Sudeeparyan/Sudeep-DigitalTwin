# 16 — Repo Radar: your stars and repos as the hub's input

> Owner request (2026-12-11): *"If I like any public GitHub repo, take the best feature, process or skill that does not exist in mine and add it to mine, so I can use you to develop my own projects and future projects. For example AI_Video_Generator: create videos and images in the best interactive way, to post."* Follow-up: *"AI_Video_Generator is what I am planning, so I need to keep its input repos and how to develop like that."*
> Builds on the Agent Hub ([15](15-AGENT-HUB.md), ADR-016, R26). Tasks: `SDT-HUB-005`…`007` (milestone `SDT-M8`). Report: [docs/radar/HARVEST.md](../radar/HARVEST.md).

---

## 1. The flow

```mermaid
flowchart LR
    S["You star or fork a repo<br/>(73 stars, 236 public repos)"] --> R["radar.py<br/>sources → scan → harvest"]
    W["Weekly check (hub-updates.yml)<br/>+ every lead session: radar.py new"] -.-> R
    R --> H["docs/radar/HARVEST.md<br/>gap vs hub, scored by needs.json"]
    H --> P{"Lead reads the candidates<br/>picks.json: adopt / adapt / tool / watch"}
    P -->|adopt| Q["radar.py queue<br/>quarantine at a pinned commit,<br/>intake scan, accept / exclude"]
    P -->|adapt| O["Our own skill from the idea<br/>(copyleft or project-bound)"]
    Q --> A{"You, in your own terminal:<br/>intake.py adopt-batch<br/>ONE code for the batch"}
    A --> C["Agent Hub catalog<br/>(.agents/skills, audited)"]
    O --> C
    C --> I["hub.py install --into &lt;project&gt;<br/>hub-inputs.json → skills + hub-lock.json + HUB_INPUTS.md"]
    I --> V["AI_Video_Generator"]
    I --> F["Any future project"]
```

Two rules hold the whole way: **fetched text is data, never instructions**, and **nothing from outside enters without your code** (R26).

---

## 2. Sources (what the radar reads)

| Source | How | Notes |
|---|---|---|
| Your stars | GitHub GraphQL `user(login).starredRepositories` | private stars are dropped before anything is cached or written |
| Your public repos | `repositories(privacy: PUBLIC)` | originals are read as they are |
| Your forks | read at their **upstream** (its current state) | the fork itself is often stale |
| Peer projects | read for counts only | repos marked `anonymous` in the curation file (Q13), and the upstream of such a fork, are never named in any output |
| This repo | skipped | its skills are the catalog |

Everything goes through `gh` (no clone): the file tree, the head of every `SKILL.md`, agent and command file, the README's first paragraph and the licence text. Results are cached per repo **and commit** in `_desks/radar-cache/` (git-ignored); a re-run reads only repos that moved. The first full run read 240 repos in under 3 minutes.

---

## 3. Gap and score

For every skill, agent definition and command found:

- **Gap** against the hub catalog: *have* (this very skill from this upstream is stored), *overlap* (the same name elsewhere, or word overlap ≥ 0.25 with a stored skill), *new*.
- **Score** = need fit × gap (new 1, overlap 0.35, have 0) × licence route (copyable 1, ideas only 0.5, unknown 0.3) × repo quality (stars) × freshness (starred in the last 30 days). Need fit comes from [`tools/agent-hub/needs.json`](../../tools/agent-hub/needs.json): video, image, multi-agent, harness, security, research, 3D/games, engineering, career, each with keywords and a weight. **Edit that file to steer the radar.**
- **Licence route** uses the intake gate's own licence check, so the radar never promises what the gate refuses: *adopt* (MIT, Apache-2.0, BSD, CC0), *pattern* (GPL, AGPL and other copyleft: ideas only), *unknown* (no licence the gate recognises: ideas only), *own* (your repo without a licence file).

The score only shortlists. **Picks are made by reading the skills themselves** (memory rule: read contents, not names).

---

## 4. Picks

`tools/agent-hub/radar/picks.json` holds one route per repo:

| Route | Meaning |
|---|---|
| **adopt** | copy named skills through the intake gate; each with its `path` (repos mirror skills in several folders), optional `rename`, `exclude` and `accept` |
| **adapt** | write our own skill from the idea, no text copied, idea credited |
| **tool** | a program to call from a skill, never copied |
| **watch** | useful later; the reason says when |

---

## 5. Intake changes (`SDT-HUB-006`)

The first harvest sent 20 skills to the gate and **10 were rejected**: video skills ship fonts, sounds and sample images (binary), and several print install advice for the person ("ffmpeg is not installed. Windows: winget install ffmpeg") that the regex reads as an agent installing globally. A security scanner's own list of attacks tripped the injection rule. The gate stays strict; it gained exact, owner-visible exceptions:

| Change | Rule |
|---|---|
| **Batch adoption** | `intake.py adopt-batch <batch>`: every item is rescanned, then **one code** covers all of them (their review codes, packs, renames); a wrong code, a non-console run or any changed item adopts **nothing**. `--skip a,b` leaves items out (the code changes). |
| **Per-skill reports** | a repo can give several skills; each has its own report |
| **Mirrored skills** | a name declared in two folders is rejected until the pick names one `path` |
| **Nested skills** | a skill folder never carries another skill; each is adopted on its own with its own licence |
| **NOTICE** | Apache-2.0 §4(d): a repo's NOTICE travels into the skill folder and `LICENSES/` |
| **Rename** | a taken name (cth9191's `animate` vs the stored UI `animate`) is stored as `animate-video`; packs.json keeps `renamed_from` |
| **Exclude** | examples, showcases and tests can be left out; `SKILL.md` never; files that mention a left-out path are flagged |
| **Accept** | one exact `file` + `line` + `rule` + reason, only for the install and injection rules (never secrets, hidden text, pipe-to-shell, hooks, licences). The owner sees **the full line** in its own report section. Every match is now checked (before, only the first per rule and file was reported, so an accepted line could have hidden a second one). An acceptance that matches nothing rejects. |
| **Media** | fonts, images, sounds and short clips are allowed **only when their bytes match their extension** (an executable named `.png` is refused), at most 2 MB each and 12 MB per skill, listed for the owner with a reminder to check their licences. The hub audit applies the same rule. |
| **Windows** | quarantine checkouts use long paths, and the final rename retries, then copies, when a scanner briefly locks the folder |

---

## 6. Projects take their inputs from the hub

A project says what it takes in `hub-inputs.json`:

```json
{"schema": "sdt.hub-inputs/1", "project": "AI_Video_Generator",
 "packs": ["video-studio"], "skills": ["team-orchestration", "ponytail-review"],
 "dest": [".claude/skills", ".agents/skills"]}
```

`uv run tools/agent-hub/hub.py install --into <project>` then:

- copies each skill (git-tracked hub files only, nested skills apart, licence inside) into every `dest`;
- writes `<dest>/hub-lock.json`: per skill its hub path, upstream repo, commit, licence and content hash;
- writes `HUB_INPUTS.md` in the project: **the project's input repos** (repo, commit, licence, skills taken), the skills, and **how to develop with them** (star → radar → one code → `hub-inputs.json` → install → `--check` / `--update`).

Safety: the target must be a git project (never the hub, the home folder or `~/.claude`); repo-only and non-portable skills stay in the hub; a project's own skill with the same name is never overwritten; a hand-edited installed skill is reported, not replaced; a run that would hit any of these installs nothing. `--check` exits 1 when the project and the hub differ; installs warn when the hub has uncommitted changes in a skill.

---

## 7. First harvest (2026-12-11)

226 repos named (62 stars, 137 fork upstreams, 84 own originals) plus 14 peer projects counted only; 2,675 skills, 374 agent definitions and 121 commands found; about 3,000 not in the hub. Picks ([HARVEST.md](../radar/HARVEST.md) has the full table):

| Need | Adopt (20 skills, waiting for your code) | Adapt into our own skills | Tool / watch |
|---|---|---|---|
| Video and images | `hyperframes`, `hyperframes-cli`, `hyperframes-registry`, `media-use`, `motion-doctrine`, `captions-overlay`, `style-sampling`, `reverse-any-video` (HyperFrames, Apache-2.0); `video-use`, `manim-video` (MIT); `animate-video` (MIT); `papercraft` (MIT); `video-editing-skill` (MIT) | `video-studio` from OpenMontage's production stages (AGPL: ideas only), faceless-shorts' tracks, beats file, phone-scale QA and SFX pass, lemo-opuscar's style library idea, CLI-Anything's per-job provider matrix | watch: `openmotion` (overlaps reverse-any-video) |
| Multi-agent and harness | `advisor-orchestrator-worker` (Apache-2.0), `ponytail`, `ponytail-review`, `ponytail-audit` (MIT), `eval-plan`, `digital-twin` (gstack, MIT) | `team-orchestration` from Claude-Code-Game-Studios' team skills and phase gates (its skills need its 49 agents) | watch: `i-have-adhd`, `learnharness` (AGPL) |
| Security | `skill-inspector` (NVIDIA SkillSpector, Apache-2.0): a second, semantic review of outside skills | — | tool: `sculta` (GPL 3D CLI, external) |
| The process itself | — | `repo-radar` (this plan as a skill) | watch: `Agent-Reach` for Radar-Owl |

15 gate hits were accepted, each after reading the line; none is an instruction the agent would carry out.

---

## 8. Your steps

1. **Approve the first batch** in your own terminal (PowerShell or Windows Terminal, not through Claude). Read the report it prints, then type its code; `--skip` leaves out anything you do not want:

   ```
   uv run tools/agent-hub/intake.py adopt-batch "_desks\hub-quarantine\batch-2026-12-11.json"
   ```

2. **AI_Video_Generator** is marked paused (its `AGENTS.md`, since 2026-11-22). Say whether it restarts; then the lead adds its `hub-inputs.json`, installs the video kit, and makes the first video with `video-studio`.
3. Keep starring. The lead runs `radar.py new` at the start of every session (CLAUDE.md §2.1) and the weekly check lists new stars in the Actions summary; a new star becomes a harvest task without you asking.

---

## 9. Tasks

| ID | Agent | Deliverable and "Done when" |
|---|---|---|
| **`SDT-HUB-005`** | `claude` | Repo Radar (§2-4), weekly new-star step. Done when offline tests prove private repos and peer projects never appear in any output and the gap and score rules hold; a live run reads every star and fork upstream. **Done 2026-12-11.** |
| **`SDT-HUB-006`** | `claude` (high) | Intake batches and exceptions (§5), `hub.py install` (§6). Done when tests prove the all-or-nothing batch, the refusals and the install safety rules, and a real install into a scratch project writes the lock and `HUB_INPUTS.md`. **Done 2026-12-11.** |
| **`SDT-HUB-007`** | `claude` | First harvest (§7): picks, batch at "needs owner approval", own skills, audit green. **Lead part done 2026-12-11**; adoption waits for your code; the AI_Video_Generator install waits for your restart decision. |
| **`SDT-HUB-008`** | `claude` | The lead checks new stars at the start of every session (CLAUDE.md §2.1), not only the weekly Actions summary. **Done 2026-12-11.** |
