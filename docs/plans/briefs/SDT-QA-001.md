# Task Brief — `SDT-QA-001`: Privacy Scan v0 in CI From Day One

- **Task ID:** `SDT-QA-001` · **Milestone:** `SDT-M1` · **Agent:** `sonnet` (mid tier)
- **Prerequisite:** `SDT-DATA-001` merged
- **Allowed `touches`:** `scripts/privacy-scan.mjs`, `packages/world-data/tests/`

---

## Goal
A build that would leak private data must fail, from the first sprint (`AGENTS.md` R16, R21; [05 §3](../05-PRIVACY-WORLD-AND-VAULT-SECURITY.md)).

## Steps
1. `scripts/privacy-scan.mjs` (Node 24, no dependencies) scans a folder (default `apps/world/dist/`, plus any path given) including `.js`, `.css`, `.html`, `.json`, `.map`, `.txt` and `.glb` JSON chunks for:
   - **canary tokens** listed in `scripts/privacy-canaries.json` (seeded into private fixtures, never real data);
   - private paths: `private_vault`, `private_inputs`, `example_code`, `00-inbox`, `/daily/`, `/people/`;
   - emails, phone numbers, API-key shapes (`sk-`, `AKIA`, `AIza`, `ghp_`, `gho_`, PEM headers).
2. Allowlist file for known-public strings (e.g. the owner's public GitHub URL), reviewed by `claude`.
3. Exit 1 with a list of `file:line: rule` (never print the matched value in full; show the first 4 characters).
4. Tests in `packages/world-data/tests/`: a planted canary fails, a planted key shape fails, a clean folder passes.
5. Add the scan to the CI workflow from `SDT-OPS-003` (one line; coordinate with `claude` in the PR).

## Done when
Planted leak fails; clean tree passes; CI runs it on every push.
