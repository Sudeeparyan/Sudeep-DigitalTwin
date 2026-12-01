"""WebAuthn ES256 passkeys + AES-256-GCM Privacy Vault tests (SDT-PRV-001).

Uses real ECDSA P-256 (secp256r1) keypairs, authentic WebAuthn authenticatorData + clientDataJSON +
COSE ES256 keys + DER ECDSA signatures, and verifies:
- Full registration and assertion unlock flows
- Public /doors metadata conformance to sdt.vault-door/1 with zero secret leakage
- Rejection (401/403) of unauthenticated, expired, wrong-origin, wrong-RP-ID, bad-flags,
  tampered clientData/signature, and replayed (non-monotonic sign_count) assertions
- AES-256-GCM envelope encryption, AAD binding (vault_id + room_id), KEK rotation,
  room locking, and cryptographic erasure (ADR-009 / R12a)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import struct
import sys
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.launcher import build_app
from app.core.settings import REPO_ROOT
from app.privacy.routes import SESSION_COOKIE, SESSION_HEADER, register
from app.privacy.service import PrivacyVaultService
from app.privacy.vault_crypto import (
    VaultCryptoError,
    VaultEnvelope,
    VaultErasedError,
    crypto_erase,
    decrypt_envelope,
    decrypt_json,
    encrypt_envelope,
    encrypt_json,
    generate_key,
    rotate_kek,
)
from app.privacy.webauthn import (
    COSE_ALG_ES256,
    FLAG_AT,
    FLAG_UP,
    FLAG_UV,
    WebAuthnReplayError,
    b64url_encode,
    cbor_encode,
    encode_cose_es256_key,
)
from app.providers.errors import TierUnavailable
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier

from conftest import FakeEngine

LOOPBACK = ("127.0.0.1", 50000)
RP_ID = "localhost"
ORIGIN = "https://localhost"


class FakeClock:
    def __init__(self, start: float = 1_750_000_000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


# ---------------------------------------------------------------------------
# Authentic WebAuthn P-256 / ES256 ceremony builders
# ---------------------------------------------------------------------------


def build_client_data(
    *,
    challenge: str,
    ceremony_type: str = "webauthn.get",
    origin: str = ORIGIN,
    cross_origin: bool = False,
) -> bytes:
    payload = {
        "type": ceremony_type,
        "challenge": challenge,
        "origin": origin,
        "crossOrigin": cross_origin,
    }
    return json.dumps(payload, separators=(",", ":")).encode("utf-8")


def build_registration_ceremony(
    private_key: ec.EllipticCurvePrivateKey,
    *,
    credential_id: bytes,
    challenge: str,
    rp_id: str = RP_ID,
    origin: str = ORIGIN,
    flags: int = FLAG_UP | FLAG_UV | FLAG_AT,
    sign_count: int = 0,
    fmt: str = "none",
) -> dict[str, str]:
    rp_id_hash = hashlib.sha256(rp_id.encode("utf-8")).digest()
    aaguid = b"\x00" * 16
    cose_pub = encode_cose_es256_key(private_key.public_key())
    auth_data = (
        rp_id_hash
        + bytes([flags])
        + struct.pack(">I", sign_count)
        + aaguid
        + struct.pack(">H", len(credential_id))
        + credential_id
        + cose_pub
    )
    client_data = build_client_data(challenge=challenge, ceremony_type="webauthn.create", origin=origin)
    att_stmt: dict[str, Any] = {}
    if fmt == "packed":
        signed = auth_data + hashlib.sha256(client_data).digest()
        sig = private_key.sign(signed, ec.ECDSA(hashes.SHA256()))
        att_stmt = {"alg": COSE_ALG_ES256, "sig": sig}
    att_obj = cbor_encode({"fmt": fmt, "attStmt": att_stmt, "authData": auth_data})
    return {
        "client_data_json": b64url_encode(client_data),
        "attestation_object": b64url_encode(att_obj),
        "authenticator_data": b64url_encode(auth_data),
    }


def build_assertion_ceremony(
    private_key: ec.EllipticCurvePrivateKey,
    *,
    credential_id: str,
    challenge: str,
    sign_count: int,
    rp_id: str = RP_ID,
    origin: str = ORIGIN,
    flags: int = FLAG_UP | FLAG_UV,
    cross_origin: bool = False,
    ceremony_type: str = "webauthn.get",
    room_id: str | None = None,
) -> dict[str, Any]:
    rp_id_hash = hashlib.sha256(rp_id.encode("utf-8")).digest()
    auth_data = rp_id_hash + bytes([flags]) + struct.pack(">I", sign_count)
    client_data = build_client_data(
        challenge=challenge,
        ceremony_type=ceremony_type,
        origin=origin,
        cross_origin=cross_origin,
    )
    signed = auth_data + hashlib.sha256(client_data).digest()
    signature = private_key.sign(signed, ec.ECDSA(hashes.SHA256()))
    body: dict[str, Any] = {
        "credential_id": credential_id,
        "client_data_json": b64url_encode(client_data),
        "authenticator_data": b64url_encode(auth_data),
        "signature": b64url_encode(signature),
    }
    if room_id is not None:
        body["room_id"] = room_id
    return body


def load_vault_door_model():
    """Load the generated Pydantic VaultDoor contract model from packages/world-data/generated/py/vault_door.py."""
    mod_path = REPO_ROOT / "packages" / "world-data" / "generated" / "py" / "vault_door.py"
    spec = importlib.util.spec_from_file_location("sdt_vault_door_contract", mod_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.VaultDoor


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def keypair() -> tuple[ec.EllipticCurvePrivateKey, str]:
    priv = ec.generate_private_key(ec.SECP256R1())
    cred_id = b64url_encode(b"passkey-owner-device-001")
    return priv, cred_id


@pytest.fixture
def privacy_app(tmp_path, clock, keypair):
    priv, cred_id = keypair
    svc = PrivacyVaultService(
        tmp_path / "privacy-store",
        rp_id=RP_ID,
        allowed_origins=(ORIGIN,),
        challenge_ttl_s=60.0,
        session_ttl_s=300.0,
        clock=clock,
    )
    svc.register_passkey(cred_id, priv.public_key(), sign_count=0, label="primary-yubikey")
    svc.store_room(
        "owner-vault",
        {
            "title": "Owner Command Vault",
            "secret_marker": "VAULT-SECRET-ALPHA-9482",
            "entries": [{"id": "blueprint-1", "summary": "Encrypted architecture roadmap"}],
        },
    )
    svc.store_room(
        "second-brain-vault",
        {
            "title": "Second Brain Encrypted Archive",
            "secret_marker": "VAULT-SECRET-BETA-7319",
            "entries": [{"id": "journal-1", "summary": "Private reflection record"}],
        },
    )

    app = FastAPI()
    register(app, service=svc)
    client = TestClient(app, client=LOOPBACK)
    yield client, svc, priv, cred_id, clock
    svc.close()


# ---------------------------------------------------------------------------
# 1. Public /doors metadata & sdt.vault-door/1 contract
# ---------------------------------------------------------------------------


def test_doors_endpoint_matches_schema_and_never_leaks_room_secrets(privacy_app):
    client, svc, priv, cred_id, _ = privacy_app
    VaultDoor = load_vault_door_model()

    r = client.get("/v1/jarvis/privacy/doors")
    assert r.status_code == 200, r.text
    raw_text = r.text
    assert "VAULT-SECRET-ALPHA-9482" not in raw_text
    assert "VAULT-SECRET-BETA-7319" not in raw_text
    assert "blueprint-1" not in raw_text
    assert "ciphertext" not in raw_text
    assert "wrapped_dek" not in raw_text

    doc = r.json()
    validated = VaultDoor.model_validate(doc)
    assert validated.schema_ == "sdt.vault-door/1"
    biometric_doors = [d for d in validated.doors if d.type == "biometric"]
    assert len(biometric_doors) >= 2
    assert all(d.state == "sealed" for d in biometric_doors)
    assert all(d.rule.kind == "owner-passkey" for d in biometric_doors)

    # After valid passkey unlock, authorized biometric doors reflect open state, still with zero secret content
    ch = client.post("/v1/jarvis/privacy/webauthn/challenge", json={"room_id": "owner-vault"}).json()["challenge"]
    assertion = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch, sign_count=1, room_id="owner-vault")
    v = client.post("/v1/jarvis/privacy/webauthn/verify", json=assertion)
    assert v.status_code == 200, v.text
    token = v.json()["session_token"]

    r_open = client.get("/v1/jarvis/privacy/doors", headers={SESSION_HEADER: token})
    assert r_open.status_code == 200
    assert "VAULT-SECRET-ALPHA-9482" not in r_open.text
    validated_open = VaultDoor.model_validate(r_open.json())
    by_id = {d.id: d.state for d in validated_open.doors}
    assert by_id["owner-vault"] == "open"
    assert by_id["second-brain-vault"] == "sealed"


# ---------------------------------------------------------------------------
# 2. Valid WebAuthn registration & assertion unlock
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fmt", ["none", "packed"])
def test_webauthn_registration_and_subsequent_assertion_unlock(tmp_path, clock, fmt):
    svc = PrivacyVaultService(
        tmp_path / f"reg-{fmt}",
        rp_id=RP_ID,
        allowed_origins=(ORIGIN,),
        clock=clock,
    )
    svc.store_room("owner-vault", {"note": f"registered-via-{fmt}"})
    app = FastAPI()
    register(app, service=svc)
    c = TestClient(app, client=LOOPBACK)

    try:
        # Registration ceremony
        reg_ch = c.post("/v1/jarvis/privacy/webauthn/challenge", json={"kind": "registration"}).json()["challenge"]
        priv = ec.generate_private_key(ec.SECP256R1())
        cred_raw = f"device-cred-{fmt}".encode("utf-8")
        reg_payload = build_registration_ceremony(
            priv, credential_id=cred_raw, challenge=reg_ch, sign_count=5, fmt=fmt
        )
        reg_resp = c.post(
            "/v1/jarvis/privacy/webauthn/register",
            json={
                "client_data_json": reg_payload["client_data_json"],
                "attestation_object": reg_payload["attestation_object"],
                "label": f"hardware-{fmt}",
            },
        )
        assert reg_resp.status_code == 201, reg_resp.text
        cred_id = reg_resp.json()["credential_id"]
        assert cred_id == b64url_encode(cred_raw)
        assert reg_resp.json()["sign_count"] == 5

        # Assertion with sign_count=5 must be rejected (not strictly greater)
        ch1 = c.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
        a_same = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch1, sign_count=5)
        assert c.post("/v1/jarvis/privacy/webauthn/verify", json=a_same).status_code == 403

        # Assertion with sign_count=6 unlocks the encrypted room
        ch2 = c.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
        a_ok = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch2, sign_count=6)
        v = c.post("/v1/jarvis/privacy/webauthn/verify", json=a_ok)
        assert v.status_code == 200, v.text
        assert v.headers.get("cache-control") == "no-store"
        # HttpOnly cookie is set automatically on TestClient too
        assert SESSION_COOKIE in v.cookies

        # Works via HttpOnly cookie
        room_cookie = c.get("/v1/jarvis/privacy/rooms/owner-vault")
        assert room_cookie.status_code == 200, room_cookie.text
        assert room_cookie.json()["payload"] == {"note": f"registered-via-{fmt}"}

        # Works via explicit X-Vault-Session header without cookies
        c_no_cookie = TestClient(app, client=LOOPBACK)
        room_hdr = c_no_cookie.get(
            "/v1/jarvis/privacy/rooms/owner-vault",
            headers={SESSION_HEADER: v.json()["session_token"]},
        )
        assert room_hdr.status_code == 200
        assert room_hdr.json()["payload"] == {"note": f"registered-via-{fmt}"}
    finally:
        svc.close()


# ---------------------------------------------------------------------------
# 3. Security rejections: unauthenticated, expired, wrong origin/RP, tampered, replay
# ---------------------------------------------------------------------------


def test_unauthenticated_and_forged_session_rejected(privacy_app):
    client, _, _, _, _ = privacy_app

    # No credentials at all -> 401 on read, lock, erase
    assert client.get("/v1/jarvis/privacy/rooms/owner-vault").status_code == 401
    assert client.post("/v1/jarvis/privacy/rooms/owner-vault/lock").status_code == 401
    assert client.post("/v1/jarvis/privacy/rooms/owner-vault/erase").status_code == 401

    # Random / forged / tampered session tokens -> 401
    for bad in [
        "not-a-token",
        "sdtv1.eyJzaWQiOiJmYWtlIn0.invalid-signature",
        "Bearer plain-api-key-not-passkey",
    ]:
        assert client.get("/v1/jarvis/privacy/rooms/owner-vault", headers={SESSION_HEADER: bad}).status_code == 401

    # Even unknown rooms return 401 when unauthenticated (no existence oracle)
    assert client.get("/v1/jarvis/privacy/rooms/nonexistent-room").status_code == 401


def test_expired_challenge_is_rejected(privacy_app):
    client, _, priv, cred_id, clock = privacy_app

    ch = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    clock.advance(61.0)  # past 60s challenge_ttl_s
    assertion = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch, sign_count=1)
    r = client.post("/v1/jarvis/privacy/webauthn/verify", json=assertion)
    assert r.status_code == 401
    assert "expired" in r.json()["detail"].lower()


def test_wrong_origin_cross_origin_and_wrong_rp_id_rejected(privacy_app):
    client, _, priv, cred_id, _ = privacy_app

    # Wrong origin
    ch1 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    bad_origin = build_assertion_ceremony(
        priv, credential_id=cred_id, challenge=ch1, sign_count=1, origin="https://phishing.example"
    )
    r1 = client.post("/v1/jarvis/privacy/webauthn/verify", json=bad_origin)
    assert r1.status_code == 403
    assert "origin" in r1.json()["detail"].lower()

    # Cross-origin iframe
    ch2 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    cross = build_assertion_ceremony(
        priv, credential_id=cred_id, challenge=ch2, sign_count=1, cross_origin=True
    )
    r2 = client.post("/v1/jarvis/privacy/webauthn/verify", json=cross)
    assert r2.status_code == 403
    assert "cross-origin" in r2.json()["detail"].lower()

    # Wrong RP ID hash
    ch3 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    bad_rp = build_assertion_ceremony(
        priv, credential_id=cred_id, challenge=ch3, sign_count=1, rp_id="evil.example"
    )
    r3 = client.post("/v1/jarvis/privacy/webauthn/verify", json=bad_rp)
    assert r3.status_code == 403
    assert "rpidhash" in r3.json()["detail"].lower()


@pytest.mark.parametrize("bad_flags", [0x00, FLAG_UP, FLAG_UV])
def test_missing_up_or_uv_flags_rejected(privacy_app, bad_flags):
    client, _, priv, cred_id, _ = privacy_app

    ch = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    assertion = build_assertion_ceremony(
        priv, credential_id=cred_id, challenge=ch, sign_count=1, flags=bad_flags
    )
    r = client.post("/v1/jarvis/privacy/webauthn/verify", json=assertion)
    assert r.status_code == 403
    assert "flags" in r.json()["detail"].lower()


def test_tampered_client_data_and_tampered_signature_rejected(privacy_app):
    client, _, priv, cred_id, _ = privacy_app

    # 1) Tampered clientDataJSON after signing
    ch1 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a1 = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch1, sign_count=1)
    tampered_cd = build_client_data(challenge=ch1, origin=ORIGIN) + b" "  # 1 extra byte breaks SHA-256 hash
    a1["client_data_json"] = b64url_encode(tampered_cd)
    r1 = client.post("/v1/jarvis/privacy/webauthn/verify", json=a1)
    assert r1.status_code == 401
    assert "signature" in r1.json()["detail"].lower()

    # 2) Tampered DER signature bytes
    ch2 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a2 = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch2, sign_count=1)
    from app.privacy.webauthn import b64url_decode

    raw_sig = bytearray(b64url_decode(a2["signature"]))
    raw_sig[-1] ^= 0xFF
    a2["signature"] = b64url_encode(bytes(raw_sig))
    r2 = client.post("/v1/jarvis/privacy/webauthn/verify", json=a2)
    assert r2.status_code == 401
    assert "signature" in r2.json()["detail"].lower()

    # 3) Signed by a different P-256 private key
    rogue_key = ec.generate_private_key(ec.SECP256R1())
    ch3 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a3 = build_assertion_ceremony(rogue_key, credential_id=cred_id, challenge=ch3, sign_count=1)
    r3 = client.post("/v1/jarvis/privacy/webauthn/verify", json=a3)
    assert r3.status_code == 401
    assert "signature" in r3.json()["detail"].lower()

    # 4) Wrong ceremony type in clientDataJSON ("webauthn.create" sent to assertion /verify)
    ch4 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a4 = build_assertion_ceremony(
        priv, credential_id=cred_id, challenge=ch4, sign_count=1, ceremony_type="webauthn.create"
    )
    r4 = client.post("/v1/jarvis/privacy/webauthn/verify", json=a4)
    assert r4.status_code == 401

    # 5) Tampered authenticatorData (sign_count incremented after signing)
    ch5 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a5 = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch5, sign_count=1)
    tampered_auth = bytearray(b64url_decode(a5["authenticator_data"]))
    tampered_auth[36] = 99  # mutate sign_count byte without re-signing
    a5["authenticator_data"] = b64url_encode(bytes(tampered_auth))
    r5 = client.post("/v1/jarvis/privacy/webauthn/verify", json=a5)
    assert r5.status_code == 401
    assert "signature" in r5.json()["detail"].lower()


def test_replay_protection_single_use_challenge_and_monotonic_sign_count(privacy_app):
    client, svc, priv, cred_id, clock = privacy_app

    # sign_count == 0 when stored_count == 0 must be rejected (must strictly increase)
    ch0 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a0 = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch0, sign_count=0)
    r0 = client.post("/v1/jarvis/privacy/webauthn/verify", json=a0)
    assert r0.status_code == 403
    assert "replay" in r0.json()["detail"].lower()

    # First valid assertion with sign_count == 10 succeeds
    ch1 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a1 = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch1, sign_count=10)
    r1 = client.post("/v1/jarvis/privacy/webauthn/verify", json=a1)
    assert r1.status_code == 200, r1.text
    assert r1.json()["sign_count"] == 10

    # Exact replay of a1 -> rejected (401 challenge already consumed)
    r_exact = client.post("/v1/jarvis/privacy/webauthn/verify", json=a1)
    assert r_exact.status_code == 401

    # Fresh challenge with same sign_count (10 <= 10) -> rejected (403 replay)
    ch2 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a_same = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch2, sign_count=10)
    r_same = client.post("/v1/jarvis/privacy/webauthn/verify", json=a_same)
    assert r_same.status_code == 403
    assert "replay" in r_same.json()["detail"].lower()

    # Fresh challenge with lower sign_count (9 <= 10) -> rejected (403 replay)
    ch3 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a_lower = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch3, sign_count=9)
    r_lower = client.post("/v1/jarvis/privacy/webauthn/verify", json=a_lower)
    assert r_lower.status_code == 403
    assert "replay" in r_lower.json()["detail"].lower()

    # Fresh challenge with strictly greater sign_count (11 > 10) -> succeeds
    ch4 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a_next = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch4, sign_count=11)
    r_next = client.post("/v1/jarvis/privacy/webauthn/verify", json=a_next)
    assert r_next.status_code == 200
    assert r_next.json()["sign_count"] == 11

    # Persisted sign_count survives service restart
    restarted = PrivacyVaultService(svc.storage_dir, rp_id=RP_ID, allowed_origins=(ORIGIN,), clock=clock)
    try:
        ch_r = restarted.issue_challenge()["challenge"]
        a_stale = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch_r, sign_count=11)
        with pytest.raises(WebAuthnReplayError):
            restarted.verify_assertion(**a_stale)
    finally:
        restarted.close()


# ---------------------------------------------------------------------------
# 4. Scoped sessions, expiration, room lock, and cryptographic erasure
# ---------------------------------------------------------------------------


def test_scoped_session_expiry_and_room_lock(privacy_app):
    client, _, priv, cred_id, clock = privacy_app

    # Issue challenge scoped ONLY to owner-vault
    ch = client.post("/v1/jarvis/privacy/webauthn/challenge", json={"room_id": "owner-vault"}).json()["challenge"]
    a = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch, sign_count=1, room_id="owner-vault")
    v = client.post("/v1/jarvis/privacy/webauthn/verify", json=a)
    assert v.status_code == 200
    token = v.json()["session_token"]
    hdr = {SESSION_HEADER: token}

    # Authorized room decrypts cleanly
    r_ok = client.get("/v1/jarvis/privacy/rooms/owner-vault", headers=hdr)
    assert r_ok.status_code == 200
    assert r_ok.json()["payload"]["secret_marker"] == "VAULT-SECRET-ALPHA-9482"

    # Out-of-scope room rejected with 403
    r_other = client.get("/v1/jarvis/privacy/rooms/second-brain-vault", headers=hdr)
    assert r_other.status_code == 403

    # Tampering with a real issued session token's payload to widen scope -> 401 (HMAC mismatch)
    prefix, payload_b64, sig_b64 = token.split(".")
    from app.privacy.webauthn import b64url_decode

    tampered_payload = json.loads(b64url_decode(payload_b64).decode("utf-8"))
    tampered_payload["rooms"] = ["*"]
    tampered_b64 = b64url_encode(json.dumps(tampered_payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    forged_token = f"{prefix}.{tampered_b64}.{sig_b64}"
    assert client.get("/v1/jarvis/privacy/rooms/second-brain-vault", headers={SESSION_HEADER: forged_token}).status_code == 401

    # Lock owner-vault -> immediately sealed
    r_lock = client.post("/v1/jarvis/privacy/rooms/owner-vault/lock", headers=hdr)
    assert r_lock.status_code == 200
    assert r_lock.json()["locked"] is True and r_lock.json()["state"] == "sealed"

    # Subsequent read with same token is rejected
    r_after_lock = client.get("/v1/jarvis/privacy/rooms/owner-vault", headers=hdr)
    assert r_after_lock.status_code in (401, 403)

    # Fresh unlock, then advance clock past session_ttl_s (300s) -> expired session rejected with 401
    ch2 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a2 = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch2, sign_count=2)
    token2 = client.post("/v1/jarvis/privacy/webauthn/verify", json=a2).json()["session_token"]
    assert client.get("/v1/jarvis/privacy/rooms/owner-vault", headers={SESSION_HEADER: token2}).status_code == 200

    clock.advance(301.0)
    r_exp = client.get("/v1/jarvis/privacy/rooms/owner-vault", headers={SESSION_HEADER: token2})
    assert r_exp.status_code == 401
    assert "expired" in r_exp.json()["detail"].lower()


def test_crypto_erase_destroys_room_irrevocably_and_leaves_no_oracle(privacy_app):
    client, svc, priv, cred_id, _ = privacy_app

    env_file = svc.storage_dir / "envelopes" / "owner-vault.envelope.json"
    assert env_file.exists()
    # Plaintext never stored on disk
    assert "VAULT-SECRET-ALPHA-9482" not in env_file.read_text(encoding="utf-8")
    assert b"VAULT-SECRET-ALPHA-9482" not in (svc.storage_dir / "privacy.sqlite3").read_bytes()

    # Unlock and erase owner-vault
    ch1 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a1 = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch1, sign_count=1)
    token1 = client.post("/v1/jarvis/privacy/webauthn/verify", json=a1).json()["session_token"]

    r_erase = client.post("/v1/jarvis/privacy/rooms/owner-vault/erase", headers={SESSION_HEADER: token1})
    assert r_erase.status_code == 200, r_erase.text
    assert r_erase.json()["erased"] is True and r_erase.json()["status"] == "erased"
    assert not env_file.exists()

    # Unauthenticated caller still gets 401 (never learns room was erased)
    c_anon = TestClient(client.app, client=LOOPBACK)
    assert c_anon.get("/v1/jarvis/privacy/rooms/owner-vault").status_code == 401

    # Fresh passkey unlock cannot decrypt erased room -> 410 Gone
    ch2 = client.post("/v1/jarvis/privacy/webauthn/challenge", json={}).json()["challenge"]
    a2 = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch2, sign_count=2)
    token2 = client.post("/v1/jarvis/privacy/webauthn/verify", json=a2).json()["session_token"]
    r_gone = client.get("/v1/jarvis/privacy/rooms/owner-vault", headers={SESSION_HEADER: token2})
    assert r_gone.status_code == 410
    assert "erased" in r_gone.json()["detail"].lower()

    # Other room remains completely intact and decryptable
    r_beta = client.get("/v1/jarvis/privacy/rooms/second-brain-vault", headers={SESSION_HEADER: token2})
    assert r_beta.status_code == 200
    assert r_beta.json()["payload"]["secret_marker"] == "VAULT-SECRET-BETA-7319"


# ---------------------------------------------------------------------------
# 5. AES-256-GCM envelope crypto unit tests (AAD, KEK rotation, crypto_erase)
# ---------------------------------------------------------------------------


def test_aes256_gcm_envelope_aad_binding_rotation_and_crypto_erase(tmp_path):
    kek = generate_key()
    other_kek = generate_key()
    secret = {"note": "classified design doc", "code": 42}

    e1 = encrypt_json(secret, kek=kek, vault_id="vault-a", room_id="room-1")
    e2 = encrypt_json(secret, kek=kek, vault_id="vault-a", room_id="room-1")

    # Fresh 256-bit DEK and 96-bit nonces per encryption
    assert e1.wrap_nonce != e2.wrap_nonce
    assert e1.data_nonce != e2.data_nonce
    assert e1.wrapped_dek != e2.wrapped_dek
    assert e1.ciphertext != e2.ciphertext
    assert "classified" not in e1.to_json()

    # Valid round-trip
    rt = VaultEnvelope.from_json(e1.to_json())
    assert decrypt_json(rt, kek=kek, expected_vault_id="vault-a", expected_room_id="room-1") == secret

    # Wrong KEK fails
    with pytest.raises(VaultCryptoError):
        decrypt_json(rt, kek=other_kek, expected_vault_id="vault-a", expected_room_id="room-1")

    # Cross-room AAD splicing attack fails even if envelope metadata is rewritten
    spliced = VaultEnvelope.from_json(e1.to_json())
    spliced.room_id = "room-2"
    with pytest.raises(VaultCryptoError):
        decrypt_json(spliced, kek=kek, expected_vault_id="vault-a", expected_room_id="room-2")

    # Cross-vault AAD splicing attack fails
    spliced_vault = VaultEnvelope.from_json(e1.to_json())
    spliced_vault.vault_id = "vault-b"
    with pytest.raises(VaultCryptoError):
        decrypt_json(spliced_vault, kek=kek, expected_vault_id="vault-b", expected_room_id="room-1")

    # Bit-flip in ciphertext fails GCM authentication tag
    tampered = VaultEnvelope.from_json(e1.to_json())
    ct = bytearray(tampered.ciphertext)
    ct[0] ^= 0x01
    tampered.ciphertext = bytes(ct)
    with pytest.raises(VaultCryptoError):
        decrypt_json(tampered, kek=kek, expected_vault_id="vault-a", expected_room_id="room-1")

    # KEK rotation re-wraps DEK cleanly
    rotated = rotate_kek(e1, old_kek=kek, new_kek=other_kek, new_kek_id="kek-v2")
    assert decrypt_json(rotated, kek=other_kek, expected_vault_id="vault-a", expected_room_id="room-1") == secret
    with pytest.raises(VaultCryptoError):
        decrypt_json(rotated, kek=kek, expected_vault_id="vault-a", expected_room_id="room-1")

    # Crypto-erase destroys envelope in memory and securely deletes file on disk
    disk_file = tmp_path / "room-1.envelope.json"
    disk_file.write_text(e1.to_json(), encoding="utf-8")
    receipt = crypto_erase(e1, envelope_path=disk_file)
    assert receipt.status == "erased" and receipt.room_id == "room-1"
    assert not disk_file.exists()
    assert e1.erased is True and e1.wrapped_dek == b"" and e1.ciphertext == b""
    with pytest.raises(VaultErasedError):
        decrypt_envelope(e1, kek=kek, expected_vault_id="vault-a", expected_room_id="room-1")


def test_storage_dir_inside_repo_is_refused():
    with pytest.raises(VaultCryptoError, match="outside the repository"):
        PrivacyVaultService(REPO_ROOT / "services" / "jarvis-core" / "illegal-vault-dir")


# ---------------------------------------------------------------------------
# 6. Full build_app() integration (auto-discovery via launcher.py)
# ---------------------------------------------------------------------------


def test_build_app_auto_registers_privacy_routes_and_separates_owner_token_from_passkey(settings, keypair):
    priv, cred_id = keypair
    engines = {
        LOCAL: FakeEngine(LOCAL, TierUnavailable("Ollama down")),
        CLAUDE: FakeEngine(CLAUDE),
        AGY: FakeEngine(AGY),
        CLOUD: FakeEngine(CLOUD),
    }
    app = build_app(
        settings,
        tiers=lambda s, ledger: [Tier(n, e, lambda policy, n=n: f"{n}-{policy}") for n, e in engines.items()],
        memory=False,
    )
    try:
        svc: PrivacyVaultService = app.state.jarvis_privacy
        svc.register_passkey(cred_id, priv.public_key(), sign_count=0)
        svc.store_room("owner-vault", {"secret": "integrated-vault-payload"})

        api_headers = {"Authorization": f"Bearer {app.state.jarvis_owner_token}"}
        c = TestClient(app, client=LOOPBACK)

        # Public doors reachable with OpenJarvis API key
        doors = c.get("/v1/jarvis/privacy/doors", headers=api_headers)
        assert doors.status_code == 200
        assert doors.json()["schema"] == "sdt.vault-door/1"

        # Plain OpenJarvis owner token alone is NOT sufficient to open an encrypted biometric vault room!
        denied = c.get("/v1/jarvis/privacy/rooms/owner-vault", headers=api_headers)
        assert denied.status_code == 401

        # Non-loopback client cannot request registration challenge even with API key
        c_remote = TestClient(app, client=("100.64.0.7", 50000))
        assert (
            c_remote.post(
                "/v1/jarvis/privacy/webauthn/challenge",
                json={"kind": "registration"},
                headers=api_headers,
            ).status_code
            == 403
        )

        # Complete real WebAuthn ES256 challenge/verify -> unlocks room
        ch = c.post("/v1/jarvis/privacy/webauthn/challenge", json={}, headers=api_headers).json()["challenge"]
        assertion = build_assertion_ceremony(priv, credential_id=cred_id, challenge=ch, sign_count=1)
        v = c.post("/v1/jarvis/privacy/webauthn/verify", json=assertion, headers=api_headers)
        assert v.status_code == 200, v.text
        session_token = v.json()["session_token"]

        unlocked = c.get(
            "/v1/jarvis/privacy/rooms/owner-vault",
            headers={**api_headers, SESSION_HEADER: session_token},
        )
        assert unlocked.status_code == 200, unlocked.text
        assert unlocked.json()["payload"] == {"secret": "integrated-vault-payload"}
    finally:
        app.state.jarvis_privacy.close()
