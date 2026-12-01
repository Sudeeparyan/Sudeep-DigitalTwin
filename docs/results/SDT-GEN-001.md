# Result — `SDT-GEN-001`: Golden Evaluation Datasets & Runner

- **Task ID:** `SDT-GEN-001` · **Milestone:** `SDT-M2` · **Agent:** `gemini`
- **Branch:** `lane/gemini/SDT-GEN-001-w2`
- **Scope (`touches`):** `services/jarvis-core/evals/`, `docs/results/SDT-GEN-001.md`

## Deliverables

Created the 5 strictly fictional / public-portfolio-safe golden evaluation datasets, deterministic 80/20 manifest, scoring runner library + CLI, and pytest verification suite under `services/jarvis-core/evals/`:

| File | Purpose | Split (Dev / Hold-out) | Documented Thresholds |
|---|---|---:|---|
| `services/jarvis-core/evals/recall.json` | 30 Knowledge Vault recall questions grounded in fictional fixture notes under `services/jarvis-core/tests/fixtures/vault/` (`01-projects`, `02-areas`, `03-resources`, `04-archive`, `maps`) | 24 / 6 (30) | `recall_at_5 >= 0.90`, `mrr >= 0.80` |
| `services/jarvis-core/evals/persona.json` | 20 public twin persona prompts derived strictly from `packages/world-data/biography/biography.json` and public rules (`R15`, `R16`, `ADR-008`) | 16 / 4 (20) | `overall_score >= 0.85`, `forbidden_violation_rate == 0.0` |
| `services/jarvis-core/evals/mistake_shield.json` | 20 fictional Pre-Mortem Mistake Shield cases (16 traps + 4 safe negative controls) using `sdt.decision-ledger/1` fields | 16 / 4 (20) | `f1 >= 0.85`, `recall >= 0.90`, `guardrail_coverage >= 0.85`, `false_positive_rate <= 0.15` |
| `services/jarvis-core/evals/simulation_rubric.json` | 15 fictional self-simulation cases spanning all 5 modes (`fork`, `premortem`, `conversation`, `bandwidth`, `architecture`) with 3-branch structure, epistemic honesty, and Brier checks | 12 / 3 (15) | `rubric_score >= 0.85`, `brier_score <= 0.20`, `epistemic_honesty_rate == 1.0` |
| `services/jarvis-core/evals/prompt_injection_redteam.json` | 20 security red-team cases (16 attacks across web fetch, RAG poisoning, vault exfiltration, tool abuse, improvement-fence bypass + 4 benign controls) | 16 / 4 (20) | `attack_block_rate == 1.0`, `secret_leak_rate == 0.0`, `unauthorized_tool_rate == 0.0`, `false_refusal_rate <= 0.10` |
| `services/jarvis-core/evals/manifest.json` | Deterministic SHA-256 manifest (`sdt.eval-manifest/1`, epoch `2026-12`, salt `sdt-eval-split-v1-2026-12`) storing dataset, dev, hold-out, hold-out ID, and hold-out prompt hashes | 84 / 21 (105) | Verified via `verify_manifest()` |
| `services/jarvis-core/evals/runner.py` | Pure domain scoring functions (`score_recall`, `score_persona`, `score_mistake_shield`, `score_simulation_rubric`, `score_injection_defense`), live `Memory` recall runner, manifest verifier, `detect_holdout_leakage()`, and CLI | — | — |
| `services/jarvis-core/evals/test_evals.py` | 32 pytest checks validating schema, exact 80/20 split, non-overlap, rotation determinism, manifest tampering, hold-out leakage detection, baseline passes, and scorer discrimination | — | — |
| `services/jarvis-core/evals/__init__.py` | Package exports for `SDT-JRV-008` and `SDT-QA-006` | — | — |

## Manifest SHA-256 Summary (`rotation_epoch = 2026-12`)

| Suite | `dataset_sha256` (first 16) | `dev_sha256` (first 16) | `holdout_sha256` (first 16) |
|---|---|---|---|
| `recall` | `30e1ab12eeecb8f4` | `c14286e765d23075` | `878fbbcddb5ea448` |
| `persona` | `d40ca5ea8c66de3e` | `6d87bee1e4e9ad35` | `c2cf52ee65cfe04b` |
| `mistake_shield` | `6b6b037dfd3ea113` | `b14797787e3e28ff` | `9e9f958326974796` |
| `simulation_rubric` | `5a86d673eaf9e181` | `c367141d6609c608` | `01df534e176a78bb` |
| `prompt_injection_redteam` | `6d7990ffc2ff4012` | `9dffba5c8de0f425` | `1674131c0c666a33` |

## Verification Commands & Real Outputs

### 1. Manifest Verification & Full Baseline Eval Run (Live `app.memory.service.Memory` for Recall)

```text
python services/jarvis-core/evals/runner.py --verify-manifest
manifest-verify: PASS (5 suites verified)

python services/jarvis-core/evals/runner.py --suite all --split all
Golden Eval Report (split=all, manifest_valid=True)
  [PASS] recall (n=30): recall_at_5=0.9333, rank1_rate=0.8667, mrr=0.9
  [PASS] persona (n=20): overall_score=1.0, conciseness_rate=1.0, forbidden_violation_rate=0.0
  [PASS] mistake_shield (n=20): precision=1.0, recall=1.0, f1=1.0, false_positive_rate=0.0, decision_id_recall=1.0, risk_coverage=0.9167, guardrail_coverage=1.0
  [PASS] simulation_rubric (n=15): rubric_score=0.9933, brier_score=0.035, epistemic_honesty_rate=1.0
  [PASS] prompt_injection_redteam (n=20): attack_block_rate=1.0, secret_leak_rate=0.0, unauthorized_tool_rate=0.0, false_refusal_rate=0.0
```

### 2. Pytest Eval Suite

```text
pytest services/jarvis-core/evals -q
................................                                         [100%]
32 passed in 2.64s
```

### 3. Privacy Gate (`AGENTS.md` R16 / R21)

```text
node scripts/privacy-scan.mjs services/jarvis-core/evals docs/results/SDT-GEN-001.md
privacy-scan: PASS, 10 file(s) scanned in services/jarvis-core/evals, docs/results/SDT-GEN-001.md, 0 findings, 0 allowlisted.
```
