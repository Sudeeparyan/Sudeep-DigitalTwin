# RES-006: Machine Designs for the 12 Flagship Labs

- **Task:** `SDT-RES-006` (brief: [briefs/SDT-RES-006.md](../plans/briefs/SDT-RES-006.md))
- **Input of:** `SDT-WLD-008` (machine rooms). Each YAML block below maps to one `machine.yaml`.
- **Contract:** [ADR-012](../plans/10-ARCHITECTURE-DECISIONS.md). A pure, seeded `simulate(config) -> list[event]`; every event has `step`, `part`, `action`, `cards_in_context`, `evidence`, `verdict`, `cost`, `caption` (15 words or fewer), `trace`.
- **Source of truth for the 12 repos:** [11 §6](../plans/11-GITHUB-REPO-INVENTORY.md). Read-only clones in `example_code/`, read but never run.
- **Status:** research only. Nothing was pushed to any repo; the 5 README drafts are for the owner to accept or reject.

---

## 0. How to read the cards

### 0.1 Card fields

| Field | Meaning |
|---|---|
| `repo_path` | Folder of the clone under `example_code/`. Every `file` below is relative to it. |
| `request` | The one fixed input every run replays. Invented demo content is labelled as invented. |
| `parts` | `id`, `kind`, `label`, `line` (one plain sentence), `file` (a real file in that repo). The `id` is what an event's `part` field will name. |
| `switches` | What the visitor can flip. `fault: true` marks a switch that breaks something. |
| `scenarios` | Named switch settings (`set`; anything not listed keeps its `default`) and how the run must end (`ends`). |
| `analogy` | One everyday picture, a few part-to-thing links, and where it breaks. |

Part `kind` words: `input`, `tool`, `store`, `index`, `retriever`, `model`, `agent`, `checker`, `gate`, `queue`, `ui`, `output`, `data`, `config`, `host`, `human`.

### 0.2 Honesty markers (R19)

Every switch has a `backed_by` value, and every scenario ending has a `basis` value. The room must show them on screen.

| Marker | Meaning |
|---|---|
| `code` | The repo has this switch or branch. The simulation follows the repo's own rule. |
| `recorded` | The repo contains a recorded run or output file for it. The room replays it. |
| `injected` | The code path exists in the repo, but nothing in the repo triggers it. The room injects the fault. |
| `counterfactual` | A what-if that the repo does not have. The room labels it as such. |
| `computed` (basis) | A number or verdict that `simulate()` calculates with the repo's own formula. |
| `scripted` (basis, or `backed_by` of a switch whose effect a model would judge) | The model step is a fixed script, as ADR-012 allows. The room says so. |

### 0.3 Ground rules that apply to all 12 machines

- **No private material (R16).** All demo content is invented for the room. No real notes, profiles, postings, keys or hostnames are used.
- **No other person's name** appears in a caption or card. Where a repo names co-authors, this document does not repeat them.
- **No live AI calls.** Where the repo calls a model, the machine replays a recorded or scripted answer. Parsing, scoring, gating and routing are computed with the repo's own logic.
- **No repo-reported headline numbers** (accuracy, "% fewer collisions", "% fewer false positives") appear in a machine unless the room computes them. §4 lists where a repo's own text claims more than its code does.

---

## 1. Summary table

| # | Repo | Machine | Size | Key switches (F = fault) |
|---:|---|---|:--:|---|
| 1 | `SecondBrain` | The Librarian's Desk | M | levels 1 to 5; stale index (F); no embedding model (F); ambiguous note |
| 2 | `DSW-Local-RAG` | The Open-Book Exam | M | search on/off; library fresh / stale / empty (F); pages 1 / 3 / 10; checker on/off |
| 3 | `Sudeep_final_submission` | The Converter Gate | M | file kind; AI captions on/off; Confidential label (F); review gate |
| 4 | `TRACE` | The Self-Healing Control Room | L | runtime; false alarm; fix works / partial / fails (F); heal trigger; AI provider none (F) |
| 5 | `ICARE` | The Three-Tier Command Chain | L | scenario; child fails (F); lossy link (F); tiny bus buffer (F) |
| 6 | `thesis-project` | Two Cars, One Crossing | M | baseline vs intentions; seed; model unreachable (F) |
| 7 | `GRASP` | The Seven-Step Driving Brain | L | A2A on/off (F); RAG on/off; MCP on/off; scenario 1 to 8; bad action (F) |
| 8 | `UniFund-Cityupstart` | The Agent Level-Up Lab | M | connectors; interview chunks; vague chunks (F); bad model JSON (F) |
| 9 | `accessibility-auditor` | The Two-Auditor Audit | M | semantic layer on/off; model call fails (F); flaky network (F) |
| 10 | `template-resume-automation` | The Honest-CV Gate | L | posting expired (F); weak fit; permit refused (F); tailor overreach (F); decisions pending; review error (F) |
| 11 | `DSA` | The Lesson Recorder | M | problem picker; step speed; wrong answer (F); endless loop (F) |
| 12 | `AI_Academy` | The Academy Request Path | S | request path; cron on/off; stale bundle (F). **Too thin: see §4** |

Size rule used: **S** is 7 parts or fewer and 3 switches or fewer. **M** is 8 to 12 parts and 4 switches or fewer. **L** is 13 or more parts, or 5 or more switches, or a chain of 7 or more stages.

---

## 2. Machine cards

### 2.1 `SecondBrain`: The Librarian's Desk

```yaml
machine:
  id: second-brain
  repo: SecondBrain
  repo_path: core/SecondBrain
  name: "The Librarian's Desk"
  complexity: M
  request: "One demo note invented for the room, never from the real vault: 'Idea: look up my notes by what they mean, not by exact words.' It is captured, filed, indexed, then one question is asked: 'retrieval of related material'."
  parts:
    - {id: capture, kind: input, label: "Capture", line: "Drops a raw thought into the inbox with no sorting.", file: ".claude/skills/capture/SKILL.md"}
    - {id: inbox, kind: store, label: "Inbox", line: "Unsorted captures wait here and nothing is lost.", file: "scripts/brain.py"}
    - {id: sorter, kind: agent, label: "Inbox sorter", line: "Files each note by the PARA rule; when unsure it picks resources and tags it review.", file: ".claude/skills/organize-inbox/SKILL.md"}
    - {id: shelves, kind: store, label: "PARA shelves", line: "Four folders hold filed notes: projects, areas, resources, archive.", file: "README.md"}
    - {id: wiki_index, kind: index, label: "Master index (L2)", line: "Rebuilds MEMORY.md with one line per note.", file: "scripts/brain.py"}
    - {id: link_check, kind: checker, label: "Link check", line: "Reports broken wiki-links and notes with no links at all.", file: ".claude/skills/link-check/SKILL.md"}
    - {id: search_index, kind: index, label: "Search index (L3)", line: "Turns each note into a vector; if the MiniLM model is missing it uses TF-IDF word weights.", file: "requirements.txt"}
    - {id: graph, kind: index, label: "Knowledge graph (L4)", line: "Notes and tags become nodes, links become edges, the most-linked notes are hubs.", file: "maps/knowledge-graph.md"}
    - {id: librarian, kind: agent, label: "Librarian (L5)", line: "Runs the whole upkeep loop: file, link, rebuild, digest.", file: ".claude/agents/librarian.md"}
    - {id: recall, kind: output, label: "Recall and search", line: "Answers 'what do I know about X' with ranked notes and paths.", file: ".claude/skills/semantic-search/SKILL.md"}
  switches:
    - {id: levels, type: choice, values: [1, 2, 3, 4, 5], default: 5, fault: false, backed_by: code, note: "Highest level switched on. Each level adds to the one below (LEVELS.md). Level 1 recall greps words; level 3 adds meaning search."}
    - {id: index_state, type: choice, values: ["fresh", "stale"], default: "fresh", fault: true, backed_by: code, note: "brain.py search loads .index/index.json and only rebuilds it when the file is missing. It never checks whether notes changed since."}
    - {id: embedder, type: choice, values: ["minilm", "tfidf"], default: "minilm", fault: true, backed_by: code, note: "brain.py _get_embedder() falls back to TF-IDF when sentence-transformers is missing or offline. TF-IDF only matches shared words."}
    - {id: note_kind, type: choice, values: ["clear", "ambiguous"], default: "clear", fault: false, backed_by: code, note: "organize-inbox: when project versus resource is unclear, prefer resource and tag it review."}
  scenarios:
    - id: l1_only
      name: "Level 1 only"
      set: {levels: 1}
      ends: {verdict: "miss", what: "The note is filed, but recall greps the words retrieval, related, material and finds nothing; meaning search is not switched on.", basis: computed}
    - id: all_five
      name: "All five levels, fresh index"
      set: {levels: 5}
      ends: {verdict: "ok", what: "The note ranks first by meaning, the graph shows it linked, and the index lists it.", basis: scripted}
    - id: stale_index
      name: "Stale index"
      set: {index_state: "stale"}
      ends: {verdict: "stale_result", what: "The note was filed after the last index run, so search never returns it. Running sync would fix it.", basis: computed}
    - id: no_embedding_model
      name: "No embedding model"
      set: {embedder: "tfidf"}
      ends: {verdict: "miss", what: "The question shares no words with the note, so TF-IDF scores it zero and prints 'nothing found'.", basis: computed}
    - id: ambiguous_note
      name: "Ambiguous note"
      set: {note_kind: "ambiguous"}
      ends: {verdict: "ok_with_review", what: "The sorter files it under resources and tags it review instead of inventing a project.", basis: scripted}
    - id: night_shift
      name: "Librarian night shift"
      set: {levels: 5, note_kind: "ambiguous"}
      ends: {verdict: "ok", what: "Inbox ends empty, orphan notes get links, indexes rebuild, and a digest is written.", basis: scripted}
  analogy:
    picture: "A small town library with a night librarian."
    maps:
      capture: "the returns slot"
      sorter: "shelving staff using a four-shelf rule"
      wiki_index: "the contents page"
      search_index: "the card catalogue"
      graph: "a wall map of 'see also' strings"
      librarian: "the night shift"
    breaks:
      - "A paper catalogue does not go stale by itself. Here it is a file that stays old until someone rebuilds it."
      - "A librarian understands the books. The search only measures word weights or vector distance, and the sorter is an AI that can misfile."
```

**Notes for `SDT-WLD-008`**
- Run on an invented vault only. `00-inbox/`, `daily/` and `people/` were not opened and must never appear (R16).
- The TF-IDF path can be computed with the repo's own algorithm (`_build_tfidf`, `tokenize`). The MiniLM scores are scripted fixtures; say so on screen.
- `brain.py` prints at most 8 matches and 10 hubs; keep those limits.

---

### 2.2 `DSW-Local-RAG`: The Open-Book Exam

```yaml
machine:
  id: local-rag
  repo: DSW-Local-RAG
  repo_path: own/DSW-Local-RAG
  name: "The Open-Book Exam"
  complexity: M
  request: "Question: 'How many days a week may I work from home?' The answer sits in one chunk of an invented company handbook. The library holds 12 chunks: handbook version 2 (dated 2024-06-01) says 3 days, version 1 (dated 2024-01-15) said 2 days. Demo text is invented; only the pipeline is real."
  parts:
    - {id: library, kind: store, label: "Document library", line: "The handbook text the pipeline ingests, each chunk tagged with source and date.", file: "local_rag_system.py"}
    - {id: splitter, kind: tool, label: "Chunk splitter", line: "Cuts text into 500-word pieces that overlap by 50 words.", file: "local_rag_system.py"}
    - {id: embedder, kind: model, label: "Embedding model", line: "Turns every chunk and the question into a vector (all-MiniLM-L6-v2).", file: "local_rag_system.py"}
    - {id: vector_store, kind: store, label: "Vector store", line: "Keeps chunks, vectors and metadata; can save to and load from a JSON file.", file: "local_rag_system.py"}
    - {id: retriever, kind: retriever, label: "Search (top k)", line: "Ranks chunks by cosine similarity and returns the best k.", file: "local_rag_system.py"}
    - {id: tray, kind: store, label: "Context tray", line: "The k chunks pasted into the prompt, each labelled with its score.", file: "local_rag_system.py"}
    - {id: model, kind: model, label: "Local model (Ollama)", line: "Reads the tray and answers; the prompt says to say so if the answer is not there.", file: "local_rag_system.py"}
    - {id: confidence, kind: checker, label: "Confidence score", line: "Blends retrieval depth, similarity, keyword overlap and answer length; capped at 95.", file: "compliance-rag-assistant/compliance_utils.py"}
    - {id: self_eval, kind: checker, label: "Self-evaluation", line: "Asks the model to grade its own completeness and accuracy and list issues.", file: "compliance-rag-assistant/compliance_utils.py"}
    - {id: answer, kind: output, label: "Answer with sources", line: "The final text; the compliance app adds numbered source markers.", file: "compliance-rag-assistant/offline/rag_engine.py"}
  switches:
    - {id: search, type: choice, values: ["on", "off"], default: "on", fault: true, backed_by: counterfactual, note: "The repo always searches. 'off' shows a model answering with an empty tray."}
    - {id: library, type: choice, values: ["fresh", "stale", "empty"], default: "fresh", fault: true, backed_by: code, note: "stale = a saved store loaded with load() before the handbook changed. empty = nothing ingested; query() returns a fixed 'no relevant documents' message and never calls the model."}
    - {id: pages, type: choice, values: [1, 3, 10], default: 3, fault: false, backed_by: code, note: "The k argument of query(); the repo default is 3 (7 in the compliance engine)."}
    - {id: checker, type: choice, values: ["on", "off"], default: "on", fault: false, backed_by: code, note: "answer() takes enable_self_eval, default true."}
  scenarios:
    - id: healthy
      name: "Healthy run"
      set: {}
      ends: {verdict: "ok", what: "The version 2 chunk ranks first, the answer says 3 days and cites it, and the confidence score is computed from the real formula.", basis: computed}
    - id: no_search
      name: "No search"
      set: {search: "off"}
      ends: {verdict: "ungrounded", what: "The tray is empty, so the model guesses from memory; the checker finds no sources behind the answer.", basis: scripted}
    - id: stale_library
      name: "Stale library"
      set: {library: "stale"}
      ends: {verdict: "stale_answer", what: "The answer says 2 days with a real source and a good score. Citations prove where it came from, not that it is current.", basis: computed}
    - id: crowded_tray
      name: "Ten pages in the tray"
      set: {pages: 10}
      ends: {verdict: "buried", what: "The right chunk is in the tray among nine others; the prompt grows tenfold and the scripted model loses the line.", basis: scripted}
    - id: empty_library
      name: "Empty library"
      set: {library: "empty"}
      ends: {verdict: "ok_refusal", what: "The fixed message 'no relevant documents found, please ingest some' appears and the model is never called.", basis: computed}
    - id: unchecked_stale
      name: "Stale and unchecked"
      set: {library: "stale", checker: "off"}
      ends: {verdict: "unchecked_wrong", what: "A confident out-of-date answer leaves with no score and no self-evaluation.", basis: computed}
  analogy:
    picture: "An open-book exam with a helpful librarian who fetches pages."
    maps:
      library: "the textbook shelf"
      retriever: "the librarian finding pages"
      tray: "the pages on the student's desk"
      model: "the student"
      checker: "the examiner checking page references"
    breaks:
      - "A student understands the page. The model only continues text."
      - "The librarian can hand over the wrong page with full confidence, and an old edition still has page numbers."
```

**Notes for `SDT-WLD-008`**
- `local_rag_system.py` has no checker. The checker parts come from the second app in the same repo, `compliance-rag-assistant/`. The room should say "from the compliance app".
- `search: off` and `library: stale` (as a content difference) are counterfactual teaching switches. `library: empty` and `pages` are real.
- The 'buried' ending depends on a scripted model. The repo does not show how `llama3.2` behaves with ten chunks.

---

### 2.3 `Sudeep_final_submission`: The Converter Gate

```yaml
machine:
  id: doc-converter
  repo: Sudeep_final_submission
  repo_path: own/Sudeep_final_submission
  name: "The Converter Gate"
  complexity: M
  request: "One invented file named 'policy_pack' is uploaded for conversion to Markdown, with classification Internal. It comes in three kinds (the file_kind switch): a searchable PDF, a scanned PDF (pages are pictures), and an Excel workbook with two embedded images."
  parts:
    - {id: upload, kind: ui, label: "Upload form", line: "The user picks a file and fills in owner, department and classification.", file: "frontend/src/pages/DocumentsPage.tsx"}
    - {id: analyzer, kind: gate, label: "File analyser", line: "Looks inside for images and merged cells and recommends standard, AI-recommended or AI-required.", file: "backend/app/services/file_analyzer.py"}
    - {id: class_gate, kind: gate, label: "Classification gate", line: "Confidential and Restricted files are never sent to the AI plugin; the flag is dropped.", file: "backend/app/main.py"}
    - {id: converter, kind: tool, label: "Converter", line: "Excel goes through openpyxl sheet by sheet; PDF, Word and PowerPoint go through MarkItDown.", file: "backend/app/services/markdown_converter.py"}
    - {id: ai_plugin, kind: model, label: "AI plugin (Azure OpenAI)", line: "Describes embedded images and reads scanned pages; every call is costed in tokens and dollars.", file: "backend/app/services/ai_plugin.py"}
    - {id: confidence, kind: checker, label: "Confidence scorer", line: "Scores structure, completeness, images and formatting from 0 to 100 with weights 35, 35, 15, 15.", file: "backend/app/services/confidence_scorer.py"}
    - {id: review_gate, kind: gate, label: "Review gate", line: "Labels the score High from 85, Medium from 65, otherwise Low; Low means manual review.", file: "frontend/src/pages/DocumentsPage.tsx"}
    - {id: store, kind: store, label: "Local store", line: "Saves the raw file, the Markdown and a JSON manifest with a SHA-256 hash.", file: "backend/app/config.py"}
    - {id: assistant, kind: agent, label: "Knowledge assistant", line: "Searches the converted Markdown with BM25 and answers with citations.", file: "backend/app/services/rag_service.py"}
  switches:
    - {id: file_kind, type: choice, values: ["searchable_pdf", "scanned_pdf", "excel_images"], default: "searchable_pdf", fault: false, backed_by: code, note: "Each kind takes a different branch in the analyser and the scorer."}
    - {id: ai_captions, type: choice, values: ["on", "off"], default: "off", fault: false, backed_by: code, note: "The enable_plugin flag. It only works when Azure credentials exist (is_plugin_available)."}
    - {id: classification, type: choice, values: ["Internal", "Confidential"], default: "Internal", fault: true, backed_by: code, note: "main.py turns the plugin off for Confidential and Restricted without adding a warning to the response."}
    - {id: review_gate_mode, type: choice, values: ["labels_only", "hold_low"], default: "labels_only", fault: false, backed_by: counterfactual, note: "The repo shows the Low label but still saves. 'hold_low' is a machine-only gate that parks Low files for a reviewer."}
  scenarios:
    - id: searchable_pdf
      name: "Searchable PDF, no AI"
      set: {}
      ends: {verdict: "ok", what: "Standard conversion; the scorer's table-free text-PDF branch gives about 78, Medium.", basis: computed}
    - id: scanned_no_ai
      name: "Scanned PDF, no AI"
      set: {file_kind: "scanned_pdf"}
      ends: {verdict: "low_confidence", what: "The analyser recommends AI, the Markdown body is empty, and the scorer gives about 42, Low. The assistant has nothing to cite.", basis: computed}
    - id: scanned_with_ai
      name: "Scanned PDF with AI captions"
      set: {file_kind: "scanned_pdf", ai_captions: "on"}
      ends: {verdict: "ok_with_cost", what: "The plugin reads the pages, text appears, the score is recomputed, and the token cost is shown.", basis: scripted}
    - id: confidential_blocked
      name: "Confidential label"
      set: {file_kind: "scanned_pdf", ai_captions: "on", classification: "Confidential"}
      ends: {verdict: "silently_blocked", what: "The plugin is dropped without a warning, so the result equals the no-AI run: empty Markdown, Low.", basis: computed}
    - id: excel_dropped_images
      name: "Excel with images, no AI"
      set: {file_kind: "excel_images"}
      ends: {verdict: "images_dropped", what: "Tables convert well, the two images are silently dropped, and the limitation is listed.", basis: computed}
    - id: held_for_review
      name: "Low-confidence gate"
      set: {file_kind: "scanned_pdf", review_gate_mode: "hold_low"}
      ends: {verdict: "held", what: "The file is parked for a reviewer instead of being saved as if it were usable.", basis: computed}
  analogy:
    picture: "Photocopying a book chapter for a study group, with a stamp saying how readable the copy is."
    maps:
      converter: "the photocopier"
      ai_plugin: "a volunteer who types up the pictures"
      confidence: "the readability stamp"
      class_gate: "a 'do not take out of the room' rule"
    breaks:
      - "The stamp is a rule of thumb from file size and structure, not a read-back. A high score does not prove every figure survived."
      - "A photocopier cannot silently ignore a stamp saying 'confidential'. Here the plugin is dropped and the user is not told."
```

**Notes for `SDT-WLD-008`**
- The repo holds a duplicate tree under `Sudeep_final_clean/`. Use the root `backend/` and `frontend/` paths above.
- The scores (about 78 and about 42) come from `_score_pdf`: structure 75, content 80 or 20, images 100 or 0, formatting 60. The room should compute them, not hard-code them.
- Image analysis needs Azure credentials. The plugin step is scripted; the analyser, scorer, gates and BM25 search are real.

---

### 2.4 `TRACE`: The Self-Healing Control Room

```yaml
machine:
  id: trace-selfheal
  repo: TRACE
  repo_path: own/TRACE
  name: "The Self-Healing Control Room"
  complexity: L
  request: "One alert: 'Agent Process Crash' on Tower-7, region us-east-1, severity critical. The repo's issue table maps this issue type to the redeploy_agent fix."
  parts:
    - {id: alert, kind: input, label: "Alert", line: "A tower agent crashes; an issue appears with a title, severity and suggested action.", file: "client/server/principal_agent_bridge.py"}
    - {id: validator, kind: checker, label: "Alert check", line: "The health monitor checks the alert is real; false alarms are logged and the run stops.", file: "AWS/aws-production/03-lambda-tools/health_monitor/handler.py"}
    - {id: severity, kind: gate, label: "Severity switch", line: "Critical gets a fix plus an on-call page in parallel; warning gets the fix only.", file: "AWS/aws-production/05-step-functions/self-healing-workflow.json"}
    - {id: principal, kind: agent, label: "Principal agent", line: "The top agent that picks restart, redeploy or reroute.", file: "principal_agent/agent.py"}
    - {id: provider, kind: model, label: "AI provider", line: "Gemini or Bedrock explains and decides; canned text is used when neither is available.", file: "client/server/agent_integration.py"}
    - {id: fixer, kind: tool, label: "Remediation tools", line: "restart_agent, redeploy_agent, reroute_traffic and rollback_change; each reports success or a next step.", file: "principal_agent/tools/remediation.py"}
    - {id: oncall, kind: tool, label: "On-call page", line: "On the critical path a message is published to engineers in parallel with the fix.", file: "AWS/aws-production/05-step-functions/self-healing-workflow.json"}
    - {id: settle, kind: queue, label: "Settle wait", line: "The workflow waits 30 seconds before looking again.", file: "AWS/aws-production/05-step-functions/self-healing-workflow.json"}
    - {id: health, kind: checker, label: "Health re-check", line: "Reads the tower status after the fix: healthy, warning or worse.", file: "principal_agent/tools/health_monitor.py"}
    - {id: evaluate, kind: gate, label: "Evaluate result", line: "Healthy logs success, warning schedules a follow-up, anything else escalates.", file: "AWS/aws-production/05-step-functions/self-healing-workflow.json"}
    - {id: humans, kind: human, label: "Escalation to humans", line: "Logs the case, notifies engineering and opens an ops item.", file: "AWS/aws-production/05-step-functions/self-healing-workflow.json"}
    - {id: dashboard, kind: ui, label: "Operator dashboard", line: "Shows active issues; a click on Auto Remediate calls the trigger endpoint.", file: "client/server/dashboard_server.py"}
    - {id: register, kind: store, label: "Issue register", line: "Marks an issue Resolved when remediation starts; unresolved issues are dropped after 15 minutes.", file: "client/server/principal_agent_bridge.py"}
  switches:
    - {id: runtime, type: choice, values: ["aws_workflow", "local_dashboard"], default: "aws_workflow", fault: false, backed_by: code, note: "aws_workflow follows the Step Functions definition: validate, fix, wait, re-check, evaluate. local_dashboard follows the Flask path: click, fix, mark Resolved. The definition is read, never deployed."}
    - {id: alert_real, type: choice, values: ["real", "false_positive"], default: "real", fault: false, backed_by: code, note: "The workflow's CheckAlertValidity branch."}
    - {id: fix_result, type: choice, values: ["works", "partial", "fails"], default: "works", fault: true, backed_by: injected, note: "The repo's tools succeed 75 to 80 percent of the time by random.choice. The room replaces chance with a seeded choice."}
    - {id: heal_trigger, type: choice, values: ["auto_heal", "operator_click", "none"], default: "auto_heal", fault: true, backed_by: code, note: "auto_heal fires 30 seconds after an issue appears (auto_heal_delay_seconds). none = nobody acts."}
    - {id: provider_up, type: choice, values: ["gemini", "bedrock", "none"], default: "gemini", fault: true, backed_by: code, note: "TRACE_AI_BACKEND picks the provider. With none, agent_integration.py falls back to canned text and direct tool calls."}
  scenarios:
    - id: clean_heal
      name: "Clean heal"
      set: {}
      ends: {verdict: "ok", what: "Validate, severity critical, fix and page in parallel, wait 30 s, tower healthy, success logged, resolution sent.", basis: computed}
    - id: false_alarm
      name: "False alarm"
      set: {alert_real: "false_positive"}
      ends: {verdict: "ok_no_action", what: "The alert check fails the alert, a false positive is logged, and no fix runs.", basis: computed}
    - id: partial_fix
      name: "Partial fix"
      set: {fix_result: "partial"}
      ends: {verdict: "partial", what: "Tower shows warning after the wait; partial success is recorded and a follow-up is scheduled.", basis: computed}
    - id: fix_fails_escalates
      name: "Fix fails, humans called"
      set: {fix_result: "fails"}
      ends: {verdict: "escalated", what: "Tower stays bad; the case is logged, engineering is notified and an ops item is opened.", basis: computed}
    - id: resolved_too_early
      name: "Dashboard says Resolved too early"
      set: {runtime: "local_dashboard", fix_result: "fails", heal_trigger: "operator_click"}
      ends: {verdict: "false_resolved", what: "The tool reports failure, yet the register already marked the issue Resolved before the result came back.", basis: computed}
    - id: nobody_acts
      name: "Nobody acts"
      set: {runtime: "local_dashboard", heal_trigger: "none"}
      ends: {verdict: "dropped_unhandled", what: "The issue sits Active, then disappears from the register after 15 minutes with no fix.", basis: computed}
    - id: no_ai_provider
      name: "No AI provider"
      set: {provider_up: "none"}
      ends: {verdict: "ok_canned_text", what: "The fix still runs through direct tool calls; the explanation text is a fixed fallback and the source says so.", basis: scripted}
  analogy:
    picture: "A night-shift ambulance dispatcher: check the call is real, send the crew, wait, ask 'is the patient stable?', call a doctor if not."
    maps:
      validator: "confirming the call is not a prank"
      fixer: "the ambulance crew"
      settle: "waiting at the scene"
      evaluate: "the stable-or-not decision"
      humans: "calling the hospital doctor"
    breaks:
      - "Real crews report back before the case is closed. The local dashboard closes the case first."
      - "Here the 'crew' is a function that succeeds by dice roll. Nothing is actually repaired."
```

**Notes for `SDT-WLD-008`**
- The tools in `remediation.py` and `health_monitor.py` simulate their results with `random`. The room uses seeded outcomes and says so.
- `dashboard_server.py` `trigger_remediation` calls `agent_integration.auto_remediate` and then `bridge.trigger_remediation`, so one click can run the fix path twice. Worth showing as a detail, not as a headline.
- `AUTO_REMEDIATION_ENABLED` appears in `.env.example` only; no code reads it. The real switch is `auto_heal_enabled` in `principal_agent_bridge.py`.
- TRACE may be a joint project. Do not name anyone in captions (see §4).

---

### 2.5 `ICARE`: The Three-Tier Command Chain

```yaml
machine:
  id: icare-command
  repo: ICARE
  repo_path: own/ICARE
  name: "The Three-Tier Command Chain"
  complexity: L
  request: "One command to the highway parent: a lane change to lane 2 at 30 m/s (the defaults in _execute_highway_scenario). It becomes three linked tasks: track nearby cars, plan the manoeuvre, control the car."
  parts:
    - {id: principal, kind: agent, label: "Principal agent", line: "Top of the tree: reads health, switches scenario and delegates.", file: "icare_principal/agent.py"}
    - {id: registry, kind: store, label: "Agent registry", line: "In-memory list of who is active or on standby and which children belong to which parent.", file: "icare_principal/tools/health_monitor.py"}
    - {id: switcher, kind: tool, label: "Scenario switcher", line: "Makes one parent active and puts the others and their children on standby.", file: "icare_principal/tools/coordination.py"}
    - {id: highway_parent, kind: agent, label: "Highway parent (100)", line: "Splits a lane change into track, plan and control tasks.", file: "icare_principal/parent_agents/highway_parent_a2a.py"}
    - {id: urban_parent, kind: agent, label: "Urban parent (200)", line: "City driving coordinator; defined as a prompt, with no message-passing class in this repo.", file: "icare_principal/parent_agents/urban_parent.py"}
    - {id: emergency_parent, kind: agent, label: "Emergency parent (300)", line: "Critical-safety coordinator; also a prompt only.", file: "icare_principal/parent_agents/emergency_parent.py"}
    - {id: bus, kind: queue, label: "A2A bus", line: "Publish and subscribe with a ring buffer, backpressure error and duplicate filtering.", file: "icare_principal/libs/a2a/bus.py"}
    - {id: qos, kind: checker, label: "Link quality monitor", line: "Flags average loss above 15 percent, jitter above 120 ms or round trip above 200 ms.", file: "icare_principal/libs/a2a/qos.py"}
    - {id: tracking, kind: agent, label: "Tracking child (1001)", line: "Estimates the car's state and watches neighbours.", file: "icare_principal/child_agents/tracking_child.py"}
    - {id: planning, kind: agent, label: "Planning child (1002)", line: "Plans the trajectory for the lane change.", file: "icare_principal/child_agents/planning_child.py"}
    - {id: control, kind: agent, label: "Control child (1003)", line: "Turns the plan into low-level control.", file: "icare_principal/child_agents/control_child.py"}
    - {id: safety, kind: agent, label: "Safety child (1007)", line: "Checks spacing and collision risk for the emergency parent.", file: "icare_principal/child_agents/safety_child.py"}
    - {id: results, kind: output, label: "Task results", line: "Each child reports success, data, error and time; the parent counts completed and failed.", file: "icare_principal/schemas.py"}
  switches:
    - {id: scenario, type: choice, values: ["highway", "urban", "emergency"], default: "highway", fault: false, backed_by: code, note: "switch_scenario() accepts exactly these three."}
    - {id: child_fault, type: choice, values: ["none", "planning_fails", "control_fails"], default: "none", fault: true, backed_by: injected, note: "A child can return success false with an error message; the parent handler for it exists, but nothing in the repo triggers it."}
    - {id: link_quality, type: choice, values: ["normal", "lossy"], default: "normal", fault: true, backed_by: code, note: "normal = the demo's own ramp (RTT 10 to 55 ms, loss 0 to 9 percent, jitter 5 to 23 ms), no alarm. lossy = loss averaging above 15 percent."}
    - {id: bus_buffer, type: choice, values: [2048, 2], default: 2048, fault: true, backed_by: code, note: "buffer_size is a constructor argument and a config value; a full topic raises BackpressureError."}
  scenarios:
    - id: healthy_lane_change
      name: "Healthy lane change"
      set: {}
      ends: {verdict: "ok", what: "Three tasks assigned, three results back, parent counts 3 completed and 0 failed.", basis: computed}
    - id: planning_fails
      name: "Planning child fails"
      set: {child_fault: "planning_fails"}
      ends: {verdict: "failure_not_contained", what: "The parent counts one failed task, yet the control task was already sent: dependencies are written into the task but nothing enforces them.", basis: computed}
    - id: switch_to_emergency
      name: "Switch to emergency"
      set: {scenario: "emergency"}
      ends: {verdict: "ok_registry_only", what: "The registry makes the emergency parent active with safety and control children; highway children go to standby. No emergency message flow exists in this repo.", basis: computed}
    - id: lossy_link
      name: "Lossy link"
      set: {link_quality: "lossy"}
      ends: {verdict: "degraded_but_delivered", what: "A high-loss warning is raised, but messages are still delivered and nothing slows or retries.", basis: computed}
    - id: tiny_buffer
      name: "Tiny bus buffer"
      set: {bus_buffer: 2}
      ends: {verdict: "stalled", what: "The third task hits a full topic, BackpressureError is logged, and the control child never hears about it.", basis: computed}
  analogy:
    picture: "A restaurant kitchen brigade: head chef, section chefs, line cooks, and order tickets on a rail."
    maps:
      principal: "the head chef"
      highway_parent: "the grill section chef"
      tracking: "the prep cook"
      bus: "the ticket rail"
      qos: "the noise level in the kitchen"
    breaks:
      - "A cook who sees the previous step burn would not plate it. Here the next ticket goes out anyway."
      - "Real tickets are signed by the chef. The signing module exists in the repo, but the bus and agents never call it."
```

**Notes for `SDT-WLD-008`**
- Only the highway parent has a real message-passing class. Urban and emergency parents are ADK prompt agents, and the scenario switch changes the registry, not message flow. The room must say so.
- Children return fixed mock values (the safety child's risk and spacing are constants, so it always answers SAFE). The timing, counts and bus rules are real; the "driving" is not.
- `libs/a2a/signing.py` (Ed25519) is present but unused by the bus and agents. `configs/a2a.yaml` names NATS, Redis and Kafka, yet only the in-process bus exists in the Python code.
- A second lens for the same room is `simulation/cav_marl_project/sumo/SCENARIO_INTENTIONS.md`: a follower that ignores the leader's intention rear-ends an obstacle, and one that reads it does not. It is documented; running it needs SUMO, so it is not part of this machine.

---

### 2.6 `thesis-project`: Two Cars, One Crossing

```yaml
machine:
  id: thesis-intersection
  repo: thesis-project
  repo_path: own/thesis-project
  name: "Two Cars, One Crossing"
  complexity: M
  request: "Two controlled cars (Agent_A and Agent_B) cross a four-way intersection among 8 background cars. Each step they may only choose SLOWER, IDLE or FASTER. Every run replays a recorded episode, not a live model call."
  parts:
    - {id: sim, kind: input, label: "Intersection simulator", line: "HighwayEnv intersection-v1 with 2 controlled cars and 8 background cars; 2 decisions per second.", file: "multi_agent_llm/config.py"}
    - {id: observer, kind: tool, label: "Observation writer", line: "Turns the numbers into sentences: positions, speeds, nearby cars, time to collision and risk level.", file: "multi_agent_llm/observation.py"}
    - {id: bus, kind: queue, label: "Intention bus", line: "Stores each car's latest message so the other car can read it.", file: "multi_agent_llm/communication.py"}
    - {id: agent_a, kind: agent, label: "Agent_A", line: "Reads its view plus Agent_B's last message; the prompt says Agent_A yields first.", file: "multi_agent_llm/agent.py"}
    - {id: agent_b, kind: agent, label: "Agent_B", line: "Reads its view plus Agent_A's message and proceeds when A yields.", file: "multi_agent_llm/agent.py"}
    - {id: model, kind: model, label: "Language model", line: "Returns intention, reasoning and action as JSON at temperature 0.3.", file: "multi_agent_llm/prompts/system_prompt.txt"}
    - {id: baseline, kind: agent, label: "Baseline driver", line: "No model and no messages: always IDLE.", file: "multi_agent_llm/run_intersection.py"}
    - {id: mapper, kind: tool, label: "Action mapper", line: "Maps text to SLOWER, IDLE or FASTER; anything unreadable becomes IDLE.", file: "multi_agent_llm/action.py"}
    - {id: step, kind: tool, label: "Simulator step", line: "Applies both actions; a collision costs 5 reward points, arriving gains 1.", file: "multi_agent_llm/run_intersection.py"}
    - {id: log, kind: output, label: "Episode log", line: "Per step: both intentions, actions, reward and whether a crash happened.", file: "multi_agent_llm/logger.py"}
  switches:
    - {id: mode, type: choice, values: ["baseline", "intentions"], default: "intentions", fault: false, backed_by: code, note: "run_intersection.py --baseline swaps both cars for the always-IDLE driver."}
    - {id: seed, type: choice, values: [0, 4, 13, 15], default: 4, fault: false, backed_by: recorded, note: "Recorded model runs exist for seeds 0, 4, 13 and 15. A recorded baseline exists for seed 4 only; other baselines are computable offline with no model."}
    - {id: model_up, type: choice, values: ["yes", "no"], default: "yes", fault: true, backed_by: code, note: "agent.py decide() catches any model error and returns 'Communication error, maintaining current speed' with action IDLE."}
  scenarios:
    - id: baseline_seed4
      name: "Baseline, seed 4"
      set: {mode: "baseline", seed: 4}
      ends: {verdict: "crash", what: "Both cars hold IDLE and the log marks a crash at step 7.", basis: recorded}
    - id: intentions_seed4
      name: "Intentions, seed 4"
      set: {seed: 4}
      ends: {verdict: "crash_later", what: "The cars talk and last 23 steps, then the log marks a crash at step 23 anyway.", basis: recorded}
    - id: intentions_seed0
      name: "Intentions, seed 0"
      set: {seed: 0}
      ends: {verdict: "ok", what: "Agent_A slows several times while Agent_B goes first; 10 steps, no crash flagged.", basis: recorded}
    - id: intentions_seed13
      name: "Intentions, seed 13"
      set: {seed: 13}
      ends: {verdict: "ok", what: "19 steps, both cars get through, no crash flagged.", basis: recorded}
    - id: model_down_seed4
      name: "Model unreachable, seed 4"
      set: {seed: 4, model_up: "no"}
      ends: {verdict: "crash", what: "Both cars fall back to IDLE, which is exactly the baseline's behaviour, so it ends like the recorded baseline run: a crash at step 7.", basis: recorded}
  analogy:
    picture: "Two drivers at a four-way stop texting each other 'I'll wait' and 'I'll go'."
    maps:
      bus: "the text thread"
      agent_a: "the driver who promised to yield"
      baseline: "a driver who never looks at the phone"
    breaks:
      - "A text can be late or wrong. The cars read a snapshot only twice a second, and nothing checks that a message is true."
      - "The recorded runs do not show that talking always helps: one of four recorded talking runs still ended in a crash."
```

**Notes for `SDT-WLD-008`**
- The model step is the recorded messages from `simulation_llm_seed*.json`, shown as scripted. The room must show the crash in seed 4 plainly; no caption may claim that sharing intentions prevents crashes.
- `HighwayEnv-master/` is a third-party MIT-licensed simulator vendored into the repo. Do not copy it into this project (R24).
- `multi_agent_llm/plan.md` contains an Azure resource hostname. Do not repeat it anywhere.

---

### 2.7 `GRASP`: The Seven-Step Driving Brain

```yaml
machine:
  id: grasp-pipeline
  repo: GRASP
  repo_path: own/GRASP
  name: "The Seven-Step Driving Brain"
  complexity: L
  request: "Scenario 1, the 2-car intersection: two cars approach from perpendicular roads. Every step the ego car runs the same 7-step pipeline and picks an action. Recorded with-AI and without-AI intersection runs exist from the research demo's own scripted agents (not from the pipeline's agent class)."
  parts:
    - {id: scene, kind: input, label: "Driving scene", line: "A highway-env road for one of 8 scenarios, with 2 to 4 cars at intersections.", file: "Final_submission/python/environments.py"}
    - {id: perception, kind: tool, label: "1. Perception (15 ms budget)", line: "Reads the car's own state, the others around it, and the nearest distance.", file: "Final_submission/python/grasp_agent.py"}
    - {id: kb, kind: store, label: "Knowledge base", line: "Ten entries: seven traffic rules, one map layout and two history patterns.", file: "Final_submission/python/knowledge_base.py"}
    - {id: rag, kind: retriever, label: "2. Retrieval (45 ms budget)", line: "Looks up the three entries mapped to this scenario; the 45 ms is a fixed number.", file: "Final_submission/python/knowledge_base.py"}
    - {id: mcp, kind: tool, label: "3. Resource view (10 ms budget)", line: "Rewrites the scene into four named resources: lidar, map, traffic, regulations.", file: "Final_submission/python/grasp_agent.py"}
    - {id: decision, kind: agent, label: "4. Decision (80 ms budget)", line: "Rules pick lane change, slow down or carry on; each rule has a fixed confidence.", file: "Final_submission/python/grasp_agent.py"}
    - {id: a2a, kind: queue, label: "5. Intention broadcast (25 ms budget)", line: "Sends the chosen action, confidence and a one-line reason to nearby cars.", file: "Final_submission/python/grasp_agent.py"}
    - {id: safety, kind: gate, label: "6. Safety check (15 ms budget)", line: "Forces SLOWER when something is within 15 m; replaces an invalid action with IDLE.", file: "Final_submission/python/grasp_agent.py"}
    - {id: optimise, kind: output, label: "7. Metrics log", line: "Records latency, messages and safe steps for later tuning.", file: "Final_submission/python/metrics.py"}
    - {id: recordings, kind: data, label: "Recorded runs", line: "Saved with-AI and without-AI runs from the research demo's scripted agents, frame by frame.", file: "research_demo/final_code/demo1_highway_simulation/scenarios/intersection_with_ai.json"}
  switches:
    - {id: a2a_on, type: choice, values: ["on", "off"], default: "on", fault: true, backed_by: code, note: "GRASPAgent a2a_enabled. Off = a reactive agent that always picks FASTER and has no proactive yield or safety override."}
    - {id: rag_on, type: choice, values: ["on", "off"], default: "on", fault: false, backed_by: code, note: "rag_enabled. Off = no scenario recommendation, so the default driving branch is used."}
    - {id: mcp_on, type: choice, values: ["on", "off"], default: "on", fault: false, backed_by: code, note: "mcp_enabled. It changes the resource view only; the decision rules never read it, so the action is the same."}
    - {id: scenario_id, type: choice, values: [1, 2, 3, 6, 8], default: 1, fault: false, backed_by: code, note: "1 to 3 are intersections with 2, 3 and 4 cars (traffic density); 6 is the pedestrian crossing; 8 is the emergency vehicle. The repo has 8 scenarios in all."}
    - {id: action_valid, type: choice, values: ["yes", "no"], default: "yes", fault: true, backed_by: injected, note: "Step 6 layer 1 replaces an action outside the action space with IDLE and flags a fallback. Nothing triggers it in the repo."}
  scenarios:
    - id: all_on
      name: "Everything on, 2-car intersection"
      set: {}
      ends: {verdict: "ok", what: "The pipeline view shows early slowing (nearest car under 35 m, or the first 3 steps); the recorded with-AI run lasts 100 steps with no collision.", basis: recorded}
    - id: a2a_off
      name: "No intention sharing"
      set: {a2a_on: "off"}
      ends: {verdict: "crash", what: "The reactive branch always picks FASTER; the recorded without-AI run (a scripted distracted driver) stops after 38 steps with a collision.", basis: recorded}
    - id: four_car
      name: "Four cars, all on"
      set: {scenario_id: 3}
      ends: {verdict: "ok", what: "Sequential passage: the retrieval entry says yield, and the agent slows whenever a car is near.", basis: computed}
    - id: pedestrian_stop
      name: "Pedestrian crossing"
      set: {scenario_id: 6}
      ends: {verdict: "ok_stopped", what: "The retrieval entry says full stop, the agent picks SLOWER, and the recorded run averages about 2 m/s with no collision.", basis: recorded}
    - id: emergency_pull_over
      name: "Emergency vehicle"
      set: {scenario_id: 8}
      ends: {verdict: "ok", what: "The entry says pull over: LANE_RIGHT if the right lane is free, otherwise SLOWER.", basis: computed}
    - id: bad_action
      name: "Invalid action"
      set: {action_valid: "no"}
      ends: {verdict: "fallback", what: "Step 6 swaps the action for IDLE and shows 'fallback activated'.", basis: computed}
  analogy:
    picture: "A learner driver with a rulebook in the glovebox, a CB radio, a standard dashboard and an instructor's foot over a second brake."
    maps:
      rag: "looking up the rulebook"
      a2a: "saying on the radio what you plan to do"
      mcp: "reading gauges that look the same in every car"
      safety: "the instructor's brake"
    breaks:
      - "In this repo the rulebook lookup and the thinking are scripted rules, not a language model."
      - "A radio only helps if the other car listens; nothing in the demo checks that."
```

**Notes for `SDT-WLD-008`**
- This machine runs the repo's rule-based `GRASPAgent`. It is not an LLM. The nine-model comparison tables in `config.py` are constants copied from the paper, not measured by the demo; the room must not show them as results.
- Knowledge retrieval is simulated: a fixed scenario-to-entry map, random similarity scores between 0.85 and 0.96, and a fixed 45 ms.
- The recorded JSON files are exported by `research_demo/final_code/demo1_highway_simulation/main.py`, which has its own scripted agents: one that shares intentions and a "distracted driver" for the without-AI case. They are not recordings of `GRASPAgent`. The room must say "recorded from the research demo", and compute the pipeline view (budgets, rules, safety check) from `GRASPAgent` on the recorded frames, labelled as a pipeline view.
- The `ADK/` folder is an empty submodule pointer in this clone. Doc 11 calls GRASP "ADK agents"; this clone does not back that (see §4).
- Co-authors are listed in `Final_submission/python/config.py`. Do not name them.

---

### 2.8 `UniFund-Cityupstart` (UniMind): The Agent Level-Up Lab

```yaml
machine:
  id: unimind-levelup
  repo: UniFund-Cityupstart
  repo_path: own/UniFund-Cityupstart
  name: "The Agent Level-Up Lab"
  complexity: M
  request: "An invented student ('Student A') answers three onboarding questions (focus: career switch, goal: ship a first product, fear: running out of money) and asks for a six-month simulation. Only the connectors switched on and the interview chunks saved change between runs."
  parts:
    - {id: onboarding, kind: ui, label: "Onboarding questions", line: "Three adaptive questions: focus, goal, fear.", file: "frontend-react/src/pages/OnboardingPage.jsx"}
    - {id: interview, kind: agent, label: "Knowledge interview", line: "A chatbot that saves what the student shares as knowledge chunks.", file: "backend-python/routers/chatbot_router.py"}
    - {id: connectors, kind: tool, label: "Connectors (simulated)", line: "Eight sources each add a fixed number to the level counter in the browser; nothing is imported and no sign-in happens.", file: "frontend-react/src/data/knowledgeBase.js"}
    - {id: chunks, kind: store, label: "Knowledge chunks", line: "A database table of what the interview saved about the student.", file: "backend-python/db.py"}
    - {id: chunk_judge, kind: checker, label: "Chunk quality judge", line: "A model scores each chunk 1 to 10; vague lines like 'I like tech' score 1 to 3.", file: "backend-python/services/eval_service.py"}
    - {id: level, kind: gate, label: "Level calculator", line: "Adds connector and chat chunks in the browser: 0 Baby, 1-5 Small, 6-15 Middle, 16-30 High, 31+ Max.", file: "frontend-react/src/data/knowledgeBase.js"}
    - {id: simulate, kind: tool, label: "Simulation request", line: "Takes the 15 newest database chunks plus the three onboarding answers.", file: "backend-python/routers/simulate_router.py"}
    - {id: model, kind: model, label: "Life-path model", line: "Must return exactly three paths whose probabilities add to 100.", file: "backend-python/services/azure_openai.py"}
    - {id: fallback, kind: tool, label: "Fallback template", line: "The same three generic paths (45, 35, 20) for everybody when the model's output is unusable.", file: "backend-python/routers/simulate_router.py"}
    - {id: sim_judge, kind: checker, label: "Simulation judge", line: "Scores personalisation and groundedness and lists claims with no support.", file: "backend-python/services/eval_service.py"}
    - {id: timeline, kind: ui, label: "Timeline and signal banner", line: "Shows the paths and a signal label from the chunk count: Minimal up to Deep Signal.", file: "frontend-react/src/pages/TimelinePage.jsx"}
    - {id: network, kind: data, label: "Agent network", line: "1,401 procedurally generated agents with stable seeded names.", file: "backend-python/services/agent_seed.py"}
  switches:
    - {id: connectors_on, type: set, values: ["linkedin", "github", "resume", "ieee", "portfolio", "azure", "youtube", "x"], default: [], fault: false, backed_by: code, note: "Level counter only: linkedin 8, github 7, resume 5, ieee 5, portfolio 4, azure 4, youtube 3, x 3; all eight total 39. Toggling a connector shows a toast and changes state; it writes nothing to the database."}
    - {id: interview_chunks, type: choice, values: [0, 5, 15, 30], default: 0, fault: false, backed_by: code, note: "Chunks saved to the database by the interview. They count towards the level and are what the simulation reads."}
    - {id: chunk_quality, type: choice, values: ["concrete", "vague"], default: "concrete", fault: true, backed_by: scripted, note: "The judge is a model call, so its scores are scripted: concrete 7 to 10, vague 1 to 3."}
    - {id: model_output, type: choice, values: ["valid_json", "malformed"], default: "valid_json", fault: true, backed_by: code, note: "Unparseable output makes simulate_router.py return the fixed template and log output_type fallback."}
  scenarios:
    - id: blank_agent
      name: "Blank agent"
      set: {}
      ends: {verdict: "ok_generic", what: "Level Baby; the simulation sees only the three answers, and the banner reads Minimal.", basis: computed}
    - id: three_connectors
      name: "Three connectors"
      set: {connectors_on: ["linkedin", "github", "resume"]}
      ends: {verdict: "level_without_data", what: "The level counter reaches 20 (High), yet the database holds no chunks: the simulation still sees only the three answers and the banner reads Minimal.", basis: computed}
    - id: all_eight
      name: "All eight connectors"
      set: {connectors_on: ["linkedin", "github", "resume", "ieee", "portfolio", "azure", "youtube", "x"]}
      ends: {verdict: "level_without_data", what: "The level counter reaches 39 (Max) and the character glows, but nothing was imported; the simulation is as generic as for a blank agent.", basis: computed}
    - id: talk_it_out
      name: "Talk it out (15 chunks)"
      set: {interview_chunks: 15}
      ends: {verdict: "ok", what: "Level Middle; the simulation reads all 15 chunks and the banner reads Strong.", basis: computed}
    - id: past_the_cap
      name: "30 chunks, only 15 read"
      set: {interview_chunks: 30}
      ends: {verdict: "ok_capped", what: "Level High, but the simulation reads only the 15 newest chunks and the banner stops at Strong; Deep Signal cannot appear.", basis: computed}
    - id: vague_lines
      name: "Many vague lines"
      set: {interview_chunks: 30, chunk_quality: "vague"}
      ends: {verdict: "quantity_not_quality", what: "30 chunks reach level High, but the judge scores them 1 to 3 and the simulation stays generic.", basis: scripted}
    - id: bad_json
      name: "Model returns bad JSON"
      set: {interview_chunks: 15, model_output: "malformed"}
      ends: {verdict: "fallback", what: "The student gets the same 45, 35, 20 template as everyone, however much context they shared.", basis: computed}
  analogy:
    picture: "A video-game character that levels up as you feed it."
    maps:
      connectors: "plugging in new data sources"
      level: "the XP bar"
      chunk_judge: "a teacher marking each fact"
    breaks:
      - "The level counts how much was shared, not how true or useful it is."
      - "A game character keeps what it eats. Here the connectors raise the bar but add no data, and the 'collective' is generated names, not real people's paths."
```

**Notes for `SDT-WLD-008`**
- Use the invented student only. The repo's own demo profile in `knowledgeBase.js` holds the owner's personal data; do not read it into the machine (R16).
- The model's system prompt says it "analyzed 2,847 human life trajectories". The code builds 1,401 generated agents and has no trajectory data. Do not repeat that line.
- The level is computed in the browser (`AgentStudioPage.jsx`: connector chunks plus chat chunks). The simulation endpoint reads database rows only. The room should show both numbers side by side; that gap is the lesson.
- The signal banner takes `knowledge_count` from the simulate response, which counts at most 15 rows (`LIMIT 15`), while its top label starts above 18. So 'Deep Signal' cannot appear on that path.

---

### 2.9 `accessibility-auditor`: The Two-Auditor Audit

```yaml
machine:
  id: a11y-auditor
  repo: accessibility-auditor
  repo_path: own/accessibility-auditor
  name: "The Two-Auditor Audit"
  complexity: M
  request: "One saved fixture page, not a live site: an image with no alt text, a link reading 'click here', a heading jump from h1 to h4, a form field with no label, and low-contrast text. The rule results are recorded; the model results are scripted in the repo's own JSON format."
  parts:
    - {id: url, kind: input, label: "Page to audit", line: "POST /api/audit with a URL and an optional skipLLM flag.", file: "local/src/api/server.js"}
    - {id: scraper, kind: tool, label: "Headless browser", line: "Loads the page with a 30-second limit and retries network errors up to 3 times with growing delays.", file: "local/src/scraper/puppeteer-scraper.js"}
    - {id: axe, kind: checker, label: "axe-core rules", line: "Runs rule-based checks such as image-alt, label, link-name and colour contrast.", file: "local/src/scraper/puppeteer-scraper.js"}
    - {id: reader, kind: model, label: "GPT-4o semantic reader", line: "Reads headings, the first 20 links, 10 images, forms and 2,000 characters of text for problems rules miss.", file: "local/src/analyzer/llm-analyzer.js"}
    - {id: combiner, kind: tool, label: "Combiner", line: "Appends both lists, tags WCAG criteria and sorts by severity; it never removes or merges findings.", file: "local/src/analyzer/combiner.js"}
    - {id: scorer, kind: checker, label: "Score and level", line: "Starts at 100 and subtracts 10, 5, 2 or 1 per critical, serious, moderate or minor finding.", file: "local/src/analyzer/combiner.js"}
    - {id: manager, kind: agent, label: "Job manager", line: "Runs scrape, semantic read and combine in order.", file: "local/src/orchestrator/job-manager.js"}
    - {id: dashboard, kind: ui, label: "Score dashboard", line: "Shows the gauge, severity bars and the violations table.", file: "local/dashboard/src/components/ScoreGauge.jsx"}
    - {id: queue, kind: queue, label: "Job queue and dead-letter queue", line: "In the cloud version a job is retried 3 times, then parked in the dead-letter queue.", file: "aws/serverless.yml"}
  switches:
    - {id: semantic_layer, type: choice, values: ["on", "off"], default: "on", fault: false, backed_by: code, note: "options.skipLLM, or no API key, switches the semantic reader off."}
    - {id: reader_ok, type: choice, values: ["yes", "no"], default: "yes", fault: true, backed_by: code, note: "analyzeContent() catches any error and returns an empty list plus an error field."}
    - {id: network, type: choice, values: ["ok", "flaky"], default: "ok", fault: true, backed_by: code, note: "Retryable errors include navigation timeout and connection reset. After 3 attempts the audit fails."}
    - {id: overlap, type: choice, values: ["none", "same_issue_twice"], default: "none", fault: false, backed_by: counterfactual, note: "The reader's finding types include missing-alt-text, which axe also reports; the combiner has no de-duplication. The scripted reader repeats the missing-alt problem."}
  scenarios:
    - id: rules_only
      name: "Rules only"
      set: {semantic_layer: "off"}
      ends: {verdict: "ok", what: "Only rule findings; the score and WCAG A, AA, AAA coverage are computed from them.", basis: computed}
    - id: rules_plus_reader
      name: "Rules plus semantic reader"
      set: {}
      ends: {verdict: "ok_more_findings", what: "The reader adds unclear-link-text and heading-flow findings; the score drops by the penalty weights.", basis: scripted}
    - id: double_count
      name: "Same problem counted twice"
      set: {overlap: "same_issue_twice"}
      ends: {verdict: "double_counted", what: "Both auditors flag the missing alt text; the list and the score count it twice.", basis: computed}
    - id: reader_down
      name: "Semantic reader fails"
      set: {reader_ok: "no"}
      ends: {verdict: "silent_degrade", what: "The error is caught, the audit finishes with rule findings only, and the result gives no sign the reader failed.", basis: computed}
    - id: flaky_network
      name: "Flaky network"
      set: {network: "flaky"}
      ends: {verdict: "failed_after_retries", what: "Three attempts with growing waits, then the audit fails; in the cloud version the job later lands in the dead-letter queue.", basis: computed}
  analogy:
    picture: "Two proofreaders: a spell-checker and an editor."
    maps:
      axe: "the spell-checker"
      reader: "the editor"
      combiner: "stapling both marked-up copies together"
    breaks:
      - "Nobody compares the two copies. If both flag the same thing, it is counted twice."
      - "The score is a sum of penalties, not a measure of how usable the page is for a person with a screen reader."
```

**Notes for `SDT-WLD-008`**
- The README says the hybrid pipeline "reduces false positives by about 40 percent". The combiner only adds findings and never filters, so the machine shows findings and score by source, and does **not** show a false-positive reduction. Doc 11's switch note ("false-positive count changes") should be reworded (see §4).
- axe results for the fixture page must be recorded once, offline, with the repo's own scraper settings. Everything after that (combine, score, level) is real.

---

### 2.10 `template-resume-automation`: The Honest-CV Gate

```yaml
machine:
  id: honest-cv
  repo: template-resume-automation
  repo_path: own/template-resume-automation
  name: "The Honest-CV Gate"
  complexity: L
  request: "One invented saved job for the repo's own kind of demo profile (a fictional student with registered evidence, never the owner's). The question every run answers: is this tailored resume ready to submit? Nothing is ever submitted."
  parts:
    - {id: posting, kind: input, label: "Saved job posting", line: "Title, company, location, text and link; duplicates are caught by a normalised key.", file: "career-dashboard/backend/services/postings.py"}
    - {id: live_check, kind: checker, label: "Posting live-check", line: "Reads the page for 'no longer accepting' wording; a check older than 48 hours is repeated.", file: "career-dashboard/backend/scripts/verify_job_url.py"}
    - {id: permit_gate, kind: gate, label: "Work-permit gate", line: "Blocks a job whose own text refuses sponsorship, unless an override is on record.", file: "career-dashboard/backend/services/sponsorship.py"}
    - {id: registry, kind: store, label: "Evidence registry", line: "The only facts a resume may use, plus a never-claim list of skills.", file: "career-dashboard/backend/services/fit.py"}
    - {id: fit, kind: checker, label: "Fit score", line: "A model proposes matches; code keeps only those quoted from the posting and backed by registered evidence.", file: "career-dashboard/backend/services/fit.py"}
    - {id: tailor, kind: agent, label: "Resume tailor", line: "Picks and rewords registered bullets for this posting.", file: "career-dashboard/backend/services/resume_studio.py"}
    - {id: guard, kind: gate, label: "Rewrite guard", line: "A reworded line must keep the same numbers, add at most 5 new words and use no never-claim skill.", file: "career-dashboard/backend/services/rewrite_guard.py"}
    - {id: pdf, kind: tool, label: "PDF builder", line: "Builds the resume at the exact page count the market's contract asks for.", file: "career-dashboard/backend/pdf_compiler.py"}
    - {id: assess, kind: checker, label: "Coverage and readability", line: "Measures how many of the posting's requirements the PDF covers and how well a parser can read it.", file: "career-dashboard/backend/services/resume_match.py"}
    - {id: review, kind: checker, label: "Independent review", line: "A second reader sees only the PDF text and the posting and reports problems.", file: "career-dashboard/backend/services/readiness.py"}
    - {id: owner, kind: human, label: "Your decisions", line: "Every item the tailor predicted must be kept or removed by the person.", file: "career-dashboard/backend/services/assurance.py"}
    - {id: verdict, kind: output, label: "Readiness verdict", line: "Ready, needs your review, or blocked; the note says nothing has been sent.", file: "career-dashboard/backend/services/readiness.py"}
  switches:
    - {id: posting_state, type: choice, values: ["open", "expired"], default: "open", fault: true, backed_by: code, note: "An expired posting fails the posting check."}
    - {id: fit_level, type: choice, values: ["strong", "weak"], default: "strong", fault: false, backed_by: code, note: "Bar is 65 out of 100 with at least half the must-haves met (FIT_THRESHOLD, MUST_HAVE_FLOOR)."}
    - {id: permit, type: choice, values: ["allows", "refuses"], default: "allows", fault: true, backed_by: code, note: "A posting sentence refusing sponsorship fails the permit check."}
    - {id: tailor_overreach, type: choice, values: ["none", "invents_skill"], default: "none", fault: true, backed_by: injected, note: "The guard exists in the repo; the room injects a rewrite that adds a never-claim skill."}
    - {id: decisions, type: choice, values: ["all_made", "pending"], default: "all_made", fault: false, backed_by: code, note: "Pending predicted items turn the Your decisions check to a warning."}
    - {id: review_state, type: choice, values: ["pass", "error"], default: "pass", fault: true, backed_by: code, note: "The independent review can report 'blocked' when it finds an error."}
  scenarios:
    - id: clean_run
      name: "Clean run"
      set: {}
      ends: {verdict: "ready", what: "All checks pass. The note says nothing is submitted: you read the resume and apply yourself.", basis: computed}
    - id: expired_posting
      name: "Posting expired"
      set: {posting_state: "expired"}
      ends: {verdict: "blocked", what: "'The posting is closed, so this application cannot be sent.'", basis: computed}
    - id: weak_fit
      name: "Weak fit"
      set: {fit_level: "weak"}
      ends: {verdict: "review", what: "The fit check warns: it meets only some must-haves and is below the bar of 65. The counts come from the real scorer.", basis: computed}
    - id: permit_refused
      name: "Permit refused"
      set: {permit: "refuses"}
      ends: {verdict: "blocked", what: "The posting's own sentence is quoted as the reason; the job cannot be sent.", basis: computed}
    - id: approval_withheld
      name: "Approval withheld"
      set: {decisions: "pending"}
      ends: {verdict: "review", what: "Suggested items still wait for you to keep or remove them.", basis: computed}
    - id: tailor_overreach
      name: "Tailor tries to over-claim"
      set: {tailor_overreach: "invents_skill"}
      ends: {verdict: "ok_guarded", what: "The guard lists why the rewrite fails and keeps the registered wording; the verdict is unaffected.", basis: computed}
    - id: review_error
      name: "Independent review finds an error"
      set: {review_state: "error"}
      ends: {verdict: "blocked", what: "The second reader's finding is shown; the resume cannot go out as it is.", basis: scripted}
  analogy:
    picture: "A pre-flight checklist signed by the captain."
    maps:
      live_check: "checking the runway is open"
      permit_gate: "checking the paperwork"
      guard: "ground crew who refuse to load anything not on the manifest"
      owner: "the captain's signature"
    breaks:
      - "A checklist proves the plane is ready, not that the trip will land you a seat. The score here is not a prediction of an interview, and the code says so."
      - "The live-check reads wording. A page that closes in new words can look open."
```

**Notes for `SDT-WLD-008`**
- The real rules gate. In demo mode the repo turns failures into advisories ('Nothing may block in demo mode'). The machine must use the non-demo rules so the three verdicts are reachable.
- Fit and coverage numbers are computed from a fixed, invented requirement matrix through the repo's `score()` and the 50 / 35 / 15 readiness weights. The model that proposes the matrix is scripted.
- The repo ships empty and holds personal data only after a user fills `me/`. Read `README.md`, `services/` and `scripts/` only.

---

### 2.11 `DSA`: The Lesson Recorder

```yaml
machine:
  id: dsa-recorder
  repo: DSA
  repo_path: own/DSA
  name: "The Lesson Recorder"
  complexity: M
  request: "The repo's own worked example for Two Sum: nums = [3,11,5,6], target = 9, answer [0,3]. The room shows how the lesson was made from the real solution, then plays it. Three problems can be picked."
  parts:
    - {id: catalog, kind: data, label: "Problem catalogue", line: "The 150 problems in order, each with its solution file.", file: "content/catalog.json"}
    - {id: solution, kind: input, label: "Real solution", line: "The Python code the lesson runs, unchanged.", file: "solutions/01_Arrays_&_Hashing/03_Two_Sum/0001-two-sum.py"}
    - {id: spec, kind: config, label: "Lesson spec", line: "The question, the everyday picture, the idea and captions tied to code lines.", file: "lessons/specs/c01_arrays_hashing.py"}
    - {id: proof, kind: checker, label: "Proof step", line: "Runs the example and extra tests; a wrong answer stops the build.", file: "lessons/build.py"}
    - {id: tracer, kind: tool, label: "Line tracer", line: "Runs the solution under a tracer and saves a snapshot at each noted line.", file: "lessons/engine/core.py"}
    - {id: views, kind: tool, label: "Structure views", line: "Draws arrays, maps, stacks, trees and graphs from the live variables.", file: "lessons/engine/views.py"}
    - {id: verifier, kind: checker, label: "Brute-force cross-check", line: "Runs thousands of random inputs against a slow obviously-right answer, with a 10-second limit.", file: "lessons/verify.py"}
    - {id: lesson_file, kind: store, label: "Lesson file", line: "For Two Sum: 15 steps, each with a line number, a caption and snapshots.", file: "content/lessons/two-sum.json"}
    - {id: schema, kind: gate, label: "Lesson format", line: "A schema both the app and the tests check every lesson file against.", file: "src/lib/lesson.ts"}
    - {id: stage, kind: ui, label: "3D stage", line: "Gives every structure a fixed slot so the camera never jumps.", file: "src/components/stage3d/layout.ts"}
    - {id: controls, kind: ui, label: "Walkthrough controls", line: "Play, pause, step, and a speed of 0.5, 1, 1.5 or 2 times.", file: "src/components/lesson/Walkthrough.tsx"}
    - {id: progress, kind: store, label: "'I understand' ticks", line: "Saved in the browser only; no account or server.", file: "src/lib/progress.ts"}
  switches:
    - {id: problem, type: choice, values: ["contains-duplicate", "valid-anagram", "two-sum"], default: "two-sum", fault: false, backed_by: code, note: "A picker over the catalogue; all 150 lessons exist as files."}
    - {id: speed, type: choice, values: [0.5, 1, 1.5, 2], default: 1, fault: false, backed_by: code, note: "The SPEEDS list in Walkthrough.tsx; the time each step stays up is divided by the speed."}
    - {id: solution_state, type: choice, values: ["correct", "wrong_answer", "endless_loop"], default: "correct", fault: true, backed_by: injected, note: "The room mutates the solution and runs the repo's own build and verify checks on it."}
  scenarios:
    - id: plays_clean
      name: "Two Sum plays"
      set: {}
      ends: {verdict: "ok", what: "15 steps play in order, each caption matches the lit line, and the lesson states O(n) time and O(n) space.", basis: recorded}
    - id: other_problem
      name: "Pick another problem"
      set: {problem: "valid-anagram"}
      ends: {verdict: "ok", what: "A different solution, different views and captions, the same player: no special code per problem.", basis: recorded}
    - id: fast_playback
      name: "Double speed"
      set: {speed: 2}
      ends: {verdict: "ok", what: "Every step stays up half as long; long captions still get more time than short ones.", basis: computed}
    - id: wrong_answer
      name: "Wrong answer injected"
      set: {solution_state: "wrong_answer"}
      ends: {verdict: "build_failed", what: "The proof step stops with 'expected [0,3], got ...' and no lesson file is written.", basis: computed}
    - id: endless_loop
      name: "Endless loop injected"
      set: {solution_state: "endless_loop"}
      ends: {verdict: "check_failed", what: "The cross-check gives up after 10 seconds and reports 'no answer, endless loop?'.", basis: scripted}
  analogy:
    picture: "A cooking show filmed in the real kitchen, not re-enacted."
    maps:
      tracer: "the camera that films each real step"
      proof: "tasting the dish before broadcast"
      verifier: "a second chef cooking a slow, certain version to compare"
    breaks:
      - "The camera only films the lines the author noted, so it cannot show a mistake nobody wrote a caption for."
      - "The film is correct for one worked example. The cross-check is what covers other inputs."
```

**Notes for `SDT-WLD-008`**
- The room's event list is the repo's lesson file almost as it stands (`line`, `text`, `views`). Add `part`, `action`, `verdict` and `trace` around it; do not rewrite the captions.
- Injected faults must be run for real by the lab script (mutate the solution, call `build` and `verify`); the endless loop is scripted so the lab does not actually hang.
- This machine overlaps with the planned Code Realm portal (doc 11 §6 row 11). Treat the room as the "how it was made" view and the portal as the "watch it" view.

---

### 2.12 `AI_Academy`: The Academy Request Path (thin: see §4)

```yaml
machine:
  id: academy-path
  repo: AI_Academy
  repo_path: own/AI_Academy
  name: "The Academy Request Path"
  complexity: S
  request: "One visitor request travels from the browser to the server and back; a scheduled job pings the deployed address. Course data is invented sample data in the repo."
  parts:
    - {id: browser, kind: ui, label: "Learner's browser", line: "A React app with a dashboard and a course viewer, routed on the client.", file: "Client/src/App.tsx"}
    - {id: sample_data, kind: data, label: "Sample catalogue", line: "Two sample courses and two sample authors; videos point at example addresses.", file: "Client/src/data/mockData.ts"}
    - {id: build, kind: tool, label: "Build and copy", line: "Builds the client and copies the files into the server's static folder under /static/.", file: "Client/build_and_transfer.ps1"}
    - {id: bundle, kind: store, label: "Static bundle", line: "The built page and its hashed script and style files.", file: "Server/static/index.html"}
    - {id: server, kind: tool, label: "FastAPI server", line: "Serves /, /index.html, /static and /status; any other path returns 404; CORS is open to all origins.", file: "Server/app/main.py"}
    - {id: cron, kind: queue, label: "Scheduled ping", line: "A GitHub Actions job calls the deployed address every 25 minutes; its comment says 5.", file: ".github/workflows/scheduled_request.yml"}
  switches:
    - {id: path, type: choice, values: ["/", "/status", "/ai-hub/basics", "/static/assets/app.js"], default: "/", fault: false, backed_by: code, note: "The server has routes for /, /index.html, /status and the /static mount only."}
    - {id: cron_on, type: choice, values: ["on", "off"], default: "on", fault: false, backed_by: code, note: "The workflow file exists; the repo does not say why it pings. A free host going to sleep is the usual reason, but that is not stated."}
    - {id: bundle_state, type: choice, values: ["fresh", "stale"], default: "fresh", fault: true, backed_by: counterfactual, note: "stale = the client was rebuilt but the copy step did not run, so the server still serves the old files."}
  scenarios:
    - id: home_page
      name: "Open the home page"
      set: {}
      ends: {verdict: "ok", what: "GET / returns index.html; the browser then fetches the script and styles from /static/assets and draws the dashboard.", basis: computed}
    - id: health_check
      name: "Health check"
      set: {path: "/status"}
      ends: {verdict: "ok", what: "The server answers with the status 'ok'.", basis: computed}
    - id: deep_link_reload
      name: "Reload a deep link"
      set: {path: "/ai-hub/basics"}
      ends: {verdict: "not_found", what: "The client router knows this path, but a reload goes to the server, which has no route for it and returns 404.", basis: computed}
    - id: stale_bundle
      name: "Stale bundle"
      set: {bundle_state: "stale"}
      ends: {verdict: "old_site", what: "The server keeps serving yesterday's files until the build output is copied over.", basis: scripted}
  analogy:
    picture: "A shop whose window display is printed elsewhere and carried in by hand."
    maps:
      build: "printing the new display"
      bundle: "the display in the window"
      server: "the shopkeeper who only knows a few shelves"
    breaks:
      - "A shopkeeper would tell a customer where the right shelf is. The server just says not found."
```

**Notes for `SDT-WLD-008`**
- This is the thinnest of the twelve (§4). If the owner agrees to the swap, use the `VisionIreland_DUB14` sketch in §4.2 instead.
- `mockData.ts` lists a second author who is not the owner. Never copy it into a caption or card.
- `Client/build_and_transfer.ps1` hard-codes drive paths from another machine; on a machine without them the copy step cannot run. That is a real detail behind the 'stale bundle' switch.

---

## 3. README drafts (for the five repos without a root README)

These are drafts for the owner. Nothing was pushed to any repo. Each one states only what the code shows, and says what is simulated or unfinished.

### 3.1 `GRASP`

````markdown
# GRASP

GRASP is the working name for a research prototype: a driving-decision pipeline for self-driving cars that combines three ideas. The vehicle looks up traffic rules (retrieval), tells nearby vehicles what it plans to do (intention sharing), and reads its surroundings through one common format (a model-context protocol view). The title in the code is "A Scalable RAG-Enhanced Multi-LLM Architecture for Intention-Aware Autonomous Vehicle Decision-Making", and the code credits the School of Computing, National College of Ireland.

## What is in the repository

| Folder | What it holds |
|---|---|
| `Final_submission/python/` | The 7-step pipeline demo on the highway-env simulator: `grasp_agent.py` (the pipeline), `knowledge_base.py` (traffic rules), `environments.py` (8 scenarios), `metrics.py`, `visualizations.py`, `demo.py` (entry point) |
| `Final_submission/` (top level) | A browser version of the demo (`index.html`, `js/`), the paper source (`GRASP_Multi_LLM/`), the slides and a speaker script |
| `research_demo/final_code/` | Demo 1: Python scenarios with pre-computed JSON results. Demo 2: a React and TypeScript web player for the same scenarios |
| `research_demo/backend/` | A FastAPI backend with services for intention sharing, language models, MAPPO and an emergency fallback |
| `autodrive-ai-sim/` | A React simulator that plays the scenario JSON files |
| `reserach_papers/` | Working notes and plans on MAPPO, intention sharing, Q-FAIR-MIX and RAG-HUB, including text converted from a third-party journal paper (the folder name is spelled this way in the repo) |
| `ADK/` | An empty submodule pointer; no code is present here |

## The eight scenarios

2-car, 3-car and 4-car intersections, highway merge, T-junction merge, pedestrian crossing, aggressive driver, emergency vehicle.

## Run the Python demo

```bash
cd Final_submission/python
pip install -r requirements.txt     # highway-env, gymnasium, pygame, numpy, matplotlib, Pillow, scipy
python demo.py                      # all scenarios and figures
python demo.py --scenario 1         # one scenario (1 to 8)
python demo.py --mode compare       # intersection with intention sharing off, then on
python demo.py --mode interactive   # pygame window
python demo.py --figures-only       # only the paper figures
```

## Run the browser demo tests

```bash
cd Final_submission
npm install
npm test
```

## What is real and what is simulated

- The driving decisions in `grasp_agent.py` are written rules, not a language model.
- Knowledge retrieval is a fixed lookup of three entries per scenario. The similarity scores are random numbers between 0.85 and 0.96 and the 45 ms latency is a fixed value.
- The comparison tables for nine language models in `Final_submission/python/config.py` are constants copied from the paper. The demo does not measure them.
- With intention sharing off, the pipeline's agent always accelerates, which is how the Python demo is built to produce intersection collisions.
- The recorded with-AI and without-AI runs in `research_demo/final_code/demo1_highway_simulation/scenarios/` come from a separate scripted demo (`main.py` there), where "without AI" is a distracted driver. They are not recordings of `grasp_agent.py`.

## Credits

The paper and demo list several authors in `Final_submission/python/config.py`. The simulator is highway-env.
````

### 3.2 `ICARE`

````markdown
# ICARE

ICARE is a prototype of a three-level multi-agent system for autonomous driving, built with Google's Agent Development Kit (ADK). A principal agent watches overall health and chooses the driving scenario. Parent agents manage a scenario (highway, urban, emergency). Child agents do one job each: tracking, planning, control, perception, safety.

## What is in the repository

| Path | What it holds |
|---|---|
| `icare_principal/` | The package: principal agent (`agent.py`), parents (`parent_agents/`), children (`child_agents/`), tools (`tools/`), an in-process message bus with quality monitoring and an Ed25519 signing module (`libs/a2a/`), settings (`configs/`), and 57 test functions in `tests/` |
| `demo_icare_principal_full.py` | A script that runs a highway lane change, a scenario switch and a message-quality check through the bus |
| `simulation/cav_marl_project/` | A SUMO and MAPPO template for connected vehicles, plus two SUMO scripts: a follower that rear-ends an obstacle, and one that uses the leader's stated intention to avoid it |
| `prompts/` | Design notes and status summaries written while building |
| `logs/` | Run logs from the demo script |

## Run it

```bash
cd icare_principal
pip install -r requirements.txt     # Python 3.11 or newer
pytest                              # the test suite
cd ..
python demo_icare_principal_full.py # needs the dependencies above
```

For the chat interface, run `adk web` from the folder that contains `icare_principal`, open the page, and pick `icare_principal`. Ask for the system status or tell it to switch to the urban scenario. The ADK agents need a Google model key.

The SUMO scripts need SUMO installed. See `simulation/cav_marl_project/README.md` and `simulation/cav_marl_project/sumo/SCENARIO_INTENTIONS.md`.

## How it fits together

1. The principal agent keeps a registry of parents and children and can switch which parent is active.
2. The highway parent turns a lane-change command into three tasks: track, plan, control. It sends them over the bus and counts completed and failed results.
3. Children send back a result with success, data, error text and time taken.

## What is real and what is simulated

- Only the highway parent has a message-passing implementation (`parent_agents/highway_parent_a2a.py`). The urban and emergency parents are ADK prompt agents.
- Children return fixed example values; for instance the safety child always reports a collision risk of 0.05 and a 15 m gap.
- Tasks carry a list of dependencies, but nothing in the code waits for them.
- The signing module and the Redis, NATS and Kafka options in `configs/a2a.yaml` are not used by the bus. Only the in-process bus exists in the Python code.
- The agent registry is in memory.
````

### 3.3 `thesis-project`

````markdown
# Intention-sharing intersection (MSc thesis project)

Two cars, each driven by a language model, approach a four-way intersection. Before choosing to slow down, keep speed or speed up, each car reads the other's short message about what it plans to do and writes its own. The project compares this with a baseline where neither car talks and both simply keep going.

## What is in the repository

| Path | What it holds |
|---|---|
| `multi_agent_llm/` | The project code: `agent.py` (model driver), `communication.py` (message bus), `observation.py` (turns simulator numbers into sentences), `action.py` (text to action), `config.py`, `logger.py`, `visualize.py`, `run_intersection.py` (entry point), `prompts/system_prompt.txt`, `plan.md` (the implementation plan) |
| `multi_agent_llm/simulation_*.json` | Recorded episodes: model runs for seeds 0, 4, 13 and 15, and a baseline run for seed 4 |
| `multi_agent_llm/*.png` | A comparison chart and an intention timeline |
| `HighwayEnv-master/` | A copy of the third-party highway-env simulator source (MIT licence). `multi_agent_llm/requirements.txt` also lists highway-env, so either copy can supply the simulator |

## Run it

From the repository root:

```bash
pip install -r multi_agent_llm/requirements.txt
# create multi_agent_llm/.env with your own Azure OpenAI settings (endpoint, key, API version, deployment)
python -m multi_agent_llm.run_intersection --seed 4 --no-render              # two model-driven cars
python -m multi_agent_llm.run_intersection --seed 4 --baseline --no-render   # no model, always IDLE
```

Each run writes a JSON log. `multi_agent_llm/visualize.py` draws the charts from a log.

## Setup of the scene

- 2 controlled cars and 8 background cars; the cars choose only SLOWER, IDLE or FASTER (target speeds 0, 15 and 25 m/s), 2 decisions per second, up to 40 steps.
- Reward: a collision costs 5, reaching the destination gains 1.
- The model answers in JSON with an intention, a reason and an action. If the call fails, the car keeps its speed.

## What the recorded runs show

- Baseline, seed 4: the log marks a crash at step 7.
- With messages, seed 4: 23 steps, then the log marks a crash at step 23.
- With messages, seeds 0, 13 and 15: the runs end after 10, 19 and 9 steps with no crash marked.

These are single runs. Four model runs and one baseline run are not enough to say that message sharing prevents crashes, and the repository does not claim it.

## Notes

- A baseline log exists for seed 4 only; the other seeds have model runs only.
- The model calls need your own Azure OpenAI deployment and cost money.
````

### 3.4 `UniFund-Cityupstart`

````markdown
# UniFund-Cityupstart (UniMind)

UniMind is a web app prototype in which each user gets a personal AI agent built from what they tell it. Agents are shown as a 3D network. A "life simulation" asks a language model for three possible six-month paths for the user, using the user's onboarding answers and the knowledge they have shared. The project notes call the git root `unimind-react`; the pitch decks use the name UniFund.

## What is in the repository

| Path | What it holds |
|---|---|
| `frontend-react/` | React 18, Vite, Three.js and Tailwind. Pages: onboarding, 3D agent network, timeline, community, runway tracker, chatbot interview, agent studio |
| `backend-python/` | FastAPI and SQLite. Routers for auth, users, agents, simulate, posts, chatbot, network, achievements, runway, agent studio and developer tools; services for the model client, chat prompts, agent seeding and answer scoring |
| `docs/` | Idea, architecture, API reference, setup, frontend and backend references, and pitch decks |
| `CLAUDE.md` | Project notes for the AI coding assistant, including the current build state |

## Run it

```bash
# backend
cd backend-python
pip install -r requirements.txt
python seed_data/run_seed.py
python -m uvicorn main:app --reload --port 8000     # http://localhost:8000/docs

# frontend, in a second terminal
cd frontend-react
npm install
npm run dev                                         # http://localhost:5173
```

The backend needs a `.env` file with your own Azure OpenAI settings (`OPENAI_API_KEY`, `AZURE_ENDPOINT`, `AZURE_API_VERSION`, `DEPLOYMENT_NAME`) and a `JWT_SECRET`. Copy `backend-python/.env.example`.

## How the simulation works

1. The user answers three onboarding questions (focus, goal, fear) and chats with the interview bot. What they share is stored as knowledge chunks.
2. `POST /api/simulate` takes the 15 newest chunks and the onboarding answers and asks the model for exactly three paths with probabilities that add up to 100.
3. If the reply cannot be parsed, the app returns a fixed template of three generic paths.
4. Two background scorers rate each new chunk from 1 to 10 and rate each simulation for personalisation and groundedness.
5. The "agent level" (Baby, Small, Middle, High, Max) is computed in the frontend from the number of chunks.

## What is real and what is simulated

- Login and sign-up pages exist, but authentication is bypassed in the app flow (per `CLAUDE.md`, state dated 2026-05-26).
- The connector screens (LinkedIn, GitHub and others) are local simulations; no sign-in to those services happens. Connecting one raises the level counter in the browser but does not add data to the database, so the simulation does not see it.
- The "agent level" is computed in the frontend; the simulation endpoint reads only database chunks.
- The 1,401 agents in the network are generated from a seeded random-number routine, not real users.
- As of the same notes, the live activity feed on the community page is hard-coded and the month-by-month 3D timeline is not built.
````

### 3.5 `AI_Academy`

````markdown
# AI Academy

A small learning-platform front end served by a minimal Python server. It shows a dashboard of courses and a course viewer. All course and author data is sample data in the source; there is no database, login or video hosting.

## What is in the repository

| Path | What it holds |
|---|---|
| `Client/` | React 18, TypeScript, Vite and Tailwind. Routes: `/` dashboard, `/ai-hub/basics` and `/ai-hub/rag/*` course viewer. Sample data is in `src/data/mockData.ts` |
| `Server/` | FastAPI app (`app/main.py`) that serves the built client from `Server/static/` and a `GET /status` health check. Needs Python 3.12 or newer (Poetry) |
| `.github/workflows/scheduled_request.yml` | A scheduled GitHub Actions job that sends a GET request to the deployed address every 25 minutes |

## Run it

```bash
# build the client (Vite uses the base path /static/)
cd Client
npm install
npm run build        # also runs build_and_transfer.ps1, which copies dist/ into Server/static/

# start the server
cd ../Server
poetry install
poetry run python app/main.py       # http://localhost:8000
```

`Client/build_and_transfer.ps1` contains fixed drive paths from the original machine. Edit the two paths at its top before using it elsewhere.

## Behaviour to know

- The server answers `/`, `/index.html`, `/static/...` and `/status`. A browser reload on a client route such as `/ai-hub/basics` goes to the server and returns 404, because the server has no catch-all route.
- CORS is open to every origin.
- The scheduled job's comment says every 5 minutes; the schedule itself is every 25 minutes.
````

---

## 4. Flags

### 4.1 Repos too thin, or backed less than doc 11 assumes

| Repo | Finding | Evidence | Suggested action |
|---|---|---|---|
| `AI_Academy` | **Too thin for a real machine.** Front end with sample data, a 40-line server and a ping job. Parts exist and the machine in 2.12 is honest, but it teaches little. Doc 11's "Soliton architecture walk-through" is not in the code. The only Soliton mention is a line in an author bio. | `Server/app/main.py`, `Client/src/data/mockData.ts` | Swap for `VisionIreland_DUB14` (§4.2) as the 12th lab, and give `AI_Academy` the Lite Lab only. Owner decision. |
| `GRASP` | Doc 11 says "ADK agents", but `ADK/` is an empty submodule pointer in this clone. The machine rests on `Final_submission/python/`. Switches are `rag`, `a2a`, `mcp`, not "agent on/off". | `ADK` has mode 160000 and no files | Reword doc 11 row 7. If the owner has the ADK repo, add it to `example_code/` and re-check. |
| `accessibility-auditor` | README claims about 40 percent fewer false positives. The combiner appends semantic findings and never removes or merges any. | `local/src/analyzer/combiner.js` | Reword doc 11 row 9's note to "findings by source, score changes". Do not show a false-positive reduction. |
| `Sudeep_final_submission` | Doc 11's "low-confidence gate" is not enforced. The app shows the Low label and still saves. The classification block is enforced but gives no warning. | `frontend/src/pages/DocumentsPage.tsx`, `backend/app/main.py` | Keep `review_gate_mode` as a labelled counterfactual. |
| `ICARE` | No root README (only `icare_principal/README.md`). Only the highway parent has message passing; urban and emergency are prompts. Children return fixed values; dependencies and signing are unused. | `parent_agents/`, `child_agents/`, `libs/a2a/` | Use the README draft in 3.2. Keep the room's captions to what runs. |
| `TRACE` | The local dashboard marks an issue Resolved before the fix result is known. `AUTO_REMEDIATION_ENABLED` is never read. Tools and health checks use random results. | `client/server/principal_agent_bridge.py`, `.env.example` | A good lesson for the room. Flag the Resolved-first behaviour to the owner as a likely bug. |
| `UniFund-Cityupstart` | Doc 11 says "a personal agent levels up as more context and connectors are added". In the code, connectors only move a browser-side level counter and write nothing to the database, so the simulation never sees them. The model prompt claims 2,847 life trajectories; the data is 1,401 generated agents. 'Deep Signal' is unreachable from the API count. | `AgentStudioPage.jsx`, `knowledgeBase.js`, `simulate_router.py`, `azure_openai.py`, `TimelinePage.jsx` | Reword doc 11 row 8. Do not repeat the 2,847 claim; suggest the owner edits that prompt line. |
| `thesis-project` | Only seed 4 has a baseline recording. One of four model runs also crashes. | `multi_agent_llm/simulation_*.json` | The machine must show the seed-4 crash plainly (as in 2.6). |
| `DSW-Local-RAG` | The checker lives in `compliance-rag-assistant/`, not in the base pipeline. | `compliance_utils.py` | The room should say "checker from the compliance app". |

### 4.2 Replacement sketch: `VisionIreland_DUB14` (Comic Audio Narrator)

Doc 11 lists this repo as an honourable mention ("comic narrated aloud"). It has a real pipeline with retries, fallbacks and caching. It is a stronger 12th machine than `AI_Academy`. This is a sketch, not part of the 12; it needs the owner's approval and a check of who built the repo.

```yaml
machine:
  id: comic-narrator
  repo: VisionIreland_DUB14
  repo_path: own/VisionIreland_DUB14
  name: "The Comic Narrator"
  complexity: M
  request: "One invented 3-panel comic PDF. Each panel is read by a vision model, turned into a narration line, given a voice and spoken. AWS calls are scripted; retries, fallbacks, caching and cost tracking follow the repo's logic."
  parts:
    - {id: extractor, kind: tool, label: "PDF panel extractor", line: "Cuts the comic PDF into panel images.", file: "Kiro_gen/backend/src/pdf_processing/extractor.py"}
    - {id: panel_reader, kind: model, label: "Panel reader (Bedrock)", line: "A vision model describes each panel.", file: "Kiro_gen/backend/src/bedrock_analysis/panel_analyzer.py"}
    - {id: characters, kind: tool, label: "Character tracker", line: "Keeps track of who appears across panels.", file: "Kiro_gen/backend/src/bedrock_analysis/character_identifier.py"}
    - {id: narrator, kind: agent, label: "Narration writer", line: "Writes the spoken line for each panel.", file: "Kiro_gen/backend/src/bedrock_analysis/narrative_generator.py"}
    - {id: voices, kind: tool, label: "Voice assignment", line: "Picks a voice for the narrator and each character.", file: "Kiro_gen/backend/src/polly_generation/voice_assignment.py"}
    - {id: speaker, kind: model, label: "Speech (Polly)", line: "Turns each line into audio.", file: "Kiro_gen/backend/src/polly_generation/generator.py"}
    - {id: cache, kind: store, label: "Response cache", line: "Saves model answers so a repeated panel costs nothing.", file: "Kiro_gen/backend/src/processing/cache_manager.py"}
    - {id: retry, kind: gate, label: "Retry handler", line: "Retries failed calls with growing waits: 5 tries for the vision model, 3 for speech and storage.", file: "Kiro_gen/backend/src/error_handling/retry_handler.py"}
    - {id: fallback, kind: gate, label: "Fallback handler", line: "If a model keeps failing: another model, then a cached answer, then a simplified analysis.", file: "Kiro_gen/backend/src/error_handling/fallback_handler.py"}
    - {id: cost, kind: checker, label: "Cost monitor", line: "Counts calls and tokens and estimates cost per job.", file: "Kiro_gen/backend/src/monitoring/cost_monitor.py"}
    - {id: library, kind: store, label: "Audio library", line: "Stores the finished audio locally and in S3.", file: "Kiro_gen/backend/src/storage/library_manager.py"}
    - {id: orchestrator, kind: agent, label: "Pipeline orchestrator", line: "Runs extract, analyse, narrate, speak, store in batches of 10 panels.", file: "Kiro_gen/backend/src/processing/pipeline_orchestrator.py"}
  switches:
    - {id: panel_reader_up, type: choice, values: ["yes", "no"], default: "yes", fault: true, backed_by: injected, note: "Primary vision model fails; the fallback handler tries other models, then a cache, then a simplified analysis."}
    - {id: cache_on, type: choice, values: ["on", "off"], default: "on", fault: false, backed_by: code, note: "enable_caching on the orchestrator."}
    - {id: neural_voices, type: choice, values: ["on", "off"], default: "on", fault: false, backed_by: code, note: "use_neural_voices on the orchestrator."}
    - {id: speech_up, type: choice, values: ["yes", "no"], default: "yes", fault: true, backed_by: injected, note: "handle_polly_fallback tries an alternative voice."}
  scenarios:
    - id: healthy
      name: "Healthy run"
      set: {}
      ends: {verdict: "ok", what: "Three panels become three spoken lines; the cost monitor reports calls, tokens and an estimate.", basis: scripted}
    - id: reader_down
      name: "Vision model down"
      set: {panel_reader_up: "no"}
      ends: {verdict: "ok_degraded", what: "Retries run, then an alternative model or a simplified analysis is used; the run finishes and counts fallbacks used.", basis: computed}
    - id: repeated_panel
      name: "A panel repeats"
      set: {cache_on: "on"}
      ends: {verdict: "ok_saved_calls", what: "The second identical panel is served from cache and the saved-calls counter goes up.", basis: computed}
    - id: speech_down
      name: "Speech service down"
      set: {speech_up: "no"}
      ends: {verdict: "ok_degraded", what: "An alternative voice is tried; if that fails the run degrades gracefully instead of crashing.", basis: computed}
  analogy:
    picture: "A radio drama studio: a script reader, a voice cast, and a producer who has backup plans."
    maps:
      panel_reader: "the person who looks at each picture and describes it"
      fallback: "the understudy"
    breaks:
      - "An understudy knows the part. A simplified analysis is a thinner description, not the same one."
```

Open points before using it: the vision model and speech steps are AWS services and need scripted answers; confirm authorship (the name looks like an event entry); the repo's folder is `Kiro_gen/`, and its logs and `.DS_Store` files are tracked.

### 4.3 People, privacy and hygiene (for the lead and the owner)

- **Other people's names.** `GRASP/Final_submission/python/config.py` lists co-authors; `AI_Academy/Client/src/data/mockData.ts` lists a second author. Neither appears in this document. The owner should confirm co-authorship for `TRACE`, `ICARE`, `thesis-project` and `VisionIreland_DUB14`; this research cannot tell.
- **Personal data in repos.** `UniFund-Cityupstart/frontend-react/src/data/knowledgeBase.js` holds the owner's profile and an email address; `.claude/settings.local.json` is tracked there too and contains local paths. Neither belongs in `apps/world/dist/` (R16). `SecondBrain`'s `00-inbox/`, `daily/` and `people/` were deliberately not opened.
- **Hostnames.** `thesis-project/multi_agent_llm/plan.md` and `UniFund-Cityupstart/CLAUDE.md` name an Azure resource host. Harmless without a key, but worth redacting before any public use.
- **Third-party code and papers.** `thesis-project/HighwayEnv-master/` is MIT-licensed third-party code (R24: ideas only, no copying). `GRASP/reserach_papers/Highwayenv/highwayenv.md` is text converted from a third-party journal paper; if the Lite Lab hologram shows repo files, keep that file out of it.
- **Duplicate trees.** `Sudeep_final_submission` repeats its code under `Sudeep_final_clean/`.

---

## 5. Verification

Each section lists the files read. Nothing was run or installed. All paths are relative to the repo folder under `example_code/`. A script checked that every `file` named in the YAML blocks of §2 and §4.2 exists in its repo, that every scenario's `set` uses declared switches with allowed values, that every machine has at least one fault switch and at least 3 scenarios, and that every YAML block parses. Result: 13 blocks (12 machines plus the §4.2 sketch), 0 missing files, 0 inconsistent scenarios.

**Project files:** `AGENTS.md`, `docs/plans/briefs/SDT-RES-006.md`, `docs/plans/11-GITHUB-REPO-INVENTORY.md` §6, `docs/plans/10-ARCHITECTURE-DECISIONS.md` (ADR-012), and `AI_World/APP_PLAN.md` §6 (read-only, outside this repo).

**`SecondBrain`** (tracked, non-personal files only): `README.md`, `LEVELS.md`, `requirements.txt`, `scripts/brain.py`, `.claude/agents/librarian.md`, `.claude/skills/{capture,organize-inbox,recall,semantic-search}/SKILL.md`, file list of `.claude/`, `maps/`, `templates/`, `03-resources/`.

**`DSW-Local-RAG`:** `README.md`, `local_rag_system.py`, `main.py` (names), `rag_cli.py` (names), `sample_document.txt`, `compliance-rag-assistant/README.md`, `compliance-rag-assistant/compliance_utils.py`, `compliance-rag-assistant/rag_engine.py` (names), `compliance-rag-assistant/offline/rag_engine.py`, file list of the repo.

**`Sudeep_final_submission`:** `Readme.md`, `backend/app/main.py`, `backend/app/config.py`, `backend/app/services/{markdown_converter,confidence_scorer,ai_plugin,data_cleaner,file_analyzer,rag_service}.py`, `frontend/src/pages/DocumentsPage.tsx` (score labels), file list.

**`TRACE`:** `README.md`, `.env.example`, `principal_agent/agent.py`, `principal_agent/tools/{remediation,health_monitor}.py`, `principal_agent/parent_agents/regional_coordinator/agent.py`, `.../tools/policy_enforcer.py`, the five `.../edge_agents/*/agent.py` headers, `client/server/{dashboard_server,principal_agent_bridge,agent_integration}.py`, `client/server/{gemini_service,bedrock_service}.py` (function lists), `AWS/aws-production/05-step-functions/self-healing-workflow.json` (all states), file list.

**`ICARE`:** `demo_icare_principal_full.py`, `icare_principal/{README.md,agent.py,schemas.py,requirements.txt,pyproject.toml}`, `icare_principal/tools/{coordination,health_monitor}.py`, `icare_principal/parent_agents/{highway_parent,emergency_parent,highway_parent_a2a}.py`, `icare_principal/child_agents/safety_child.py` (and headers of the other four), `icare_principal/libs/a2a/{bus,qos,signing}.py`, `icare_principal/configs/a2a.yaml`, `simulation/cav_marl_project/README.md`, `.../sumo/SCENARIO_INTENTIONS.md`, test function counts.

**`thesis-project`:** `multi_agent_llm/{plan.md,config.py,agent.py,communication.py,observation.py,action.py,run.py,run_intersection.py,visualize.py,requirements.txt}`, `prompts/system_prompt.txt`, all eight `simulation*.json` logs (step counts, crash flags, actions), `HighwayEnv-master/{LICENSE,README.md}` (header only).

**`GRASP`:** `Final_submission/python/{grasp_agent,knowledge_base,environments,config,metrics,demo}.py`, `Final_submission/python/requirements.txt`, `Final_submission/python/outputs/results_summary.txt`, `Final_submission/{package.json,GRASP_Speaker_Script.md}`, `research_demo/final_code/{README.md,demo1_highway_simulation/README.md,demo2_web_application/README.md}`, `research_demo/backend/main.py` (head), `reserach_papers/Highwayenv/highwayenv.md` (head), all `research_demo/final_code/demo1_highway_simulation/scenarios/*.json` (outcome fields), `autodrive-ai-sim/public/scenarios/*.json` (listing), `ADK` entry (empty submodule).

**`UniFund-Cityupstart`:** `CLAUDE.md`, `docs/setup.md`, `backend-python/.env.example` (key names only), `backend-python/requirements.txt`, `backend-python/routers/{simulate_router,chatbot_router,agent_studio_router}.py`, `backend-python/services/{azure_openai,eval_service}.py`, `backend-python/db.py` (table names), `frontend-react/src/data/knowledgeBase.js` (level and connector sections only), `frontend-react/src/pages/TimelinePage.jsx` (banner and count flow), `frontend-react/src/pages/AgentStudioPage.jsx` (level counter and connector toggle only), `frontend-react/src/lib/api.js` (one line), `frontend-react/src/lib/agentData.js` (header), `.claude/settings.local.json` (first lines, to confirm it is tracked).

**`accessibility-auditor`:** `README.md`, `local/src/{analyzer/combiner,analyzer/llm-analyzer,orchestrator/job-manager,scraper/puppeteer-scraper,api/server}.js`, `aws/serverless.yml` (queue section), file list.

**`template-resume-automation`:** `README.md`, `career-dashboard/backend/services/{fit,readiness,rewrite_guard,postings}.py`, `career-dashboard/backend/scripts/verify_job_url.py`, file list of `career-dashboard/backend/`. Not opened: `me/`, profile data.

**`DSA`:** `README.md`, `docs/ARCHITECTURE.md`, `lessons/{build,verify}.py`, `content/catalog.json`, `content/lessons/two-sum.json`, `src/components/lesson/Walkthrough.tsx` (speed section), file list.

**`AI_Academy`:** `Server/app/main.py`, `Server/pyproject.toml`, `Server/static/index.html`, `.github/workflows/scheduled_request.yml`, `Client/{package.json,vite.config.ts,build_and_transfer.ps1,.bolt/prompt}`, `Client/src/{App.tsx,data/mockData.ts}`, `Client/src/pages/CourseViewer.tsx` (head).

**Replacement candidates (read for §4.2):** `VisionIreland_DUB14/Kiro_gen/README.md`, `backend/src/processing/pipeline_orchestrator.py`, `backend/src/error_handling/{retry_handler,fallback_handler}.py` (config and strategy sections), `backend/src/monitoring/cost_monitor.py` (head); `AgentMarketPlace/backend/app/api/v1/endpoints/leaderboard.py` (judged too thin: it reads a JSON file).
