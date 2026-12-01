# Result — `SDT-PRV-001`: WebAuthn ES256 Passkeys & AES-256-GCM Privacy Vault Service

- **Task ID:** `SDT-PRV-001` · **Milestone:** `SDT-M6` · **Branch:** `task/SDT-PRV-001`
- **Brief:** [SDT-PRV-001](../plans/briefs/SDT-PRV-001.md) · **Design:** [05-PRIVACY-WORLD-AND-VAULT-SECURITY.md](../plans/05-PRIVACY-WORLD-AND-VAULT-SECURITY.md), [ADR-009](../plans/10-ARCHITECTURE-DECISIONS.md) · **Contract:** `packages/world-data/schema/vault-door.schema.json` (`sdt.vault-door/1`)

## Done-when, verified

| Criterion | Result |
|---|---|
| WebAuthn ES256 P-256 registration & assertion verification (`webauthn.py`) | Implemented with `cryptography` ECDSA P-256 SHA-256 + RFC 8949 CBOR / COSE ES256 (`alg=-7`, `crv=1`) decoding, single-use time-bounded 32-byte challenges (`challenge_ttl_s=60s`), `rpIdHash` verification, exact `origin` + `crossOrigin` checks, UP/UV (`flags & 0x05 == 0x05`) enforcement, strictly monotonic `sign_count` (`new_count > stored_count`) replay protection, and HMAC-SHA256 signed unlock sessions (`sdtv1.<payload>.<sig>`). |
| AES-256-GCM envelope encryption + AAD binding + `crypto_erase` (`vault_crypto.py`) | Implemented per-room/item random 256-bit DEK wrapped by a 256-bit KEK via `AESGCM`, canonical AAD binding (`vault_id` + `room_id` + optional `item_id` + purpose separation), KEK rotation (`rotate_kek`), and cryptographic erasure (`crypto_erase`) with in-memory zeroing and overwrite-before-unlink disk erasure. |
| Privacy Vault service & FastAPI router (`service.py`, `routes.py`) | Mounted at `/v1/jarvis/privacy` (auto-discovered by `app/core/launcher.py` via `register(app)`): `GET /doors` (`sdt.vault-door/1` public metadata only), `POST /webauthn/challenge`, `POST /webauthn/register`, `POST /webauthn/verify`, `GET /rooms/{room_id}`, `POST /rooms/{room_id}/lock`, `POST /rooms/{room_id}/erase`. |
| Unauthenticated, expired, wrong-origin/RP, tampered, and replayed assertions rejected (`401`/`403`) | Proven by 16 tests in `services/jarvis-core/tests/test_privacy_vault.py` using real P-256 keypairs, authentic `authenticatorData` + `clientDataJSON` + DER ECDSA signatures. |
| No regressions across `services/jarvis-core` | **139 passed** (123 existing + 16 new) with zero failures. |
| Privacy scan clean on all touched files | **0 findings** across all 7 created files. |

## What changed

| Path | Summary |
|---|---|
| `services/jarvis-core/app/privacy/__init__.py` | Package exports for WebAuthn verifier, AES-256-GCM envelope crypto, service, and router. |
| `services/jarvis-core/app/privacy/webauthn.py` | ES256/P-256 WebAuthn registration (`none` & `packed` self-attestation) and assertion verification, minimal RFC 8949 CBOR/COSE codec, single-use TTL challenges, UP/UV flags, strictly monotonic `sign_count` replay protection, and HMAC-SHA256 scoped unlock sessions. |
| `services/jarvis-core/app/privacy/vault_crypto.py` | AES-256-GCM envelope encryption (`sdt.vault-envelope/1`), random 256-bit DEK wrapped by 256-bit KEK, `vault_id` + `room_id` AAD binding, KEK rotation, and `crypto_erase` (memory zeroing + overwrite/fsync/unlink). |
| `services/jarvis-core/app/privacy/service.py` | `PrivacyVaultService` managing public `sdt.vault-door/1` metadata, SQLite (`PRAGMA secure_delete = ON`) credential & envelope persistence outside the repo (R16), encrypted room reads, immediate room locking, and irrevocable crypto-erasure (`VACUUM`). |
| `services/jarvis-core/app/privacy/routes.py` | FastAPI `APIRouter(prefix="/v1/jarvis/privacy", tags=["privacy"])` + `register(app)` hook for `launcher.py`; HttpOnly `SameSite=Strict` cookie + `X-Vault-Session` header support, `Cache-Control: no-store` on sensitive responses, and strict separation from the OpenJarvis bearer API key. |
| `services/jarvis-core/tests/test_privacy_vault.py` | 16 end-to-end and unit tests covering `sdt.vault-door/1` contract validation, registration/assertion flows, all `401`/`403` security rejections, room scoping/locking, AES-256-GCM AAD/rotation/erasure, and `build_app` auto-discovery. |
| `docs/results/SDT-PRV-001.md` | Task verification record. |

## Verification commands & real outputs

### 1. New privacy vault test suite
```text
$ PYTHONPATH="services/jarvis-core;vendor/OpenJarvis/src" pytest services/jarvis-core/tests/test_privacy_vault.py -v
16 passed, 4 warnings in 21.21s
```

### 2. Full `jarvis-core` regression suite
```text
$ PYTHONPATH="services/jarvis-core;vendor/OpenJarvis/src" pytest services/jarvis-core/tests -q
139 passed, 92 warnings in 208.14s (0:03:28)
```

### 3. Privacy scan on all created files
```text
$ node scripts/privacy-scan.mjs services/jarvis-core/app/privacy/__init__.py services/jarvis-core/app/privacy/webauthn.py services/jarvis-core/app/privacy/vault_crypto.py services/jarvis-core/app/privacy/service.py services/jarvis-core/app/privacy/routes.py services/jarvis-core/tests/test_privacy_vault.py docs/results/SDT-PRV-001.md
privacy-scan: PASS, 7 file(s) scanned ..., 0 findings, 0 allowlisted.
```
