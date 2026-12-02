# Result — `SDT-OPS-005`: Owner-Gated Preview Deploy (ADR-003, Q8, Q9)

- **Task ID:** `SDT-OPS-005`
- **Branch:** `task/SDT-OPS-005`
- **Deliverables:**
  - `.github/workflows/deploy-preview.yml`
  - `docs/runbooks/deploy.md`
  - `docs/results/SDT-OPS-005.md`

---

## Summary of Changes

1. **`.github/workflows/deploy-preview.yml`**
   - Triggered **strictly via manual `workflow_dispatch`** (never auto-deploys on `push`, `pull_request`, or `schedule`) with inputs:
     - `target_host`: `github-pages` (default) | `cloudflare-pages` | `vercel`
     - `dry_run`: boolean (default `true`)
   - Least-privilege permissions: `contents: read` on `verify-and-build`; `contents: read`, `pages: write`, `id-token: write` scoped strictly to `deploy-preview`.
   - Owner sign-off gate (Q9): `deploy-preview` requires GitHub Environment `preview` approval and runs only when `dry_run == false`.
   - Five mandatory pre-deploy hard gates in `verify-and-build` (any failure aborts before artifact upload and blocks `deploy-preview`):
     1. `npm ci --no-audit --no-fund` + `npm run verify` (`tsc`, `vitest`, `vite build`, `codegen:check`)
     2. `npm run privacy:scan -- apps/world/dist` (zero findings required; explicit path so missing `dist` cannot pass silently)
     3. `node apps/world/scripts/ui-quality.mjs --static-only` (note: verified exact CLI flag in `apps/world/scripts/ui-quality.mjs:380` is `--static-only`)
     4. `uv run --quiet tools/agent-hub/hub.py audit` & `build --check` with `DISABLE_TELEMETRY=1`, `DO_NOT_TRACK=1`
     5. Post-build smoke check confirming `apps/world/dist/index.html`, `#root`, compiled JS bundles, and zero `.env*`, keys/certs, vault shards, SQLite DBs, symlinks, or private folder names
   - Defense-in-depth re-verification: `deploy-preview` re-runs `node scripts/privacy-scan.mjs apps/world/dist` and `test -s apps/world/dist/index.html` after downloading the verified artifact before publishing to GitHub Pages, Cloudflare Pages, or Vercel (preview only, never `--prod`).
2. **`docs/runbooks/deploy.md`**
   - Full operational runbook covering ADR-003 Option A topology (static public world + local/Tailscale owner Jarvis backend), Q8/Q9 owner approval policy, GitHub `preview` environment and per-host secret setup, local pre-flight, dry-run → live preview workflow, planted-canary abort verification drill, and per-host rollback/takedown procedures.

---

## Verification Commands & Real Outputs

### 1. YAML Syntax & Workflow Structure Validation (`yaml.safe_load`)

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
uv run --quiet --no-project --with pyyaml==6.0.3 python -c "
import yaml, pathlib
doc = yaml.safe_load(pathlib.Path('.github/workflows/deploy-preview.yml').read_text(encoding='utf-8'))
on_cfg = doc.get(True) or doc.get('on')
assert list(on_cfg.keys()) == ['workflow_dispatch']
inputs = on_cfg['workflow_dispatch']['inputs']
assert set(inputs['target_host']['options']) == {'github-pages', 'cloudflare-pages', 'vercel'}
assert inputs['dry_run']['type'] == 'boolean' and inputs['dry_run']['default'] is True
deploy_job = doc['jobs']['deploy-preview']
assert deploy_job['environment']['name'] == 'preview'
assert deploy_job['permissions'] == {'contents': 'read', 'pages': 'write', 'id-token': 'write'}
assert doc['jobs']['verify-and-build']['permissions'] == {'contents': 'read'}
print('YAML parse & structure assertions: PASS')
print('  triggers:', list(on_cfg.keys()))
print('  target_host options:', inputs['target_host']['options'])
print('  dry_run default:', inputs['dry_run']['default'])
print('  jobs:', list(doc['jobs'].keys()))
print('  deploy-preview environment:', deploy_job['environment']['name'])
print('  deploy-preview permissions:', deploy_job['permissions'])
"
```

Output (exit code `0`):
```text
YAML parse & structure assertions: PASS
  triggers: ['workflow_dispatch']
  target_host options: ['github-pages', 'cloudflare-pages', 'vercel']
  dry_run default: True
  jobs: ['verify-and-build', 'deploy-preview']
  deploy-preview environment: preview
  deploy-preview permissions: {'contents': 'read', 'pages': 'write', 'id-token': 'write'}
```

### 2. Planted-Canary Abort Proof (`scripts/privacy-scan.mjs`)

```powershell
$scratch = ".tmp-canary-drill"
New-Item -ItemType Directory -Path $scratch -Force | Out-Null
try {
  $token = node -e "const d = JSON.parse(require('fs').readFileSync('scripts/privacy-canaries.json','utf8')); console.log(d.canaries[0].token);"
  Set-Content -Path (Join-Path $scratch "index.html") -Value "<!doctype html><html><body>$token</body></html>" -Encoding utf8
  node scripts/privacy-scan.mjs $scratch
  Write-Host "EXIT_CODE=$LASTEXITCODE"
} finally {
  Remove-Item -Recurse -Force $scratch -ErrorAction SilentlyContinue
}
```

Output (privacy-scan exit code `1` — hard-aborts deploy):
```text
.tmp-canary-drill/index.html:1: canary/vault-note (col 29) "SDT-..."
privacy-scan: FAIL, 1 finding(s) in 1 file(s) of 1 scanned in .tmp-canary-drill (0 allowlisted). Do not publish this build (AGENTS.md R16).
EXIT_CODE=1
```

### 3. Pre-Deploy Verification Gates (Local Dry-Run)

#### Gate 1 — `npm.cmd run verify`
```text
> @sdt/world@0.1.0 check: tsc -p tsconfig.json --noEmit -> PASS
> @sdt/world@0.1.0 test: vitest run -> Test Files 20 passed (20), Tests 159 passed (159)
> @sdt/world@0.1.0 build: vite build -> 139 modules transformed, built in 3.81s (apps/world/dist/)
> @sdt/world-data@0.0.0 verify: node scripts/codegen.mjs --check -> codegen:check: generated/ matches 19 schemas (40 files)
```

#### Gate 2 — `npm.cmd run privacy:scan -- apps/world/dist`
```text
privacy-scan: PASS, 77 file(s) scanned in apps/world/dist, 0 findings, 0 allowlisted.
```

#### Gate 3 — `node apps/world/scripts/ui-quality.mjs --static-only`
```text
== Phase 1: Design Token WCAG 2.1 AA Contrast ==
  PASS 19 semantic palette pairs checked (0 failure(s))
== Phase 2: Static Anti-Slop Scan ==
  PASS 26 file(s) scanned across apps/world/src/hud, apps/world/src/portfolio2d, apps/world/src/hub -> 0 error(s), 9 tracked baseline waiver(s)
UI QUALITY GATE: PASS
```

#### Gate 4 — `uv run --quiet tools/agent-hub/hub.py audit` & `build --check` (`DISABLE_TELEMETRY=1`, `DO_NOT_TRACK=1`)
```text
ok: 94 skills, 13 robots; frontmatter, names, licences, router, loadouts, no hooks/binaries
up to date: 94 skills, 13 robots
```

#### Gate 5 — Post-Build Smoke Check on `apps/world/dist`
```text
Post-build smoke check PASS: apps/world/dist/index.html present, 6 JS bundle(s), 77 total file(s), 0 forbidden artifacts.
```

### 4. Privacy Scan on All Touched Deliverables

```powershell
node scripts/privacy-scan.mjs .github/workflows/deploy-preview.yml docs/runbooks/deploy.md docs/results/SDT-OPS-005.md
```

Output (exit code `0`):
```text
privacy-scan: PASS, 3 file(s) scanned in .github/workflows/deploy-preview.yml, docs/runbooks/deploy.md, docs/results/SDT-OPS-005.md, 0 findings, 0 allowlisted.
```
