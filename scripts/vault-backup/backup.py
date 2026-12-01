#!/usr/bin/env python3
"""Create an AES-256-GCM envelope-encrypted vault backup (SDT-OPS-004).

Packs a source vault directory into deterministic tar bytes, derives a 256-bit KEK via
Scrypt (default) or PBKDF2-HMAC-SHA256, generates a fresh random 256-bit DEK per shard
(core vault plus optional per-subject or per-entry shards for R12a crypto-erase), wraps
DEKs in `keyring.json`, and writes `backup.sdtvault`, optional `shards/*.sdtshard`, and
`manifest.json` (SHA-256 of ciphertext & plaintext tree, salt, nonce, key_id — never
storing any raw key, KEK, or passphrase).
"""
from __future__ import annotations

import argparse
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
    IntegrityError,
    KdfParams,
    VaultBackupError,
    atomic_write_bytes,
    atomic_write_json,
    compute_tree_digest,
    derive_kek,
    encrypt_shard_container,
    generate_id,
    normalize_rel_path,
    pack_deterministic_tar,
    resolve_passphrase,
    scan_directory_tree,
    sha256_bytes,
    sha256_file,
    utc_now_iso,
    wrap_dek,
    zeroize,
)


def _normalize_prefix(prefix: str) -> str:
    return normalize_rel_path(prefix)


def _assign_shard(
    rel_path: str,
    *,
    subject_prefixes: Sequence[str],
    per_entry: bool,
) -> tuple[str, str | None]:
    """Return `(shard_id, subject_label)` for a vault-relative file path."""
    if per_entry:
        return f"entry:{rel_path}", rel_path
    for prefix in subject_prefixes:
        if rel_path == prefix:
            return f"subject:{rel_path}", rel_path
        if rel_path.startswith(prefix + "/"):
            remainder = rel_path[len(prefix) + 1 :]
            subject_token = remainder.split("/", 1)[0]
            subject = f"{prefix}/{subject_token}"
            return f"subject:{subject}", subject
    return CORE_SHARD_ID, None


def _shard_filename(shard_id: str) -> str:
    if shard_id == CORE_SHARD_ID:
        return "backup.sdtvault"
    digest = sha256_bytes(shard_id.encode("utf-8"))[:16]
    return f"shards/shard-{digest}.sdtshard"


def sync_backup_to_remote(
    backup_dir: Path,
    remote_dir: Path,
    *,
    include_keyring: bool = True,
) -> dict[str, Any]:
    """Mirror encrypted backup artifacts to an owner-chosen private remote directory and verify SHA-256."""
    src = backup_dir.resolve()
    dst = remote_dir.resolve()
    dst.mkdir(parents=True, exist_ok=True)

    manifest_path = src / "manifest.json"
    if not manifest_path.is_file():
        raise IntegrityError("cannot sync to remote: manifest.json is missing")

    files_to_copy: list[str] = ["manifest.json", "backup.sdtvault"]
    if include_keyring and (src / "keyring.json").is_file():
        files_to_copy.append("keyring.json")

    shards_dir = src / "shards"
    if shards_dir.is_dir():
        for shard_file in sorted(shards_dir.glob("*.sdtshard")):
            files_to_copy.append(f"shards/{shard_file.name}")

    copied: list[dict[str, Any]] = []
    for rel in files_to_copy:
        src_file = src / Path(*rel.split("/"))
        if not src_file.is_file():
            raise IntegrityError(f"expected backup artifact missing before remote sync: {rel}")
        data = src_file.read_bytes()
        expected_sha = sha256_bytes(data)
        dst_file = dst / Path(*rel.split("/"))
        atomic_write_bytes(dst_file, data)
        actual_sha = sha256_file(dst_file)
        if actual_sha != expected_sha:
            raise IntegrityError(f"remote verification mismatch for {rel}")
        copied.append({"file": rel, "bytes": len(data), "sha256": actual_sha})

    return {
        "include_keyring": include_keyring,
        "files_synced": len(copied),
        "artifacts": copied,
    }


def create_backup(
    source_dir: Path,
    output_dir: Path,
    passphrase: str,
    *,
    kdf: str = "scrypt",
    kdf_options: Mapping[str, int] | None = None,
    subject_prefixes: Sequence[str] = (),
    per_entry: bool = False,
    backup_id: str | None = None,
    remote_dir: Path | None = None,
    remote_include_keyring: bool = True,
) -> dict[str, Any]:
    """Encrypt `source_dir` into `output_dir` and return the written manifest dictionary."""
    src_root = source_dir.resolve()
    out_root = output_dir.resolve()
    if not src_root.is_dir():
        raise VaultBackupError(f"source vault directory does not exist: {src_root.name}")
    if out_root == src_root or src_root in out_root.parents:
        raise VaultBackupError("output directory must not be inside the source vault directory")

    out_root.mkdir(parents=True, exist_ok=True)
    norm_prefixes = sorted({_normalize_prefix(p) for p in subject_prefixes if p.strip()})

    file_records, empty_dirs = scan_directory_tree(src_root)

    # Group files into deterministic shards.
    shard_files: dict[str, list[tuple[str, bytes]]] = {CORE_SHARD_ID: []}
    shard_subjects: dict[str, str | None] = {CORE_SHARD_ID: None}
    shard_empty_dirs: dict[str, list[str]] = {CORE_SHARD_ID: []}
    manifest_files: list[dict[str, Any]] = []

    for rec in file_records:
        rel = rec["path"]
        shard_id, subject = _assign_shard(rel, subject_prefixes=norm_prefixes, per_entry=per_entry)
        shard_files.setdefault(shard_id, [])
        shard_subjects[shard_id] = subject
        shard_empty_dirs.setdefault(shard_id, [])
        raw_bytes = (src_root / Path(*rel.split("/"))).read_bytes()
        shard_files[shard_id].append((rel, raw_bytes))
        manifest_files.append({
            "path": rel,
            "size": rec["size"],
            "sha256": rec["sha256"],
            "shard_id": shard_id,
        })

    for rel_dir in empty_dirs:
        if not per_entry and norm_prefixes:
            shard_id, subject = _assign_shard(rel_dir, subject_prefixes=norm_prefixes, per_entry=False)
            shard_files.setdefault(shard_id, [])
            shard_subjects.setdefault(shard_id, subject)
            shard_empty_dirs.setdefault(shard_id, [])
            shard_empty_dirs[shard_id].append(rel_dir)
        else:
            shard_empty_dirs[CORE_SHARD_ID].append(rel_dir)

    manifest_files.sort(key=lambda item: item["path"])
    plaintext_tree_sha256 = compute_tree_digest(manifest_files, empty_dirs)

    opts = dict(kdf_options or {})
    kdf_params = KdfParams.create(
        algorithm=kdf,
        n=opts.get("n"),
        r=opts.get("r"),
        p=opts.get("p"),
        iterations=opts.get("iterations"),
    )

    bid = backup_id or generate_id("bkp", 8)
    created_at = utc_now_iso()

    kek_buf = bytearray(derive_kek(passphrase, kdf_params))
    try:
        kek = bytes(kek_buf)
        wrapped_entries: dict[str, dict[str, str]] = {}
        shard_manifests: list[dict[str, Any]] = []

        ordered_shard_ids = [CORE_SHARD_ID] + sorted(
            sid for sid in shard_files if sid != CORE_SHARD_ID
        )

        core_meta: dict[str, Any] | None = None
        for shard_id in ordered_shard_ids:
            is_core = shard_id == CORE_SHARD_ID
            entries = shard_files[shard_id]
            s_empty_dirs = sorted(shard_empty_dirs.get(shard_id, []))
            tar_bytes = pack_deterministic_tar(entries, s_empty_dirs)
            tar_sha256 = sha256_bytes(tar_bytes)
            plaintext_bytes = sum(len(data) for _, data in entries)

            key_id = generate_id("dek", 8)
            dek_buf = bytearray(os.urandom(DEK_BYTES))
            try:
                dek = bytes(dek_buf)
                wrapped = wrap_dek(
                    kek,
                    dek,
                    backup_id=bid,
                    shard_id=shard_id,
                    key_id=key_id,
                    kdf_params=kdf_params,
                )
                container_bytes, nonce_b64 = encrypt_shard_container(
                    dek,
                    tar_bytes,
                    backup_id=bid,
                    shard_id=shard_id,
                    key_id=key_id,
                    is_core=is_core,
                )
            finally:
                zeroize(dek_buf)

            rel_file = _shard_filename(shard_id)
            out_file = out_root / Path(*rel_file.split("/"))
            atomic_write_bytes(out_file, container_bytes)
            ct_sha256 = sha256_bytes(container_bytes)

            wrapped_entries[key_id] = wrapped
            shard_info = {
                "shard_id": shard_id,
                "subject": shard_subjects.get(shard_id),
                "key_id": key_id,
                "file": rel_file,
                "nonce_b64": nonce_b64,
                "ciphertext_sha256": ct_sha256,
                "ciphertext_bytes": len(container_bytes),
                "tar_sha256": tar_sha256,
                "plaintext_bytes": plaintext_bytes,
                "file_count": len(entries),
                "empty_dirs": s_empty_dirs,
                "erased": False,
            }
            shard_manifests.append(shard_info)
            if is_core:
                core_meta = shard_info
    finally:
        zeroize(kek_buf)

    assert core_meta is not None
    keyring_doc = {
        "format": KEYRING_FORMAT_VERSION,
        "backup_id": bid,
        "updated_at": created_at,
        "kdf": kdf_params.to_dict(),
        "keys": wrapped_entries,
    }
    keyring_path = out_root / "keyring.json"
    atomic_write_json(keyring_path, keyring_doc)
    keyring_sha256 = sha256_file(keyring_path)

    manifest: dict[str, Any] = {
        "format": FORMAT_VERSION,
        "backup_id": bid,
        "created_at": created_at,
        "status": "active",
        "kdf": kdf_params.to_dict(),
        "salt_b64": kdf_params.salt_b64,
        "key_id": core_meta["key_id"],
        "nonce_b64": core_meta["nonce_b64"],
        "ciphertext_file": core_meta["file"],
        "ciphertext_sha256": core_meta["ciphertext_sha256"],
        "plaintext_tree_sha256": plaintext_tree_sha256,
        "keyring_file": "keyring.json",
        "keyring_sha256": keyring_sha256,
        "subject_prefixes": norm_prefixes,
        "per_entry": bool(per_entry),
        "file_count": len(manifest_files),
        "total_plaintext_bytes": sum(item["size"] for item in manifest_files),
        "shards": shard_manifests,
        "files": manifest_files,
        "empty_dirs": empty_dirs,
        "erasure_history": [],
    }
    atomic_write_json(out_root / "manifest.json", manifest)

    if remote_dir is not None:
        sync_report = sync_backup_to_remote(
            out_root,
            remote_dir,
            include_keyring=remote_include_keyring,
        )
        manifest["remote_sync"] = sync_report

    return manifest


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Pack and AES-256-GCM envelope-encrypt a vault directory (SDT-OPS-004)."
    )
    p.add_argument("--source", required=True, type=Path, help="Source vault directory to back up")
    p.add_argument("--out", required=True, type=Path, help="Output directory for backup artifacts")
    p.add_argument(
        "--kdf",
        choices=("scrypt", "pbkdf2-sha256"),
        default="scrypt",
        help="Key derivation function for KEK (default: scrypt)",
    )
    p.add_argument(
        "--subject-prefix",
        action="append",
        default=[],
        help="Vault-relative directory prefix whose immediate children get independent DEKs for R12a crypto-erase (repeatable)",
    )
    p.add_argument(
        "--per-entry",
        action="store_true",
        help="Assign an independent 256-bit DEK and ciphertext shard to every file",
    )
    p.add_argument(
        "--remote",
        type=Path,
        default=None,
        help="Optional owner-chosen private remote directory to mirror encrypted artifacts to",
    )
    p.add_argument(
        "--remote-no-keyring",
        action="store_true",
        help="Omit keyring.json when syncing to --remote (split-knowledge backup)",
    )
    p.add_argument(
        "--passphrase-env",
        default="SDT_VAULT_PASSPHRASE",
        help="Environment variable containing the backup passphrase (default: SDT_VAULT_PASSPHRASE)",
    )
    p.add_argument(
        "--passphrase-file",
        type=Path,
        default=None,
        help="Optional file containing the backup passphrase",
    )
    return p


def main(argv: Sequence[str] | None = None) -> int:
    import json

    args = _build_parser().parse_args(argv)
    try:
        pw = resolve_passphrase(
            passphrase_env=args.passphrase_env,
            passphrase_file=args.passphrase_file,
            confirm=True,
        )
        manifest = create_backup(
            args.source,
            args.out,
            pw,
            kdf=args.kdf,
            subject_prefixes=args.subject_prefix,
            per_entry=args.per_entry,
            remote_dir=args.remote,
            remote_include_keyring=not args.remote_no_keyring,
        )
    except VaultBackupError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1

    summary = {
        "ok": True,
        "backup_id": manifest["backup_id"],
        "format": manifest["format"],
        "kdf": manifest["kdf"]["algorithm"],
        "key_id": manifest["key_id"],
        "shard_count": len(manifest["shards"]),
        "file_count": manifest["file_count"],
        "total_plaintext_bytes": manifest["total_plaintext_bytes"],
        "ciphertext_sha256": manifest["ciphertext_sha256"],
        "plaintext_tree_sha256": manifest["plaintext_tree_sha256"],
    }
    if "remote_sync" in manifest:
        summary["remote_files_synced"] = manifest["remote_sync"]["files_synced"]
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
