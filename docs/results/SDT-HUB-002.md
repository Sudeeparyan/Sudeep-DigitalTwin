# Result — `SDT-HUB-002`: Intake Gate for Outside Skills + Update Check

- **Agent:** `claude` (lead, Sonnet 5.5; the brief's tier is high) · **Date:** 2026-11-29 · **Branch:** `task/SDT-HUB-002`
- **Design:** [15 §5](../plans/15-AGENT-HUB.md) · ADR-016, `AGENTS.md` R26

## What changed

| Path | What |
|---|---|
| `tools/agent-hub/intake.py` | `fetch` (one commit into git-ignored `_desks/hub-quarantine/`, git hooks off, symlinks recorded), `scan`, `adopt`, `updates` |
| `tools/agent-hub/tests/test_intake.py` | 22 tests (offline) |
| `.agents/skills/agent-hub/find-skills/` | The CLI's `find-skills` (MIT), adapted to search-and-propose only; it passes the gate itself |
| `packs.json`, `agents.json`, router, CREDITS | `agent-hub` pack; Repo-Gardener carries `find-skills`; catalog now 94 skills |
| `.github/workflows/hub-updates.yml` | Weekly read-only update check into the run summary |

**Rejects:** unknown or restricted licence; hooks (folders, frontmatter, event JSON); plugin manifests; symlinks; binaries; files over 1 MB; global or unconfirmed installs; pipe-to-shell; prompt-injection phrases; hidden bidi/zero-width/tag characters; credential shapes. **Flags** (owner reads): scripts, network calls, running commands, credential access, install text, name already stored.

**Approval:** `adopt` rescans, refuses if anything changed since review, needs a real console and the owner typing the report's 8-character code, then copies the skill with its licence inside the folder, records upstream commit and the CLI-compatible content hash in `packs.json`, and asks for a catalog rebuild.

## Checks (real output)

```text
$ python -m unittest discover -s tools/agent-hub/tests   -> Ran 43 tests OK (21 hub + 22 intake,
    incl. the four done-when rejections and the skills CLI README's hash test vectors)

$ intake.py fetch vercel-labs/skills --skill find-skills       -> REJECTED
    SKILL.md:100: global-install; SKILL.md:100: auto-yes-install        (exit 1)
$ intake.py fetch mattpocock/skills --skill tdd                -> needs owner approval
    flags: name already stored; mocking.md: network, reads-credentials
$ intake.py adopt <that folder> --pack test-pack
    Git Bash with </dev/null, with a piped code, and the PowerShell agent tool: all refused, nothing written
$ intake.py updates   -> 14 upstreams; 1 moved: mvanhorn/last30days-skill 5aabbc227096 -> 2107c767942a
$ hub.py audit        -> ok: 94 skills, 13 robots
```

## Bug found in this task

The first version used `sys.stdin.isatty()`. On Windows that is **true for the null device**, so a background run passed the "interactive" check; it only failed because reading input hit end-of-file. Now the Windows console API (`GetConsoleMode`) decides, `EOFError` counts as "not adopted", and two tests cover the null device and pipes.

## Limits

The console check stops agents running in the background or through tools. It cannot stop someone who controls your own terminal. The static scan catches known patterns; **read the skill before you adopt it.** `last30days` has a newer upstream version, not taken (needs a fresh intake and your review).
