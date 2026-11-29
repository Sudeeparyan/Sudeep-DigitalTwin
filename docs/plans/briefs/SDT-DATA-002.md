# Task Brief — `SDT-DATA-002`: Portfolio Extractor → Biography Bundle

- **Task ID:** `SDT-DATA-002` · **Milestone:** `SDT-M1` · **Agent:** `sonnet` (mid tier)
- **Prerequisite:** `SDT-DATA-001` and `SDT-OPS-002` merged
- **Allowed `touches`:** `scripts/extract-portfolio.mjs`, `packages/world-data/biography/`

---

## Goal
Turn the owner's old portfolio (local, git-ignored clone `example_code/core/portfolio-legacy`, React + Vite; not vendored since 2026-11-29, R16) into a schema-valid `biography.json` that feeds Zone 2 (Career Odyssey) and the 2D `/portfolio` route.

## Steps
1. Read `example_code/core/portfolio-legacy/src/components/{Education,Experience,Projects,Skills,Certifications,Contact}.jsx` and the profile summary in `VISION.md` §4.
2. Extract the data with a parser (Babel AST or careful static parsing), not by hand-copying; write `packages/world-data/biography/biography.json` valid against `biography.schema.json`.
3. Copy referenced images (project screenshots) into `packages/world-data/biography/assets/` with a `licences.json` row each (owner-authored).
4. **Privacy:** no phone number, no personal email, no home address in the bundle; contact = public GitHub/LinkedIn links only (`SDT-QA-001` scan must pass).
5. Field-level test: each education/experience/project entry matches its source line.

## Done when
`biography.json` validates; field-level test passes; privacy scan passes on the bundle.
