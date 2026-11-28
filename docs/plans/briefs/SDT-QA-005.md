# Task Brief — `SDT-QA-005`: Secret Scan of the Owner's Public Repositories

- **Task ID:** `SDT-QA-005`
- **Milestone:** `SDT-M0`
- **Assigned Agent:** `sonnet`
- **Prerequisite:** `SDT-OPS-001` merged (`IMPLEMENTATION: ON`)
- **Allowed `touches`:** `docs/security/owner-repo-secret-audit.md`

---

## Goal
Find any committed secrets (API keys, tokens, passwords, private keys) in the owner's **97 public original repositories** before the 3D world starts linking to them. The scan is read-only: it reports, and the owner decides and fixes ([11 §5 H1–H2](../11-GITHUB-REPO-INVENTORY.md)). A committed `.env` is already known in `ChatBot`.

## Steps
1. Clone each public original (list from `gh repo list Sudeeparyan --source --visibility public`) into a **scratch folder outside this repo**, each in its own empty directory.
2. Run `gitleaks detect --redact` over each clone, **including history**.
3. Write the report: one row per repo with the result (clean / findings), and for each finding the file, commit and rule ID. **Never print a secret value**; `--redact` output only.
4. Mark findings that look like real provider keys (OpenAI, Gemini, Azure, AWS, Groq…) as `rotate first`.
5. Delete the scratch clones when done.

## Verification ("Done when")
- The report has a row for every one of the 97 repos.
- `grep` of the report for common key patterns (`sk-`, `AKIA`, `AIza`, `ghp_`) finds nothing unredacted.
- `RESULT.md` records the commands and counts.
