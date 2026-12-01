"""Unit and integration tests for encrypted vault backup, byte-identical restore, and R12a crypto-erase (SDT-OPS-004)."""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

VAULT_BACKUP_DIR = Path(__file__).resolve().parents[1]
if str(VAULT_BACKUP_DIR) not in sys.path:
    sys.path.insert(0, str(VAULT_BACKUP_DIR))

from backup import create_backup  # noqa: E402
from crypto_erase import (  # noqa: E402
    crypto_erase_subject,
    crypto_erase_vault,
    rotate_backup_keys,
)
from crypto_format import (  # noqa: E402
    FORMAT_VERSION,
    AuthenticationError,
    CryptoErasedError,
    IntegrityError,
    SafetyGuardError,
    VaultBackupError,
    compute_tree_digest,
    find_repo_root,
    pack_deterministic_tar,
    scan_directory_tree,
    sha256_bytes,
    sha256_file,
    unpack_safe_tar,
)
from restore import restore_backup, verify_backup  # noqa: E402

# Fast but floor-compliant KDF options for unit tests (real defaults are also tested).
FAST_SCRYPT = {"n": 2**14, "r": 8, "p": 1}
FAST_PBKDF2 = {"iterations": 200_000}


def _build_scratch_vault(root: Path) -> Path:
    """Populate a realistic scratch vault with UTF-8 notes, binary blobs, CRLF/LF mix, and an empty dir."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "notes").mkdir(parents=True, exist_ok=True)
    (root / "contacts" / "alice").mkdir(parents=True, exist_ok=True)
    (root / "contacts" / "bob").mkdir(parents=True, exist_ok=True)
    (root / "media").mkdir(parents=True, exist_ok=True)
    (root / "empty-shelf").mkdir(parents=True, exist_ok=True)

    (root / "notes" / "architecture.md").write_bytes(
        b"# Architecture Note\n\nEnvelope encryption keeps each shard independent.\n"
    )
    (root / "notes" / "crlf-preserved.txt").write_bytes(
        b"line one\r\nline two\r\nline three with unicode \xe2\x9c\x93\r\n"
    )
    (root / "contacts" / "alice" / "profile.md").write_bytes(
        b"# Subject Alice\n\nConfidential meeting note alpha-77.\n"
    )
    (root / "contacts" / "alice" / "attachment.bin").write_bytes(
        bytes(range(256)) * 4
    )
    (root / "contacts" / "bob" / "profile.md").write_bytes(
        b"# Subject Bob\n\nConfidential meeting note beta-88.\n"
    )
    (root / "media" / "index-snapshot.bin").write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + bytes(reversed(range(256)))
    )
    return root


def _assert_directories_byte_identical(src: Path, dst: Path) -> None:
    src_files, src_empty = scan_directory_tree(src)
    dst_files, dst_empty = scan_directory_tree(dst)
    assert src_files == dst_files
    assert src_empty == dst_empty
    assert compute_tree_digest(src_files, src_empty) == compute_tree_digest(dst_files, dst_empty)
    for rec in src_files:
        rel = Path(*rec["path"].split("/"))
        assert (src / rel).read_bytes() == (dst / rel).read_bytes()


def test_deterministic_tar_packing_is_byte_identical() -> None:
    entries_a = [
        ("z/last.txt", b"omega"),
        ("a/first.md", b"alpha\n"),
        ("m/bin.dat", b"\x00\xff\x10\x20"),
    ]
    entries_b = list(reversed(entries_a))
    tar_1 = pack_deterministic_tar(entries_a, empty_dirs=["empty/b", "empty/a"])
    tar_2 = pack_deterministic_tar(entries_b, empty_dirs=["empty/a", "empty/b"])
    assert tar_1 == tar_2
    assert sha256_bytes(tar_1) == sha256_bytes(tar_2)


def test_roundtrip_byte_identical_restore_scrypt_and_zero_secret_leakage(tmp_path: Path) -> None:
    source = _build_scratch_vault(tmp_path / "source-vault")
    backup_dir = tmp_path / "backup-out"
    restored = tmp_path / "restored-vault"
    passphrase = "correct-horse-battery-staple-99"

    manifest = create_backup(
        source,
        backup_dir,
        passphrase,
        kdf="scrypt",
        kdf_options=FAST_SCRYPT,
    )

    assert manifest["format"] == FORMAT_VERSION
    assert manifest["status"] == "active"
    assert (backup_dir / "backup.sdtvault").is_file()
    assert (backup_dir / "manifest.json").is_file()
    assert (backup_dir / "keyring.json").is_file()

    # Manifest, keyring, and ciphertext must never contain the raw passphrase or plaintext content.
    for artifact in ("manifest.json", "keyring.json", "backup.sdtvault"):
        raw = (backup_dir / artifact).read_bytes()
        assert passphrase.encode("utf-8") not in raw
        assert b"alpha-77" not in raw
        assert b"Envelope encryption keeps each shard independent." not in raw

    verify_report = verify_backup(backup_dir, passphrase)
    assert verify_report["ok"] is True
    assert verify_report["verified_shards"] == 1

    restore_report = restore_backup(backup_dir, restored, passphrase)
    assert restore_report["ok"] is True
    assert restore_report["byte_identical"] is True
    assert restore_report["full_restore"] is True
    assert restore_report["plaintext_tree_sha256"] == manifest["plaintext_tree_sha256"]
    _assert_directories_byte_identical(source, restored)


def test_roundtrip_byte_identical_restore_pbkdf2(tmp_path: Path) -> None:
    source = _build_scratch_vault(tmp_path / "source-vault")
    backup_dir = tmp_path / "backup-pbkdf2"
    restored = tmp_path / "restored-pbkdf2"
    passphrase = "pbkdf2-owner-passphrase-42"

    manifest = create_backup(
        source,
        backup_dir,
        passphrase,
        kdf="pbkdf2-sha256",
        kdf_options=FAST_PBKDF2,
    )
    assert manifest["kdf"]["algorithm"] == "pbkdf2-sha256"

    report = restore_backup(backup_dir, restored, passphrase)
    assert report["byte_identical"] is True
    _assert_directories_byte_identical(source, restored)


def test_wrong_passphrase_rejected_and_target_untouched(tmp_path: Path) -> None:
    source = _build_scratch_vault(tmp_path / "source-vault")
    backup_dir = tmp_path / "backup-out"
    restored = tmp_path / "restored-vault"

    create_backup(source, backup_dir, "true-owner-passphrase", kdf_options=FAST_SCRYPT)

    with pytest.raises(AuthenticationError):
        verify_backup(backup_dir, "wrong-passphrase")

    with pytest.raises(AuthenticationError):
        restore_backup(backup_dir, restored, "wrong-passphrase")

    assert not restored.exists()


def test_tampered_ciphertext_and_forged_manifest_rejected(tmp_path: Path) -> None:
    source = _build_scratch_vault(tmp_path / "source-vault")
    backup_dir = tmp_path / "backup-out"
    passphrase = "tamper-test-passphrase"

    create_backup(source, backup_dir, passphrase, kdf_options=FAST_SCRYPT)
    vault_file = backup_dir / "backup.sdtvault"
    original = bytearray(vault_file.read_bytes())

    # 1) Flip a single bit in ciphertext payload -> caught by SHA-256 preflight (IntegrityError).
    tampered = bytearray(original)
    tampered[-5] ^= 0x01
    vault_file.write_bytes(bytes(tampered))

    with pytest.raises(IntegrityError):
        restore_backup(backup_dir, tmp_path / "restored-1", passphrase)

    # 2) Even if an attacker also forges manifest.json SHA-256 to match the tampered bytes,
    #    AES-256-GCM tag authentication MUST still reject it with AuthenticationError.
    manifest_path = backup_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    forged_sha = sha256_file(vault_file)
    manifest["ciphertext_sha256"] = forged_sha
    manifest["shards"][0]["ciphertext_sha256"] = forged_sha
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    with pytest.raises(AuthenticationError):
        restore_backup(backup_dir, tmp_path / "restored-2", passphrase)

    # 3) Restore original ciphertext and flip 1 bit in wrapped DEK inside keyring.json (with forged keyring SHA).
    vault_file.write_bytes(bytes(original))
    orig_sha = sha256_file(vault_file)
    manifest["ciphertext_sha256"] = orig_sha
    manifest["shards"][0]["ciphertext_sha256"] = orig_sha

    kr_path = backup_dir / "keyring.json"
    kr = json.loads(kr_path.read_text(encoding="utf-8"))
    key_id = manifest["key_id"]
    wrapped = bytearray(kr["keys"][key_id]["wrapped_dek_b64"].encode("ascii"))
    # Flip a valid base64 character in the middle of wrapped_dek_b64.
    idx = 8
    wrapped[idx] = ord("B") if wrapped[idx] == ord("A") else ord("A")
    kr["keys"][key_id]["wrapped_dek_b64"] = wrapped.decode("ascii")
    kr_path.write_text(json.dumps(kr, indent=2), encoding="utf-8")
    manifest["keyring_sha256"] = sha256_file(kr_path)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    with pytest.raises(AuthenticationError):
        restore_backup(backup_dir, tmp_path / "restored-3", passphrase)


def test_standalone_key_rotation_rekeys_shards_and_preserves_bytes(tmp_path: Path) -> None:
    source = _build_scratch_vault(tmp_path / "rot-source")
    backup_dir = tmp_path / "rot-backup"
    restored = tmp_path / "rot-restored"

    before = create_backup(
        source,
        backup_dir,
        "initial-passphrase",
        kdf_options=FAST_SCRYPT,
        subject_prefixes=["contacts"],
    )
    old_ct_sha = before["ciphertext_sha256"]
    old_key_id = before["key_id"]

    rot = rotate_backup_keys(
        backup_dir,
        "initial-passphrase",
        "rotated-passphrase",
        reencrypt_shards=True,
    )
    assert rot["ok"] is True
    assert rot["rotated_shards"] == 3

    after = json.loads((backup_dir / "manifest.json").read_text(encoding="utf-8"))
    assert after["key_id"] != old_key_id
    assert after["ciphertext_sha256"] != old_ct_sha
    assert after["plaintext_tree_sha256"] == before["plaintext_tree_sha256"]

    with pytest.raises(AuthenticationError):
        restore_backup(backup_dir, tmp_path / "rot-old", "initial-passphrase")

    report = restore_backup(backup_dir, restored, "rotated-passphrase")
    assert report["byte_identical"] is True
    _assert_directories_byte_identical(source, restored)


def test_unsafe_tar_members_and_source_symlinks_rejected(tmp_path: Path) -> None:
    # Build a malicious tar containing a path traversal entry.
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        ti = tarfile.TarInfo(name="../escape.txt")
        data = b"pwned"
        ti.size = len(data)
        tf.addfile(ti, io.BytesIO(data))
    with pytest.raises(IntegrityError):
        unpack_safe_tar(buf.getvalue(), tmp_path / "extract")

    # Malicious symlink member inside tar.
    buf2 = io.BytesIO()
    with tarfile.open(fileobj=buf2, mode="w") as tf:
        ti = tarfile.TarInfo(name="link.txt")
        ti.type = tarfile.SYMTYPE
        ti.linkname = "/etc/passwd"
        tf.addfile(ti)
    with pytest.raises(IntegrityError):
        unpack_safe_tar(buf2.getvalue(), tmp_path / "extract-sym")


def test_full_vault_crypto_erase_renders_backup_and_snapshot_copy_unrecoverable(tmp_path: Path) -> None:
    source = _build_scratch_vault(tmp_path / "source-vault")
    backup_dir = tmp_path / "backup-out"
    passphrase = "erase-vault-passphrase"

    manifest = create_backup(source, backup_dir, passphrase, kdf_options=FAST_SCRYPT)

    # Simulate an attacker or stale remote still holding a pre-erasure copy of backup.sdtvault + manifest.json.
    stale_copy = tmp_path / "stale-copy"
    stale_copy.mkdir()
    shutil.copy2(backup_dir / "backup.sdtvault", stale_copy / "backup.sdtvault")
    shutil.copy2(backup_dir / "manifest.json", stale_copy / "manifest.json")

    erase_report = crypto_erase_vault(
        backup_dir,
        reason="Owner requested full scratch vault decommission (R12a drill)",
    )
    assert erase_report["ok"] is True
    assert erase_report["scope"] == "vault"
    assert manifest["key_id"] in erase_report["destroyed_key_ids"]
    assert not (backup_dir / "keyring.json").exists()
    assert not (backup_dir / "backup.sdtvault").exists()

    receipt_path = backup_dir / "erasure-receipts" / erase_report["receipt_file"]
    assert receipt_path.is_file()
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert receipt["rule"] == "AGENTS.md R12a"
    assert receipt["receipt_sha256"] == erase_report["receipt_sha256"]

    # 1) Restoring the erased backup fails with CryptoErasedError.
    with pytest.raises(CryptoErasedError):
        restore_backup(backup_dir, tmp_path / "restored-erased", passphrase)

    # 2) Even if someone kept a copy of backup.sdtvault + old manifest.json,
    #    without the destroyed keyring DEK it is cryptographically unrecoverable.
    with pytest.raises(CryptoErasedError):
        restore_backup(stale_copy, tmp_path / "restored-stale", passphrase)


def test_per_subject_crypto_erase_with_rotation_keeps_surviving_vault_byte_identical(tmp_path: Path) -> None:
    source = _build_scratch_vault(tmp_path / "live-vault")
    backup_dir = tmp_path / "backup-sharded"
    passphrase = "sharded-passphrase-1"
    rotated_passphrase = "sharded-passphrase-2"

    manifest = create_backup(
        source,
        backup_dir,
        passphrase,
        kdf_options=FAST_SCRYPT,
        subject_prefixes=["contacts"],
    )

    shard_map = {s["shard_id"]: s for s in manifest["shards"]}
    assert "vault-core" in shard_map
    assert "subject:contacts/alice" in shard_map
    assert "subject:contacts/bob" in shard_map

    alice_shard = shard_map["subject:contacts/alice"]
    alice_shard_file = backup_dir / Path(*alice_shard["file"].split("/"))
    assert alice_shard_file.is_file()

    # Keep a pre-erasure copy of Alice's ciphertext shard to verify key destruction makes it useless.
    copied_alice_bytes = alice_shard_file.read_bytes()

    # Run R12a crypto-erase on contacts/alice + shred live files + rotate surviving backup keys.
    erase_report = crypto_erase_subject(
        backup_dir,
        subject="contacts/alice",
        reason="GDPR subject erasure request (R12a drill)",
        live_vault_dir=source,
        rotate=True,
        current_passphrase=passphrase,
        new_passphrase=rotated_passphrase,
    )
    assert erase_report["ok"] is True
    assert erase_report["rotated"] is True
    assert alice_shard["key_id"] in erase_report["destroyed_key_ids"]
    assert erase_report["live_files_shredded_count"] == 2
    assert not alice_shard_file.exists()
    assert not (source / "contacts" / "alice" / "profile.md").exists()
    assert (source / "contacts" / "bob" / "profile.md").is_file()

    # Zero plaintext trace of 'alice' remains in manifest.json, keyring.json, or erasure receipt.
    for check_path in (
        backup_dir / "manifest.json",
        backup_dir / "keyring.json",
        backup_dir / "erasure-receipts" / erase_report["receipt_file"],
    ):
        assert "alice" not in check_path.read_text(encoding="utf-8").lower()

    # Old passphrase no longer works after rotation.
    with pytest.raises(AuthenticationError):
        restore_backup(backup_dir, tmp_path / "restored-old-pw", passphrase, allow_erased=True)

    # Requesting Alice specifically raises CryptoErasedError.
    with pytest.raises(CryptoErasedError):
        restore_backup(backup_dir, tmp_path / "restored-alice", rotated_passphrase, subject="contacts/alice")

    # Even if an attacker puts Alice's old ciphertext shard back on disk, its DEK is gone.
    alice_shard_file.write_bytes(copied_alice_bytes)
    with pytest.raises(CryptoErasedError):
        restore_backup(backup_dir, tmp_path / "restored-alice-2", rotated_passphrase, subject="contacts/alice")

    # Strict restore without allow_erased fails so missing subjects are never silent.
    with pytest.raises(CryptoErasedError):
        restore_backup(backup_dir, tmp_path / "restored-strict", rotated_passphrase, allow_erased=False)

    # Restoring surviving shards with allow_erased=True succeeds byte-identically for Bob & core notes!
    restored_surviving = tmp_path / "restored-surviving"
    restore_report = restore_backup(
        backup_dir,
        restored_surviving,
        rotated_passphrase,
        allow_erased=True,
    )
    assert restore_report["ok"] is True
    assert restore_report["byte_identical"] is True
    assert restore_report["full_restore"] is False
    assert not (restored_surviving / "contacts" / "alice").exists()
    _assert_directories_byte_identical(source, restored_surviving)


def test_per_entry_crypto_erase_single_secret_file(tmp_path: Path) -> None:
    source = _build_scratch_vault(tmp_path / "entry-vault")
    backup_dir = tmp_path / "backup-per-entry"
    passphrase = "per-entry-passphrase"

    manifest = create_backup(
        source,
        backup_dir,
        passphrase,
        kdf_options=FAST_SCRYPT,
        per_entry=True,
    )
    assert manifest["per_entry"] is True
    # 1 core shard + 6 per-entry file shards.
    assert len(manifest["shards"]) == 7

    erase_report = crypto_erase_subject(
        backup_dir,
        entry_path="notes/crlf-preserved.txt",
        reason="Single secret note R12a erasure",
    )
    assert erase_report["scope"] == "entry"
    assert erase_report["removed_ciphertext_shards"] == 1

    with pytest.raises(CryptoErasedError):
        restore_backup(backup_dir, tmp_path / "r-single", passphrase, subject="notes/crlf-preserved.txt")

    restored = tmp_path / "r-surviving"
    report = restore_backup(backup_dir, restored, passphrase, allow_erased=True)
    assert report["byte_identical"] is True
    assert report["restored_file_count"] == 5
    assert not (restored / "notes" / "crlf-preserved.txt").exists()
    assert (restored / "notes" / "architecture.md").read_bytes() == (
        source / "notes" / "architecture.md"
    ).read_bytes()


def test_r12a_safety_guard_blocks_code_and_public_assets(tmp_path: Path) -> None:
    repo_root = find_repo_root()
    assert repo_root is not None

    for protected in (
        repo_root,
        repo_root / "scripts" / "vault-backup",
        repo_root / "docs",
        repo_root / "apps",
        repo_root / "packages",
    ):
        with pytest.raises(SafetyGuardError):
            crypto_erase_vault(protected, reason="Should be blocked by R12a guard")

    # Even if live_vault_dir points to tracked code while backup_dir is in tmp_path, guard blocks it.
    source = _build_scratch_vault(tmp_path / "src")
    backup_dir = tmp_path / "bkp"
    create_backup(source, backup_dir, "guard-passphrase", kdf_options=FAST_SCRYPT)
    with pytest.raises(SafetyGuardError):
        crypto_erase_vault(
            backup_dir,
            reason="Should reject tracked live_vault_dir",
            live_vault_dir=repo_root / "scripts" / "vault-backup",
        )
    # Backup must remain untouched because guard failed BEFORE any destructive step.
    assert (backup_dir / "keyring.json").is_file()
    assert (backup_dir / "backup.sdtvault").is_file()


def test_remote_mirror_and_split_knowledge_restore(tmp_path: Path) -> None:
    source = _build_scratch_vault(tmp_path / "source-vault")
    local_backup = tmp_path / "local-backup"
    remote_mirror = tmp_path / "owner-private-remote"
    restored = tmp_path / "restored-from-remote"
    passphrase = "remote-mirror-passphrase"

    # Split-knowledge sync: remote gets ciphertext + manifest, local retains keyring.json.
    manifest = create_backup(
        source,
        local_backup,
        passphrase,
        kdf_options=FAST_SCRYPT,
        subject_prefixes=["contacts"],
        remote_dir=remote_mirror,
        remote_include_keyring=False,
    )
    assert manifest["remote_sync"]["include_keyring"] is False
    assert (remote_mirror / "backup.sdtvault").is_file()
    assert not (remote_mirror / "keyring.json").exists()

    # Remote alone cannot be decrypted without the local keyring.
    with pytest.raises(CryptoErasedError):
        restore_backup(remote_mirror, restored, passphrase)

    # Providing the local keyring allows byte-identical restore directly from the remote mirror.
    report = restore_backup(
        remote_mirror,
        restored,
        passphrase,
        keyring_path=local_backup / "keyring.json",
    )
    assert report["byte_identical"] is True
    _assert_directories_byte_identical(source, restored)


def test_cli_end_to_end_backup_restore_and_crypto_erase(tmp_path: Path) -> None:
    source = _build_scratch_vault(tmp_path / "cli-source")
    backup_dir = tmp_path / "cli-backup"
    restored = tmp_path / "cli-restored"

    env = dict(os.environ)
    env["SDT_VAULT_PASSPHRASE"] = "cli-integration-passphrase-2026"

    r_bkp = subprocess.run(
        [
            sys.executable,
            str(VAULT_BACKUP_DIR / "backup.py"),
            "--source",
            str(source),
            "--out",
            str(backup_dir),
            "--subject-prefix",
            "contacts",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_bkp.returncode == 0, r_bkp.stderr
    bkp_json = json.loads(r_bkp.stdout)
    assert bkp_json["ok"] is True
    assert bkp_json["shard_count"] == 3

    r_res = subprocess.run(
        [
            sys.executable,
            str(VAULT_BACKUP_DIR / "restore.py"),
            "--backup-dir",
            str(backup_dir),
            "--target",
            str(restored),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_res.returncode == 0, r_res.stderr
    res_json = json.loads(r_res.stdout)
    assert res_json["ok"] is True
    assert res_json["byte_identical"] is True
    _assert_directories_byte_identical(source, restored)

    r_erase = subprocess.run(
        [
            sys.executable,
            str(VAULT_BACKUP_DIR / "crypto_erase.py"),
            "--backup-dir",
            str(backup_dir),
            "--all",
            "--reason",
            "CLI end-to-end erasure drill",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_erase.returncode == 0, r_erase.stderr
    erase_json = json.loads(r_erase.stdout)
    assert erase_json["ok"] is True

    # Restore after CLI erase must fail with exit code 1.
    r_after = subprocess.run(
        [
            sys.executable,
            str(VAULT_BACKUP_DIR / "restore.py"),
            "--backup-dir",
            str(backup_dir),
            "--target",
            str(tmp_path / "cli-after"),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_after.returncode == 1
    assert "crypto-erased" in r_after.stderr.lower()
