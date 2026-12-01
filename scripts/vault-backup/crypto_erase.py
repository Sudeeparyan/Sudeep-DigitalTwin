#!/usr/bin/env python3
"""R12a crypto-erase and backup key rotation procedure (SDT-OPS-004).

Implements AGENTS.md R12a ("key destroyed, ciphertext removed, backups rotated —
never applies to code or public assets"):
  - Full-vault crypto-erase: destroys `keyring.json`, shreds `backup.sdtvault` and
    every `shards/*.sdtshard`, scrubs manifest metadata, and writes a tamper-evident
    erasure audit receipt.
  - Per-subject / per-entry crypto-erase: removes only the target shard's wrapped DEK
    from `keyring.json`, shreds its ciphertext shard, scrubs target filenames/subject
    identifiers from `manifest.json` (preserving only hashes for erased-query detection),
    optionally rotates keys & re-encrypts surviving shards, and writes an audit receipt.
  - Hard safety guard (`assert_safe_erase_target`): blocks any operation targeting
    tracked repository code or public assets.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from crypto_format import (  # noqa: E402
    CORE_SHARD_ID,
    DEK_BYTES,
    FORMAT_VERSION,
    KEYRING_FORMAT_VERSION,
    RECEIPT_FORMAT_VERSION,
    CryptoErasedError,
    IntegrityError,
    KdfParams,
    SafetyGuardError,
    VaultBackupError,
    assert_safe_erase_target,
    atomic_write_bytes,
    atomic_write_json,
    canonical_json_bytes,
    compute_tree_digest,
    decrypt_shard_container,
    derive_kek,
    encrypt_shard_container,
    generate_id,
    normalize_rel_path,
    resolve_passphrase,
    secure_shred,
    sha256_bytes,
    sha256_file,
    unwrap_dek,
    utc_now_iso,
    wrap_dek,
    zeroize,
)


def _load_manifest(backup_dir: Path) -> dict[str, Any]:
    path = backup_dir / "manifest.json"
    if not path.is_file():
        raise IntegrityError("manifest.json not found in backup directory")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise IntegrityError("manifest.json is not valid JSON") from exc
    if not isinstance(data, dict) or data.get("format") != FORMAT_VERSION:
        raise IntegrityError("manifest.json has unsupported format")
    return data


def _load_keyring(backup_dir: Path, manifest: Mapping[str, Any]) -> tuple[Path, dict[str, Any]]:
    kr_rel = normalize_rel_path(str(manifest.get("keyring_file", "keyring.json")))
    kr_path = (backup_dir / Path(*kr_rel.split("/"))).resolve()
    if not kr_path.is_file():
        raise CryptoErasedError("keyring.json is already absent")
    try:
        data = json.loads(kr_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise IntegrityError("keyring.json is not valid JSON") from exc
    if not isinstance(data, dict) or data.get("format") != KEYRING_FORMAT_VERSION:
        raise IntegrityError("keyring.json has unsupported format")
    return kr_path, data


def _write_receipt(receipt_dir: Path, payload: dict[str, Any]) -> tuple[Path, dict[str, Any]]:
    receipt_dir.mkdir(parents=True, exist_ok=True)
    body = dict(payload)
    body.pop("receipt_sha256", None)
    receipt_sha = sha256_bytes(canonical_json_bytes(body))
    body["receipt_sha256"] = receipt_sha
    receipt_path = receipt_dir / f"erasure-receipt-{body['erasure_id']}.json"
    atomic_write_json(receipt_path, body)
    return receipt_path, body


def _shred_live_files(live_vault_dir: Path, rel_paths: Sequence[str], *, repo_root: Path | None) -> int:
    live_root = live_vault_dir.resolve()
    assert_safe_erase_target(live_root, repo_root=repo_root)
    if not live_root.is_dir():
        return 0
    shredded = 0
    touched_parents: list[Path] = []
    for rel in rel_paths:
        clean = normalize_rel_path(rel)
        target = (live_root / Path(*clean.split("/"))).resolve()
        if live_root not in target.parents:
            raise SafetyGuardError("refusing to shred file outside live vault directory")
        assert_safe_erase_target(target, repo_root=repo_root)
        if target.is_file():
            secure_shred(target)
            shredded += 1
            touched_parents.append(target.parent)
    # Remove only empty ancestor directories of the shredded files (never unrelated folders or live_root).
    for parent in sorted(set(touched_parents), key=lambda p: len(p.parts), reverse=True):
        cur = parent
        while cur != live_root and live_root in cur.parents:
            try:
                cur.rmdir()
            except OSError:
                break
            cur = cur.parent
    return shredded


def rotate_backup_keys(
    backup_dir: Path,
    current_passphrase: str,
    new_passphrase: str | None = None,
    *,
    reencrypt_shards: bool = True,
    kdf: str | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Rotate KEK salt (and optionally DEKs + ciphertext) for all surviving shards in `backup_dir`."""
    bdir = backup_dir.resolve()
    assert_safe_erase_target(bdir, repo_root=repo_root)

    manifest = _load_manifest(bdir)
    if manifest.get("status") == "erased":
        raise CryptoErasedError("cannot rotate keys on a fully erased backup")

    backup_id = str(manifest["backup_id"])
    old_kdf = KdfParams.from_dict(manifest["kdf"])
    kr_path, keyring = _load_keyring(bdir, manifest)
    old_keys_map = keyring.get("keys")
    if not isinstance(old_keys_map, dict):
        raise IntegrityError("keyring.json is missing 'keys' map")

    new_kdf = KdfParams.create(algorithm=kdf or old_kdf.algorithm)
    old_kek_buf = bytearray(derive_kek(current_passphrase, old_kdf))
    new_kek_buf = bytearray(derive_kek(new_passphrase or current_passphrase, new_kdf))

    rotated_key_ids: list[dict[str, str]] = []
    new_keys_map: dict[str, dict[str, str]] = {}
    core_shard_meta: dict[str, Any] | None = None

    try:
        old_kek = bytes(old_kek_buf)
        new_kek = bytes(new_kek_buf)

        for shard in manifest.get("shards", []):
            if shard.get("erased"):
                continue

            shard_id = str(shard["shard_id"])
            old_key_id = str(shard["key_id"])
            key_entry = old_keys_map.get(old_key_id)
            if key_entry is None:
                raise CryptoErasedError(f"missing DEK {old_key_id!r} for surviving shard {shard_id!r}")

            old_dek_buf = bytearray(
                unwrap_dek(old_kek, key_entry, backup_id=backup_id, kdf_params=old_kdf)
            )
            try:
                old_dek = bytes(old_dek_buf)
                if reencrypt_shards:
                    rel_file = normalize_rel_path(str(shard["file"]))
                    shard_path = (bdir / Path(*rel_file.split("/"))).resolve()
                    if bdir not in shard_path.parents or not shard_path.is_file():
                        raise IntegrityError(f"surviving ciphertext shard missing: {rel_file}")
                    tar_bytes = decrypt_shard_container(
                        old_dek,
                        shard_path.read_bytes(),
                        expected_backup_id=backup_id,
                        expected_shard_id=shard_id,
                        expected_key_id=old_key_id,
                        expected_nonce_b64=str(shard["nonce_b64"]),
                        is_core=(shard_id == CORE_SHARD_ID),
                    )
                    new_key_id = generate_id("dek", 8)
                    new_dek_buf = bytearray(os.urandom(DEK_BYTES))
                    try:
                        new_dek = bytes(new_dek_buf)
                        container_bytes, new_nonce_b64 = encrypt_shard_container(
                            new_dek,
                            tar_bytes,
                            backup_id=backup_id,
                            shard_id=shard_id,
                            key_id=new_key_id,
                            is_core=(shard_id == CORE_SHARD_ID),
                        )
                        wrapped = wrap_dek(
                            new_kek,
                            new_dek,
                            backup_id=backup_id,
                            shard_id=shard_id,
                            key_id=new_key_id,
                            kdf_params=new_kdf,
                        )
                    finally:
                        zeroize(new_dek_buf)

                    secure_shred(shard_path)
                    atomic_write_bytes(shard_path, container_bytes)
                    shard["key_id"] = new_key_id
                    shard["nonce_b64"] = new_nonce_b64
                    shard["ciphertext_sha256"] = sha256_bytes(container_bytes)
                    shard["ciphertext_bytes"] = len(container_bytes)
                    new_keys_map[new_key_id] = wrapped
                    rotated_key_ids.append({"old_key_id": old_key_id, "new_key_id": new_key_id})
                else:
                    wrapped = wrap_dek(
                        new_kek,
                        old_dek,
                        backup_id=backup_id,
                        shard_id=shard_id,
                        key_id=old_key_id,
                        kdf_params=new_kdf,
                    )
                    new_keys_map[old_key_id] = wrapped
                    rotated_key_ids.append({"old_key_id": old_key_id, "new_key_id": old_key_id})
            finally:
                zeroize(old_dek_buf)

            if shard_id == CORE_SHARD_ID:
                core_shard_meta = shard
    finally:
        zeroize(old_kek_buf)
        zeroize(new_kek_buf)

    rotated_at = utc_now_iso()
    secure_shred(kr_path)
    new_keyring = {
        "format": KEYRING_FORMAT_VERSION,
        "backup_id": backup_id,
        "updated_at": rotated_at,
        "kdf": new_kdf.to_dict(),
        "keys": new_keys_map,
    }
    atomic_write_json(kr_path, new_keyring)

    manifest["kdf"] = new_kdf.to_dict()
    manifest["salt_b64"] = new_kdf.salt_b64
    manifest["keyring_sha256"] = sha256_file(kr_path)
    manifest["rotated_at"] = rotated_at
    if core_shard_meta is not None:
        manifest["key_id"] = core_shard_meta["key_id"]
        manifest["nonce_b64"] = core_shard_meta["nonce_b64"]
        manifest["ciphertext_sha256"] = core_shard_meta["ciphertext_sha256"]
    atomic_write_json(bdir / "manifest.json", manifest)

    return {
        "ok": True,
        "backup_id": backup_id,
        "rotated_at": rotated_at,
        "reencrypted_shards": reencrypt_shards,
        "rotated_shards": len(rotated_key_ids),
        "key_transitions": rotated_key_ids,
    }


def _find_target_shards(
    manifest: Mapping[str, Any],
    *,
    subject: str | None,
    entry_path: str | None,
) -> list[dict[str, Any]]:
    shards = manifest.get("shards", [])
    if subject is not None:
        norm = subject.strip().replace("\\", "/").strip("/")
        matched = [
            s
            for s in shards
            if not s.get("erased")
            and (
                norm in {str(s.get("shard_id", "")), str(s.get("subject") or "")}
                or str(s.get("shard_id", "")) in {f"subject:{norm}", f"entry:{norm}"}
            )
        ]
        return matched
    if entry_path is not None:
        norm_entry = normalize_rel_path(entry_path)
        entry_shards = {
            f["shard_id"]
            for f in manifest.get("files", [])
            if f.get("path") == norm_entry
        }
        matched = [
            s
            for s in shards
            if not s.get("erased")
            and (
                s.get("shard_id") in entry_shards
                or s.get("shard_id") == f"entry:{norm_entry}"
                or s.get("subject") == norm_entry
            )
        ]
        return matched
    raise VaultBackupError("either subject or entry_path must be specified")


def crypto_erase_subject(
    backup_dir: Path,
    *,
    subject: str | None = None,
    entry_path: str | None = None,
    reason: str,
    live_vault_dir: Path | None = None,
    receipt_dir: Path | None = None,
    rotate: bool = False,
    current_passphrase: str | None = None,
    new_passphrase: str | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """R12a targeted crypto-erase of a subject or single entry shard."""
    if not reason or not reason.strip():
        raise VaultBackupError("R12a crypto-erase requires a non-empty audit reason")

    bdir = backup_dir.resolve()
    assert_safe_erase_target(bdir, repo_root=repo_root)
    if live_vault_dir is not None:
        assert_safe_erase_target(live_vault_dir, repo_root=repo_root)
    out_receipt_dir = (receipt_dir or (bdir / "erasure-receipts")).resolve()
    assert_safe_erase_target(out_receipt_dir, repo_root=repo_root)

    manifest = _load_manifest(bdir)
    if manifest.get("status") == "erased":
        raise CryptoErasedError("backup is already fully crypto-erased")

    targets = _find_target_shards(manifest, subject=subject, entry_path=entry_path)
    if not targets:
        query = subject if subject is not None else entry_path
        raise VaultBackupError(f"no active shard matched {query!r} for crypto-erase")

    for shard in targets:
        if shard.get("shard_id") == CORE_SHARD_ID:
            raise VaultBackupError(
                "target entry lives inside the shared 'vault-core' shard; re-back up with "
                "--subject-prefix or --per-entry for selective erasure, or run full-vault crypto-erase (--all)"
            )

    kr_path, keyring = _load_keyring(bdir, manifest)
    keys_map = keyring.get("keys")
    if not isinstance(keys_map, dict):
        raise IntegrityError("keyring.json is missing 'keys' map")

    erasure_id = generate_id("erase", 8)
    erased_at = utc_now_iso()
    destroyed_key_ids: list[str] = []
    removed_shards: list[dict[str, Any]] = []
    target_shard_ids = {str(s["shard_id"]) for s in targets}

    erased_file_paths = [
        str(f["path"]) for f in manifest.get("files", []) if f.get("shard_id") in target_shard_ids
    ]

    for shard in targets:
        key_id = str(shard["key_id"])
        if key_id in keys_map:
            del keys_map[key_id]
            destroyed_key_ids.append(key_id)

        rel_file = normalize_rel_path(str(shard["file"]))
        shard_path = (bdir / Path(*rel_file.split("/"))).resolve()
        if bdir not in shard_path.parents:
            raise SafetyGuardError(f"shard path escapes backup directory: {rel_file}")
        bytes_shredded = secure_shred(shard_path) if shard_path.is_file() else 0
        removed_shards.append({
            "file": rel_file,
            "pre_erasure_ciphertext_sha256": shard.get("ciphertext_sha256"),
            "bytes_shredded": bytes_shredded,
        })

        # Scrub subject identity from manifest, keeping only SHA-256 hashes for erased-query detection.
        hash_tokens: set[str] = set()
        for token in (shard.get("shard_id"), shard.get("subject")):
            if token:
                hash_tokens.add(sha256_bytes(str(token).encode("utf-8")))
        for fpath in erased_file_paths:
            hash_tokens.add(sha256_bytes(fpath.encode("utf-8")))
            hash_tokens.add(sha256_bytes(f"entry:{fpath}".encode("utf-8")))

        opaque_id = f"erased:{sha256_bytes(str(shard['shard_id']).encode('utf-8'))[:16]}"
        shard["shard_id"] = opaque_id
        shard["subject"] = None
        shard["erased"] = True
        shard["erased_at"] = erased_at
        shard["erasure_id"] = erasure_id
        shard["erased_subject_hashes"] = sorted(hash_tokens)
        shard["nonce_b64"] = None
        shard["ciphertext_sha256"] = None
        shard["ciphertext_bytes"] = 0
        shard["tar_sha256"] = None
        shard["plaintext_bytes"] = 0
        shard["file_count"] = 0
        shard["empty_dirs"] = []

    # Shred old keyring.json on disk before atomically writing the pruned keyring.
    secure_shred(kr_path)
    keyring["updated_at"] = erased_at
    keyring["keys"] = keys_map
    atomic_write_json(kr_path, keyring)

    live_shredded = 0
    if live_vault_dir is not None and erased_file_paths:
        live_shredded = _shred_live_files(live_vault_dir, erased_file_paths, repo_root=repo_root)

    # Scrub erased files from manifest["files"] and update active counts.
    surviving_files = [
        f for f in manifest.get("files", []) if f.get("shard_id") not in target_shard_ids
    ]
    surviving_empty_dirs = sorted(
        d for s in manifest.get("shards", []) if not s.get("erased") for d in s.get("empty_dirs", [])
    )
    manifest["files"] = surviving_files
    manifest["empty_dirs"] = surviving_empty_dirs
    manifest["file_count"] = len(surviving_files)
    manifest["total_plaintext_bytes"] = sum(int(f["size"]) for f in surviving_files)
    manifest["active_plaintext_tree_sha256"] = compute_tree_digest(surviving_files, surviving_empty_dirs)
    manifest["keyring_sha256"] = sha256_file(kr_path)
    manifest["status"] = "partially_erased"
    manifest.setdefault("erasure_history", []).append({
        "erasure_id": erasure_id,
        "erased_at": erased_at,
        "scope": "entry" if entry_path is not None else "subject",
        "destroyed_key_ids": destroyed_key_ids,
        "removed_shard_count": len(removed_shards),
    })
    atomic_write_json(bdir / "manifest.json", manifest)

    rotation_report: dict[str, Any] | None = None
    if rotate:
        if not current_passphrase:
            raise VaultBackupError("--rotate requires the current passphrase")
        rotation_report = rotate_backup_keys(
            bdir,
            current_passphrase,
            new_passphrase,
            reencrypt_shards=True,
            repo_root=repo_root,
        )

    receipt_payload: dict[str, Any] = {
        "format": RECEIPT_FORMAT_VERSION,
        "erasure_id": erasure_id,
        "erased_at": erased_at,
        "rule": "AGENTS.md R12a",
        "scope": "entry" if entry_path is not None else "subject",
        "backup_id": manifest["backup_id"],
        "reason": reason.strip(),
        "destroyed_key_ids": destroyed_key_ids,
        "removed_ciphertext_shards": removed_shards,
        "erased_file_count": len(erased_file_paths),
        "live_files_shredded_count": live_shredded,
        "rotated": bool(rotate),
    }
    if rotation_report is not None:
        receipt_payload["rotation_rotated_shards"] = rotation_report["rotated_shards"]

    receipt_path, receipt = _write_receipt(out_receipt_dir, receipt_payload)
    return {
        "ok": True,
        "erasure_id": erasure_id,
        "scope": receipt["scope"],
        "backup_id": manifest["backup_id"],
        "destroyed_key_ids": destroyed_key_ids,
        "removed_ciphertext_shards": len(removed_shards),
        "live_files_shredded_count": live_shredded,
        "rotated": bool(rotate),
        "receipt_file": receipt_path.name,
        "receipt_sha256": receipt["receipt_sha256"],
    }


def crypto_erase_vault(
    backup_dir: Path,
    *,
    reason: str,
    live_vault_dir: Path | None = None,
    receipt_dir: Path | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """R12a full-vault crypto-erase: destroys all key material and shreds all ciphertext."""
    if not reason or not reason.strip():
        raise VaultBackupError("R12a crypto-erase requires a non-empty audit reason")

    bdir = backup_dir.resolve()
    assert_safe_erase_target(bdir, repo_root=repo_root)
    if live_vault_dir is not None:
        assert_safe_erase_target(live_vault_dir, repo_root=repo_root)
    out_receipt_dir = (receipt_dir or (bdir / "erasure-receipts")).resolve()
    assert_safe_erase_target(out_receipt_dir, repo_root=repo_root)

    manifest = _load_manifest(bdir)
    erasure_id = generate_id("erase", 8)
    erased_at = utc_now_iso()

    destroyed_key_ids: list[str] = []
    kr_rel = normalize_rel_path(str(manifest.get("keyring_file", "keyring.json")))
    kr_path = (bdir / Path(*kr_rel.split("/"))).resolve()
    if kr_path.is_file():
        try:
            kr_data = json.loads(kr_path.read_text(encoding="utf-8"))
            if isinstance(kr_data, dict) and isinstance(kr_data.get("keys"), dict):
                destroyed_key_ids = sorted(str(k) for k in kr_data["keys"].keys())
        except Exception:
            pass
        secure_shred(kr_path)

    removed_shards: list[dict[str, Any]] = []
    for shard in manifest.get("shards", []):
        if shard.get("erased"):
            continue
        key_id = str(shard.get("key_id", ""))
        if key_id and key_id not in destroyed_key_ids:
            destroyed_key_ids.append(key_id)
        rel_file = normalize_rel_path(str(shard["file"]))
        shard_path = (bdir / Path(*rel_file.split("/"))).resolve()
        if bdir not in shard_path.parents:
            raise SafetyGuardError(f"shard path escapes backup directory: {rel_file}")
        bytes_shredded = secure_shred(shard_path) if shard_path.is_file() else 0
        removed_shards.append({
            "file": rel_file,
            "pre_erasure_ciphertext_sha256": shard.get("ciphertext_sha256"),
            "bytes_shredded": bytes_shredded,
        })
        shard["shard_id"] = f"erased:{sha256_bytes(str(shard['shard_id']).encode('utf-8'))[:16]}"
        shard["subject"] = None
        shard["erased"] = True
        shard["erased_at"] = erased_at
        shard["erasure_id"] = erasure_id
        shard["nonce_b64"] = None
        shard["ciphertext_sha256"] = None
        shard["ciphertext_bytes"] = 0
        shard["tar_sha256"] = None
        shard["plaintext_bytes"] = 0
        shard["file_count"] = 0
        shard["empty_dirs"] = []

    # Also shred any stray *.sdtshard or backup.sdtvault files in bdir.
    core_file = bdir / "backup.sdtvault"
    if core_file.is_file():
        secure_shred(core_file)
    shards_dir = bdir / "shards"
    if shards_dir.is_dir():
        for leftover in sorted(shards_dir.glob("*.sdtshard")):
            secure_shred(leftover)
        try:
            shards_dir.rmdir()
        except OSError:
            pass

    erased_file_count = len(manifest.get("files", []))
    live_shredded = 0
    if live_vault_dir is not None:
        live_root = live_vault_dir.resolve()
        if live_root.is_dir():
            live_rels: list[str] = []
            for dirpath, _, filenames in os.walk(live_root, followlinks=False):
                for fname in filenames:
                    fp = Path(dirpath) / fname
                    if fp.is_file() and not fp.is_symlink():
                        live_rels.append(fp.relative_to(live_root).as_posix())
            live_shredded = _shred_live_files(live_root, live_rels, repo_root=repo_root)

    manifest["status"] = "erased"
    manifest["erased_at"] = erased_at
    manifest["salt_b64"] = None
    manifest["kdf"] = None
    manifest["key_id"] = None
    manifest["nonce_b64"] = None
    manifest["ciphertext_sha256"] = None
    manifest["keyring_sha256"] = None
    manifest["files"] = []
    manifest["empty_dirs"] = []
    manifest["file_count"] = 0
    manifest["total_plaintext_bytes"] = 0
    manifest.setdefault("erasure_history", []).append({
        "erasure_id": erasure_id,
        "erased_at": erased_at,
        "scope": "vault",
        "destroyed_key_ids": sorted(destroyed_key_ids),
        "removed_shard_count": len(removed_shards),
    })
    atomic_write_json(bdir / "manifest.json", manifest)

    receipt_payload: dict[str, Any] = {
        "format": RECEIPT_FORMAT_VERSION,
        "erasure_id": erasure_id,
        "erased_at": erased_at,
        "rule": "AGENTS.md R12a",
        "scope": "vault",
        "backup_id": manifest["backup_id"],
        "reason": reason.strip(),
        "destroyed_key_ids": sorted(destroyed_key_ids),
        "removed_ciphertext_shards": removed_shards,
        "erased_file_count": erased_file_count,
        "live_files_shredded_count": live_shredded,
        "rotated": False,
    }
    receipt_path, receipt = _write_receipt(out_receipt_dir, receipt_payload)

    return {
        "ok": True,
        "erasure_id": erasure_id,
        "scope": "vault",
        "backup_id": manifest["backup_id"],
        "destroyed_key_ids": sorted(destroyed_key_ids),
        "removed_ciphertext_shards": len(removed_shards),
        "live_files_shredded_count": live_shredded,
        "receipt_file": receipt_path.name,
        "receipt_sha256": receipt["receipt_sha256"],
    }


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Execute AGENTS.md R12a crypto-erase or key rotation on a vault backup (SDT-OPS-004)."
    )
    p.add_argument("--backup-dir", required=True, type=Path, help="Vault backup directory")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--all", action="store_true", help="Crypto-erase the entire vault backup")
    mode.add_argument("--subject", default=None, help="Crypto-erase a specific subject shard")
    mode.add_argument("--entry", default=None, help="Crypto-erase a specific per-entry file shard")
    mode.add_argument("--rotate-only", action="store_true", help="Rotate KEK/DEKs on surviving shards without erasing")
    p.add_argument("--reason", default="", help="Audit reason recorded in the erasure receipt (required for erase)")
    p.add_argument("--live-vault", type=Path, default=None, help="Optional live vault directory to also shred erased files from")
    p.add_argument("--receipt-dir", type=Path, default=None, help="Optional directory to write erasure audit receipts")
    p.add_argument("--rotate", action="store_true", help="Rotate KEK and re-encrypt surviving shards after subject/entry erasure")
    p.add_argument("--passphrase-env", default="SDT_VAULT_PASSPHRASE", help="Env var for current passphrase (for --rotate / --rotate-only)")
    p.add_argument("--new-passphrase-env", default=None, help="Optional env var for new passphrase during rotation")
    p.add_argument("--passphrase-file", type=Path, default=None, help="Optional file containing current passphrase")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        if args.rotate_only:
            cur_pw = resolve_passphrase(
                passphrase_env=args.passphrase_env,
                passphrase_file=args.passphrase_file,
                confirm=False,
            )
            new_pw = os.environ.get(args.new_passphrase_env) if args.new_passphrase_env else None
            report = rotate_backup_keys(args.backup_dir, cur_pw, new_pw, reencrypt_shards=True)
        elif args.all:
            report = crypto_erase_vault(
                args.backup_dir,
                reason=args.reason,
                live_vault_dir=args.live_vault,
                receipt_dir=args.receipt_dir,
            )
        else:
            cur_pw = None
            new_pw = None
            if args.rotate:
                cur_pw = resolve_passphrase(
                    passphrase_env=args.passphrase_env,
                    passphrase_file=args.passphrase_file,
                    confirm=False,
                )
                new_pw = os.environ.get(args.new_passphrase_env) if args.new_passphrase_env else None
            report = crypto_erase_subject(
                args.backup_dir,
                subject=args.subject,
                entry_path=args.entry,
                reason=args.reason,
                live_vault_dir=args.live_vault,
                receipt_dir=args.receipt_dir,
                rotate=args.rotate,
                current_passphrase=cur_pw,
                new_passphrase=new_pw,
            )
    except VaultBackupError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1

    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
