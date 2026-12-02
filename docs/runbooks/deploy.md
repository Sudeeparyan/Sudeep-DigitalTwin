# Runbook — Owner-Gated Preview Deployment (ADR-003, Q8, Q9)

- **Task:** `SDT-OPS-005`
- **Workflow:** `.github/workflows/deploy-preview.yml`
- **Design:** [ADR-003 & ADR-009](../plans/10-ARCHITECTURE-DECISIONS.md) · [05 — Privacy World Security Spec](../plans/05-PRIVACY-WORLD-AND-VAULT-SECURITY.md) · `AGENTS.md` R16, R21, R22, R26

---

## 1. Deployment Topology (Option A — ADR-003 / Q8)

Option A separates the **public static 3D world** from the **private always-on Jarvis owner backend**:

| Layer | Where It Runs | What It Serves | Access Control |
|---|---|---|---|
| **Public 3D World (`apps/world/dist/`)** | Static hosting: **GitHub Pages** (default), **Cloudflare Pages**, or **Vercel** | 3D Command Nexus, Career Odyssey, Repo Archipelago, Skill Forge, Future Horizon, Chrono-Mirror public demo, 2D `/#portfolio`, 2D `/#hub` | 100% public static bundle; **zero** vault data, personal contacts, journals, or secrets (`AGENTS.md` R16) |
| **Owner Jarvis Backend (`services/jarvis-core`)** | Owner's always-on home PC / mini-server (Ollama + `jarvis-core` + local SQLite/vector index + owner CLIs) | Knowledge Vault, Decision Ledger, Pre-Mortem Shield, Goal-GPS daemon, WebAuthn vault streaming, Tiers 2–3 subscription CLIs | Private **Tailscale** tailnet only (`127.0.0.1` / Tailscale IP); never bound to public WAN; hardware WebAuthn passkeys required (R22, ADR-006) |
| **Public Twin Chat (optional, later)** | Small rate-limited cloud VM or serverless endpoint | Public Twin Q&A strictly against `public_index` only (API tier only, owner daily budget cap) | Physically isolated from `owner_index`; subscription CLIs never exposed (ADR-006, ADR-009) |

### Owner Publishing Gate (Q9)

- **Manual trigger only:** `.github/workflows/deploy-preview.yml` runs exclusively via `workflow_dispatch`. Pushes and pull requests **never** trigger deployment.
- **Default dry-run:** `dry_run` defaults to `true` so verification and artifact inspection never publish by accident.
- **Environment sign-off:** Live preview deployment (`dry_run=false`) requires explicit owner approval on the GitHub `preview` environment.
- **URL & Likeness policy (Q9 default):** Preview deploys publish to a dedicated preview URL and **never** overwrite `sudeeparyan.github.io`. Owner 3D likeness assets remain gated until explicit owner sign-off.

---

## 2. Mandatory Pre-Deploy Verification Gates

Every run of `.github/workflows/deploy-preview.yml` executes five hard gates in `verify-and-build` (with `contents: read` only). Any non-zero exit aborts the workflow before artifact upload and blocks `deploy-preview`:

| Gate | Command | What It Enforces |
|---|---|---|
| **1. Build & Contracts** | `npm ci --no-audit --no-fund && npm run verify` | TypeScript check (`tsc`), Vitest suite, Vite production build (`apps/world/dist/`), and JSON Schema → Zod/Pydantic freshness (`codegen:check`, R20) |
| **2. Privacy Scan (Hard Gate)** | `npm run privacy:scan -- apps/world/dist` | Zero findings across canary tokens (plain + base64/base64url), private paths, local OS paths, emails, phone numbers, API key shapes, PEM headers, symlinks, and malformed GLBs (R16, R21) |
| **3. UI Quality Static Gate** | `node apps/world/scripts/ui-quality.mjs --static-only` | WCAG 2.1 AA palette contrast (`>= 4.5:1`), 44px/48px touch targets, reduced-motion checks, and anti-slop static rules |
| **4. Agent Hub Integrity** | `DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 uv run --quiet tools/agent-hub/hub.py audit && uv run --quiet tools/agent-hub/hub.py build --check` | Stored skills pass provenance/no-hooks/no-global-install audit and catalog is fresh (ADR-016, R26) |
| **5. Post-Build Smoke Check** | Bash check on `apps/world/dist/` | Verifies non-empty `apps/world/dist/index.html` with `#root`, compiled JS bundles under `apps/world/dist/assets/`, and zero `.env*`, key/cert files, vault shards, SQLite DBs, symlinks, or private folder names |

**Defense in depth:** When `dry_run=false` and the owner approves the `preview` environment, the `deploy-preview` job downloads the verified artifact and re-runs `node scripts/privacy-scan.mjs apps/world/dist` and `test -s apps/world/dist/index.html` immediately before uploading to the target host.

---

## 3. One-Time GitHub Environment & Secrets Setup

### Step A — Create the `preview` Environment (Required for All Hosts)

1. Open **GitHub Repository → Settings → Environments → New environment**.
2. Name the environment exactly: `preview`.
3. Under **Deployment protection rules**:
   - Enable **Required reviewers** and add the repository owner account.
   - Under **Deployment branches and tags**, restrict deployments to `main` (or selected branches only).
4. Save protection rules.

### Step B — Configure the Chosen Target Host

#### Option 1: GitHub Pages (ADR-003 Default — No Static Secrets Required)

1. Open **Repository → Settings → Pages**.
2. Set **Source** to **GitHub Actions**.
3. The workflow uses scoped least-privilege OIDC permissions (`contents: read`, `pages: write`, `id-token: write`) only inside the approved `deploy-preview` job.
4. **Routing note:** `apps/world` uses hash routes (`/#portfolio`, `/#hub`), so static hosting requires zero server-side rewrite rules. If deploying under a repository subpath (`/<repo>/`) instead of a custom domain, set Vite's base path before release.

#### Option 2: Cloudflare Pages

Add the following inside **Settings → Environments → `preview`**:

| Kind | Name | Scope / Value |
|---|---|---|
| Secret | `CLOUDFLARE_API_TOKEN` | Scoped API token with **Cloudflare Pages: Edit** only (no Zone/DNS/Account admin rights) |
| Secret | `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account identifier |
| Variable (or Secret) | `CLOUDFLARE_PAGES_PROJECT` | Pre-created Cloudflare Pages project name |

Deployments publish to a deterministic preview branch alias (`preview-<8-char-sha>`) with Wrangler telemetry disabled (`WRANGLER_SEND_METRICS=false`).

#### Option 3: Vercel (Preview Only — Never `--prod`)

Add the following inside **Settings → Environments → `preview`**:

| Kind | Name | Scope / Value |
|---|---|---|
| Secret | `VERCEL_TOKEN` | Scoped Vercel deployment token |
| Secret | `VERCEL_ORG_ID` | Vercel team/personal org ID |
| Secret | `VERCEL_PROJECT_ID` | Target Vercel project ID |

The workflow invokes `vercel deploy apps/world/dist --yes` without `--prod` (creating an isolated preview URL) and with `VERCEL_TELEMETRY_DISABLED=1`.

### Step C — Owner Backend Tailscale Checklist (Option A)

1. Run `services/jarvis-core` bound to `127.0.0.1` or the host's Tailscale IP (`100.x.y.z`), never `0.0.0.0` on a public network interface.
2. Connect the owner's phone and workstation to the same private Tailscale tailnet with ACLs restricting the Jarvis port to owner devices only.
3. Configure WebAuthn allowed origins in `jarvis-core` to match the preview origin when testing biometric vault doors.
4. Confirm owner CLI tiers (`claude`, `agy`) are logged in locally and unreachable from any public endpoint (R22).

---

## 4. Preview Deploy Procedure

### Phase 1 — Local Pre-Flight (Windows PowerShell, uppercase `C:\...`)

```powershell
# Run from repo root (uppercase C:\... per AGENTS.md R17)
npm.cmd run verify
npm.cmd run privacy:scan -- apps/world/dist
node apps/world/scripts/ui-quality.mjs --static-only
$env:DISABLE_TELEMETRY = "1"; $env:DO_NOT_TRACK = "1"
uv run --quiet tools/agent-hub/hub.py audit
uv run --quiet tools/agent-hub/hub.py build --check
```

### Phase 2 — Mandatory Dry-Run in GitHub Actions

1. Open **Actions → `deploy-preview` → Run workflow** (or use `gh`):
   ```powershell
   gh workflow run deploy-preview.yml --ref main -f target_host=github-pages -f dry_run=true
   ```
2. Confirm `verify-and-build` passes all 5 gates and uploads `preview-dist-<run_id>`.
3. Confirm `deploy-preview` is **skipped** (external hosting untouched).
4. Optionally download `preview-dist-<run_id>` and inspect `index.html` and `assets/`.

### Phase 3 — Owner-Approved Live Preview Deploy

1. Trigger the workflow with `dry_run=false`:
   ```powershell
   gh workflow run deploy-preview.yml --ref main -f target_host=github-pages -f dry_run=false
   ```
2. Wait for `verify-and-build` to pass all 5 gates.
3. In the workflow run page, click **Review deployments**, verify commit SHA and target host, and approve the `preview` environment.
4. Once `deploy-preview` completes, open the emitted preview URL and verify:
   - `/` (3D Command Nexus boots without console errors)
   - `/#portfolio` (2D portfolio renders cleanly at `1440x900` and `390x844`)
   - `/#hub` (Agent Hub catalog loads cleanly)
   - Biometric vault doors display the sealed public state when unauthenticated.

---

## 5. Planted-Canary Verification Drill (Proving Deploy Abort)

Run this drill locally whenever modifying `scripts/privacy-scan.mjs` or `.github/workflows/deploy-preview.yml` to prove a planted leak hard-aborts deployment. Never plant a canary in a tracked file or commit a scratch folder.

### Windows PowerShell Drill

```powershell
$scratch = Join-Path ([System.IO.Path]::GetTempPath()) ("sdt-canary-drill-" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $scratch | Out-Null
try {
  # Read the first canary token dynamically from scripts/privacy-canaries.json (never hardcode tokens in docs)
  $token = node -e "const d = JSON.parse(require('fs').readFileSync('scripts/privacy-canaries.json','utf8')); console.log(d.canaries[0].token);"
  Set-Content -Path (Join-Path $scratch "index.html") -Value "<!doctype html><html><body>$token</body></html>" -Encoding utf8
  node scripts/privacy-scan.mjs $scratch
  $exitCode = $LASTEXITCODE
  Write-Host "Planted-canary privacy-scan exit code: $exitCode (expected: 1)"
  if ($exitCode -ne 1) { throw "Expected privacy-scan to fail with exit code 1, got $exitCode" }
} finally {
  Remove-Item -Recurse -Force $scratch
}
```

Expected result:
- `privacy-scan.mjs` reports `canary/vault-note` with a masked preview (`"SDT-..."`), prints `privacy-scan: FAIL ... Do not publish this build (AGENTS.md R16).`, and exits with code `1`.
- In `.github/workflows/deploy-preview.yml`, Gate 2 exits `1`, which aborts `verify-and-build`, prevents artifact upload, and blocks `deploy-preview`.

---

## 6. Rollback & Emergency Takedown

### Immediate Rollback by Host

- **GitHub Pages:**
  - **Rollback to last known-good commit:** Re-run `deploy-preview.yml` with `target_host=github-pages`, `dry_run=false` against the last known-good commit/tag, and approve `preview`.
  - **Immediate unpublish (suspected privacy leak):** Open **Repository → Settings → Pages → Unpublish site** (takes effect immediately without waiting for a rebuild).
- **Cloudflare Pages:**
  - Open **Cloudflare Dashboard → Workers & Pages → `<project>` → Deployments**, select the previous known-good deployment, and click **Rollback to this deployment** (instant atomic rollback).
  - For a leaky preview alias, delete the preview deployment from the same screen.
- **Vercel:**
  - Instant rollback: `npx --yes vercel@41.4.0 rollback <previous-deployment-url> --token "$VERCEL_TOKEN"`.
  - Immediate takedown of a preview URL: `npx --yes vercel@41.4.0 rm <preview-deployment-url> --yes --token "$VERCEL_TOKEN"`.

### Post-Incident Privacy Checklist

1. Confirm the faulty build is unpublished or rolled back and verify HTTP `404` or clean content on the public URL.
2. Run `node scripts/privacy-scan.mjs apps/world/dist` locally to reproduce and identify the root cause.
3. Add a regression test in `packages/world-data/tests/privacy-scan.test.mjs` if a new leak vector escaped detection.
4. Rotate any exposed token/secret immediately; if vault subject data was affected, follow `docs/runbooks/vault-backup.md` §4 (R12a crypto-erase).
5. Re-run the dry-run workflow and verify all 5 gates pass before requesting a new `preview` environment approval.
