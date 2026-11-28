# `_board/`: The Task Board for Sudeep-DigitalTwin

The one way every AI (and the owner) claims, updates and finishes tasks. `BOARD.md` at the repo root is a view of `_board/state.json`, rewritten after every change; **only its Inbox keeps hand edits**.

## Use it

```bash
python C:\Users\sudee\Desktop\Sudeep_digital_twin\Sudeep-DigitalTwin\_board\board.py show            # everything
python C:\Users\sudee\Desktop\Sudeep_digital_twin\Sudeep-DigitalTwin\_board\board.py next --as sonnet # a worker's next task
python C:\Users\sudee\Desktop\Sudeep_digital_twin\Sudeep-DigitalTwin\_board\board.py check           # must print "check: fine"
```

All commands are in the docstring at the top of `board.py` (`next`, `note`, `done`, `block`, `pause`, `add`, `set`, `review`, `ask`, `answer`, `give`, …). Inbox commands work without the lead: `- [ ] give ID AGENT`, `- [ ] top ID`, `- [ ] drop ID`, `- [ ] stopped AGENT`.

## Where it came from (owner question Q7)

`board.py` and `test_board.py` are copied from `C:\Users\sudee\Desktop\ai_world\_board\` (sha256 of the original `board.py`: `2f9f880ac5c082aa…`). **Q7 decision (lead, 2026-11-28): a standalone board in this repo.** The shared `ai_world` board resolves every app's desks under its own root folder, so registering a project that lives outside `ai_world` would have needed code changes on a board that is in daily use. The two boards can be merged later if the owner wants one queue.

The only code change: an optional `config.json` replaces the project settings (title, app, ID prefix, areas, area → agent routing, team). Without it the `ai_world` defaults apply, which is why the original 49 tests still pass untouched.

| File | Committed | What |
|---|---|---|
| `board.py` | yes | The tool (stdlib only) |
| `config.json` | yes | SDT settings: app `SDT` at the repo root, areas from `TASKS.md`, desks `_desks/<agent>/…` |
| `test_board.py` | yes | Original 49 tests (run with defaults) |
| `test_config.py` | yes | Tests of the SDT settings |
| `state.json`, `history.jsonl`, `done.md` | yes, by the lead at checkpoints | The board's truth and log |
| `.lock`, `backups/`, `rejected/` | no (`.gitignore`) | Runtime files |

## Model tiers and parallel workers

`TASKS.md` §1 *Model Tiers* decides which model runs a task. Tasks carry a `tier:high|mid|low` tag. One board agent holds one task, so when the lead runs several Sonnet or Haiku subagents at once, each gets its own board agent (`sonnet2`, `sonnet3`, …, kind `sonnet`) and its own desk `_desks/sonnet/<ID>`; those agents are set to `off` between tasks.

## Git guard

`.githooks/pre-commit` (enable once per clone: `git config core.hooksPath .githooks`):
1. In the main folder only the lead commits (`git -c sdt.lead=1 commit`); desks are free.
2. `private_vault/`, `private_inputs/`, `example_code/`, `_desks/`, `_backup/`, `.env*` (except `.env.example`), `*.pem`, `*.key` are refused even after `git add -f`.
3. Added lines shaped like credentials are refused; the value is never printed. `vendor/` is exempt from this rule only (byte-exact public upstream snapshots whose security tests contain fake keys).

## Tests

```bash
cd _board
python -m unittest test_board test_config      # 53 tests
```
