# RESULT — `SDT-OPS-002`: Vendor the 4 Must-Have Repos

- **Agent:** `claude` (high tier) · **Branch:** `task/SDT-OPS-002` · **Date:** 2026-11-28

## What was done
- `vendor/OpenJarvis`, `vendor/billion-context`, `vendor/SecondBrain`, `vendor/portfolio-legacy` created as **filtered snapshots** of the commits pinned in `vendor/MANIFEST.json` (ADR-002 amended: a `git subtree` would have pushed OpenJarvis's 73.5 MB prebuilt macOS Ollama binary into this public repo's history).
- `vendor/sync.py` (stdlib only): re-create, `--verify`, `--bump NAME`. Downloaded code is never executed.
- `.gitattributes`: `vendor/** -text`, so the vendored bytes stay identical to upstream on every checkout.
- `.githooks/pre-commit`: `vendor/` exempt from the credential-line rule only (upstream security tests carry fake keys; spot-checked: every match is a fixture in `tests/security/`, `test_redaction.py`, `test_bootstrap_keys.py`, `security_scanner.py`, or billion-context `tests/`). Path rule still applies.
- `CREDITS.md` created with the four vendored repos (billion-context's attribution clause, OpenJarvis Apache-2.0).

## Verification (real output)

```text
$ python vendor/sync.py
vendor/SecondBrain: 40 files, 0.1 MB @ 378fe7987887
vendor/OpenJarvis: 2236 files, 27.9 MB @ 9c03f6c9a37f
vendor/billion-context: 2645 files, 46.3 MB @ 65b1a32cab53
vendor/portfolio-legacy: 111 files, 22.3 MB @ 87bc39ee5c0d

$ python vendor/sync.py --verify
ok   vendor/SecondBrain @ 378fe7987887
ok   vendor/OpenJarvis @ 9c03f6c9a37f
ok   vendor/billion-context @ 65b1a32cab53
ok   vendor/portfolio-legacy @ 87bc39ee5c0d

$ git ls-remote <repo> HEAD   (for each of the 4)
378fe7987887 · 9c03f6c9a37f · 65b1a32cab53 · 87bc39ee5c0d   ← match MANIFEST commits

staged files under vendor/ = 5034 = 5032 vendored files + MANIFEST.json + sync.py (nothing silently ignored)
.env / .pem / .key files in vendor/: only vendor/OpenJarvis/deploy/docker/.env.example (allowed)
```

## Done-when checklist
- [x] 4 trees present under `vendor/`
- [x] Manifest SHAs match `git ls-remote`
- [x] No `.env` or keys in `vendor/` (only `.env.example`; key-shaped strings are test fixtures)
