# Task Brief — `SDT-OPS-002`: Download & Vendor the 4 Mandatory Core Repositories

- **Task ID:** `SDT-OPS-002`
- **Milestone:** `SDT-M0`
- **Assigned Agent:** `claude`
- **Prerequisite:** `SDT-OPS-001` merged (`IMPLEMENTATION: ON`), `Q2` confirmed
- **Allowed `touches`:** `vendor/`

---

## Goal
Download and vendor the 4 required `Sudeeparyan` repositories into `vendor/` using `git subtree add --prefix vendor/<name> <url> <branch> --squash` ([ADR-002](../10-ARCHITECTURE-DECISIONS.md)), recording SHAs, fork upstreams, licences, and tree hashes in `vendor/MANIFEST.json`.

## Steps
1. Run `git subtree add --squash` for:
   - `https://github.com/Sudeeparyan/SecondBrain.git` (`main`) → `vendor/SecondBrain/` *(public template/engine only; personal notes live strictly in git-ignored `private_vault/SecondBrain/`)*
   - `https://github.com/Sudeeparyan/OpenJarvis.git` (`main`) → `vendor/OpenJarvis/` *(fork upstream: `open-jarvis/OpenJarvis`)*
   - `https://github.com/Sudeeparyan/billion-context.git` (`master`) → `vendor/billion-context/` *(fork upstream: `ranxianglei/billion-context`)*
   - `https://github.com/Sudeeparyan/sudeeparyan.github.io.git` (`main`) → `vendor/portfolio-legacy/`
2. Generate `vendor/MANIFEST.json` with `repo_url`, `branch`, `commit_sha`, `upstream_parent`, `license`, and `tree_sha256`.

## Verification ("Done when")
- All 4 trees exist under `vendor/`; `MANIFEST.json` SHAs match `git ls-remote`.
- No `.env`, API keys, or personal vault files exist inside `vendor/`.
