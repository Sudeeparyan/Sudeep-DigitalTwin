"""AES-256-GCM envelope encryption & cryptographic erasure for the Privacy Vault (SDT-PRV-001, ADR-009, R12a).

Each vault room or item is encrypted with a fresh random 256-bit Data Encryption Key (DEK).
The DEK itself is wrapped with a 256-bit Key Encryption Key (KEK) using AES-256-GCM.
Both the DEK wrap and the payload encryption bind Associated Authenticated Data (AAD)
derived from ``vault_id``, ``room_id`` (and optional ``item_id``), preventing cross-room
or cross-vault ciphertext substitution.

``crypto_erase`` zeroes in-memory key/ciphertext buffers and overwrites & removes on-disk
envelopes so erased rooms can never be decrypted again (AGENTS.md R12a).
"""
from __future__ import annotations

import json
import os
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .webauthn import b64url_decode, b64url_encode

ENVELOPE_SCHEMA = "sdt.vault-envelope/1"
ENVELOPE_ALG = "AES-256-GCM"
KEY_BYTES = 32   # 256-bit AES key
NONCE_BYTES = 12  # 96-bit GCM nonce


class VaultCryptoError(ValueError):
    """Raised on encryption/decryption, AAD mismatch, or key-handling errors."""


class VaultErasedError(VaultCryptoError):
    """Raised when attempting to access a room/item that has been crypto-erased."""


def generate_key() -> bytes:
    """Generate a cryptographically random 256-bit (32-byte) AES key."""
    return secrets.token_bytes(KEY_BYTES)


def _validate_key(key: bytes, name: str) -> bytes:
    if not isinstance(key, (bytes, bytearray)) or len(key) != KEY_BYTES:
        raise VaultCryptoError(f"{name} must be exactly {KEY_BYTES} bytes (256 bits)")
    return bytes(key)


def _zero_bytearray(buf: bytearray) -> None:
    """Overwrite a mutable byte buffer in place with zeros."""
    for i in range(len(buf)):
        buf[i] = 0


def build_aad(
    *,
    purpose: str,
    vault_id: str,
    room_id: str,
    item_id: str | None = None,
    kek_id: str | None = None,
) -> bytes:
    """Construct canonical AAD binding ``vault_id`` + ``room_id`` (+ optional ``item_id`` / ``kek_id``)."""
    if not vault_id or not room_id:
        raise VaultCryptoError("vault_id and room_id are required for AAD binding")
    doc: dict[str, Any] = {
        "v": 1,
        "purpose": purpose,
        "vault_id": vault_id,
        "room_id": room_id,
    }
    if item_id is not None:
        doc["item_id"] = item_id
    if kek_id is not None:
        doc["kek_id"] = kek_id
    return json.dumps(doc, separators=(",", ":"), sort_keys=True).encode("utf-8")


@dataclass
class VaultEnvelope:
    """Serialized AES-256-GCM envelope for one encrypted vault room or item."""

    vault_id: str
    room_id: str
    kek_id: str
    wrap_nonce: bytes
    wrapped_dek: bytes
    data_nonce: bytes
    ciphertext: bytes
    item_id: str | None = None
    schema: str = ENVELOPE_SCHEMA
    alg: str = ENVELOPE_ALG
    erased: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "alg": self.alg,
            "vault_id": self.vault_id,
            "room_id": self.room_id,
            "item_id": self.item_id,
            "kek_id": self.kek_id,
            "wrap_nonce": b64url_encode(self.wrap_nonce),
            "wrapped_dek": b64url_encode(self.wrapped_dek),
            "data_nonce": b64url_encode(self.data_nonce),
            "ciphertext": b64url_encode(self.ciphertext),
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), separators=(",", ":"), sort_keys=True)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VaultEnvelope":
        if not isinstance(data, dict):
            raise VaultCryptoError("envelope must be a JSON object")
        if data.get("schema") != ENVELOPE_SCHEMA:
            raise VaultCryptoError(f"unsupported envelope schema: {data.get('schema')!r}")
        if data.get("alg") != ENVELOPE_ALG:
            raise VaultCryptoError(f"unsupported envelope algorithm: {data.get('alg')!r}")
        try:
            wrap_nonce = b64url_decode(data["wrap_nonce"])
            wrapped_dek = b64url_decode(data["wrapped_dek"])
            data_nonce = b64url_decode(data["data_nonce"])
            ciphertext = b64url_decode(data["ciphertext"])
        except Exception as exc:
            raise VaultCryptoError(f"corrupted envelope binary fields: {exc}") from exc
        if len(wrap_nonce) != NONCE_BYTES or len(data_nonce) != NONCE_BYTES:
            raise VaultCryptoError("envelope nonces must be 12 bytes (96 bits)")
        return cls(
            vault_id=str(data["vault_id"]),
            room_id=str(data["room_id"]),
            item_id=data.get("item_id"),
            kek_id=str(data["kek_id"]),
            wrap_nonce=wrap_nonce,
            wrapped_dek=wrapped_dek,
            data_nonce=data_nonce,
            ciphertext=ciphertext,
            schema=str(data["schema"]),
            alg=str(data["alg"]),
        )

    @classmethod
    def from_json(cls, raw: str) -> "VaultEnvelope":
        try:
            doc = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise VaultCryptoError("envelope is not valid JSON") from exc
        return cls.from_dict(doc)


@dataclass(frozen=True)
class ErasureReceipt:
    """Audit record for a completed cryptographic erasure (contains zero secret bytes)."""

    vault_id: str
    room_id: str
    item_id: str | None
    erased_at: float
    status: str = "erased"


def encrypt_envelope(
    plaintext: bytes,
    *,
    kek: bytes,
    vault_id: str,
    room_id: str,
    item_id: str | None = None,
    kek_id: str = "kek-v1",
) -> VaultEnvelope:
    """Encrypt ``plaintext`` with a fresh random 256-bit DEK wrapped by ``kek`` using AES-256-GCM + AAD."""
    kek_bytes = _validate_key(kek, "kek")
    if not isinstance(plaintext, (bytes, bytearray)):
        raise VaultCryptoError("plaintext must be bytes")

    dek = bytearray(generate_key())
    try:
        wrap_nonce = secrets.token_bytes(NONCE_BYTES)
        data_nonce = secrets.token_bytes(NONCE_BYTES)

        w_aad = build_aad(purpose="dek-wrap", vault_id=vault_id, room_id=room_id, item_id=item_id, kek_id=kek_id)
        p_aad = build_aad(purpose="payload", vault_id=vault_id, room_id=room_id, item_id=item_id)

        wrapped_dek = AESGCM(kek_bytes).encrypt(wrap_nonce, bytes(dek), w_aad)
        ciphertext = AESGCM(bytes(dek)).encrypt(data_nonce, bytes(plaintext), p_aad)
    finally:
        _zero_bytearray(dek)

    return VaultEnvelope(
        vault_id=vault_id,
        room_id=room_id,
        item_id=item_id,
        kek_id=kek_id,
        wrap_nonce=wrap_nonce,
        wrapped_dek=wrapped_dek,
        data_nonce=data_nonce,
        ciphertext=ciphertext,
    )


def decrypt_envelope(
    envelope: VaultEnvelope,
    *,
    kek: bytes,
    expected_vault_id: str,
    expected_room_id: str,
    expected_item_id: str | None = None,
) -> bytes:
    """Unwrap DEK and decrypt an AES-256-GCM envelope, enforcing strict AAD binding."""
    if envelope.erased or not envelope.wrapped_dek or not envelope.ciphertext:
        raise VaultErasedError(f"vault envelope for room {expected_room_id!r} has been crypto-erased")

    kek_bytes = _validate_key(kek, "kek")
    if envelope.vault_id != expected_vault_id or envelope.room_id != expected_room_id or envelope.item_id != expected_item_id:
        raise VaultCryptoError("envelope scope mismatch (vault_id/room_id/item_id)")

    w_aad = build_aad(
        purpose="dek-wrap",
        vault_id=expected_vault_id,
        room_id=expected_room_id,
        item_id=expected_item_id,
        kek_id=envelope.kek_id,
    )
    p_aad = build_aad(
        purpose="payload",
        vault_id=expected_vault_id,
        room_id=expected_room_id,
        item_id=expected_item_id,
    )

    try:
        raw_dek = AESGCM(kek_bytes).decrypt(envelope.wrap_nonce, envelope.wrapped_dek, w_aad)
    except InvalidTag as exc:
        raise VaultCryptoError("DEK unwrap authentication failed (wrong KEK, tampered key wrap, or AAD mismatch)") from exc

    dek = bytearray(raw_dek)
    try:
        return AESGCM(bytes(dek)).decrypt(envelope.data_nonce, envelope.ciphertext, p_aad)
    except InvalidTag as exc:
        raise VaultCryptoError("payload decryption authentication failed (tampered ciphertext or AAD mismatch)") from exc
    finally:
        _zero_bytearray(dek)


def encrypt_json(
    payload: dict[str, Any],
    *,
    kek: bytes,
    vault_id: str,
    room_id: str,
    item_id: str | None = None,
    kek_id: str = "kek-v1",
) -> VaultEnvelope:
    """Encrypt a JSON-serializable dict into an AES-256-GCM envelope."""
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode("utf-8")
    return encrypt_envelope(raw, kek=kek, vault_id=vault_id, room_id=room_id, item_id=item_id, kek_id=kek_id)


def decrypt_json(
    envelope: VaultEnvelope,
    *,
    kek: bytes,
    expected_vault_id: str,
    expected_room_id: str,
    expected_item_id: str | None = None,
) -> dict[str, Any]:
    """Decrypt an AES-256-GCM envelope and parse its JSON payload."""
    raw = decrypt_envelope(
        envelope,
        kek=kek,
        expected_vault_id=expected_vault_id,
        expected_room_id=expected_room_id,
        expected_item_id=expected_item_id,
    )
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise VaultCryptoError("decrypted payload is not valid UTF-8 JSON") from exc
    if not isinstance(parsed, dict):
        raise VaultCryptoError("decrypted payload must be a JSON object")
    return parsed


def rotate_kek(
    envelope: VaultEnvelope,
    *,
    old_kek: bytes,
    new_kek: bytes,
    new_kek_id: str,
) -> VaultEnvelope:
    """Re-wrap an envelope's DEK under ``new_kek`` without changing the payload ciphertext."""
    if envelope.erased or not envelope.wrapped_dek:
        raise VaultErasedError(f"cannot rotate KEK for erased room {envelope.room_id!r}")
    old_bytes = _validate_key(old_kek, "old_kek")
    new_bytes = _validate_key(new_kek, "new_kek")

    old_aad = build_aad(
        purpose="dek-wrap",
        vault_id=envelope.vault_id,
        room_id=envelope.room_id,
        item_id=envelope.item_id,
        kek_id=envelope.kek_id,
    )
    try:
        raw_dek = AESGCM(old_bytes).decrypt(envelope.wrap_nonce, envelope.wrapped_dek, old_aad)
    except InvalidTag as exc:
        raise VaultCryptoError("failed to unwrap DEK with old KEK during rotation") from exc

    dek = bytearray(raw_dek)
    try:
        new_nonce = secrets.token_bytes(NONCE_BYTES)
        new_aad = build_aad(
            purpose="dek-wrap",
            vault_id=envelope.vault_id,
            room_id=envelope.room_id,
            item_id=envelope.item_id,
            kek_id=new_kek_id,
        )
        new_wrapped = AESGCM(new_bytes).encrypt(new_nonce, bytes(dek), new_aad)
    finally:
        _zero_bytearray(dek)

    return VaultEnvelope(
        vault_id=envelope.vault_id,
        room_id=envelope.room_id,
        item_id=envelope.item_id,
        kek_id=new_kek_id,
        wrap_nonce=new_nonce,
        wrapped_dek=new_wrapped,
        data_nonce=envelope.data_nonce,
        ciphertext=envelope.ciphertext,
    )


def secure_delete_file(path: Path) -> None:
    """Overwrite a file with random bytes then zeros, fsync, and unlink (best-effort crypto-erase on disk)."""
    if not path.exists() or not path.is_file():
        return
    size = path.stat().st_size
    if size > 0:
        with path.open("r+b") as fh:
            fh.seek(0)
            fh.write(secrets.token_bytes(size))
            fh.flush()
            os.fsync(fh.fileno())
            fh.seek(0)
            fh.write(b"\x00" * size)
            fh.flush()
            os.fsync(fh.fileno())
    path.unlink(missing_ok=True)


def crypto_erase(
    envelope: VaultEnvelope | None = None,
    *,
    vault_id: str | None = None,
    room_id: str | None = None,
    item_id: str | None = None,
    envelope_path: Path | None = None,
    now: float | None = None,
) -> ErasureReceipt:
    """Cryptographically erase a vault envelope (ADR-009 / AGENTS.md R12a).

    Destroys wrapped DEK and ciphertext in memory, securely overwrites and unlinks
    any backing file, and returns an erasure receipt with zero secret material.
    """
    eff_vault_id = vault_id or (envelope.vault_id if envelope is not None else "")
    eff_room_id = room_id or (envelope.room_id if envelope is not None else "")
    eff_item_id = item_id if item_id is not None else (envelope.item_id if envelope is not None else None)

    if envelope is not None:
        # Overwrite mutable copies before clearing references
        for attr in ("wrapped_dek", "ciphertext", "wrap_nonce", "data_nonce"):
            buf = bytearray(getattr(envelope, attr))
            _zero_bytearray(buf)
            setattr(envelope, attr, b"")
        envelope.erased = True

    if envelope_path is not None:
        secure_delete_file(envelope_path)

    return ErasureReceipt(
        vault_id=eff_vault_id,
        room_id=eff_room_id,
        item_id=eff_item_id,
        erased_at=time.time() if now is None else float(now),
    )


def load_or_create_kek(path: Path) -> bytes:
    """Load a 256-bit KEK from ``path`` (base64url) or generate and save one atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raw = b64url_decode(path.read_text(encoding="utf-8").strip())
        return _validate_key(raw, "kek")
    kek = generate_key()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(b64url_encode(kek) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(path)
    return kek
