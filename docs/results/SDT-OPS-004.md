# Result — `SDT-OPS-004`: Encrypted Vault Backups, Byte-Identical Restore Drill & R12a Crypto-Erase

- **Task ID:** `SDT-OPS-004` · **Milestone:** `SDT-M1` · **Branch:** `task/SDT-OPS-004-v2`
- **Brief:** [SDT-OPS-004](../plans/briefs/SDT-OPS-004.md) · **Design:** [05 — Biometric Privacy World Security Spec](../plans/05-PRIVACY-WORLD-AND-VAULT-SECURITY.md) · [ADR-009](../plans/10-ARCHITECTURE-DECISIONS.md) · `AGENTS.md` R12a, R13, R16, R21

---

## Done-When Summary

| Criterion | Result |
|---|---|
| Envelope-encrypted vault backup (`backup.py`) | Deterministic PAX tar packing, Scrypt (`n=32768, r=8, p=1`, default) and PBKDF2-HMAC-SHA256 (`600,000` iters) KEK derivation, random 256-bit DEK per backup and per subject/entry shard, AES-256-GCM with header AAD, `backup.sdtvault` + `shards/*.sdtshard` + `keyring.json` + `manifest.json` (never stores raw keys or passphrases). |
| Byte-identical restore drill (`restore.py`) | Authenticates ciphertext SHA-256, wrapped-DEK GCM tag, container header AAD + GCM tag, and tar SHA-256 in memory before writing; verifies every restored file's byte length, SHA-256, empty directories, and `plaintext_tree_sha256` on disk (`byte_identical: true`). |
| R12a crypto-erase (`crypto_erase.py`) | Supports full-vault, per-subject, and per-entry crypto-erase plus full KEK/DEK key rotation (`--rotate`), 3-pass shredding of removed ciphertext and superseded keyrings, subject scrubbing from manifest, tamper-evident erasure audit receipts, and programmatic safety guard (`SafetyGuardError`) blocking tracked code and public assets. |
| Automated unit + integration tests | **13 passed** in `scripts/vault-backup/tests/test_vault_backup.py`. |
| Privacy scan (`R16`/`R21`) | `node scripts/privacy-scan.mjs scripts/vault-backup docs/runbooks/vault-backup.md docs/results/SDT-OPS-004.md`: **0 findings (PASS)**. |

---

## Deliverables Created

| Path | Summary |
|---|---|
| `scripts/vault-backup/__init__.py` | Package marker for `scripts/vault-backup`. |
| `scripts/vault-backup/crypto_format.py` | Pure cryptographic primitives (`KdfParams`, Scrypt/PBKDF2HMAC `derive_kek`, AES-256-GCM `wrap_dek`/`unwrap_dek`, `encrypt_shard_container`/`decrypt_shard_container`), deterministic PAX tar packing/safe extraction, tree hashing, 3-pass `secure_shred`, and R12a `assert_safe_erase_target` safety guard. |
| `scripts/vault-backup/backup.py` | Packs source vault deterministically, creates core + optional `--subject-prefix` / `--per-entry` DEK-encrypted shards, writes `backup.sdtvault`, `keyring.json`, and `manifest.json`, and supports verified `--remote` mirroring (including `--remote-no-keyring` split-knowledge mode). |
| `scripts/vault-backup/restore.py` | Authenticates and decrypts all selected shards before writing to target, extracts safely (blocking traversal and symlinks), and verifies byte-identical per-file and `plaintext_tree_sha256` digests (`--verify-only`, `--subject`, `--allow-erased`, `--keyring`). |
| `scripts/vault-backup/crypto_erase.py` | Executes R12a full-vault (`--all`), per-subject (`--subject`), or per-entry (`--entry`) crypto-erase and surviving-shard key rotation (`--rotate` / `--rotate-only`), records tamper-evident `erasure-receipt-<id>.json` with `receipt_sha256`, and blocks tracked code/public paths. |
| `scripts/vault-backup/tests/test_vault_backup.py` | 13 unit & integration tests covering deterministic tar, Scrypt & PBKDF2 round-trip byte-identical restore, zero secret leakage, wrong passphrase rejection, tampered ciphertext & forged manifest rejection, standalone key rotation, traversal/symlink blocking, full-vault & per-subject & per-entry crypto-erase, snapshot-copy unrecoverability, R12a safety guard, split-knowledge remote restore, and CLI end-to-end execution. |
| `docs/runbooks/vault-backup.md` | Operator runbook covering envelope architecture, backup & private-remote mirroring, byte-identical restore drill, and R12a crypto-erase & rotation procedures. |

---

## Verification Evidence

### 1. Pytest Suite (`scripts/vault-backup/tests`)

```text
$ .venv/Scripts/python.exe -m pytest scripts/vault-backup/tests -q -p no:cacheprovider
.............                                                            [100%]
13 passed in 6.73s
```

### 2. Live Scratch-Vault Restore & R12a Crypto-Erase Drill (CLI)

Executed on an ephemeral scratch vault outside the repository (cleaned up immediately after the drill):

```text
$ python scripts/vault-backup/backup.py --source <SCRATCH_VAULT> --out <BACKUP_DIR> --subject-prefix contacts
{
  "backup_id": "bkp-b13030d7a5737432",
  "ciphertext_sha256": "ffaffea1902e5ae69d9986d5e8fc405d27e95d5190f06f4bd3b10b5b73204189",
  "file_count": 3,
  "format": "sdt.vault-backup/1",
  "kdf": "scrypt",
  "key_id": "dek-2777f62245d7c3fc",
  "ok": true,
  "plaintext_tree_sha256": "8c41fd80684808b179b932cfebd8c96aa0b3a45b96d78e186408818d9a2cd758",
  "shard_count": 3,
  "total_plaintext_bytes": 100
}

$ python scripts/vault-backup/restore.py --backup-dir <BACKUP_DIR> --target <RESTORED_DIR>
{
  "backup_id": "bkp-b13030d7a5737432",
  "byte_identical": true,
  "erased_subjects": [],
  "full_restore": true,
  "ok": true,
  "plaintext_tree_sha256": "8c41fd80684808b179b932cfebd8c96aa0b3a45b96d78e186408818d9a2cd758",
  "restored_bytes": 100,
  "restored_file_count": 3,
  "restored_shards": 3
}

$ python scripts/vault-backup/crypto_erase.py --backup-dir <BACKUP_DIR> --subject contacts/alice --rotate --reason "Scratch R12a drill"
{
  "backup_id": "bkp-b13030d7a5737432",
  "destroyed_key_ids": [
    "dek-72f371a38ddd1e5d"
  ],
  "erasure_id": "erase-4f3327756a08c4f7",
  "live_files_shredded_count": 0,
  "ok": true,
  "receipt_file": "erasure-receipt-erase-4f3327756a08c4f7.json",
  "receipt_sha256": "a5abb2ad9790dd5d58b25ca2c75db95676c5adef1cfeee616ff41794a234ed39",
  "removed_ciphertext_shards": 1,
  "rotated": true,
  "scope": "subject"
}

$ python scripts/vault-backup/restore.py --backup-dir <BACKUP_DIR> --target <RESTORED_SUBJECT> --subject contacts/alice
{"ok": false, "error": "subject/entry 'contacts/alice' was crypto-erased under R12a and is unrecoverable"}
(exit code 1)

$ python scripts/vault-backup/restore.py --backup-dir <BACKUP_DIR> --target <RESTORED_SURVIVING> --allow-erased
{
  "backup_id": "bkp-b13030d7a5737432",
  "byte_identical": true,
  "erased_subjects": [
    "erased:750c24400db78ce2"
  ],
  "full_restore": false,
  "ok": true,
  "plaintext_tree_sha256": "5a1559f6e97b4b6506264b58df84d66a5e155c97faedbfb5718b472bd93127f9",
  "restored_bytes": 71,
  "restored_file_count": 2,
  "restored_shards": 2
}
```

### 3. Privacy Scan

```text
$ node scripts/privacy-scan.mjs scripts/vault-backup docs/runbooks/vault-backup.md docs/results/SDT-OPS-004.md
privacy-scan: PASS, 8 file(s) scanned in scripts/vault-backup, docs/runbooks/vault-backup.md, docs/results/SDT-OPS-004.md, 0 findings, 0 allowlisted.
```
