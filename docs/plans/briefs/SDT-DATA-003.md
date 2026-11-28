# Task Brief — `SDT-DATA-003`: Repo Curation File From Doc 11

- **Task ID:** `SDT-DATA-003` · **Milestone:** `SDT-M1` · **Agent:** `sonnet` desk, **low tier (Haiku)**: exact recipe, data entry from a document
- **Prerequisite:** `SDT-DATA-001` merged (`repo-curation.schema.json` exists)
- **Allowed `touches`:** `packages/world-data/curation/`

---

## Goal
Turn the hand-written columns of [11-GITHUB-REPO-INVENTORY.md](../11-GITHUB-REPO-INVENTORY.md) into data the world reads, so the document and the world never disagree.

## Steps
1. For each of the 219 public repos in doc 11 §3–§4, write one entry in `packages/world-data/curation/repos.curation.yaml`: `name`, `kind` (original / fork), `group` (A–G or 1–10), `top_feature`, `place`, `flagship` (bool), `verdict` (forks only: vendor / adopt / copy-skills / pattern / tool / external / learn / skip), `upstream` (forks).
2. **Peer projects (doc 11 §5 H6):** set `anonymous: true` for the ~10 peer MSc repos; their `top_feature` and captions must contain no personal names (`Q13` default).
3. Do not include any private repo.
4. Test `curation.test.ts` (or `.py`): validates against the schema; exactly one entry per public repo name in doc 11; unknown verdict fails; anonymous entries contain no name from the repo-name list.

## Done when
Schema-valid; 219 entries; test green.
