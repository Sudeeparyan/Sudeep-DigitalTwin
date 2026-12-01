"""Pure cryptographic, deterministic archive, and R12a safety primitives (SDT-OPS-004).

Envelope architecture:
  1. Owner passphrase + random 32-byte salt -> 256-bit KEK via Scrypt (default) or PBKDF2-HMAC-SHA256.
  2. Each backup shard (root vault-core and optional per-subject / per-entry shards) receives a fresh
     random 256-bit DEK (`os.urandom(32)`) and unique `key_id`.
  3. Each DEK is wrapped with AES-256-GCM under the KEK (stored in `keyring.json`, never raw).
  4. Each shard's deterministic tar bytes are encrypted with AES-256-GCM under its DEK and written
     to `backup.sdtvault` (core) or `shards/<file>.sdtshard`, authenticating the full JSON header as AAD.
  5. R12a crypto-erase destroys the wrapped DEK(s) and shreds ciphertext shard(s), making any copy
     of the ciphertext cryptographically unrecoverable even with the owner passphrase.
"""
from __future__ import annotations

import base64
import getpass
import hashlib
import io
import json
import os
import re
import secrets
import struct
import subprocess
import tarfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

FORMAT_VERSION = "sdt.vault-backup/1"
RECEIPT_FORMAT_VERSION = "sdt.crypto-erase-receipt/1"
KEYRING_FORMAT_VERSION = "sdt.vault-keyring/1"

VAULT_MAGIC = b"SDTVAULT"
SHARD_MAGIC = b"SDTSHARD"
BINARY_VERSION = 1

SALT_BYTES = 32
NONCE_BYTES = 12
DEK_BYTES = 32
KEK_BYTES = 32

CORE_SHARD_ID = "vault-core"

# OWASP-aligned defaults and minimum security floors.
DEFAULT_SCRYPT_N = 2**15
DEFAULT_SCRYPT_R = 8
DEFAULT_SCRYPT_P = 1
MIN_SCRYPT_N = 2**14
MIN_SCRYPT_R = 8
MIN_SCRYPT_P = 1

DEFAULT_PBKDF2_ITERATIONS = 600_000
MIN_PBKDF2_ITERATIONS = 200_000

# Repository directories that R12a crypto-erase MUST NEVER modify or delete.
PROTECTED_REPO_PREFIXES = frozenset({
    "apps",
    "packages",
    "services",
    "scripts",
    "tools",
    "docs",
    "vendor",
    ".github",
    ".git",
})

_DRIVE_RE = re.compile(r"^[A-Za-z]:")


class VaultBackupError(Exception):
    """Base error for vault backup, restore, and crypto-erase operations."""


class AuthenticationError(VaultBackupError):
    """Passphrase is wrong or AES-256-GCM authentication tag verification failed."""


class IntegrityError(VaultBackupError):
    """Manifest, container header, ciphertext digest, or archive path failed validation."""


class CryptoErasedError(VaultBackupError):
    """The backup or requested subject/entry was crypto-erased under R12a and cannot be recovered."""


class SafetyGuardError(VaultBackupError):
    """R12a safety guard blocked an operation targeting tracked code or public assets."""


@dataclass(frozen=True)
class KdfParams:
    algorithm: str
    salt_b64: str
    n: int | None = None
    r: int | None = None
    p: int | None = None
    iterations: int | None = None

    def to_dict(self) -> dict[str, Any]:
        if self.algorithm == "scrypt":
            return {
                "algorithm": "scrypt",
                "salt_b64": self.salt_b64,
                "n": self.n,
                "r": self.r,
                "p": self.p,
            }
        if self.algorithm == "pbkdf2-sha256":
            return {
                "algorithm": "pbkdf2-sha256",
                "salt_b64": self.salt_b64,
                "iterations": self.iterations,
            }
        raise IntegrityError(f"unsupported KDF algorithm: {self.algorithm!r}")

    @classmethod
    def create(
        cls,
        algorithm: str = "scrypt",
        *,
        salt: bytes | None = None,
        n: int | None = None,
        r: int | None = None,
        p: int | None = None,
        iterations: int | None = None,
    ) -> "KdfParams":
        raw_salt = salt if salt is not None else os.urandom(SALT_BYTES)
        if len(raw_salt) < 16:
            raise IntegrityError("KDF salt must be at least 16 bytes")
        salt_b64 = b64e(raw_salt)
        algo = algorithm.lower().strip()
        if algo == "scrypt":
            params = cls(
                algorithm="scrypt",
                salt_b64=salt_b64,
                n=DEFAULT_SCRYPT_N if n is None else int(n),
                r=DEFAULT_SCRYPT_R if r is None else int(r),
                p=DEFAULT_SCRYPT_P if p is None else int(p),
            )
        elif algo in ("pbkdf2", "pbkdf2-sha256"):
            params = cls(
                algorithm="pbkdf2-sha256",
                salt_b64=salt_b64,
                iterations=DEFAULT_PBKDF2_ITERATIONS if iterations is None else int(iterations),
            )
        else:
            raise IntegrityError(f"unsupported KDF algorithm {algorithm!r}; use 'scrypt' or 'pbkdf2-sha256'")
        params.validate()
        return params

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "KdfParams":
        if not isinstance(data, Mapping):
            raise IntegrityError("kdf metadata must be a JSON object")
        algo = str(data.get("algorithm", "")).lower().strip()
        salt_b64 = str(data.get("salt_b64", ""))
        if algo == "scrypt":
            params = cls(
                algorithm="scrypt",
                salt_b64=salt_b64,
                n=int(data["n"]) if "n" in data else None,
                r=int(data["r"]) if "r" in data else None,
                p=int(data["p"]) if "p" in data else None,
            )
        elif algo == "pbkdf2-sha256":
            params = cls(
                algorithm="pbkdf2-sha256",
                salt_b64=salt_b64,
                iterations=int(data["iterations"]) if "iterations" in data else None,
            )
        else:
            raise IntegrityError(f"unsupported KDF algorithm in manifest: {algo!r}")
        params.validate()
        return params

    def validate(self) -> None:
        raw_salt = b64d(self.salt_b64, field="kdf.salt_b64")
        if len(raw_salt) < 16:
            raise IntegrityError("KDF salt must be at least 16 bytes")
        if self.algorithm == "scrypt":
            if self.n is None or self.r is None or self.p is None:
                raise IntegrityError("scrypt requires n, r, and p parameters")
            if self.n < MIN_SCRYPT_N or (self.n & (self.n - 1)) != 0:
                raise IntegrityError(f"scrypt n must be a power of two >= {MIN_SCRYPT_N}")
            if self.r < MIN_SCRYPT_R or self.p < MIN_SCRYPT_P:
                raise IntegrityError(f"scrypt requires r >= {MIN_SCRYPT_R} and p >= {MIN_SCRYPT_P}")
        elif self.algorithm == "pbkdf2-sha256":
            if self.iterations is None or self.iterations < MIN_PBKDF2_ITERATIONS:
                raise IntegrityError(f"pbkdf2-sha256 requires iterations >= {MIN_PBKDF2_ITERATIONS}")
        else:
            raise IntegrityError(f"unsupported KDF algorithm: {self.algorithm!r}")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def b64e(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def b64d(value: str, *, field: str = "value") -> bytes:
    try:
        return base64.b64decode(value.encode("ascii"), validate=True)
    except Exception as exc:
        raise IntegrityError(f"invalid base64 in {field}") from exc


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def generate_id(prefix: str, nbytes: int = 8) -> str:
    return f"{prefix}-{secrets.token_hex(nbytes)}"


def zeroize(buf: bytearray) -> None:
    """Best-effort in-memory zeroization for mutable key buffers."""
    for idx in range(len(buf)):
        buf[idx] = 0


def derive_kek(passphrase: str | bytes, params: KdfParams) -> bytes:
    """Derive a 256-bit Key Encryption Key (KEK) using Scrypt or PBKDF2-HMAC-SHA256."""
    params.validate()
    pw_bytes = passphrase.encode("utf-8") if isinstance(passphrase, str) else bytes(passphrase)
    if not pw_bytes:
        raise VaultBackupError("passphrase must not be empty")
    salt = b64d(params.salt_b64, field="kdf.salt_b64")
    if params.algorithm == "scrypt":
        assert params.n is not None and params.r is not None and params.p is not None
        kdf = Scrypt(salt=salt, length=KEK_BYTES, n=params.n, r=params.r, p=params.p)
        return kdf.derive(pw_bytes)
    if params.algorithm == "pbkdf2-sha256":
        assert params.iterations is not None
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=KEK_BYTES,
            salt=salt,
            iterations=params.iterations,
        )
        return kdf.derive(pw_bytes)
    raise IntegrityError(f"unsupported KDF algorithm: {params.algorithm!r}")


def _wrap_aad(backup_id: str, shard_id: str, key_id: str, kdf_params: KdfParams) -> bytes:
    return canonical_json_bytes({
        "backup_id": backup_id,
        "format": FORMAT_VERSION,
        "kdf": kdf_params.to_dict(),
        "key_id": key_id,
        "purpose": "wrap-dek",
        "shard_id": shard_id,
    })


def wrap_dek(
    kek: bytes,
    dek: bytes,
    *,
    backup_id: str,
    shard_id: str,
    key_id: str,
    kdf_params: KdfParams,
) -> dict[str, str]:
    """Envelope-wrap a 256-bit DEK under the KEK using AES-256-GCM."""
    if len(kek) != KEK_BYTES or len(dek) != DEK_BYTES:
        raise IntegrityError("KEK and DEK must both be 32 bytes")
    nonce = os.urandom(NONCE_BYTES)
    aad = _wrap_aad(backup_id, shard_id, key_id, kdf_params)
    wrapped = AESGCM(kek).encrypt(nonce, dek, aad)
    return {
        "key_id": key_id,
        "shard_id": shard_id,
        "wrap_nonce_b64": b64e(nonce),
        "wrapped_dek_b64": b64e(wrapped),
        "aad_sha256": sha256_bytes(aad),
    }


def unwrap_dek(
    kek: bytes,
    entry: Mapping[str, Any],
    *,
    backup_id: str,
    kdf_params: KdfParams,
) -> bytes:
    """Authenticate and unwrap a 256-bit DEK from a keyring entry."""
    if len(kek) != KEK_BYTES:
        raise IntegrityError("KEK must be 32 bytes")
    key_id = str(entry.get("key_id", ""))
    shard_id = str(entry.get("shard_id", ""))
    nonce = b64d(str(entry.get("wrap_nonce_b64", "")), field="wrap_nonce_b64")
    wrapped = b64d(str(entry.get("wrapped_dek_b64", "")), field="wrapped_dek_b64")
    if len(nonce) != NONCE_BYTES:
        raise IntegrityError("wrap nonce must be 12 bytes")
    aad = _wrap_aad(backup_id, shard_id, key_id, kdf_params)
    expected_aad_hash = entry.get("aad_sha256")
    if expected_aad_hash and expected_aad_hash != sha256_bytes(aad):
        raise AuthenticationError(f"wrapped DEK metadata mismatch for {key_id}")
    try:
        dek = AESGCM(kek).decrypt(nonce, wrapped, aad)
    except InvalidTag as exc:
        raise AuthenticationError(
            f"failed to unwrap DEK {key_id!r}: wrong passphrase or tampered keyring"
        ) from exc
    if len(dek) != DEK_BYTES:
        raise IntegrityError("unwrapped DEK has unexpected length")
    return dek


def encrypt_shard_container(
    dek: bytes,
    plaintext: bytes,
    *,
    backup_id: str,
    shard_id: str,
    key_id: str,
    is_core: bool,
) -> tuple[bytes, str]:
    """Encrypt deterministic tar bytes into a self-authenticating binary container.

    Returns `(container_bytes, nonce_b64)`. The full canonical JSON header is bound as GCM AAD.
    """
    if len(dek) != DEK_BYTES:
        raise IntegrityError("DEK must be 32 bytes")
    nonce = os.urandom(NONCE_BYTES)
    nonce_b64 = b64e(nonce)
    header = {
        "backup_id": backup_id,
        "format": FORMAT_VERSION,
        "key_id": key_id,
        "nonce_b64": nonce_b64,
        "shard_id": shard_id,
    }
    header_bytes = canonical_json_bytes(header)
    ciphertext = AESGCM(dek).encrypt(nonce, plaintext, header_bytes)
    magic = VAULT_MAGIC if is_core else SHARD_MAGIC
    prefix = magic + struct.pack(">HI", BINARY_VERSION, len(header_bytes))
    return prefix + header_bytes + ciphertext, nonce_b64


def decrypt_shard_container(
    dek: bytes,
    container_bytes: bytes,
    *,
    expected_backup_id: str,
    expected_shard_id: str,
    expected_key_id: str,
    expected_nonce_b64: str,
    is_core: bool,
) -> bytes:
    """Authenticate container header + GCM tag and return decrypted tar bytes."""
    if len(dek) != DEK_BYTES:
        raise IntegrityError("DEK must be 32 bytes")
    magic = VAULT_MAGIC if is_core else SHARD_MAGIC
    min_len = len(magic) + 6 + 16
    if len(container_bytes) < min_len:
        raise IntegrityError("encrypted container is truncated")
    if container_bytes[: len(magic)] != magic:
        raise IntegrityError("encrypted container magic header mismatch")
    version, header_len = struct.unpack(">HI", container_bytes[len(magic) : len(magic) + 6])
    if version != BINARY_VERSION:
        raise IntegrityError(f"unsupported container binary version: {version}")
    header_start = len(magic) + 6
    header_end = header_start + header_len
    if header_end >= len(container_bytes):
        raise IntegrityError("encrypted container header length exceeds container size")
    header_bytes = container_bytes[header_start:header_end]
    ciphertext = container_bytes[header_end:]

    try:
        header = json.loads(header_bytes.decode("utf-8"))
    except Exception as exc:
        raise IntegrityError("encrypted container header is not valid UTF-8 JSON") from exc

    if header.get("format") != FORMAT_VERSION:
        raise IntegrityError(f"unexpected container format: {header.get('format')!r}")
    if header.get("backup_id") != expected_backup_id:
        raise AuthenticationError("container backup_id does not match manifest")
    if header.get("shard_id") != expected_shard_id:
        raise AuthenticationError("container shard_id does not match manifest")
    if header.get("key_id") != expected_key_id:
        raise AuthenticationError("container key_id does not match manifest")
    if header.get("nonce_b64") != expected_nonce_b64:
        raise AuthenticationError("container nonce does not match manifest")

    nonce = b64d(expected_nonce_b64, field="nonce_b64")
    if len(nonce) != NONCE_BYTES:
        raise IntegrityError("container nonce must be 12 bytes")

    try:
        return AESGCM(dek).decrypt(nonce, ciphertext, header_bytes)
    except InvalidTag as exc:
        raise AuthenticationError(
            f"AES-256-GCM authentication failed for shard {expected_shard_id!r}: tampered ciphertext or wrong key"
        ) from exc


def normalize_rel_path(rel_path: str) -> str:
    """Validate and normalize a relative POSIX path inside a vault archive."""
    norm = rel_path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    norm = norm.rstrip("/")
    if not norm or norm == ".":
        raise IntegrityError(f"empty or root relative path is not allowed: {rel_path!r}")
    if "\x00" in norm:
        raise IntegrityError("null byte in path is not allowed")
    if norm.startswith("/") or _DRIVE_RE.match(norm):
        raise IntegrityError(f"absolute or drive-qualified path is not allowed: {rel_path!r}")
    parts = norm.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise IntegrityError(f"path traversal or empty segment is not allowed: {rel_path!r}")
    return "/".join(parts)


def pack_deterministic_tar(
    files: Sequence[tuple[str, bytes]],
    empty_dirs: Sequence[str] = (),
) -> bytes:
    """Pack `(rel_path, data)` entries and optional empty dirs into deterministic tar bytes."""
    norm_dirs = sorted({normalize_rel_path(d) for d in empty_dirs})
    seen_files: dict[str, bytes] = {}
    for rel_path, data in files:
        clean = normalize_rel_path(rel_path)
        if clean in seen_files:
            raise IntegrityError(f"duplicate file path in tar: {clean}")
        seen_files[clean] = data

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tf:
        for rel_dir in norm_dirs:
            ti = tarfile.TarInfo(name=rel_dir)
            ti.type = tarfile.DIRTYPE
            ti.size = 0
            ti.mtime = 0
            ti.uid = 0
            ti.gid = 0
            ti.uname = ""
            ti.gname = ""
            ti.mode = 0o755
            tf.addfile(ti)

        for rel_path in sorted(seen_files):
            payload = seen_files[rel_path]
            ti = tarfile.TarInfo(name=rel_path)
            ti.type = tarfile.REGTYPE
            ti.size = len(payload)
            ti.mtime = 0
            ti.uid = 0
            ti.gid = 0
            ti.uname = ""
            ti.gname = ""
            ti.mode = 0o644
            tf.addfile(ti, io.BytesIO(payload))

    return buf.getvalue()


def unpack_safe_tar(tar_bytes: bytes, dest_dir: Path) -> tuple[list[str], list[str]]:
    """Safely extract regular files and empty directories from deterministic tar bytes.

    Blocks absolute paths, `..` traversal, Windows drive prefixes, symlinks, hardlinks, and devices.
    Returns `(restored_files, restored_dirs)` as sorted relative POSIX paths.
    """
    dest_root = dest_dir.resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    restored_files: list[str] = []
    restored_dirs: list[str] = []

    try:
        with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:*") as tf:
            members = tf.getmembers()
            # Validate every member before writing a single byte to disk.
            validated: list[tuple[tarfile.TarInfo, str, Path]] = []
            for member in members:
                if member.issym() or member.islnk() or member.isdev() or member.isfifo():
                    raise IntegrityError(f"unsafe tar member type for {member.name!r}")
                if not (member.isfile() or member.isdir()):
                    raise IntegrityError(f"unsupported tar member type for {member.name!r}")
                clean = normalize_rel_path(member.name)
                target = (dest_root / Path(*clean.split("/"))).resolve()
                if dest_root != target and dest_root not in target.parents:
                    raise IntegrityError(f"tar member escapes target directory: {member.name!r}")
                validated.append((member, clean, target))

            for member, clean, target in validated:
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    restored_dirs.append(clean)
                else:
                    extracted = tf.extractfile(member)
                    if extracted is None:
                        raise IntegrityError(f"failed to read tar member {clean!r}")
                    data = extracted.read()
                    if len(data) != member.size:
                        raise IntegrityError(f"truncated tar member {clean!r}")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                    restored_files.append(clean)
    except IntegrityError:
        raise
    except tarfile.TarError as exc:
        raise IntegrityError(f"malformed tar payload: {exc}") from exc

    return sorted(restored_files), sorted(restored_dirs)


def compute_tree_digest(
    file_records: Sequence[Mapping[str, Any]],
    empty_dirs: Sequence[str] = (),
) -> str:
    """Compute a deterministic SHA-256 digest over a plaintext directory tree."""
    lines: list[str] = []
    for rel_dir in sorted({normalize_rel_path(d) for d in empty_dirs}):
        lines.append(f"D {rel_dir}\n")
    for rec in sorted(file_records, key=lambda r: str(r["path"])):
        clean = normalize_rel_path(str(rec["path"]))
        lines.append(f"F {rec['sha256']} {int(rec['size'])} {clean}\n")
    return sha256_bytes("".join(lines).encode("utf-8"))


def scan_directory_tree(root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Scan a directory on disk into sorted file records and empty directory paths.

    Rejects symlinks to prevent symlink escape and ensure deterministic snapshots.
    """
    root = root.resolve()
    if not root.is_dir():
        raise IntegrityError(f"directory does not exist: {root.name}")
    file_records: list[dict[str, Any]] = []
    empty_dirs: list[str] = []

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        current = Path(dirpath)
        dirnames.sort()
        filenames.sort()

        for dname in dirnames:
            dpath = current / dname
            if dpath.is_symlink():
                raise IntegrityError(f"symlink directory is not permitted in vault: {dname}")

        for fname in filenames:
            fpath = current / fname
            if fpath.is_symlink():
                raise IntegrityError(f"symlink file is not permitted in vault: {fname}")
            rel = normalize_rel_path(fpath.relative_to(root).as_posix())
            data = fpath.read_bytes()
            file_records.append({
                "path": rel,
                "size": len(data),
                "sha256": sha256_bytes(data),
            })

        if current != root and not dirnames and not filenames:
            empty_dirs.append(normalize_rel_path(current.relative_to(root).as_posix()))

    file_records.sort(key=lambda r: r["path"])
    empty_dirs.sort()
    return file_records, empty_dirs


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{secrets.token_hex(6)}.tmp"
    try:
        with tmp.open("wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def atomic_write_json(path: Path, payload: Mapping[str, Any]) -> None:
    encoded = (json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")
    atomic_write_bytes(path, encoded)


def secure_shred(path: Path) -> int:
    """Overwrite a file 3 times (random, zeros, random) with fsync, then unlink it.

    Returns the original file size in bytes. Note: on SSD/CoW storage, cryptographic erasure
    (destroying the 256-bit DEK) is the primary guarantee; shredding is defense-in-depth.
    """
    if not path.exists():
        return 0
    if path.is_symlink() or not path.is_file():
        raise SafetyGuardError(f"refusing to shred non-regular file: {path.name}")
    size = path.stat().st_size
    if size > 0:
        with path.open("r+b") as fh:
            for pattern in (os.urandom(size), b"\x00" * size, os.urandom(size)):
                fh.seek(0)
                fh.write(pattern)
                fh.flush()
                os.fsync(fh.fileno())
    path.unlink()
    return size


def resolve_passphrase(
    *,
    passphrase: str | None = None,
    passphrase_env: str = "SDT_VAULT_PASSPHRASE",
    passphrase_file: Path | None = None,
    confirm: bool = False,
) -> str:
    """Resolve owner passphrase safely without accepting bare CLI secret arguments."""
    if passphrase is not None:
        if not passphrase:
            raise VaultBackupError("passphrase must not be empty")
        return passphrase
    if passphrase_file is not None:
        raw = passphrase_file.read_text(encoding="utf-8").rstrip("\r\n")
        if not raw:
            raise VaultBackupError("passphrase file is empty")
        return raw
    env_val = os.environ.get(passphrase_env)
    if env_val:
        return env_val
    first = getpass.getpass("Vault backup passphrase: ")
    if not first:
        raise VaultBackupError("passphrase must not be empty")
    if confirm:
        second = getpass.getpass("Confirm passphrase: ")
        if first != second:
            raise VaultBackupError("passphrases did not match")
    return first


def find_repo_root(start: Path | None = None) -> Path | None:
    """Locate the Sudeep-DigitalTwin repository root by walking upward from `start`."""
    cur = (start or Path(__file__)).resolve()
    if cur.is_file():
        cur = cur.parent
    for candidate in (cur, *cur.parents):
        if (candidate / ".git").exists() and (candidate / "AGENTS.md").exists():
            return candidate
    return None


def _has_git_tracked_files(repo_root: Path, target: Path) -> bool:
    """Return True if `target` or anything beneath it is tracked by git."""
    try:
        rel = target.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return False
    if not rel or rel == ".":
        return True
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "ls-files", "--", rel],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except OSError:
        return False
    return proc.returncode == 0 and bool(proc.stdout.strip())


def assert_safe_erase_target(target_path: Path, *, repo_root: Path | None = None) -> None:
    """Enforce AGENTS.md R12a: crypto-erase NEVER applies to code or public assets."""
    resolved = target_path.resolve()
    root = repo_root.resolve() if repo_root is not None else find_repo_root()
    if root is None:
        return

    if resolved == root:
        raise SafetyGuardError("R12a guard: refusing to run crypto-erase on the repository root")

    if root in resolved.parents:
        rel_parts = resolved.relative_to(root).parts
        if rel_parts and rel_parts[0] in PROTECTED_REPO_PREFIXES:
            raise SafetyGuardError(
                f"R12a guard: refusing to crypto-erase protected code/public path '{rel_parts[0]}/...'"
            )
        if _has_git_tracked_files(root, resolved):
            raise SafetyGuardError(
                "R12a guard: refusing to crypto-erase git-tracked code or public assets"
            )
