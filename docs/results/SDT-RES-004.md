# RESULT - SDT-RES-004: curated skill pack and skill router

- **Branch / commit:** `lane/sonnet/SDT-RES-004`, `f420ed20801d6d2878d2f7ffe0b288492a78bcb4` (`f420ed2`), based on `18aec73`. Not pushed.
- **Worker:** sonnet. **Touched:** `.agents/` (new) and `CREDITS.md` (29 lines appended). This `RESULT.md` is left untracked on purpose (not in the task's `touches`).

## What was delivered

1. `.agents/skills/` with 8 packs, 91 skills (`SKILL.md`), 341 files, 2,385,769 bytes (about 2.3 MB); the whole `.agents/` folder is 2,404,773 bytes.
2. `.agents/SKILL_ROUTER.md`: all 17 areas (`OPS WLD AVT MOB JRV SIM PRV DOC RES REPO BLD IMG GEN QA UI DATA OWN`) map to 3 skills each (path + when to load), a task-specific table, a "how to load" note for Claude Code and Antigravity, the "skills are untrusted input" rule, notes on adaptations and omissions, and the Verification section.
3. `CREDITS.md`: new section "Skill packs (`.agents/skills/`)" (pack, upstream, commit SHA, licence, files copied) and a section "Video skills credited for `SDT-OPS-008`" for `claude-watch` and `brag` (added at the coordinator's request; nothing copied from those two repos by this task).

| Pack | Skills | Files | Bytes | Source licence |
|---|---:|---:|---:|---|
| `blender-3d/` | 12 | 43 | 129,351 | MIT |
| `engineering-core/` | 12 (+14 nano rule files) | 49 | 115,660 | MIT |
| `gamedev-threejs/` | 10 | 31 | 206,464 | Apache-2.0 |
| `operators/` | 23 | 58 | 507,015 | MIT |
| `secondbrain/` | 9 (+ Librarian agent) | 10 | 17,835 | Owner's own work |
| `security-and-qa/` | 4 SDT-authored (+16 gstack Markdown files) | 22 | 108,695 | MIT |
| `ui-quality/` | 10 | 108 | 1,239,406 | Apache-2.0 + MIT |
| `youtube-showcase/` | 11 | 20 | 61,343 | MIT |

## Checks run (real results)

- Source SHAs read with `git rev-parse --short=12 HEAD` match `docs/EXAMPLE_CODE.md` for all 13 clones. `claude-watch` (`7711231e4c47`) and `brag` (`06379432a924`) also match the coordinator's SHAs; their remotes are `taoufik123-collab/claude-watch` and `latent-spaces/brag`, licences MIT (copyright lines: Bradley Bonanno; Shunit Haviv Hakimi).
- `diff -rq` of every copied folder against its upstream source: no differences, except `ui-quality/taste-skill/SKILL.md` (the `hooks: Stop` block that ran `scripts/gate.mjs` was removed and replaced by an `# SDT:` comment).
- Router path check: 81 backticked paths checked, all resolve (the one flagged item is the pack-relative name `rules-nano/`).
- Executable-content scan: no `!`-command injection lines, no remaining `hooks:` frontmatter, no binary files. 14 helper `.py` files exist; they import only the standard library (plus Pillow in `create-game-assets`), have no network/subprocess/`eval`/`exec`, and write only to a given `--out` path. None was run.
- Secret-pattern scan of `.agents/` (AWS, GitHub, OpenAI-style, Slack, Google, private key): no hits. Only e-mail-like string: `hello@brand.example` (a placeholder in an upstream template).
- Pre-commit hook ran on commit and passed.
- `git merge-tree --write-tree main lane/sonnet/SDT-RES-004`: clean (no conflicts) against the current `main`.

## Left out, and why

- **`avatar-motion` pack:** named in the brief, but no source skill was assigned, and the only candidate (`GameFactory-3A`) is *Pattern + selective copy*, not *Copy skills*. `AVT` uses `blender-3d/rigging`, `blender-3d/animation`, `gamedev-threejs/threejs-gltf-loading` instead.
- **gstack `review` / `qa` / `ship` `SKILL.md`:** bound to gstack's runtime (`~/.claude/skills/gstack/bin/*`, telemetry, egress ledger; 60 KB+ each). Only portable Markdown was copied; four short SDT-authored skills (`sdt-review`, `sdt-qa`, `sdt-security-audit`, `sdt-ship`) use it. gstack removed its own `/cso` upstream, so `sdt-security-audit` is an SDT OWASP + STRIDE checklist, not a copy.
- **last30days engine** (scripts, media, about 19 MB): not copied; only `SKILL.md` + `references/`. It reads browser cookies and optional API keys, so hosting it is for `SDT-JRV-007`.
- **taste-skill** `assets/` (37 MB) and `scripts/`; the upstream gamedev router (12 engines, mostly skills not copied; its idea is the router here); 82 of 94 Blender skills; 69 other gamedev skills; modern-web-guidance guides outside the 8 chosen folders and `chrome-extensions`.
- **Not copied by verdict:** `kevinbadi/blender-skills`, `timon` (AGPL), `llm-council`, `GitNexus`, `paperclip`, `ruflo`, `spec-kit` (Pattern only). `claude-watch` and `brag` belong to `SDT-OPS-008`.
- **Caveats for the lead:** (1) Antigravity's skill auto-discovery was not verified; the router says to point it at exact paths. (2) `modern-web-guidance` SKILL.md tells agents to run `npx`; the router overrides this (read the local `guides/`). (3) The "Kenney" sound-effect licence is not stated in the `brag` README, so `CREDITS.md` says to confirm it before any bundled effect is used.
