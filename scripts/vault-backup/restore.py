#!/usr/bin/env python3
"""Authenticate, decrypt, restore, and byte-identically verify a vault backup (SDT-OPS-004).

All active shards are authenticated (ciphertext SHA-256, wrapped-DEK AES-256-GCM tag,
container header AAD + AES-256-GCM tag, and tar SHA-256) BEFORE any file is written
to the target directory. After extraction, every restored file and the full plaintext
tree SHA-256 are re-hashed from disk and compared against `manifest.json`.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from crypto_format import (  # noqa: E402
    CORE_SHARD_ID,
    FORMAT_VERSION,
    KEYRING_FORMAT_VERSION,
    AuthenticationError,
    CryptoErasedError,
    IntegrityError,
    KdfParams,
    VaultBackupError,
    assert_safe_erase_target,
    compute_tree_digest,
    decrypt_shard_container,
    derive_kek,
    normalize_rel_path,
    resolve_passphrase,
    scan_directory_tree,
    sha256_bytes,
    sha256_file,
    unpack_safe_tar,
    unwrap_dek,
    zeroize,
)


def _load_json_file(path: Path, label: str) -> dict[str, Any]:
    if not path.is_file():
        raise IntegrityError(f"{label} not found: {path.name}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise IntegrityError(f"{label} is not valid JSON") from exc
    if not isinstance(data, dict):
        raise IntegrityError(f"{label} must be a JSON object")
    return data


def _matches_subject(shard: Mapping[str, Any], query: str) -> bool:
    norm = query.strip().replace("\\", "/").strip("/")
    shard_id = str(shard.get("shard_id", ""))
    subject = str(shard.get("subject") or "")
    if norm in {shard_id, subject} or shard_id in {f"subject:{norm}", f"entry:{norm}"}:
        return True
    erased_hashes = shard.get("erased_subject_hashes") or []
    candidates = {
        sha256_bytes(norm.encode("utf-8")),
        sha256_bytes(f"subject:{norm}".encode("utf-8")),
        sha256_bytes(f"entry:{norm}".encode("utf-8")),
    }
    return any(h in candidates for h in erased_hashes)


def _decrypt_and_authenticate_shards(
    backup_dir: Path,
    passphrase: str,
    *,
    keyring_path: Path | None = None,
    allow_erased: bool = False,
    subject: str | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[tuple[dict[str, Any], bytes]], list[str]]:
    """Authenticate manifest, keyring, and all selected shards in memory before writing to disk."""
    bdir = backup_dir.resolve()
    manifest = _load_json_file(bdir / "manifest.json", "manifest.json")

    if manifest.get("format") != FORMAT_VERSION:
        raise IntegrityError(f"unsupported backup manifest format: {manifest.get('format')!r}")
    if manifest.get("status") == "erased":
        raise CryptoErasedError(
            f"backup {manifest.get('backup_id')!r} was crypto-erased under R12a and is unrecoverable"
        )

    backup_id = str(manifest.get("backup_id") or "")
    if not backup_id:
        raise IntegrityError("manifest.json is missing backup_id")

    kdf_params = KdfParams.from_dict(manifest.get("kdf", {}))
    if manifest.get("salt_b64") and manifest["salt_b64"] != kdf_params.salt_b64:
        raise IntegrityError("manifest salt_b64 does not match kdf.salt_b64")

    kr_path = (keyring_path or (bdir / str(manifest.get("keyring_file", "keyring.json")))).resolve()
    if not kr_path.is_file():
        raise CryptoErasedError(
            "keyring.json is missing (key material destroyed under R12a or split-knowledge keyring not provided)"
        )

    expected_kr_sha = manifest.get("keyring_sha256")
    if expected_kr_sha and sha256_file(kr_path) != expected_kr_sha:
        raise IntegrityError("keyring.json SHA-256 does not match manifest.json")

    keyring = _load_json_file(kr_path, "keyring.json")
    if keyring.get("format") != KEYRING_FORMAT_VERSION:
        raise IntegrityError(f"unsupported keyring format: {keyring.get('format')!r}")
    if keyring.get("backup_id") != backup_id:
        raise AuthenticationError("keyring backup_id does not match manifest backup_id")
    keys_map = keyring.get("keys")
    if not isinstance(keys_map, dict):
        raise IntegrityError("keyring.json is missing 'keys' map")

    shards = manifest.get("shards")
    if not isinstance(shards, list) or not shards:
        raise IntegrityError("manifest.json contains no shards")

    erased_subjects: list[str] = []
    selected_shards: list[dict[str, Any]] = []

    if subject is not None:
        matched = [s for s in shards if _matches_subject(s, subject)]
        if not matched:
            raise VaultBackupError(f"no shard found matching subject/entry {subject!r}")
        for shard in matched:
            if shard.get("erased"):
                raise CryptoErasedError(
                    f"subject/entry {subject!r} was crypto-erased under R12a and is unrecoverable"
                )
            selected_shards.append(shard)
    else:
        for shard in shards:
            if shard.get("erased"):
                label = str(shard.get("subject") or shard.get("shard_id"))
                erased_subjects.append(label)
                continue
            selected_shards.append(shard)

        if erased_subjects and not allow_erased:
            raise CryptoErasedError(
                "backup contains R12a crypto-erased subjects/entries "
                f"({', '.join(erased_subjects)}); pass allow_erased=True / --allow-erased "
                "to restore only surviving shards"
            )
        if not selected_shards:
            raise CryptoErasedError("all shards in this backup have been crypto-erased")

    kek_buf = bytearray(derive_kek(passphrase, kdf_params))
    decrypted_shards: list[tuple[dict[str, Any], bytes]] = []
    try:
        kek = bytes(kek_buf)
        for shard in selected_shards:
            shard_id = str(shard["shard_id"])
            key_id = str(shard["key_id"])
            rel_file = normalize_rel_path(str(shard["file"]))
            shard_path = (bdir / Path(*rel_file.split("/"))).resolve()
            if bdir not in shard_path.parents:
                raise IntegrityError(f"shard file path escapes backup directory: {rel_file}")

            key_entry = keys_map.get(key_id)
            if key_entry is None:
                raise CryptoErasedError(
                    f"DEK {key_id!r} for shard {shard_id!r} is missing from keyring (crypto-erased)"
                )
            if not shard_path.is_file():
                raise IntegrityError(f"ciphertext shard file is missing: {rel_file}")

            container_bytes = shard_path.read_bytes()
            actual_ct_sha = sha256_bytes(container_bytes)
            if actual_ct_sha != shard["ciphertext_sha256"]:
                raise IntegrityError(
                    f"ciphertext SHA-256 mismatch for {rel_file} (expected {shard['ciphertext_sha256'][:12]}, "
                    f"got {actual_ct_sha[:12]})"
                )

            dek_buf = bytearray(unwrap_dek(kek, key_entry, backup_id=backup_id, kdf_params=kdf_params))
            try:
                tar_bytes = decrypt_shard_container(
                    bytes(dek_buf),
                    container_bytes,
                    expected_backup_id=backup_id,
                    expected_shard_id=shard_id,
                    expected_key_id=key_id,
                    expected_nonce_b64=str(shard["nonce_b64"]),
                    is_core=(shard_id == CORE_SHARD_ID),
                )
            finally:
                zeroize(dek_buf)

            actual_tar_sha = sha256_bytes(tar_bytes)
            if actual_tar_sha != shard["tar_sha256"]:
                raise IntegrityError(f"decrypted tar SHA-256 mismatch for shard {shard_id!r}")

            decrypted_shards.append((shard, tar_bytes))
    finally:
        zeroize(kek_buf)

    return manifest, selected_shards, decrypted_shards, sorted(erased_subjects)


def verify_backup(
    backup_dir: Path,
    passphrase: str,
    *,
    keyring_path: Path | None = None,
    allow_erased: bool = False,
    subject: str | None = None,
) -> dict[str, Any]:
    """Authenticate and decrypt all selected shards in memory without writing files to disk."""
    manifest, selected_shards, decrypted_shards, erased_subjects = _decrypt_and_authenticate_shards(
        backup_dir,
        passphrase,
        keyring_path=keyring_path,
        allow_erased=allow_erased,
        subject=subject,
    )
    active_ids = {str(s["shard_id"]) for s in selected_shards}
    expected_files = [f for f in manifest.get("files", []) if f["shard_id"] in active_ids]
    return {
        "ok": True,
        "backup_id": manifest["backup_id"],
        "verified_shards": len(decrypted_shards),
        "expected_file_count": len(expected_files),
        "erased_subjects": erased_subjects,
        "plaintext_tree_sha256": manifest["plaintext_tree_sha256"],
    }


def restore_backup(
    backup_dir: Path,
    target_dir: Path,
    passphrase: str,
    *,
    keyring_path: Path | None = None,
    allow_erased: bool = False,
    subject: str | None = None,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Authenticate, decrypt, extract, and verify a byte-identical restore into `target_dir`."""
    target_root = target_dir.resolve()

    # Authenticate everything before touching `target_dir`.
    manifest, selected_shards, decrypted_shards, erased_subjects = _decrypt_and_authenticate_shards(
        backup_dir,
        passphrase,
        keyring_path=keyring_path,
        allow_erased=allow_erased,
        subject=subject,
    )

    if target_root.exists():
        if not target_root.is_dir():
            raise VaultBackupError(f"target path exists and is not a directory: {target_root.name}")
        existing_entries = list(target_root.iterdir())
        if existing_entries:
            if not overwrite:
                raise VaultBackupError(
                    "target directory is not empty; pass overwrite=True / --overwrite to replace it"
                )
            assert_safe_erase_target(target_root)
            for item in existing_entries:
                if item.is_dir() and not item.is_symlink():
                    shutil.rmtree(item)
                else:
                    item.unlink()
    else:
        target_root.mkdir(parents=True, exist_ok=True)

    for _, tar_bytes in decrypted_shards:
        unpack_safe_tar(tar_bytes, target_root)

    # Re-scan disk to prove byte-identical restore against manifest.json.
    restored_files, restored_empty_dirs = scan_directory_tree(target_root)

    active_ids = {str(s["shard_id"]) for s in selected_shards}
    expected_files = sorted(
        (
            {"path": f["path"], "size": int(f["size"]), "sha256": f["sha256"]}
            for f in manifest.get("files", [])
            if f["shard_id"] in active_ids
        ),
        key=lambda item: item["path"],
    )
    expected_empty_dirs = sorted(
        d
        for s in selected_shards
        for d in s.get("empty_dirs", [])
    )

    if restored_files != expected_files:
        raise IntegrityError(
            "post-restore byte verification failed: restored file digests do not match manifest.json"
        )
    if restored_empty_dirs != expected_empty_dirs:
        raise IntegrityError(
            "post-restore directory verification failed: empty directories do not match manifest.json"
        )

    actual_tree_sha = compute_tree_digest(restored_files, restored_empty_dirs)
    is_full_restore = subject is None and not erased_subjects
    if is_full_restore:
        expected_tree_sha = manifest["plaintext_tree_sha256"]
        if actual_tree_sha != expected_tree_sha:
            raise IntegrityError(
                f"plaintext tree SHA-256 mismatch (expected {expected_tree_sha[:12]}, got {actual_tree_sha[:12]})"
            )
    else:
        expected_tree_sha = compute_tree_digest(expected_files, expected_empty_dirs)
        if actual_tree_sha != expected_tree_sha:
            raise IntegrityError("active plaintext tree SHA-256 mismatch after partial restore")

    return {
        "ok": True,
        "backup_id": manifest["backup_id"],
        "byte_identical": True,
        "full_restore": is_full_restore,
        "restored_shards": len(decrypted_shards),
        "restored_file_count": len(restored_files),
        "restored_bytes": sum(f["size"] for f in restored_files),
        "plaintext_tree_sha256": actual_tree_sha,
        "erased_subjects": erased_subjects,
    }


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Authenticate, decrypt, and byte-identically restore a vault backup (SDT-OPS-004)."
    )
    p.add_argument("--backup-dir", required=True, type=Path, help="Directory containing backup.sdtvault and manifest.json")
    p.add_argument("--target", type=Path, default=None, help="Target directory to restore into (required unless --verify-only)")
    p.add_argument("--keyring", type=Path, default=None, help="Optional alternate path to keyring.json (split-knowledge restore)")
    p.add_argument("--subject", default=None, help="Restore only a single subject or entry shard")
    p.add_argument("--allow-erased", action="store_true", help="Allow restoring surviving shards when some subjects were R12a crypto-erased")
    p.add_argument("--overwrite", action="store_true", help="Clear existing contents of --target before restoring")
    p.add_argument("--verify-only", action="store_true", help="Authenticate and decrypt in memory without writing to disk")
    p.add_argument(
        "--passphrase-env",
        default="SDT_VAULT_PASSPHRASE",
        help="Environment variable containing the backup passphrase (default: SDT_VAULT_PASSPHRASE)",
    )
    p.add_argument("--passphrase-file", type=Path, default=None, help="Optional file containing the backup passphrase")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        pw = resolve_passphrase(
            passphrase_env=args.passphrase_env,
            passphrase_file=args.passphrase_file,
            confirm=False,
        )
        if args.verify_only:
            report = verify_backup(
                args.backup_dir,
                pw,
                keyring_path=args.keyring,
                allow_erased=args.allow_erased,
                subject=args.subject,
            )
        else:
            if args.target is None:
                raise VaultBackupError("--target is required unless --verify-only is specified")
            report = restore_backup(
                args.backup_dir,
                args.target,
                pw,
                keyring_path=args.keyring,
                allow_erased=args.allow_erased,
                subject=args.subject,
                overwrite=args.overwrite,
            )
    except VaultBackupError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1

    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
