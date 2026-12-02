# Result — `SDT-OPS-006`: Production Deploy Workflow & Root README Update

- **Task ID:** `SDT-OPS-006`
- **Branch:** `task/SDT-OPS-006`
- **Deliverables:**
  - `.github/workflows/deploy-prod.yml`
  - `README.md`
  - `docs/results/SDT-OPS-006.md`

## Summary

Implemented the owner-gated production deployment workflow (`.github/workflows/deploy-prod.yml`) and updated root `README.md`:
- **Manual `workflow_dispatch` Only (`Q9`):** Never auto-deploys on push or PR; requires `dry_run=false`, `confirm_owner_signoff == "APPROVE-PROD"`, and approval on the protected GitHub Environment `production`.
- **6 Release Gates:** Gate 0 (owner sign-off phrase), Gate 1 (`npm ci` + `npm run verify`), Gate 2 (`npm run privacy:scan -- apps/world/dist`), Gate 3 (`node apps/world/scripts/ui-quality.mjs --static-only`), Gate 4 (`hub.py audit` + `build --check` with telemetry disabled), Gate 5 (post-build zero-forbidden-artifact check), plus defense-in-depth re-scan before publish and live URL smoke + privacy check after publish.
- **Root `README.md`:** Updated with verified architecture metrics, quick-start & full verification commands, deploy runbook links, and the 4 human-only owner steps (`SDT-OWN-001`–`SDT-OWN-004`).

## Verification Commands & Exact Outputs

### 1. Workflow YAML & Q9 Gate Validation
```text
$ uv run python -c "import yaml, pathlib; d = yaml.safe_load(pathlib.Path('.github/workflows/deploy-prod.yml').read_text(encoding='utf-8')); on_cfg = d.get('on') or d.get(True); assert list(on_cfg.keys()) == ['workflow_dispatch']; assert 'confirm_owner_signoff' in on_cfg['workflow_dispatch']['inputs']; assert d['jobs']['deploy-production']['environment']['name'] == 'production'; print('YAML OK:', list(d['jobs'].keys()), 'triggers=', list(on_cfg.keys()))"
YAML OK: ['release-gates', 'deploy-production'] triggers= ['workflow_dispatch']
```

### 2. Privacy Scan
```text
$ node scripts/privacy-scan.mjs .github/workflows/deploy-prod.yml README.md
privacy-scan: PASS, 2 file(s) scanned in .github/workflows/deploy-prod.yml, README.md, 0 findings, 0 allowlisted.
```
