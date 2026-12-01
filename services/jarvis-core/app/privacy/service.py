"""Privacy Vault service: coordinates public door metadata, WebAuthn passkeys, and AES-256-GCM encrypted rooms (SDT-PRV-001).

Public door metadata strictly conforms to ``sdt.vault-door/1`` (``packages/world-data/schema/vault-door.schema.json``)
and never touches encrypted room envelopes or private payloads. Decryption happens in memory only after a valid,
active, non-expired WebAuthn ES256 passkey unlock session is verified.
"""
from __future__ import annotations

import copy
import os
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterable, Literal, Sequence

from ..core.settings import REPO_ROOT, Settings
from .vault_crypto import (
    ErasureReceipt,
    VaultCryptoError,
    VaultEnvelope,
    VaultErasedError,
    crypto_erase,
    decrypt_json,
    encrypt_json,
    load_or_create_kek,
)
from .webauthn import (
    DEFAULT_ALLOWED_ORIGINS,
    DEFAULT_CHALLENGE_TTL_S,
    DEFAULT_RP_ID,
    DEFAULT_SESSION_TTL_S,
    PasskeyCredential,
    UnlockSession,
    WebAuthnError,
    WebAuthnSessionError,
    WebAuthnVerifier,
    b64url_decode,
    b64url_encode,
)

ROOM_ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
VAULT_DOOR_SCHEMA = "sdt.vault-door/1"

# Default public door catalog (docs/plans/05 §2); strictly conforms to packages/world-data/schema/vault-door.schema.json.
# Contains placement, titles, and unlock rules ONLY — never secret contents or private paths.
DEFAULT_DOORS: tuple[dict[str, Any], ...] = (
    {
        "id": "nexus-philosophy-door",
        "type": "milestone",
        "zone": "z1-nexus",
        "title": "Engineering Philosophy Alcove",
        "position": {"x": 12.0, "y": 0.0, "z": -6.0},
        "rule": {"kind": "puzzle", "metric": None, "threshold": None},
        "progress": 0.0,
        "state": "sealed",
    },
    {
        "id": "commits-250",
        "type": "goal-locked",
        "zone": "z1-nexus",
        "title": "Unlocks at 250 shipped commits",
        "position": {"x": 0.0, "y": 0.0, "z": 8.0},
        "rule": {"kind": "metric", "metric": "stats.commits_shipped", "threshold": 250.0},
        "progress": 0.4,
        "state": "sealed",
    },
    {
        "id": "owner-vault",
        "type": "biometric",
        "zone": "z6-privacy",
        "title": "Owner Biometric Vault",
        "position": {"x": -20.0, "y": -4.0, "z": 0.0},
        "rule": {"kind": "owner-passkey", "metric": None, "threshold": None},
        "progress": None,
        "state": "sealed",
    },
    {
        "id": "second-brain-vault",
        "type": "biometric",
        "zone": "z6-privacy",
        "title": "Second Brain Archive Vault",
        "position": {"x": -28.0, "y": -4.0, "z": 6.0},
        "rule": {"kind": "owner-passkey", "metric": None, "threshold": None},
        "progress": None,
        "state": "sealed",
    },
    {
        "id": "memory-cinema-vault",
        "type": "biometric",
        "zone": "z6-privacy",
        "title": "Memory Cinema Vault",
        "position": {"x": -28.0, "y": -4.0, "z": -6.0},
        "rule": {"kind": "owner-passkey", "metric": None, "threshold": None},
        "progress": None,
        "state": "sealed",
    },
)

_DB_SCHEMA = """
PRAGMA secure_delete = ON;

CREATE TABLE IF NOT EXISTS credentials (
    credential_id TEXT PRIMARY KEY,
    public_key_sec1 BLOB NOT NULL,
    sign_count INTEGER NOT NULL,
    label TEXT NOT NULL,
    created_at REAL NOT NULL,
    last_used_at REAL
);

CREATE TABLE IF NOT EXISTS room_envelopes (
    room_id TEXT PRIMARY KEY,
    envelope_json TEXT NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS erased_rooms (
    room_id TEXT PRIMARY KEY,
    erased_at REAL NOT NULL,
    status TEXT NOT NULL
);
"""


class RoomNotFoundError(LookupError):
    """Raised when an authorized caller requests a vault room that does not exist."""


class InvalidRoomIdError(ValueError):
    """Raised when a room_id does not match the lowercase-hyphen slug contract."""


def validate_room_id(room_id: str) -> str:
    if not isinstance(room_id, str) or len(room_id) > 80 or not ROOM_ID_RE.match(room_id):
        raise InvalidRoomIdError("room_id must match ^[a-z0-9]+(-[a-z0-9]+)*$ (max 80 chars)")
    return room_id


def _load_or_create_secret(path: Path) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raw = b64url_decode(path.read_text(encoding="utf-8").strip())
        if len(raw) >= 32:
            return raw
    secret = secrets.token_bytes(32)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(b64url_encode(secret) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(path)
    return secret


class PrivacyVaultService:
    """High-level Privacy Vault service combining WebAuthn passkeys and AES-256-GCM room storage."""

    def __init__(
        self,
        storage_dir: Path,
        *,
        vault_id: str = "sdt-owner-vault",
        rp_id: str = DEFAULT_RP_ID,
        allowed_origins: Iterable[str] = DEFAULT_ALLOWED_ORIGINS,
        challenge_ttl_s: float = DEFAULT_CHALLENGE_TTL_S,
        session_ttl_s: float = DEFAULT_SESSION_TTL_S,
        doors: Sequence[dict[str, Any]] | None = None,
        clock: Callable[[], float] = time.time,
        kek: bytes | None = None,
        kek_id: str = "kek-v1",
    ) -> None:
        resolved = Path(storage_dir).resolve()
        if resolved == REPO_ROOT or REPO_ROOT in resolved.parents:
            raise VaultCryptoError("privacy vault storage_dir must be outside the repository (AGENTS.md R16)")
        resolved.mkdir(parents=True, exist_ok=True)
        (resolved / "envelopes").mkdir(parents=True, exist_ok=True)

        self.storage_dir = resolved
        self.vault_id = vault_id
        self.kek_id = kek_id
        self._clock = clock
        self._db_lock = threading.Lock()
        self._doors: list[dict[str, Any]] = [copy.deepcopy(d) for d in (doors if doors is not None else DEFAULT_DOORS)]

        self._kek = bytes(kek) if kek is not None else load_or_create_kek(resolved / "vault.kek")
        session_secret = _load_or_create_secret(resolved / "session.key")

        self._db = sqlite3.connect(str(resolved / "privacy.sqlite3"), check_same_thread=False)
        self._db.execute("PRAGMA secure_delete = ON")
        self._db.executescript(_DB_SCHEMA)
        self._db.commit()

        self.webauthn = WebAuthnVerifier(
            rp_id=rp_id,
            allowed_origins=allowed_origins,
            challenge_ttl_s=challenge_ttl_s,
            session_ttl_s=session_ttl_s,
            session_secret=session_secret,
            clock=clock,
            on_credential_update=self._persist_credential,
        )
        self._load_credentials()

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        *,
        clock: Callable[[], float] = time.time,
    ) -> "PrivacyVaultService":
        rp_id = os.environ.get("JARVIS_WEBAUTHN_RP_ID") or DEFAULT_RP_ID
        raw_origins = os.environ.get("JARVIS_WEBAUTHN_ORIGINS", "").strip()
        origins: Iterable[str] = (
            [o.strip() for o in raw_origins.split(",") if o.strip()]
            if raw_origins
            else DEFAULT_ALLOWED_ORIGINS
        )
        return cls(
            settings.home.resolve() / "privacy",
            rp_id=rp_id,
            allowed_origins=origins,
            clock=clock,
        )

    def close(self) -> None:
        with self._db_lock:
            self._db.close()

    # ---- Persistence helpers ----

    def _load_credentials(self) -> None:
        with self._db_lock:
            rows = self._db.execute(
                "SELECT credential_id, public_key_sec1, sign_count, label, created_at, last_used_at FROM credentials"
            ).fetchall()
        for cred_id, pub_sec1, sign_count, label, created_at, last_used_at in rows:
            cred = self.webauthn.register_credential(
                cred_id,
                bytes(pub_sec1),
                sign_count=int(sign_count),
                label=str(label),
                persist=False,
            )
            cred.created_at = float(created_at)
            cred.last_used_at = float(last_used_at) if last_used_at is not None else None

    def _persist_credential(self, cred: PasskeyCredential) -> None:
        with self._db_lock:
            self._db.execute(
                """
                INSERT INTO credentials (credential_id, public_key_sec1, sign_count, label, created_at, last_used_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(credential_id) DO UPDATE SET
                    public_key_sec1 = excluded.public_key_sec1,
                    sign_count = excluded.sign_count,
                    label = excluded.label,
                    last_used_at = excluded.last_used_at
                """,
                (
                    cred.credential_id,
                    sqlite3.Binary(cred.public_key_sec1),
                    int(cred.sign_count),
                    cred.label,
                    float(cred.created_at),
                    cred.last_used_at,
                ),
            )
            self._db.commit()

    def _envelope_path(self, room_id: str) -> Path:
        safe = validate_room_id(room_id)
        return self.storage_dir / "envelopes" / f"{safe}.envelope.json"

    # ---- Public doors (sdt.vault-door/1) ----

    def get_doors(self, *, session_token: str | None = None) -> dict[str, Any]:
        """Return public door metadata conforming strictly to ``sdt.vault-door/1``.

        Never reads encrypted room envelopes or leaks private contents.
        Biometric doors appear ``sealed`` unless the caller presents a valid active passkey session.
        """
        active_session: UnlockSession | None = None
        if session_token:
            try:
                active_session = self.webauthn.validate_session(session_token)
            except WebAuthnSessionError:
                active_session = None

        public_doors: list[dict[str, Any]] = []
        for d in self._doors:
            entry = copy.deepcopy(d)
            if entry["type"] == "biometric":
                if active_session is not None and active_session.allows_room(entry["id"]):
                    entry["state"] = "open"
                else:
                    entry["state"] = "sealed"
            public_doors.append(entry)

        return {
            "schema": VAULT_DOOR_SCHEMA,
            "doors": public_doors,
        }

    # ---- WebAuthn ceremonies ----

    def issue_challenge(
        self,
        *,
        kind: Literal["assertion", "registration"] = "assertion",
        room_id: str | None = None,
    ) -> dict[str, Any]:
        if room_id is not None:
            validate_room_id(room_id)
        rec = self.webauthn.issue_challenge(kind=kind, room_id=room_id)
        allow_creds = [
            {"type": "public-key", "id": c.credential_id}
            for c in self.webauthn.list_credentials()
        ]
        return {
            "challenge_id": rec.challenge_id,
            "challenge": rec.challenge,
            "kind": rec.kind,
            "rp_id": self.webauthn.rp_id,
            "timeout_ms": int(self.webauthn.challenge_ttl_s * 1000),
            "expires_at": rec.expires_at,
            "user_verification": "required",
            "room_id": rec.room_id,
            "allow_credentials": allow_creds,
        }

    def register_passkey(
        self,
        credential_id: str | bytes,
        public_key: Any,
        *,
        sign_count: int = 0,
        label: str = "owner-passkey",
    ) -> PasskeyCredential:
        return self.webauthn.register_credential(
            credential_id,
            public_key,
            sign_count=sign_count,
            label=label,
        )

    def verify_registration(
        self,
        *,
        client_data_json: bytes | str,
        attestation_object: bytes | str | None = None,
        authenticator_data: bytes | str | None = None,
        label: str = "owner-passkey",
    ) -> PasskeyCredential:
        return self.webauthn.verify_registration(
            client_data_json=client_data_json,
            attestation_object=attestation_object,
            authenticator_data=authenticator_data,
            label=label,
        )

    def verify_assertion(
        self,
        *,
        credential_id: str | bytes,
        client_data_json: bytes | str,
        authenticator_data: bytes | str,
        signature: bytes | str,
        room_id: str | None = None,
    ) -> UnlockSession:
        if room_id is not None:
            validate_room_id(room_id)
        return self.webauthn.verify_assertion(
            credential_id=credential_id,
            client_data_json=client_data_json,
            authenticator_data=authenticator_data,
            signature=signature,
            room_id=room_id,
        )

    # ---- Encrypted Vault Room storage & access ----

    def store_room(
        self,
        room_id: str,
        payload: dict[str, Any],
        *,
        allow_recreate_erased: bool = False,
    ) -> VaultEnvelope:
        """Encrypt and persist a vault room's secret payload using AES-256-GCM envelope encryption."""
        safe_id = validate_room_id(room_id)
        with self._db_lock:
            erased_row = self._db.execute(
                "SELECT erased_at FROM erased_rooms WHERE room_id = ?", (safe_id,)
            ).fetchone()
            if erased_row is not None and not allow_recreate_erased:
                raise VaultErasedError(f"room {safe_id!r} was crypto-erased")

        envelope = encrypt_json(
            payload,
            kek=self._kek,
            vault_id=self.vault_id,
            room_id=safe_id,
            kek_id=self.kek_id,
        )
        raw_json = envelope.to_json()
        env_path = self._envelope_path(safe_id)
        tmp_path = env_path.with_suffix(".tmp")
        tmp_path.write_text(raw_json, encoding="utf-8")
        try:
            os.chmod(tmp_path, 0o600)
        except OSError:
            pass
        tmp_path.replace(env_path)

        now = self._clock()
        with self._db_lock:
            if allow_recreate_erased:
                self._db.execute("DELETE FROM erased_rooms WHERE room_id = ?", (safe_id,))
            self._db.execute(
                """
                INSERT INTO room_envelopes (room_id, envelope_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(room_id) DO UPDATE SET
                    envelope_json = excluded.envelope_json,
                    updated_at = excluded.updated_at
                """,
                (safe_id, raw_json, now),
            )
            self._db.commit()
        return envelope

    def _load_envelope(self, room_id: str) -> VaultEnvelope | None:
        with self._db_lock:
            row = self._db.execute(
                "SELECT envelope_json FROM room_envelopes WHERE room_id = ?", (room_id,)
            ).fetchone()
        if row is None:
            return None
        return VaultEnvelope.from_json(row[0])

    def _is_erased(self, room_id: str) -> bool:
        with self._db_lock:
            row = self._db.execute(
                "SELECT 1 FROM erased_rooms WHERE room_id = ?", (room_id,)
            ).fetchone()
        return row is not None

    def read_room(self, room_id: str, *, session_token: str | None) -> dict[str, Any]:
        """Decrypt and return a vault room's payload ONLY when backed by a valid active passkey session."""
        # Always authenticate BEFORE validating room_id, existence, or erasure (no oracle for visitors).
        self.webauthn.validate_session(session_token)
        safe_id = validate_room_id(room_id)
        session = self.webauthn.validate_session(session_token, room_id=safe_id)

        if self._is_erased(safe_id):
            raise VaultErasedError(f"vault room {safe_id!r} has been crypto-erased")

        envelope = self._load_envelope(safe_id)
        if envelope is None:
            raise RoomNotFoundError(f"vault room {safe_id!r} not found")

        payload = decrypt_json(
            envelope,
            kek=self._kek,
            expected_vault_id=self.vault_id,
            expected_room_id=safe_id,
        )
        return {
            "room_id": safe_id,
            "vault_id": self.vault_id,
            "unlocked_by": session.credential_id,
            "session_expires_at": session.expires_at,
            "payload": payload,
        }

    def lock_room(self, room_id: str, *, session_token: str | None) -> dict[str, Any]:
        """Seal a vault room immediately across active unlock sessions (requires valid passkey session)."""
        self.webauthn.validate_session(session_token)
        safe_id = validate_room_id(room_id)
        self.webauthn.validate_session(session_token, room_id=safe_id)
        locked_count = self.webauthn.lock_room(safe_id)
        return {
            "room_id": safe_id,
            "state": "sealed",
            "locked": True,
            "sessions_locked": locked_count,
        }

    def erase_room(self, room_id: str, *, session_token: str | None) -> ErasureReceipt:
        """Cryptographically erase a vault room (ADR-009 / AGENTS.md R12a).

        Requires a valid active passkey unlock session authorized for ``room_id``.
        Destroys wrapped DEK and ciphertext on disk & SQLite, locks active sessions, and logs an erasure receipt.
        """
        self.webauthn.validate_session(session_token)
        safe_id = validate_room_id(room_id)
        self.webauthn.validate_session(session_token, room_id=safe_id)

        envelope = self._load_envelope(safe_id)
        env_path = self._envelope_path(safe_id)
        now = self._clock()

        receipt = crypto_erase(
            envelope,
            vault_id=self.vault_id,
            room_id=safe_id,
            envelope_path=env_path,
            now=now,
        )

        with self._db_lock:
            self._db.execute("PRAGMA secure_delete = ON")
            self._db.execute("DELETE FROM room_envelopes WHERE room_id = ?", (safe_id,))
            self._db.execute(
                """
                INSERT INTO erased_rooms (room_id, erased_at, status)
                VALUES (?, ?, ?)
                ON CONFLICT(room_id) DO UPDATE SET
                    erased_at = excluded.erased_at,
                    status = excluded.status
                """,
                (safe_id, receipt.erased_at, receipt.status),
            )
            self._db.commit()
            # Reclaim freed pages so ciphertext bytes are scrubbed from the SQLite file as well
            self._db.execute("VACUUM")

        self.webauthn.lock_room(safe_id)
        return receipt

    def has_credentials(self) -> bool:
        return len(self.webauthn.list_credentials()) > 0
