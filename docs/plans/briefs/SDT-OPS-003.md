# Task Brief — `SDT-OPS-003`: Monorepo Workspaces & CI Pipeline

- **Task ID:** `SDT-OPS-003`
- **Milestone:** `SDT-M0`
- **Assigned Agent:** `claude`
- **Prerequisite:** `SDT-OPS-001` merged (`IMPLEMENTATION: ON`)
- **Allowed `touches`:** `package.json` (root), `pyproject.toml` (root), `.github/workflows/`, `.nvmrc`, `.python-version`

---

## Goal
Initialize the unified npm + uv workspace manifests and baseline GitHub Actions CI workflow so every Sprint 1+ PR automatically runs verification, tests, and privacy scans.

## Steps
1. Pin Node (`24` in `.nvmrc`) and Python (`3.12` in `.python-version`).
2. Create root `package.json` (`apps/*`, `packages/*` workspaces) and root `pyproject.toml` (`services/*` uv workspace).
3. Add `.github/workflows/ci.yml` running workspace verify, `pytest`, and `privacy-scan` checks.

## Verification ("Done when")
- CI workflow passes cleanly on the empty/initial workspace layout.
