# Result: `SDT-QA-005` Secret Scan of the Owner's Public Repositories

- **Agent:** `sonnet` · **Date:** 2026-12-01 · **Branch:** `lane/sonnet/SDT-QA-005`
- **Brief:** [SDT-QA-005](../plans/briefs/SDT-QA-005.md) · [11 §5 H1–H2](../plans/11-GITHUB-REPO-INVENTORY.md) · `AGENTS.md` R16, R21
- **Approval:** Owner explicitly approved running the read-only audit (`A4`).

## What changed

| Path | What |
|---|---|
| `docs/security/owner-repo-secret-audit.md` | Full read-only secret audit across all **97** public original repositories under `Sudeeparyan`, with executive metrics, prioritized actionable findings (`rotate first` vs review), complete 97-repo table, and reviewed false positives. Zero secret values recorded. |
| `docs/results/SDT-QA-005.md` | This verification record. |

## Method & Headline Counts

- Listed all public original repositories via `gh repo list Sudeeparyan --source --visibility public --limit 200 --json name,defaultBranchRef,isArchived,url` → **97 repositories**.
- Checked tool availability: `gitleaks` was not installed in this environment, so an isolated Python full-history scanner ran in a temporary folder outside the repository (`%TEMP%/sdt-qa005-scan`, deleted immediately after completion).
- Each repository was bare-cloned (`git clone --quiet --bare --no-tags`), scanned across all refs and commits (`git log --all --root -m --no-abbrev --diff-filter=AM --raw` + `git cat-file --batch`), and deleted immediately after scanning.
- Initial parallel run encountered 3 recoverable errors (2 stale pilot clone directories for `ChatBot` and `TRACE`, plus 1 gitlink submodule `cat-file` desync on `PythonLearning`). All 3 were re-scanned cleanly with mode `160000` gitlinks filtered out, bringing scan completion to **97/97 (0 errors)**.
- Ambiguous raw hits underwent metadata-only verification (file magic bytes, SHA-256 `RECORD` context, empty `KEY=` template checks, branch-tip inspection for `sudeeparyan.github.io`) without printing or storing any secret material.

| Metric | Count |
|---|---:|
| Public original repositories audited | **97** |
| Clone / scan errors | **0** |
| Commits inspected (all branches) | **702** |
| Unique non-binary blobs scanned | **37,163** |
| Clean non-empty repositories | **79** |
| Empty repositories (0 commits) | **3** (`AI_Assignments`, `AI_Learnings_HandsOn`, `nodeapi`) |
| Repositories with actionable findings (`finding`) | **15** |
| — Priority `rotate first` (provider keys / DB URIs) | **13** (`ChatBot`, `Diwaker_ML`, `loginkey`, `Personal-App`, `Prabha`, `Prabha_Final`, `Simple_AI_Chatbot`, `smato`, `smatonodeapi`, `sudeeparyan.github.io`, `SudeepCart`, `VisionIreland_DUB14`, `Zomatoapi`) |
| — Lower-priority review | **2** (`Pradeep`, `pytohnAssignments`) |
| Repositories with raw hits verified as false positives | **11** |

### Key Highlights for Owner (`SDT-OWN-003`)

- Confirmed known `11 §5 H1`: `ChatBot` has a committed `.env` (`31d6635`, `HEAD`) containing an OpenAI API key (`rotate first`).
- Newly discovered live/HEAD exposures (`rotate first`):
  - `sudeeparyan.github.io`: Google API key is **live right now** on the `gh-pages` branch tip (`1403b31`, `assets/index-DC4WtTOH.js`) plus 12 older `gh-pages` bundles, and in `main` history (`.env` @ `49f9659`, `src/chatbot.jsx` @ `a3508f2`).
  - `Simple_AI_Chatbot`: committed `server/.env` (`e9ad07e`, `HEAD`) with a Google API key.
  - `SudeepCart`: OpenAI API key in `server.js` (`c6c6726`, `HEAD`).
  - `Personal-App`: Google API key in `example/cloudbuild.yaml` (`d6a06c3`, `HEAD`).
  - `loginkey`, `smato`, `smatonodeapi`, `Zomatoapi`: MongoDB Atlas connection URIs with embedded credentials in `HEAD`.
- History-only provider key exposures (`rotate first`): `Diwaker_ML` (Groq key in `.env.example` @ `7b18635`), `Prabha` (Google key in `thesis_chatbot.py` @ `705e753`), `Prabha_Final` (`.env` + Google key @ `6167a3c`), `VisionIreland_DUB14` (Google key in `backup_code/.env.example` @ `27aeb47`).

## Verification (Real Checks)

| Done when | Result |
|---|---|
| Report has a row for all 97 public original repos | **PASS** — 97/97 rows verified programmatically against `gh repo list` |
| Key-prefix check (`sk-`, `AKIA`, `AIza`, `ghp_`, `gho_`, `gsk_`, `hf_`, `xox`) on report finds nothing unredacted | **PASS** — 0 matches in `docs/security/owner-repo-secret-audit.md` |
| `node scripts/privacy-scan.mjs docs/security/owner-repo-secret-audit.md docs/results/SDT-QA-005.md` | **PASS** — exit 0, 0 findings |
| Scratch scan folder (`%TEMP%/sdt-qa005-scan`) deleted cleanly | **PASS** — `Test-Path` returned `False` |

*(No UI changes in this task, so no Playwright/browser screenshots apply.)*
