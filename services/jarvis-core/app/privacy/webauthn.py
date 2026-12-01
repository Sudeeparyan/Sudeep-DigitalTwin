"""WebAuthn passkey registration & assertion verification (ES256 / P-256) and unlock sessions (SDT-PRV-001).

Implements real cryptographic verification using ``cryptography`` (ECDSA P-256 with SHA-256 / COSE alg -7):
- Single-use, time-bounded 32-byte challenges (``challenge_ttl_s``)
- Relying Party ID hash (``SHA-256(rp_id)``) verification
- Exact ``origin`` verification (plus rejecting ``crossOrigin: true``)
- User Presence (UP, 0x01) and User Verification (UV, 0x04) flags enforcement (``flags & 0x05 == 0x05``)
- Strictly monotonic ``sign_count`` replay protection (``new_count > stored_count``)
- Short-lived HMAC-SHA256 signed unlock session tokens with server-side revocation & per-room locking
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import struct
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Literal

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

# WebAuthn authenticatorData flag bits (W3C WebAuthn §6.1)
FLAG_UP = 0x01  # User Present
FLAG_UV = 0x04  # User Verified
FLAG_AT = 0x40  # Attested Credential Data included
FLAG_ED = 0x80  # Extension Data included
REQUIRED_ASSERTION_FLAGS = FLAG_UP | FLAG_UV  # 0x05

# COSE constants for ES256 (ECDSA w/ SHA-256 on P-256 / secp256r1)
COSE_KTY_EC2 = 2
COSE_ALG_ES256 = -7
COSE_CRV_P256 = 1

SESSION_TOKEN_PREFIX = "sdtv1"
DEFAULT_CHALLENGE_TTL_S = 60.0
DEFAULT_SESSION_TTL_S = 900.0
DEFAULT_RP_ID = "localhost"
DEFAULT_ALLOWED_ORIGINS = (
    "https://localhost",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8040",
    "http://127.0.0.1:8040",
)


class WebAuthnError(ValueError):
    """Base error for WebAuthn verification and unlock-session failures."""


class WebAuthnChallengeError(WebAuthnError):
    """Missing, expired, reused, or wrong-purpose challenge."""


class WebAuthnOriginError(WebAuthnError):
    """Origin, cross-origin, or RP ID mismatch."""


class WebAuthnFlagsError(WebAuthnError):
    """Authenticator flags did not assert required UP/UV/AT bits."""


class WebAuthnSignatureError(WebAuthnError):
    """ECDSA signature verification or payload integrity failed."""


class WebAuthnReplayError(WebAuthnError):
    """Authenticator sign_count did not strictly increase (replay or cloned authenticator)."""


class WebAuthnSessionError(WebAuthnError):
    """Unlock session token is missing, malformed, expired, revoked, or out of scope."""


# ---------------------------------------------------------------------------
# Base64url helpers
# ---------------------------------------------------------------------------


def b64url_encode(data: bytes) -> str:
    """Encode bytes to unpadded base64url ASCII string."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64url_decode(data: str | bytes) -> bytes:
    """Decode base64url string or bytes, rejecting malformed characters."""
    if isinstance(data, bytes):
        try:
            raw_str = data.decode("ascii")
        except UnicodeDecodeError as exc:
            raise WebAuthnError("base64url input must be ASCII") from exc
    elif isinstance(data, str):
        raw_str = data
    else:
        raise WebAuthnError("base64url input must be str or bytes")

    s = raw_str.strip()
    if not s:
        raise WebAuthnError("empty base64url input")
    # Reject standard base64 '+' / '/' or whitespace inside payload
    if any(c in s for c in ("+", "/", " ", "\n", "\r", "\t")):
        raise WebAuthnError("invalid base64url characters")
    rem = len(s) % 4
    if rem == 1:
        raise WebAuthnError("invalid base64url length")
    padded = s + ("=" * ((4 - rem) % 4))
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii"))
    except Exception as exc:
        raise WebAuthnError("malformed base64url data") from exc


def _to_bytes(value: bytes | str, field_name: str) -> bytes:
    if isinstance(value, (bytes, bytearray)):
        return bytes(value)
    if isinstance(value, str):
        try:
            return b64url_decode(value)
        except WebAuthnError as exc:
            raise WebAuthnError(f"invalid base64url in {field_name}: {exc}") from exc
    raise WebAuthnError(f"{field_name} must be bytes or base64url string")


# ---------------------------------------------------------------------------
# Minimal RFC 8949 CBOR encoder/decoder for WebAuthn COSE keys & attestation
# ---------------------------------------------------------------------------


def _cbor_encode_head(major: int, n: int) -> bytes:
    if n < 24:
        return bytes([(major << 5) | n])
    if n < 256:
        return bytes([(major << 5) | 24, n])
    if n < 65536:
        return struct.pack(">BH", (major << 5) | 25, n)
    if n < (1 << 32):
        return struct.pack(">BI", (major << 5) | 26, n)
    return struct.pack(">BQ", (major << 5) | 27, n)


def cbor_encode(obj: Any) -> bytes:
    """Encode a Python value (int, bytes, str, list, dict, bool, None) to CBOR."""
    if obj is None:
        return b"\xf6"
    if isinstance(obj, bool):
        return b"\xf5" if obj else b"\xf4"
    if isinstance(obj, int):
        if obj >= 0:
            return _cbor_encode_head(0, obj)
        return _cbor_encode_head(1, -1 - obj)
    if isinstance(obj, (bytes, bytearray)):
        raw = bytes(obj)
        return _cbor_encode_head(2, len(raw)) + raw
    if isinstance(obj, str):
        raw = obj.encode("utf-8")
        return _cbor_encode_head(3, len(raw)) + raw
    if isinstance(obj, (list, tuple)):
        return _cbor_encode_head(4, len(obj)) + b"".join(cbor_encode(x) for x in obj)
    if isinstance(obj, dict):
        parts = [_cbor_encode_head(5, len(obj))]
        for k, v in obj.items():
            parts.append(cbor_encode(k))
            parts.append(cbor_encode(v))
        return b"".join(parts)
    raise WebAuthnError(f"unsupported CBOR type: {type(obj).__name__}")


def _cbor_decode_item(buf: memoryview, offset: int, depth: int = 0) -> tuple[Any, int]:
    if depth > 16:
        raise WebAuthnError("CBOR nesting too deep")
    if offset >= len(buf):
        raise WebAuthnError("truncated CBOR input")
    initial = buf[offset]
    offset += 1
    major = initial >> 5
    ai = initial & 0x1F

    def _read_uint() -> tuple[int, int]:
        nonlocal offset
        if ai < 24:
            return ai, offset
        if ai == 24:
            if offset + 1 > len(buf):
                raise WebAuthnError("truncated CBOR uint8")
            val = buf[offset]
            return val, offset + 1
        if ai == 25:
            if offset + 2 > len(buf):
                raise WebAuthnError("truncated CBOR uint16")
            val = struct.unpack_from(">H", buf, offset)[0]
            return val, offset + 2
        if ai == 26:
            if offset + 4 > len(buf):
                raise WebAuthnError("truncated CBOR uint32")
            val = struct.unpack_from(">I", buf, offset)[0]
            return val, offset + 4
        if ai == 27:
            if offset + 8 > len(buf):
                raise WebAuthnError("truncated CBOR uint64")
            val = struct.unpack_from(">Q", buf, offset)[0]
            return val, offset + 8
        raise WebAuthnError(f"unsupported CBOR additional info: {ai}")

    if major == 0:
        val, offset = _read_uint()
        return val, offset
    if major == 1:
        val, offset = _read_uint()
        return -1 - val, offset
    if major == 2:
        length, offset = _read_uint()
        if offset + length > len(buf):
            raise WebAuthnError("truncated CBOR byte string")
        return bytes(buf[offset : offset + length]), offset + length
    if major == 3:
        length, offset = _read_uint()
        if offset + length > len(buf):
            raise WebAuthnError("truncated CBOR text string")
        try:
            text = bytes(buf[offset : offset + length]).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise WebAuthnError("invalid UTF-8 in CBOR text string") from exc
        return text, offset + length
    if major == 4:
        length, offset = _read_uint()
        items = []
        for _ in range(length):
            item, offset = _cbor_decode_item(buf, offset, depth + 1)
            items.append(item)
        return items, offset
    if major == 5:
        length, offset = _read_uint()
        mapping: dict[Any, Any] = {}
        for _ in range(length):
            key, offset = _cbor_decode_item(buf, offset, depth + 1)
            val, offset = _cbor_decode_item(buf, offset, depth + 1)
            mapping[key] = val
        return mapping, offset
    if major == 7:
        if ai == 20:
            return False, offset
        if ai == 21:
            return True, offset
        if ai == 22:
            return None, offset
        raise WebAuthnError(f"unsupported CBOR simple value: {ai}")
    raise WebAuthnError(f"unsupported CBOR major type: {major}")


def cbor_decode_prefix(data: bytes, offset: int = 0) -> tuple[Any, int]:
    """Decode one CBOR item starting at ``offset`` and return ``(value, next_offset)``."""
    return _cbor_decode_item(memoryview(data), offset)


def cbor_decode(data: bytes) -> Any:
    """Decode a complete CBOR buffer, rejecting trailing garbage."""
    value, end = cbor_decode_prefix(data, 0)
    if end != len(data):
        raise WebAuthnError("trailing bytes after CBOR object")
    return value


# ---------------------------------------------------------------------------
# P-256 / COSE ES256 key conversion helpers
# ---------------------------------------------------------------------------


def encode_cose_es256_key(public_key: ec.EllipticCurvePublicKey) -> bytes:
    """Encode a P-256 public key as a COSE_Key CBOR map (alg=-7 ES256, crv=1 P-256)."""
    if not isinstance(public_key.curve, ec.SECP256R1):
        raise WebAuthnError("only P-256 (SECP256R1) keys are supported for ES256")
    nums = public_key.public_numbers()
    x = nums.x.to_bytes(32, "big")
    y = nums.y.to_bytes(32, "big")
    return cbor_encode({1: COSE_KTY_EC2, 3: COSE_ALG_ES256, -1: COSE_CRV_P256, -2: x, -3: y})


def decode_cose_es256_key(cbor_bytes: bytes) -> ec.EllipticCurvePublicKey:
    """Decode a COSE_Key CBOR map into a validated P-256 public key."""
    cose = cbor_decode(cbor_bytes)
    return cose_map_to_p256_public_key(cose)


def cose_map_to_p256_public_key(cose: Any) -> ec.EllipticCurvePublicKey:
    """Validate a decoded COSE_Key map (ES256 / P-256) and construct an EllipticCurvePublicKey."""
    if not isinstance(cose, dict):
        raise WebAuthnError("COSE_Key must be a CBOR map")
    if cose.get(1) != COSE_KTY_EC2:
        raise WebAuthnError(f"unsupported COSE key type: {cose.get(1)!r} (expected EC2=2)")
    if cose.get(3) != COSE_ALG_ES256:
        raise WebAuthnError(f"unsupported COSE algorithm: {cose.get(3)!r} (expected ES256=-7)")
    if cose.get(-1) != COSE_CRV_P256:
        raise WebAuthnError(f"unsupported COSE curve: {cose.get(-1)!r} (expected P-256=1)")
    x = cose.get(-2)
    y = cose.get(-3)
    if not isinstance(x, bytes) or len(x) != 32 or not isinstance(y, bytes) or len(y) != 32:
        raise WebAuthnError("COSE P-256 key requires 32-byte x and y coordinates")
    try:
        return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b"\x04" + x + y)
    except ValueError as exc:
        raise WebAuthnError(f"invalid P-256 curve point: {exc}") from exc


def public_key_to_sec1(public_key: ec.EllipticCurvePublicKey) -> bytes:
    """Serialize a P-256 public key to 65-byte uncompressed SEC1 point (0x04 || X || Y)."""
    if not isinstance(public_key.curve, ec.SECP256R1):
        raise WebAuthnError("only P-256 (SECP256R1) keys are supported")
    return public_key.public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )


def load_p256_public_key(
    key: ec.EllipticCurvePublicKey | bytes | str | dict[str, Any],
) -> ec.EllipticCurvePublicKey:
    """Load a P-256 public key from EllipticCurvePublicKey, SEC1, DER SPKI, COSE CBOR, base64url, or JWK."""
    if isinstance(key, ec.EllipticCurvePublicKey):
        if not isinstance(key.curve, ec.SECP256R1):
            raise WebAuthnError("public key must use P-256 (SECP256R1)")
        return key
    if isinstance(key, dict):
        if key.get("kty") == "EC" and key.get("crv") == "P-256":
            x = b64url_decode(key["x"])
            y = b64url_decode(key["y"])
            if len(x) != 32 or len(y) != 32:
                raise WebAuthnError("JWK P-256 coordinates must be 32 bytes each")
            try:
                return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b"\x04" + x + y)
            except ValueError as exc:
                raise WebAuthnError(f"invalid JWK P-256 point: {exc}") from exc
        return cose_map_to_p256_public_key(key)
    raw = _to_bytes(key, "public_key")
    # 1) Uncompressed SEC1 point (65 bytes starting with 0x04)
    if len(raw) == 65 and raw[0] == 0x04:
        try:
            return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw)
        except ValueError as exc:
            raise WebAuthnError(f"invalid SEC1 P-256 point: {exc}") from exc
    # 2) COSE CBOR map (starts with major type 5 -> 0xa0..0xbf)
    if raw and (raw[0] >> 5) == 5:
        return decode_cose_es256_key(raw)
    # 3) DER SubjectPublicKeyInfo
    try:
        loaded = serialization.load_der_public_key(raw)
    except Exception as exc:
        raise WebAuthnError("unrecognized P-256 public key encoding") from exc
    if not isinstance(loaded, ec.EllipticCurvePublicKey) or not isinstance(loaded.curve, ec.SECP256R1):
        raise WebAuthnError("SPKI public key must be ECDSA P-256 (SECP256R1)")
    return loaded


# ---------------------------------------------------------------------------
# AuthenticatorData parsing
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ParsedAuthenticatorData:
    rp_id_hash: bytes
    flags: int
    sign_count: int
    aaguid: bytes | None = None
    credential_id: bytes | None = None
    credential_public_key: ec.EllipticCurvePublicKey | None = None

    @property
    def user_present(self) -> bool:
        return bool(self.flags & FLAG_UP)

    @property
    def user_verified(self) -> bool:
        return bool(self.flags & FLAG_UV)

    @property
    def has_attested_credential_data(self) -> bool:
        return bool(self.flags & FLAG_AT)


def parse_authenticator_data(raw: bytes, *, require_attested: bool = False) -> ParsedAuthenticatorData:
    """Parse W3C WebAuthn authenticatorData bytes."""
    if len(raw) < 37:
        raise WebAuthnError(f"authenticatorData too short ({len(raw)} bytes; minimum 37)")
    rp_id_hash = raw[:32]
    flags = raw[32]
    sign_count = struct.unpack(">I", raw[33:37])[0]

    aaguid = None
    credential_id = None
    credential_public_key = None

    if flags & FLAG_AT:
        if len(raw) < 55:
            raise WebAuthnError("attested credential data truncated before credentialIdLength")
        aaguid = raw[37:53]
        cred_id_len = struct.unpack(">H", raw[53:55])[0]
        if cred_id_len == 0 or 55 + cred_id_len >= len(raw):
            raise WebAuthnError("attested credential data truncated in credentialId or publicKey")
        credential_id = raw[55 : 55 + cred_id_len]
        cose_offset = 55 + cred_id_len
        cose_map, next_offset = cbor_decode_prefix(raw, cose_offset)
        credential_public_key = cose_map_to_p256_public_key(cose_map)
        # If extensions flag is not set, there should not be trailing garbage
        if not (flags & FLAG_ED) and next_offset != len(raw):
            raise WebAuthnError("unexpected trailing bytes in authenticatorData")
    elif require_attested:
        raise WebAuthnFlagsError("registration requires AT flag (0x40) with attested credential data")

    return ParsedAuthenticatorData(
        rp_id_hash=rp_id_hash,
        flags=flags,
        sign_count=sign_count,
        aaguid=aaguid,
        credential_id=credential_id,
        credential_public_key=credential_public_key,
    )


# ---------------------------------------------------------------------------
# Data models: Credential, Challenge, Session
# ---------------------------------------------------------------------------


@dataclass
class PasskeyCredential:
    credential_id: str
    public_key_sec1: bytes
    sign_count: int = 0
    label: str = "owner-passkey"
    created_at: float = 0.0
    last_used_at: float | None = None

    def public_key(self) -> ec.EllipticCurvePublicKey:
        return load_p256_public_key(self.public_key_sec1)


@dataclass(frozen=True)
class ChallengeRecord:
    challenge_id: str
    challenge: str  # base64url(32 random bytes)
    kind: Literal["assertion", "registration"]
    room_id: str | None
    issued_at: float
    expires_at: float


@dataclass
class UnlockSession:
    session_id: str
    token: str
    credential_id: str
    rooms: tuple[str, ...]  # ("*",) means all owner vault rooms, or explicit room_id tuple
    issued_at: float
    expires_at: float
    sign_count: int
    revoked: bool = False
    locked_rooms: set[str] = field(default_factory=set)

    def allows_room(self, room_id: str) -> bool:
        if self.revoked or room_id in self.locked_rooms:
            return False
        return "*" in self.rooms or room_id in self.rooms


# ---------------------------------------------------------------------------
# WebAuthn Verifier
# ---------------------------------------------------------------------------


class WebAuthnVerifier:
    """Stateful ES256 WebAuthn registration/assertion verifier and unlock-session issuer."""

    def __init__(
        self,
        *,
        rp_id: str = DEFAULT_RP_ID,
        allowed_origins: Iterable[str] = DEFAULT_ALLOWED_ORIGINS,
        challenge_ttl_s: float = DEFAULT_CHALLENGE_TTL_S,
        session_ttl_s: float = DEFAULT_SESSION_TTL_S,
        session_secret: bytes | None = None,
        clock: Callable[[], float] = time.time,
        on_credential_update: Callable[[PasskeyCredential], None] | None = None,
    ) -> None:
        if not rp_id or not rp_id.strip():
            raise ValueError("rp_id must be non-empty")
        origins = tuple(dict.fromkeys(o.strip() for o in allowed_origins if o and o.strip() and o.strip() != "*"))
        if not origins:
            raise ValueError("at least one explicit allowed origin is required (wildcard '*' is forbidden)")
        if challenge_ttl_s <= 0:
            raise ValueError("challenge_ttl_s must be positive")
        if session_ttl_s <= 0:
            raise ValueError("session_ttl_s must be positive")

        self.rp_id = rp_id.strip()
        self._rp_id_hash = hashlib.sha256(self.rp_id.encode("utf-8")).digest()
        self.allowed_origins = origins
        self.challenge_ttl_s = float(challenge_ttl_s)
        self.session_ttl_s = float(session_ttl_s)
        self._session_secret = session_secret if session_secret is not None else secrets.token_bytes(32)
        if len(self._session_secret) < 32:
            raise ValueError("session_secret must be at least 32 bytes")
        self._clock = clock
        self._on_credential_update = on_credential_update

        self._lock = threading.Lock()
        self._credentials: dict[str, PasskeyCredential] = {}
        self._challenges: dict[str, ChallengeRecord] = {}  # keyed by base64url challenge string
        self._sessions: dict[str, UnlockSession] = {}  # keyed by session_id

    # ---- Credentials ----

    def register_credential(
        self,
        credential_id: str | bytes,
        public_key: ec.EllipticCurvePublicKey | bytes | str | dict[str, Any],
        *,
        sign_count: int = 0,
        label: str = "owner-passkey",
        persist: bool = True,
    ) -> PasskeyCredential:
        """Register (or load) a P-256 passkey credential."""
        cred_id = b64url_encode(credential_id) if isinstance(credential_id, (bytes, bytearray)) else str(credential_id).strip()
        if not cred_id:
            raise WebAuthnError("credential_id must be non-empty")
        if sign_count < 0 or sign_count > 0xFFFFFFFF:
            raise WebAuthnError("sign_count must be a uint32")
        pub = load_p256_public_key(public_key)
        cred = PasskeyCredential(
            credential_id=cred_id,
            public_key_sec1=public_key_to_sec1(pub),
            sign_count=int(sign_count),
            label=label,
            created_at=self._clock(),
        )
        with self._lock:
            self._credentials[cred_id] = cred
        if persist and self._on_credential_update is not None:
            self._on_credential_update(cred)
        return cred

    def list_credentials(self) -> list[PasskeyCredential]:
        with self._lock:
            return list(self._credentials.values())

    def get_credential(self, credential_id: str) -> PasskeyCredential | None:
        with self._lock:
            return self._credentials.get(credential_id)

    # ---- Challenges ----

    def _prune_locked(self, now: float) -> None:
        expired_ch = [k for k, rec in self._challenges.items() if now > rec.expires_at]
        for k in expired_ch:
            self._challenges.pop(k, None)
        expired_sess = [sid for sid, sess in self._sessions.items() if now > sess.expires_at]
        for sid in expired_sess:
            self._sessions.pop(sid, None)

    def issue_challenge(
        self,
        *,
        kind: Literal["assertion", "registration"] = "assertion",
        room_id: str | None = None,
    ) -> ChallengeRecord:
        """Issue a fresh 32-byte single-use WebAuthn challenge bounded by ``challenge_ttl_s``."""
        if kind not in ("assertion", "registration"):
            raise WebAuthnChallengeError(f"unsupported challenge kind: {kind!r}")
        now = self._clock()
        challenge_b64 = b64url_encode(secrets.token_bytes(32))
        record = ChallengeRecord(
            challenge_id=b64url_encode(secrets.token_bytes(16)),
            challenge=challenge_b64,
            kind=kind,
            room_id=room_id,
            issued_at=now,
            expires_at=now + self.challenge_ttl_s,
        )
        with self._lock:
            self._prune_locked(now)
            self._challenges[challenge_b64] = record
        return record

    def _consume_challenge(
        self,
        challenge_str: str,
        *,
        expected_kind: Literal["assertion", "registration"],
        requested_room_id: str | None = None,
    ) -> ChallengeRecord:
        now = self._clock()
        with self._lock:
            # Find matching challenge in constant time over pending challenges (small set)
            matched_key: str | None = None
            for key in list(self._challenges.keys()):
                if hmac.compare_digest(key.encode("ascii"), challenge_str.encode("ascii", errors="ignore")):
                    matched_key = key
                    break
            if matched_key is None:
                raise WebAuthnChallengeError("unknown, expired, or already used challenge")
            record = self._challenges.pop(matched_key)

        if now > record.expires_at:
            raise WebAuthnChallengeError("challenge expired")
        if record.kind != expected_kind:
            raise WebAuthnChallengeError(f"challenge kind mismatch: expected {expected_kind}, got {record.kind}")
        if requested_room_id is not None and record.room_id is not None and requested_room_id != record.room_id:
            raise WebAuthnChallengeError("challenge is scoped to a different vault room")
        return record

    # ---- ClientDataJSON & AuthData verification ----

    def _verify_client_data(
        self,
        client_data_bytes: bytes,
        *,
        expected_type: Literal["webauthn.get", "webauthn.create"],
        expected_kind: Literal["assertion", "registration"],
        requested_room_id: str | None = None,
    ) -> tuple[dict[str, Any], ChallengeRecord]:
        try:
            client_data = json.loads(client_data_bytes.decode("utf-8"))
        except Exception as exc:
            raise WebAuthnSignatureError("clientDataJSON is not valid UTF-8 JSON") from exc
        if not isinstance(client_data, dict):
            raise WebAuthnSignatureError("clientDataJSON must be a JSON object")

        cd_type = client_data.get("type")
        if cd_type != expected_type:
            raise WebAuthnSignatureError(f"invalid clientDataJSON type: expected {expected_type!r}, got {cd_type!r}")

        if client_data.get("crossOrigin") is True:
            raise WebAuthnOriginError("cross-origin WebAuthn ceremonies are rejected")

        origin = client_data.get("origin")
        if not isinstance(origin, str) or origin not in self.allowed_origins:
            raise WebAuthnOriginError(f"origin not allowed: {origin!r}")

        challenge_str = client_data.get("challenge")
        if not isinstance(challenge_str, str) or not challenge_str:
            raise WebAuthnChallengeError("clientDataJSON missing challenge")

        record = self._consume_challenge(
            challenge_str,
            expected_kind=expected_kind,
            requested_room_id=requested_room_id,
        )
        return client_data, record

    def _verify_rp_and_flags(self, parsed: ParsedAuthenticatorData) -> None:
        if not hmac.compare_digest(parsed.rp_id_hash, self._rp_id_hash):
            raise WebAuthnOriginError("authenticatorData rpIdHash does not match configured rp_id")
        if (parsed.flags & REQUIRED_ASSERTION_FLAGS) != REQUIRED_ASSERTION_FLAGS:
            missing = []
            if not parsed.user_present:
                missing.append("UP(0x01)")
            if not parsed.user_verified:
                missing.append("UV(0x04)")
            raise WebAuthnFlagsError(f"required authenticator flags missing: {', '.join(missing)}")

    # ---- Registration verification ----

    def verify_registration(
        self,
        *,
        client_data_json: bytes | str,
        attestation_object: bytes | str | None = None,
        authenticator_data: bytes | str | None = None,
        label: str = "owner-passkey",
    ) -> PasskeyCredential:
        """Verify a WebAuthn registration ceremony (ES256 / P-256) and store the passkey credential."""
        cd_bytes = _to_bytes(client_data_json, "client_data_json")
        self._verify_client_data(
            cd_bytes,
            expected_type="webauthn.create",
            expected_kind="registration",
        )

        att_fmt = "none"
        att_stmt: dict[str, Any] = {}
        if attestation_object is not None:
            att_bytes = _to_bytes(attestation_object, "attestation_object")
            decoded = cbor_decode(att_bytes)
            if not isinstance(decoded, dict) or not isinstance(decoded.get("authData"), bytes):
                raise WebAuthnError("attestationObject must be a CBOR map containing authData bytes")
            auth_bytes = decoded["authData"]
            att_fmt = str(decoded.get("fmt", "none"))
            raw_stmt = decoded.get("attStmt", {})
            if isinstance(raw_stmt, dict):
                att_stmt = raw_stmt
        elif authenticator_data is not None:
            auth_bytes = _to_bytes(authenticator_data, "authenticator_data")
        else:
            raise WebAuthnError("either attestation_object or authenticator_data is required")

        parsed = parse_authenticator_data(auth_bytes, require_attested=True)
        self._verify_rp_and_flags(parsed)

        assert parsed.credential_id is not None and parsed.credential_public_key is not None

        # Verify self-attestation if packed format includes a signature
        if att_fmt == "packed" and "sig" in att_stmt:
            alg = att_stmt.get("alg")
            sig = att_stmt.get("sig")
            if alg != COSE_ALG_ES256 or not isinstance(sig, bytes):
                raise WebAuthnSignatureError("packed attestation must use ES256 (-7) with bytes signature")
            signed_data = auth_bytes + hashlib.sha256(cd_bytes).digest()
            try:
                parsed.credential_public_key.verify(sig, signed_data, ec.ECDSA(hashes.SHA256()))
            except InvalidSignature as exc:
                raise WebAuthnSignatureError("invalid packed attestation signature") from exc
        elif att_fmt not in ("none", "packed"):
            raise WebAuthnError(f"unsupported attestation format: {att_fmt!r}")

        return self.register_credential(
            parsed.credential_id,
            parsed.credential_public_key,
            sign_count=parsed.sign_count,
            label=label,
        )

    # ---- Assertion verification & Session token issuance ----

    def verify_assertion(
        self,
        *,
        credential_id: str | bytes,
        client_data_json: bytes | str,
        authenticator_data: bytes | str,
        signature: bytes | str,
        room_id: str | None = None,
    ) -> UnlockSession:
        """Verify an ES256 WebAuthn assertion and issue a short-lived scoped unlock session.

        Checks performed:
        1. ``clientDataJSON`` type == ``webauthn.get``, exact ``origin``, ``crossOrigin`` != True
        2. Single-use, non-expired challenge bound to assertion kind and optional room scope
        3. Registered credential lookup
        4. ``authenticatorData`` ``rpIdHash == SHA-256(rp_id)`` and ``flags & 0x05 == 0x05`` (UP + UV)
        5. ECDSA P-256 SHA-256 DER signature over ``authenticatorData || SHA-256(clientDataJSON)``
        6. Strictly monotonic ``sign_count`` (``new_count > stored_count``) replay protection
        """
        cred_id = b64url_encode(credential_id) if isinstance(credential_id, (bytes, bytearray)) else str(credential_id).strip()
        cd_bytes = _to_bytes(client_data_json, "client_data_json")
        auth_bytes = _to_bytes(authenticator_data, "authenticator_data")
        sig_bytes = _to_bytes(signature, "signature")

        # 1 & 2. Verify clientDataJSON and consume single-use challenge
        _, challenge_rec = self._verify_client_data(
            cd_bytes,
            expected_type="webauthn.get",
            expected_kind="assertion",
            requested_room_id=room_id,
        )

        # 3. Lookup credential
        with self._lock:
            cred = self._credentials.get(cred_id)
        if cred is None:
            raise WebAuthnSignatureError("unknown passkey credential")

        # 4. Parse authenticatorData, verify rpIdHash and UP/UV flags
        parsed = parse_authenticator_data(auth_bytes, require_attested=False)
        self._verify_rp_and_flags(parsed)

        # 5. Verify ECDSA P-256 SHA-256 signature over authData || SHA-256(clientDataJSON)
        client_data_hash = hashlib.sha256(cd_bytes).digest()
        signed_data = auth_bytes + client_data_hash
        try:
            cred.public_key().verify(sig_bytes, signed_data, ec.ECDSA(hashes.SHA256()))
        except InvalidSignature as exc:
            raise WebAuthnSignatureError("invalid ES256 assertion signature") from exc

        # 6. Strictly monotonic sign_count replay protection (new_count > stored_count)
        now = self._clock()
        with self._lock:
            live_cred = self._credentials.get(cred_id)
            if live_cred is None:
                raise WebAuthnSignatureError("passkey credential was removed")
            if parsed.sign_count <= live_cred.sign_count:
                raise WebAuthnReplayError(
                    f"replayed assertion rejected: sign_count {parsed.sign_count} <= stored {live_cred.sign_count}"
                )
            live_cred.sign_count = parsed.sign_count
            live_cred.last_used_at = now
            updated_cred = live_cred

        if self._on_credential_update is not None:
            self._on_credential_update(updated_cred)

        # 7. Issue short-lived HMAC-signed unlock session token
        effective_room = room_id or challenge_rec.room_id
        rooms = (effective_room,) if effective_room is not None else ("*",)
        return self._create_session(cred_id, rooms=rooms, sign_count=parsed.sign_count, now=now)

    def _sign_session_payload(self, payload_b64: str) -> str:
        mac = hmac.new(self._session_secret, f"{SESSION_TOKEN_PREFIX}.{payload_b64}".encode("ascii"), hashlib.sha256)
        return b64url_encode(mac.digest())

    def _create_session(
        self,
        credential_id: str,
        *,
        rooms: tuple[str, ...],
        sign_count: int,
        now: float,
    ) -> UnlockSession:
        session_id = b64url_encode(secrets.token_bytes(16))
        expires_at = now + self.session_ttl_s
        payload = {
            "v": 1,
            "sid": session_id,
            "cid": credential_id,
            "rooms": list(rooms),
            "iat": round(now, 3),
            "exp": round(expires_at, 3),
        }
        payload_b64 = b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
        sig_b64 = self._sign_session_payload(payload_b64)
        token = f"{SESSION_TOKEN_PREFIX}.{payload_b64}.{sig_b64}"
        session = UnlockSession(
            session_id=session_id,
            token=token,
            credential_id=credential_id,
            rooms=rooms,
            issued_at=now,
            expires_at=expires_at,
            sign_count=sign_count,
        )
        with self._lock:
            self._prune_locked(now)
            self._sessions[session_id] = session
        return session

    def validate_session(self, token: str | None, *, room_id: str | None = None) -> UnlockSession:
        """Validate an HMAC-signed unlock session token against expiry, revocation, and optional room scope."""
        if not token or not isinstance(token, str):
            raise WebAuthnSessionError("passkey unlock session required")
        parts = token.strip().split(".")
        if len(parts) != 3 or parts[0] != SESSION_TOKEN_PREFIX:
            raise WebAuthnSessionError("malformed unlock session token")
        _, payload_b64, sig_b64 = parts
        expected_sig = self._sign_session_payload(payload_b64)
        if not hmac.compare_digest(sig_b64.encode("ascii", errors="ignore"), expected_sig.encode("ascii")):
            raise WebAuthnSessionError("invalid unlock session signature")

        try:
            payload = json.loads(b64url_decode(payload_b64).decode("utf-8"))
        except Exception as exc:
            raise WebAuthnSessionError("corrupted unlock session payload") from exc

        sid = payload.get("sid")
        exp = payload.get("exp")
        cid = payload.get("cid")
        if not isinstance(sid, str) or not isinstance(exp, (int, float)) or not isinstance(cid, str):
            raise WebAuthnSessionError("incomplete unlock session payload")

        now = self._clock()
        if now > float(exp):
            with self._lock:
                self._sessions.pop(sid, None)
            raise WebAuthnSessionError("unlock session expired")

        with self._lock:
            session = self._sessions.get(sid)
            if session is None or session.revoked:
                raise WebAuthnSessionError("unlock session revoked or unknown")
            if not hmac.compare_digest(session.token.encode("ascii"), token.strip().encode("ascii")):
                raise WebAuthnSessionError("unlock session token mismatch")
            if now > session.expires_at:
                self._sessions.pop(sid, None)
                raise WebAuthnSessionError("unlock session expired")
            if room_id is not None and not session.allows_room(room_id):
                raise WebAuthnSessionError(f"unlock session does not authorize room {room_id!r}")
            return session

    def lock_room(self, room_id: str, *, session_id: str | None = None) -> int:
        """Lock ``room_id`` on the given session (or across all active sessions if ``session_id`` is None)."""
        count = 0
        with self._lock:
            for sid, sess in list(self._sessions.items()):
                if session_id is not None and sid != session_id:
                    continue
                if sess.allows_room(room_id):
                    sess.locked_rooms.add(room_id)
                    count += 1
        return count

    def revoke_session(self, session_id: str) -> bool:
        """Revoke a specific unlock session immediately."""
        with self._lock:
            sess = self._sessions.pop(session_id, None)
            if sess is not None:
                sess.revoked = True
                return True
            return False

    def revoke_all_sessions(self) -> int:
        """Revoke all active unlock sessions."""
        with self._lock:
            count = len(self._sessions)
            for sess in self._sessions.values():
                sess.revoked = True
            self._sessions.clear()
            return count
