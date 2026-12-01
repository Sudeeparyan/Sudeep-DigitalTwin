# Runbook — Encrypted Vault Backups, Restore Drill & R12a Crypto-Erase

- **Task:** `SDT-OPS-004`
- **Design:** [05 — Biometric Privacy World Security Spec](../plans/05-PRIVACY-WORLD-AND-VAULT-SECURITY.md) · [ADR-009](../plans/10-ARCHITECTURE-DECISIONS.md) · `AGENTS.md` R12a, R16, R21
- **Tools:** `scripts/vault-backup/backup.py`, `scripts/vault-backup/restore.py`, `scripts/vault-backup/crypto_erase.py`

---

## 1. Cryptographic Architecture

Every backup uses two-layer **AES-256-GCM envelope encryption** (`format: "sdt.vault-backup/1"`):

1. **Deterministic archive (`backup.py`):** Vault files and empty directories are packed into deterministic PAX tar bytes (sorted POSIX paths, `mtime=0`, `uid=0`, `gid=0`, normalized permissions, symlinks rejected).
2. **Key Encryption Key (KEK):** Derived from the owner passphrase and a fresh random 32-byte salt via **Scrypt** (`n=32768, r=8, p=1`, default) or **PBKDF2-HMAC-SHA256** (`600,000` iterations).
3. **Random 256-bit DEKs (`keyring.json`):** Each backup generates an independent random 256-bit Data Encryption Key (DEK) for the core vault shard (`backup.sdtvault`) and an independent random 256-bit DEK for every subject or entry shard (`shards/shard-<hash>.sdtshard`). DEKs are wrapped with AES-256-GCM under the KEK with AAD binding `backup_id`, `shard_id`, `key_id`, and KDF parameters. Raw passphrases, KEKs, and raw DEKs are **never** written to disk.
4. **Authenticated Ciphertext (`backup.sdtvault` + `shards/*.sdtshard`):** Each shard payload is encrypted with AES-256-GCM under its own DEK and a random 12-byte nonce, binding the canonical JSON header (`format`, `backup_id`, `shard_id`, `key_id`, `nonce_b64`) as GCM AAD.
5. **Manifest (`manifest.json`):** Records `ciphertext_sha256`, `plaintext_tree_sha256`, `tar_sha256`, `salt_b64`, `nonce_b64`, `key_id`, and per-file SHA-256 hashes (vault-relative POSIX paths only; never local absolute paths or secrets).

---

## 2. Running an Encrypted Backup

Never pass the passphrase as a bare CLI argument. Provide it via the `SDT_VAULT_PASSPHRASE` environment variable, `--passphrase-file`, or interactive prompt.

### A. Standard Whole-Vault Backup (Scrypt default)

```powershell
$env:SDT_VAULT_PASSPHRASE = "<owner-strong-passphrase>"
.venv\Scripts\python.exe scripts/vault-backup/backup.py `
  --source "<VAULT_DIR>" `
  --out "<BACKUP_OUT_DIR>"
```

To use PBKDF2-HMAC-SHA256 instead of Scrypt:

```powershell
.venv\Scripts\python.exe scripts/vault-backup/backup.py `
  --source "<VAULT_DIR>" `
  --out "<BACKUP_OUT_DIR>" `
  --kdf pbkdf2-sha256
```

### B. Per-Subject / Per-Entry Sharded Backup (Recommended for R12a)

Assign each subject under a contact/CRM folder (or every individual file via `--per-entry`) its own random 256-bit DEK and ciphertext shard so individual subjects can later be crypto-erased without losing the rest of the vault:

```powershell
.venv\Scripts\python.exe scripts/vault-backup/backup.py `
  --source "<VAULT_DIR>" `
  --out "<BACKUP_OUT_DIR>" `
  --subject-prefix "<CONTACTS_SUBDIR>"
```

### C. Mirroring to an Owner-Chosen Private Remote

Mirror verified ciphertext artifacts to a local mount, encrypted external drive, Tailscale NAS, or synced private folder:

```powershell
.venv\Scripts\python.exe scripts/vault-backup/backup.py `
  --source "<VAULT_DIR>" `
  --out "<BACKUP_OUT_DIR>" `
  --subject-prefix "<CONTACTS_SUBDIR>" `
  --remote "<OWNER_PRIVATE_REMOTE_DIR>"
```

For **split-knowledge backups** (ciphertext on cloud/remote object storage via `rclone` or S3/B2/R2, key envelope kept strictly on the owner's local machine or offline key store), add `--remote-no-keyring`. Destroying a DEK locally immediately renders remote ciphertext snapshots cryptographically unrecoverable.

When using `rclone` to sync `<BACKUP_OUT_DIR>` to a private bucket, mirror the encrypted folder only (never the plaintext vault) and enable object versioning cleanup during R12a rotation.

---

## 3. Byte-Identical Restore Drill

Run a restore drill into an empty scratch directory after every backup format change or quarterly schedule:

```powershell
# 1. Fast in-memory authentication & integrity check (no disk writes):
.venv\Scripts\python.exe scripts/vault-backup/restore.py `
  --backup-dir "<BACKUP_OUT_DIR>" `
  --verify-only

# 2. Full restore drill into an empty scratch directory:
.venv\Scripts\python.exe scripts/vault-backup/restore.py `
  --backup-dir "<BACKUP_OUT_DIR>" `
  --target "<SCRATCH_RESTORE_DIR>"
```

Success criteria:
- Exit code `0` and JSON output reports `"byte_identical": true` and `"full_restore": true`.
- `plaintext_tree_sha256` matches `manifest.json` identically.
- Every restored file is verified on disk for exact byte length and SHA-256 digest before `restore.py` returns `0`.
- For split-knowledge remotes, pass `--keyring "<LOCAL_KEYRING_PATH>/keyring.json"`.

---

## 4. R12a Crypto-Erase & Backup Rotation Procedure

Per `AGENTS.md` R12a and ADR-009, private vault entries may be crypto-erased on the owner's instruction (secrets revocation or GDPR subject erasure). **R12a never applies to code or public assets.** `crypto_erase.py` enforces a programmatic safety guard (`assert_safe_erase_target`) that blocks tracked repository paths (`apps/`, `packages/`, `services/`, `scripts/`, `tools/`, `docs/`, `vendor/`, `.github/`, `.git/`, or any `git ls-files` path) before modifying a single byte.

### A. Targeted Subject or Single-Entry Crypto-Erase + Key Rotation

```powershell
# Erase one subject shard, shred matching live files, and rotate surviving keys/ciphertext:
.venv\Scripts\python.exe scripts/vault-backup/crypto_erase.py `
  --backup-dir "<BACKUP_OUT_DIR>" `
  --subject "<CONTACTS_SUBDIR>/<SUBJECT_NAME>" `
  --live-vault "<VAULT_DIR>" `
  --rotate `
  --reason "GDPR subject erasure request (R12a)"
```

To erase a single file from a `--per-entry` backup, replace `--subject` with `--entry "<REL_FILE_PATH>"`. To also change the passphrase during rotation, set `SDT_VAULT_NEW_PASSPHRASE` and pass `--new-passphrase-env SDT_VAULT_NEW_PASSPHRASE`.

What happens:
1. The target shard's wrapped DEK is removed from `keyring.json` (old `keyring.json` is 3-pass shredded before replacement).
2. The target ciphertext shard (`shards/shard-<hash>.sdtshard`) is 3-pass shredded and unlinked.
3. Subject name and erased file paths are scrubbed from `manifest.json` (retaining only one-way hashes to detect erased-subject restore attempts).
4. With `--rotate`, surviving shards are re-encrypted with fresh random 256-bit DEKs, fresh nonces, and a fresh KDF salt.
5. A self-verifying audit receipt (`erasure-receipts/erasure-receipt-<id>.json` with `receipt_sha256`) is written with zero keys, passphrases, or plaintext snippets.
6. Re-sync the rotated backup to the owner-chosen private remote and purge superseded remote snapshots/versions.

To restore surviving shards after a selective erasure:

```powershell
.venv\Scripts\python.exe scripts/vault-backup/restore.py `
  --backup-dir "<BACKUP_OUT_DIR>" `
  --target "<SCRATCH_RESTORE_DIR>" `
  --allow-erased
```

### B. Full-Vault Crypto-Erase

```powershell
.venv\Scripts\python.exe scripts/vault-backup/crypto_erase.py `
  --backup-dir "<BACKUP_OUT_DIR>" `
  --all `
  --reason "Owner-instructed full vault decommission (R12a)"
```

Destroys `keyring.json`, shreds `backup.sdtvault` and all `shards/*.sdtshard`, marks `manifest.json` as `"status": "erased"`, and writes the audit receipt. Even if an older snapshot of `backup.sdtvault` survives elsewhere, destroying its 256-bit DEK renders it cryptographically unrecoverable even with the owner's passphrase.

---

## 5. Operational Safeguards

- **Why crypto-erase beats overwrite-only:** Modern SSDs and copy-on-write filesystems perform wear-leveling, so overwriting plaintext blocks alone is insufficient. Destroying the 256-bit AES-GCM DEK (key destruction) is the primary cryptographic guarantee; 3-pass shredding and remote snapshot rotation provide defense-in-depth.
- **No secrets in git or builds:** Never store backups, `keyring.json`, or passphrases inside tracked repository paths. Always verify public changes with `node scripts/privacy-scan.mjs`.
- **Verify after every drill:** Clean up temporary scratch directories after completing a restore drill so plaintext copies do not linger on disk.
