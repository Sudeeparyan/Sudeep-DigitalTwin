# RESULT — `SDT-OPS-001`: Board, Git Guards, Desks

- **Agent:** `claude` (high tier) · **Branch:** `task/SDT-OPS-001` · **Date:** 2026-11-28
- **Convention (new):** results live in `docs/results/<ID>.md`, so parallel branches never collide on a root `RESULT.md`.

## What was done
- `_board/board.py` copied from `ai_world` (sha256 `2f9f880ac5c082aa216794be64004037b2a258a10ffba7cea41c6319911eff8e`) + optional `config.json` loader and a configurable title. Q7 answered: standalone board ([_board/README.md](../../_board/README.md)).
- `_board/config.json`: app `SDT` at the repo root, 17 areas and routing from `TASKS.md`, team `claude` / `gemini` / `sonnet` (+ one-shot `sonnet2`–`sonnet5` for parallel subagents).
- Board seeded from `TASKS.md`: 8 milestones, **70 tasks** with needs, touches, briefs and `tier:` tags; Q1–Q14 with defaults. Sprint 0 and the first Sprint 1 tasks are `ready`; later sprints are `todo` until their briefs exist.
- Briefs added: `SDT-DATA-001`, `SDT-DATA-002`, `SDT-DATA-003`, `SDT-QA-001`. `SDT-DATA-001` moved to `claude` (contracts are high tier).
- `.githooks/pre-commit` + `git config core.hooksPath .githooks`; `.gitignore` extended for board runtime files.
- Desks: `_desks/gemini/Sudeep-DigitalTwin` (detached at `main`), `_desks/sonnet/SDT-RES-00{1,2,5,6,7}` (one per running research task).
- The hand-written `BOARD.md` was moved to `_backup/2026-11-28-cleanup/BOARD.hand-written.md` (the board's `init` requires that); its inbox was carried over, and it stays in git history at commit `6b8b240`.

## Verification (real output)

```text
$ cd _board && python -m unittest test_board
Ran 49 tests in 193.622s
OK

$ python -m unittest test_config -v
test_area_routing_matches_tasks_md ... ok
test_ids_use_the_sdt_prefix ... ok
test_one_app_and_team ... ok
test_worker_desk_and_brief_paths ... ok
Ran 4 tests
OK

$ python _board/board.py check
check: fine

== T1 plain add of private file:
The following paths are ignored by one of your .gitignore files: private_vault
== T2 forced add + commit:
pre-commit: refused, these paths must never be committed (AGENTS.md R16):
  private_vault/dummy.txt
== T3 credential-shaped line:
pre-commit: refused, staged lines look like credentials in:
  tmp_fake_key.txt
== T4 main-folder commit without lead flag:
pre-commit: this is the main folder; only the lead commits here (git -c sdt.lead=1 commit).
```

All four test files were removed after the run.

## Done-when checklist
- [x] `board.py check` exits 0
- [x] Staging a dummy file in `private_vault/` is refused by `.gitignore` and by the hook (even with `-f`)
- [x] Desks exist; workers commit only in desks
