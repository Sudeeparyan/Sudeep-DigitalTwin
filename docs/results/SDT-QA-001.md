# Result: `SDT-QA-001` Privacy Scan v0

- **Agent:** `sonnet2` (mid tier) · **Date:** 2026-11-29 · **Branch:** `lane/sonnet2/SDT-QA-001` (based on `4918e87`, not rebased, not pushed)
- **Brief:** [SDT-QA-001](../plans/briefs/SDT-QA-001.md) · `AGENTS.md` R16, R21 · [05 §3](../plans/05-PRIVACY-WORLD-AND-VAULT-SECURITY.md)

## What changed

| Path | What |
|---|---|
| `scripts/privacy-scan.mjs` | The scanner (Node 24, standard library only) |
| `scripts/privacy-canaries.json` | 6 random `SDT-CANARY-<24 hex>` tokens, one per kind of private fixture. The scanner refuses any other token format, so real data cannot be listed there |
| `scripts/privacy-allowlist.json` | 5 entries, **for `claude` to review** |
| `packages/world-data/tests/privacy-scan.test.mjs` | 58 tests; every planted leak is built in a temp folder at run time |

No CI or `package.json` edits (lead's instruction). `ci.yml` already runs `npm run privacy:scan`, which picks the script up.

## Behaviour

- `node scripts/privacy-scan.mjs [--canaries f] [--allowlist f] [path ...]`. The default path is `apps/world/dist/`; if it does not exist the scan says "nothing to scan" and exits 0. A missing **explicit** path exits 2.
- Exit 1 lists `file:line: rule` (plus the column, which matters in minified files). At most 4 characters of a match are printed, including a canary or key inside a file name. Exit 2 means bad usage or bad config; config is loaded even when there is nothing to scan.
- Rules from the brief: canaries, the six private paths, emails (`example.com` counts), phones, key shapes (`sk-`, `AKIA`, `AIza`, `ghp_`, `gho_`) and PEM headers.
- **Added beyond the brief:** `_desks/` and `_backup/` paths; local home paths (`C:\Users\...`, `/Users/<name>/Desktop` and similar); `ASIA`, other `gh?_` prefixes, `github_pat_`, Slack and Hugging Face shapes; base64 and base64url forms of canaries; private paths and canaries in file names (reported as line `0`); `\/` and `\uXXXX` escapes; UTF-16 text with a BOM.
- Fails instead of skipping: symlinks (not followed), malformed `.glb`, files over 200 MB.
- Text files get every rule. Other files get every rule except email and phone. `.glb` files get both: all rules on the JSON chunk, then the second set on the raw bytes.
- Heuristics that limit false alarms: `logo@2x.png` is not an email; an all-lowercase `sk-...` CSS class is not a key; unspaced digit runs need a leading `+` to count as a phone.
- Canaries, key shapes and PEM headers **cannot** be allowlisted. A false alarm on one of these needs a scanner change.

## Allowlist (please review)

Each of the 5 entries is limited to one fictional example file:

| Rule | File in `schema/examples/` | Why it trips |
|---|---|---|
| `email` (`someone@example.com`) | `biography.invalid-email-field.json` | Proves the contract rejects an email field |
| `local-path` (`C:\Users\`, JSON-escaped) | `repo-graph.invalid-absolute-path.json` | Proves the contract rejects drive-letter paths |
| `private-path` (`00-inbox`), 3 entries | `hook-pattern.valid.json` and both `hook-pattern.invalid-*.json` | `source_note` is a vault path by design. These files are **on `main` only** (`SDT-DATA-004`), so the entries do nothing on this branch |

A test confirms that the same strings still fail in a build.

The brief's example, the owner's public GitHub URL, needs no entry because no rule matches a plain URL.

## Checks (real output)

```text
$ node --test "packages/world-data/tests/*.test.mjs"
ℹ tests 58
ℹ pass 58
ℹ fail 0

$ npm run privacy:scan          # from the desk root
privacy-scan: nothing to scan, apps/world/dist/ does not exist yet (no build). Config loaded: 24 canary needles, 5 allowlist entries.
exit=0

$ npm run privacy:scan -- packages/world-data/schema/examples
privacy-scan: PASS, 34 file(s) scanned in packages/world-data/schema/examples, 0 findings, 2 allowlisted.
exit=0

$ node <desk>/scripts/privacy-scan.mjs demo      # throwaway folder with 3 planted leaks
demo/assets/index.js:2: canary/vault-note (col 15) "SDT-..."
demo/assets/index.js:3: api-key/sk (col 12) "sk-p..."
demo/assets/index.js:4: private-path/daily (col 8) "/da..."
privacy-scan: FAIL, 3 finding(s) in 1 file(s) of 1 scanned in demo (0 allowlisted). Do not publish this build (AGENTS.md R16).
exit=1
```

The same demo folder run through `npm run privacy:scan --` also exited 1.

| Done when | Covered by |
|---|---|
| Planted canary fails | One test per token, plus one across 15 file types, encodings and locations |
| Planted key shape fails | One test per shape; also text and binary files |
| Private path fails | One test per path; also escaped and file-name forms |
| Clean folder passes | 6 benign files with look-alikes (timestamps, versions, base64, `@2x` assets, CSS classes) |
| Exit 1 lists `file:line: rule` | Format, sort order and summary test |

- **Speed:** about 31 MB (11 MB of awkward text for the regexes, 20 MB of random bytes) scanned in 1.3 to 1.9 s.
- **False alarms on real packages:** `json-schema-to-zod` (92 files) had no findings. `zod` (596 files) had 137 email and phone findings, all in its `*.test.ts` files, `README.md` and `package.json`, none in its shipped JavaScript. `three.js` was not available to check. Author emails in licence banners of a future bundle would be flagged.
- **Not run:** Linux (all runs were on Windows with Node 24.21.0). The 200 MB limit and big-endian UTF-16 have no test. There is no UI, so no screenshots.

## Checked against the newer `main` (`0e3c818`, no rebase)

`main` changed none of this task's files. I copied its `packages/world-data/` to a scratch folder and added this task's files:

```text
$ node --test packages/world-data/tests/privacy-scan.test.mjs
ℹ tests 58
ℹ pass 58
ℹ fail 0

$ node scripts/privacy-scan.mjs packages/world-data/schema/examples packages/world-data/curation
privacy-scan: PASS, 48 file(s) scanned in packages/world-data/schema/examples, packages/world-data/curation, 0 findings, 5 allowlisted.
exit=0
```

Before the 3 `hook-pattern` entries were added, that scan failed with 3 `00-inbox` findings. This was a simulation of the merge, so rerun both commands on the real merge.

## Found while reviewing, fixed, each with a test

1. The escaped-text pass could hide a second value on a minified line when the first was allowlisted.
2. The Unix home-path rule missed a path that ended at a quote.
3. A phone number followed by another number (`... 4567 2026`) was missed because of an upper digit limit.
4. Symlinks were skipped silently.
5. A canary used as a file name was printed in full in the reported path.

A repeated finding in `.glb` files was also removed.

## For the lead at merge

1. **Wire in the tests.** Until then CI runs the scan but not its tests. In `packages/world-data/package.json`, add `"test:scan": "node --test tests/privacy-scan.test.mjs"`. On current `main`, `test` then becomes `npm run test:ts && npm run test:py && npm run test:curation && npm run test:scan`.
2. `node --test packages/world-data/tests/` (the form in the task notes) **fails on Node 24.21.0** with `MODULE_NOT_FOUND`: it does not search a folder argument. Use the file path or a quoted glob.
3. Review the 5 allowlist entries.

## Limits of v0 (candidates for `SDT-QA-003`)

- Compressed content is not unpacked (`.gz`, `.br`, `.zip`, compressed PNG text chunks). A precompressed copy of a leak would not be seen in that copy.
- A leaked photo is caught only by its file path or a canary that survives in its metadata. Image pipelines often strip metadata; a hash deny-list would close this.
- Base64 is decoded for canaries only. URL-encoded and HTML-entity forms are not decoded.
- No email or phone checks in binary files. Local phone numbers written without spaces or `+` are not matched.
- Secrets with no known shape (for example an arbitrary `.env` value) are not detected.
- `.git` folders are skipped.
