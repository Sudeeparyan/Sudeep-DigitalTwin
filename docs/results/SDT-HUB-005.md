# Result — `SDT-HUB-005`, `SDT-HUB-006`, `SDT-HUB-007`: Repo Radar, intake batches, project installs, first harvest

- **Agent:** `claude` (lead, Opus 5.5, high tier) · **Date:** 2026-12-11 · **Branch:** `task/SDT-HUB-005` (one branch for the three tasks: each builds on the one before, and they were done in one sitting; separate commits)
- **Design:** [16](../plans/16-REPO-RADAR.md) · extends [15](../plans/15-AGENT-HUB.md) §5 · `AGENTS.md` R16, R24, R26

## What changed

| Path | What |
|---|---|
| `tools/agent-hub/radar.py`, `needs.json` | `sources` / `scan` / `harvest` / `new` / `queue`; GitHub through `gh` only, cache per repo and commit, retries on GitHub's 502s |
| `tools/agent-hub/intake.py` | `adopt-batch` (one code), per-skill reports, `path`, nested skills apart, NOTICE, rename, `exclude`, line-exact `accept`, media by signature, every match checked, Windows long paths and locked-rename fallback |
| `tools/agent-hub/install.py`, `hub.py install` | project installs: `hub-inputs.json` → skills, `hub-lock.json`, `HUB_INPUTS.md`, `--check`, `--update`, uncommitted-hub warning |
| `tools/agent-hub/hub.py` | audit admits fonts, images and sounds only when their bytes match the extension |
| `.agents/skills/video-studio/video-studio`, `harness/team-orchestration`, `agent-hub/repo-radar` | our own skills (ideas credited in `CREDITS.md`) |
| `tools/agent-hub/radar/picks.json`, `seen.json`, `docs/radar/HARVEST.md` | first harvest: picks with 15 read-and-accepted hits; stars marked harvested |
| `.github/workflows/hub-updates.yml` | weekly step: stars not harvested yet |
| tests | `test_radar.py` (14), `test_install.py` (9), `test_intake.py` +17, `test_hub.py` +1 |

## Checks (real output)

```
$ uv run --no-project --with pyyaml==6.0.3 python -m unittest discover -s tools/agent-hub/tests
Ran 84 tests in 7.8s
OK

$ uv run tools/agent-hub/hub.py audit
ok: 97 skills, 13 robots; frontmatter, names, licences, router, loadouts, no hooks/binaries
$ uv run tools/agent-hub/hub.py build --check
up to date: 97 skills, 13 robots

$ uv run tools/agent-hub/radar.py sources
73 public stars, 236 public own repos (139 forks) for Sudeeparyan
$ uv run tools/agent-hub/radar.py scan
scanned 240 repos, 3 errors            # the 3 are empty repositories
$ uv run tools/agent-hub/radar.py harvest --as-of 2026-12-11 --update-seen
226 repos, 3170 capabilities, 3060 new; 73 new star(s). Wrote docs/radar/HARVEST.md
  (summary line: 14 peer project(s) read but not named (Q13))

$ uv run tools/agent-hub/radar.py queue
20 skill(s) ready for the owner, 0 rejected by the gate
Owner, in your own terminal: uv run tools/agent-hub/intake.py adopt-batch "...\_desks\hub-quarantine\batch-2026-12-11.json"
  (first run before the gate changes: 10 ready, 10 rejected: 6 for media files, 5 for install advice printed
   for the person, 2 for security text quoting attacks; every hit was read before it was accepted or excluded)

$ uv run tools/agent-hub/hub.py install --into <scratch git project>     # hub-inputs.json: pack video-studio + 2 skills, 2 dests
installed 6, updated 0, unchanged 0 into ...\demo-project (.claude/skills, .agents/skills); wrote HUB_INPUTS.md and hub-lock.json
$ uv run tools/agent-hub/hub.py install --into <scratch git project> --check
0 of 6 not in step with the hub          (exit 0)

$ npm run privacy:scan
privacy-scan: PASS, 79 file(s) scanned in apps/world/dist, 0 findings, 0 allowlisted.
leak check over HARVEST.md, seen.json, picks.json: 16 anonymous peer names → 0 found; 17 private repo names → 0 found
```

## Not done here (needs the owner)

- **Adopting the 20 skills** needs the owner's code in a real terminal (R26); an agent cannot approve its own intake.
- **AI_Video_Generator** is paused by its own `AGENTS.md` (since 2026-11-22). Its `hub-inputs.json`, the install and the first `video-studio` video wait for the owner's restart decision.
- The weekly new-star step runs on GitHub with the workflow token; check its first run summary after the merge.
