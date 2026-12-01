# Owner Public Original Repositories — Read-Only Secret Audit

- **Task:** `SDT-QA-005` ([brief](../plans/briefs/SDT-QA-005.md) · [11 §5 H1–H2](../plans/11-GITHUB-REPO-INVENTORY.md))
- **Audit Date:** 2026-12-01
- **Scope:** All **97** public original (`--source --visibility public`) GitHub repositories under `Sudeeparyan`, full commit history across all branches (`--all`).
- **Mode:** Strictly read-only. No remote repository was modified; all scratch bare clones in system temp were deleted after verification. **Zero secret values are recorded anywhere in this report.**

## 1. Executive Summary

| Metric | Value |
|---|---:|
| Public original repositories listed (`gh repo list --source --visibility public`) | **97** |
| Repositories scanned cleanly (0 clone/scan errors) | **97** |
| Total commits inspected across all branches | **702** |
| Total unique text blobs scanned | **37,163** |
| Clean repositories (non-empty, 0 actionable findings) | **79** |
| Empty repositories (0 commits) | **3** |
| Repositories with actionable findings (`finding`) | **15** |
| — Priority `rotate first` (provider API keys or DB credentials) | **13** |
| — Lower-priority review (`review & rotate if live` / `review & remove`) | **2** |
| Additional repositories with raw scanner hits verified as false positives | **11** |

### Methodology

- `gitleaks` was not installed in the worker environment, so an isolated Python full-history scanner ran outside the repository (deleted after completion) over bare clones (`git clone --quiet --bare --no-tags`) of all 97 public originals.
- Every commit across all branches (`git log --all --root -m --no-abbrev --diff-filter=AM --raw`) and every unique non-binary blob (`git cat-file --batch`, up to 5 MB per blob) was checked for:
  - Provider API keys and tokens (OpenAI, Anthropic, OpenRouter, Groq, AWS access key IDs, Google/Gemini API keys, Google OAuth client secrets, GitHub classic/fine-grained tokens, Slack tokens, Hugging Face tokens, Stripe live keys, Tavily, Perplexity, Replicate, Fireworks, SendGrid, LangSmith, Azure Storage connection strings).
  - PEM private key headers (`pem-private-key`) and private key filenames (`committed-private-key-file`).
  - Committed `.env` and `.env.*` files (`committed-env-file`, excluding template/example variants).
  - Database/broker connection URIs with embedded non-placeholder credentials (`mongodb-uri-credentials`, Postgres/MySQL/Redis/AMQP URIs).
  - High-confidence hardcoded provider/application secret assignments (`hardcoded-provider-secret`, `hardcoded-secret-assignment`).
- Every raw finding underwent metadata-only triage (file magic bytes, SHA-256 `RECORD` context, empty template line detection, branch-tip inspection) without printing any secret material.

## 2. Prioritized Actionable Findings (`15` Repositories)

> **Owner action order:** Rotate every `rotate first` credential at the provider dashboard **before** rewriting git history (`git filter-repo` / BFG) or archiving/deleting repositories, because exposed public commits must be treated as permanently compromised.

| # | Repo | Location (`HEAD` / `history` / `gh-pages`) | File Path | Short SHA | Rule ID | Recommended Action |
|---:|---|---|---|---|---|---|
| 1 | `ChatBot` | **`HEAD`** | `.env` | `31d6635` | `committed-env-file`, `openai-api-key` | **`rotate first`** — Rotate OpenAI API key immediately; remove `.env` and rewrite git history (or archive repo). Matches `11 §5 H1` / `SDT-OWN-003`. |
| 2 | `loginkey` | **`HEAD`** | `loginapp/db.js` | `6834393` | `mongodb-uri-credentials` | **`rotate first`** — Rotate MongoDB Atlas database credentials in `loginapp/db.js`; move URI to environment variable and purge history or archive. |
| 3 | `Personal-App` | **`HEAD`** | `example/cloudbuild.yaml` | `d6a06c3` | `google-api-key` | **`rotate first`** — Rotate Google/Gemini API key in `example/cloudbuild.yaml`; switch to Secret Manager/substitution and purge git history. |
| 4 | `Simple_AI_Chatbot` | **`HEAD`** | `server/.env` | `e9ad07e` | `committed-env-file`, `google-api-key` | **`rotate first`** — Rotate Google/Gemini API key immediately; remove `server/.env` and rewrite git history. |
| 5 | `smato` | **`HEAD`** | `smatoapi/app.js` | `ddcaebb` | `mongodb-uri-credentials` | **`rotate first`** — Rotate MongoDB Atlas database credentials in `smatoapi/app.js`; move URI to environment variable and purge history or archive. |
| 6 | `smatonodeapi` | **`HEAD`** | `app.js` | `2aa28fc` | `mongodb-uri-credentials` | **`rotate first`** — Rotate MongoDB Atlas database credentials in `app.js`; move URI to environment variable and purge history or archive. |
| 7 | `sudeeparyan.github.io` | **live `gh-pages` tip (`1403b31`)** | `assets/index-DC4WtTOH.js` | `5d0e619` | `google-api-key` | **`rotate first`** — live site bundle exposes Google API key; rotate, rebuild/redeploy `gh-pages`, purge history |
| 8 | `sudeeparyan.github.io` | `gh-pages` history (12 earlier bundles) | `assets/index-*.js` | `159fd5b`..`00b412e` | `google-api-key` | **`rotate first`** — purge `gh-pages` history after rotating key |
| 9 | `sudeeparyan.github.io` | `main` history | `.env` | `49f9659` | `committed-env-file`, `google-api-key` | **`rotate first`** — purge `.env` from git history |
| 10 | `sudeeparyan.github.io` | `main` history | `src/chatbot.jsx` | `a3508f2` | `google-api-key` | **`rotate first`** — purge hardcoded key commit from git history |
| 11 | `SudeepCart` | **`HEAD`** | `server.js` | `c6c6726` | `openai-api-key` | **`rotate first`** — Rotate OpenAI API key in `server.js`; move to environment variable and purge git history. |
| 12 | `Zomatoapi` | **`HEAD`** | `app.js` | `447dae8` | `mongodb-uri-credentials` | **`rotate first`** — Rotate MongoDB Atlas database credentials in `app.js`; move URI to environment variable and purge history or archive. |
| 13 | `Diwaker_ML` | `history` | `.env.example` | `7b18635` | `groq-api-key` | **`rotate first`** — Rotate Groq API key exposed in commit history (`.env.example` @ `7b18635`); purge git history. |
| 14 | `Prabha` | `history` | `thesis_chatbot.py` | `705e753` | `google-api-key` | **`rotate first`** — Rotate Google API key exposed in commit history (`thesis_chatbot.py` @ `705e753`); purge git history. |
| 15 | `Prabha_Final` | `history` | `.env` | `6167a3c` | `committed-env-file`, `google-api-key` | **`rotate first`** — Rotate Google API key exposed in commit history (`.env` @ `6167a3c`); purge git history. |
| 16 | `VisionIreland_DUB14` | `history` | `backup_code/.env.example` | `27aeb47` | `google-api-key` | **`rotate first`** — Rotate Google API key exposed in commit history (`backup_code/.env.example` @ `27aeb47`); purge git history. |
| 17 | `Pradeep` | **`HEAD`** | `MarketInsight-main/MarketInsight-main/frontend/.env.production` | `d15473d` | `committed-env-file` | `review & remove` — Committed `MarketInsight-main/MarketInsight-main/frontend/.env.production` contains only `VITE_API_URL` (no API keys); remove or document as public config. |
| 18 | `pytohnAssignments` | **`HEAD`** | `fast_api/bookstore/authentication/user_auth.py` | `505e10a` | `hardcoded-secret-assignment` (`SECRET_KEY`) | `review & rotate if live` — Hardcoded 64-char hex JWT `SECRET_KEY` in `fast_api/bookstore/authentication/user_auth.py`; rotate and move to env var if reused outside coursework. |

## 3. Complete Audit Table — All 97 Public Original Repositories

Every public original repository under `Sudeeparyan` (ordered alphabetically, matching `gh repo list Sudeeparyan --source --visibility public --limit 200`).

| # | Repository | Default Branch | Commits | Blobs | Status | Finding Summary (File · Short SHA · Rule ID) | Recommended Action |
|---:|---|---|---:|---:|---|---|---|
| 1 | `3d-car` | `main` | 6 | 124 | `clean` | — | none |
| 2 | `a-resume-builder` | `main` | 18 | 1394 | `clean` | — *(raw hit verified false positive; see §4)* | none |
| 3 | `accessibility-auditor` | `main` | 4 | 81 | `clean` | — | none |
| 4 | `AgentMarketPlace` | `main` | 1 | 98 | `clean` | — | none |
| 5 | `ai-email-classification-Sudeep-Masthan-CA-1` | `main` | 7 | 19 | `clean` | — | none |
| 6 | `ai-email-classification-Sudeep-Masthan-CA-1-test` | `main` | 1 | 16 | `clean` | — | none |
| 7 | `ai-email-classification-Sudeep-Masthan-CA-1-test-2` | `master` | 10 | 16 | `clean` | — | none |
| 8 | `AI_2027` | `main` | 5 | 869 | `clean` | — | none |
| 9 | `AI_Academy` | `main` | 20 | 74 | `clean` | — | none |
| 10 | `AI_Assignments` | *(none)* | 0 | 0 | `clean` (empty) | — *(0 commits)* | none |
| 11 | `AI_Implementation` | `main` | 1 | 210 | `clean` | — | none |
| 12 | `AI_Knowledge_Base` | `main` | 6 | 1467 | `clean` | — | none |
| 13 | `AI_Learnings_HandsOn` | *(none)* | 0 | 0 | `clean` (empty) | — *(0 commits)* | none |
| 14 | `aimoney` | `main` | 2 | 710 | `clean` | — | none |
| 15 | `API-design` | `main` | 5 | 98 | `clean` | — *(raw hit verified false positive; see §4)* | none |
| 16 | `automation` | `main` | 27 | 25 | `clean` | — | none |
| 17 | `AWS` | `main` | 2 | 290 | `clean` | — | none |
| 18 | `AWS_Integration` | `main` | 1 | 16 | `clean` | — | none |
| 19 | `Bank_service` | `master` | 2 | 22 | `clean` | — | none |
| 20 | `Bootstrap` | `main` | 2 | 7 | `clean` | — | none |
| 21 | `ChatBot` | `master` | 1 | 17 | **`finding`** | `.env` (`31d6635`, HEAD) · `committed-env-file`, `openai-api-key` | **`rotate first`** |
| 22 | `Data_Visualization` | `master` | 167 | 6738 | `clean` | — *(raw hit verified false positive; see §4)* | none |
| 23 | `DevOps_learning` | `master` | 2 | 767 | `clean` | — *(raw hit verified false positive; see §4)* | none |
| 24 | `dileep` | `main` | 2 | 30 | `clean` | — | none |
| 25 | `Diwaker_ML` | `main` | 6 | 39 | **`finding`** | `.env.example` (`7b18635`, history) · `groq-api-key` | **`rotate first`** |
| 26 | `DSA` | `main` | 13 | 1337 | `clean` | — | none |
| 27 | `DSW-Local-RAG` | `master` | 1 | 38 | `clean` | — *(raw hit verified false positive; see §4)* | none |
| 28 | `durga` | `main` | 3 | 23 | `clean` | — | none |
| 29 | `DV` | `Develop_Client` | 22 | 6315 | `clean` | — *(raw hit verified false positive; see §4)* | none |
| 30 | `ECOMMERCE` | `main` | 2 | 17 | `clean` | — | none |
| 31 | `Google_Prototype` | `main` | 1 | 17 | `clean` | — | none |
| 32 | `GRASP` | `main` | 3 | 381 | `clean` | — | none |
| 33 | `HackStartPrototype` | `main` | 2 | 1 | `clean` | — | none |
| 34 | `hardware` | `main` | 2 | 7 | `clean` | — | none |
| 35 | `Hooks` | `main` | 2 | 49 | `clean` | — | none |
| 36 | `HotelBooking` | `main` | 2 | 15 | `clean` | — | none |
| 37 | `ICARE` | `main` | 1 | 102 | `clean` | — | none |
| 38 | `js2` | `main` | 3 | 10 | `clean` | — | none |
| 39 | `langgraph` | `main` | 2 | 16 | `clean` | — | none |
| 40 | `loginapi` | `main` | 2 | 7 | `clean` | — | none |
| 41 | `loginkey` | `main` | 2 | 9 | **`finding`** | `loginapp/db.js` (`6834393`, HEAD) · `mongodb-uri-credentials` | **`rotate first`** |
| 42 | `Masthan` | `master` | 2 | 22 | `clean` | — | none |
| 43 | `MCP_Chatbot_exmaples` | `main` | 1 | 1 | `clean` | — | none |
| 44 | `MLOps_Data_Visualization` | `main` | 28 | 198 | `clean` | — | none |
| 45 | `Mukesh` | `master` | 2 | 27 | `clean` | — | none |
| 46 | `NCI-Thesis` | `master` | 2 | 188 | `clean` | — | none |
| 47 | `Neetcode150` | `main` | 1 | 157 | `clean` | — | none |
| 48 | `nodeapi` | *(none)* | 0 | 0 | `clean` (empty) | — *(0 commits)* | none |
| 49 | `Personal-App` | `main` | 1 | 51 | **`finding`** | `example/cloudbuild.yaml` (`d6a06c3`, HEAD) · `google-api-key` | **`rotate first`** |
| 50 | `Personal_PPT` | `main` | 2 | 1 | `clean` | — | none |
| 51 | `planner` | `main` | 2 | 13 | `clean` | — | none |
| 52 | `Planner_drag-and-drop` | `main` | 2 | 13 | `clean` | — | none |
| 53 | `Planner_final` | `master` | 2 | 13 | `clean` | — | none |
| 54 | `Prabha` | `main` | 6 | 29 | **`finding`** | `thesis_chatbot.py` (`705e753`, history) · `google-api-key` | **`rotate first`** |
| 55 | `Prabha_Final` | `master` | 3 | 48 | **`finding`** | `.env` (`6167a3c`, history) · `committed-env-file`, `google-api-key` | **`rotate first`** |
| 56 | `Pradeep` | `main` | 1 | 45 | **`finding`** | `MarketInsight-main/MarketInsight-main/frontend/.env.production` (`d15473d`, HEAD) · `committed-env-file` | `review & remove` |
| 57 | `public-resume-builder` | `main` | 1 | 70 | `clean` | — | none |
| 58 | `PythonLearning` | `main` | 4 | 39 | `clean` | — | none |
| 59 | `pytohnAssignments` | `master` | 1 | 401 | **`finding`** | `fast_api/bookstore/authentication/user_auth.py` (`505e10a`, HEAD) · `hardcoded-secret-assignment` | `review & rotate if live` |
| 60 | `Quadcopter` | `main` | 2 | 2 | `clean` | — | none |
| 61 | `React` | `main` | 2 | 60 | `clean` | — | none |
| 62 | `reactapp` | `main` | 2 | 32 | `clean` | — | none |
| 63 | `Resturant-idea` | `master` | 1 | 26 | `clean` | — *(raw hit verified false positive; see §4)* | none |
| 64 | `resume-builder` | `main` | 9 | 839 | `clean` | — | none |
| 65 | `Rover-` | `main` | 3 | 2 | `clean` | — | none |
| 66 | `S-cart` | `main` | 5 | 6 | `clean` | — | none |
| 67 | `S-Movies` | `master` | 3 | 33 | `clean` | — | none |
| 68 | `SecondBrain` | `main` | 1 | 40 | `clean` | — | none |
| 69 | `sim` | `main` | 1 | 1 | `clean` | — | none |
| 70 | `Simple_AI_Chatbot` | `master` | 1 | 15 | **`finding`** | `server/.env` (`e9ad07e`, HEAD) · `committed-env-file`, `google-api-key` | **`rotate first`** |
| 71 | `smato` | `main` | 2 | 3 | **`finding`** | `smatoapi/app.js` (`ddcaebb`, HEAD) · `mongodb-uri-credentials` | **`rotate first`** |
| 72 | `smatonodeapi` | `main` | 1 | 2 | **`finding`** | `app.js` (`2aa28fc`, HEAD) · `mongodb-uri-credentials` | **`rotate first`** |
| 73 | `Stencil_learnings` | `master` | 2 | 100 | `clean` | — | none |
| 74 | `Sudeep-DigitalTwin` | `main` | 98 | 5844 | `clean` | — *(raw hit verified false positive; see §4)* | none |
| 75 | `Sudeep-wiki` | `main` | 2 | 2 | `clean` | — | none |
| 76 | `Sudeep_Chatbot` | `main` | 3 | 1 | `clean` | — | none |
| 77 | `Sudeep_final_submission` | `master` | 2 | 85 | `clean` | — | none |
| 78 | `Sudeep_Markdown` | `main` | 2 | 1 | `clean` | — | none |
| 79 | `Sudeep_Report` | `main` | 2 | 13 | `clean` | — | none |
| 80 | `sudeeparyan.github.io` | `main` | 36 | 161 | **`finding`** | `assets/index-DC4WtTOH.js` (`5d0e619`, live `gh-pages`), 12 older `assets/index-*.js` bundles, `.env` (`49f9659`), `src/chatbot.jsx` (`a3508f2`) · `committed-env-file`, `google-api-key` | **`rotate first`** |
| 81 | `SudeepCart` | `master` | 9 | 159 | **`finding`** | `server.js` (`c6c6726`, HEAD) · `openai-api-key` | **`rotate first`** |
| 82 | `Sustainify` | `main` | 6 | 70 | `clean` | — | none |
| 83 | `template-resume-automation` | `main` | 17 | 957 | `clean` | — *(raw hit verified false positive; see §4)* | none |
| 84 | `Template-ResumeBuilder` | `main` | 2 | 141 | `clean` | — | none |
| 85 | `thesis-project` | `main` | 1 | 127 | `clean` | — | none |
| 86 | `TRACE` | `main` | 6 | 218 | `clean` | — *(raw hit verified false positive; see §4)* | none |
| 87 | `Transformer-Neural-Network` | `main` | 4 | 22 | `clean` | — | none |
| 88 | `UniFund` | `main` | 2 | 80 | `clean` | — | none |
| 89 | `UniFund-Cityupstart` | `master` | 19 | 4635 | `clean` | — *(raw hit verified false positive; see §4)* | none |
| 90 | `Vinay` | `master` | 4 | 200 | `clean` | — | none |
| 91 | `VisionIreland_DUB14` | `main` | 18 | 349 | **`finding`** | `backup_code/.env.example` (`27aeb47`, history) · `google-api-key` | **`rotate first`** |
| 92 | `weather_report` | `main` | 2 | 67 | `clean` | — | none |
| 93 | `WeatherApp` | `main` | 1 | 1 | `clean` | — | none |
| 94 | `WeatherApp.github.io` | `main` | 2 | 13 | `clean` | — | none |
| 95 | `Zomato` | `main` | 2 | 32 | `clean` | — | none |
| 96 | `Zomatoapi` | `master` | 3 | 5 | **`finding`** | `app.js` (`447dae8`, HEAD) · `mongodb-uri-credentials` | **`rotate first`** |
| 97 | `zomatoreactapp` | `main` | 2 | 32 | `clean` | — | none |

## 4. Reviewed False Positives (Verified Clean of Real Secrets)

The following 11 repositories triggered raw heuristic hits during scanning and were verified via metadata-only inspection (no secret values logged) to contain no real credentials:

| Repository | Verification Reason |
|---|---|
| `a-resume-builder` | Empty `KEY=` template lines in `career-dashboard/.env.example` (`668267a`). |
| `API-design` | Empty `KEY=` template lines in `final/.env.example` (`c1832b1`). |
| `Data_Visualization` | Base64 `sha256=` package hash in committed Python venv `flask_server/.dv_venv/Lib/site-packages/distributed-2023.7.1.dist-info/RECORD` (`c5b775f`); not a credential. |
| `DevOps_learning` | Binary ZIP-format Apple Keynote slide decks (`demo-kubernetes-components/Slides/K8s-Vortrag.key`, `What_is_K8s.key`, `05820a8`); not cryptographic private keys. |
| `DSW-Local-RAG` | Empty `KEY=` template lines in `compliance-rag-assistant/.env.example` and `compliance-rag-assistant/online/.env.example` (`27bc92b`). |
| `DV` | Base64 `sha256=` package hash in committed Python venv `flask_server/.dv_venv/Lib/site-packages/distributed-2023.7.1.dist-info/RECORD` (`c5b775f`); not a credential. |
| `Resturant-idea` | Development placeholder fallback literal in `backend/app.py` (`6161d3d`) containing explicit placeholder text; not a live credential. |
| `Sudeep-DigitalTwin` | Synthetic security-scanner/redaction unit-test fixtures inside vendored upstream test suites (`vendor/OpenJarvis/tests/security/*`, `vendor/OpenJarvis/src/openjarvis/evals/datasets/security_scanner.py`, `vendor/billion-context/tests/*`, `6cf5190`). |
| `template-resume-automation` | Empty `KEY=` template lines in `career-dashboard/.env.example` (`bd67996`). |
| `TRACE` | Empty `KEY=` template lines and placeholder comment in `.env.example` (`04dfe86`). |
| `UniFund-Cityupstart` | Placeholder strings in `backend-python/.env.example` (`9e6a6db`). Note: non-secret hygiene items (`.claude/settings.local.json`, `knowledgeBase.js`) remain tracked separately under `11 §5 H9` / `SDT-OWN-003`. |

## 5. Notes & Follow-Up

- **World linkage policy:** Per [11 §5 H1–H2](../plans/11-GITHUB-REPO-INVENTORY.md), this task is strictly read-only. Remediation belongs to the owner (`SDT-OWN-003`).
- **Submodules:** `PythonLearning` references two gitlink submodules (`DSA`, `Python_TIPS_Assignment`). `DSA` is already audited directly as a public original above (`clean`); `Python_TIPS_Assignment` is external to the 97 public originals list.
- **Non-secret PII / local config hygiene:** `11 §5 H9` notes non-secret personal metadata/tool config in `UniFund-Cityupstart` (`.claude/settings.local.json`, `knowledgeBase.js`); those are outside secret-key rules and remain tracked under `SDT-OWN-003`.
