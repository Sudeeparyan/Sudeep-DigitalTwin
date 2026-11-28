# 05 — Biometric Privacy World ("Doors, Vaults & Secrets") Security Spec

> **Related Tasks:** `SDT-QA-001` (privacy scan v0, Sprint 1), `SDT-OPS-004` (encrypted backup), `SDT-PRV-001`, `SDT-PRV-002`, `SDT-QA-003`.
> **Core Invariant (`AGENTS.md` R16):** Zero private bytes, filenames, notes, or secrets ever enter the static frontend bundle (`apps/world/dist/`) or public API responses.

---

## 1. Threat Model & Public/Private Split

Because **Sudeep’s Digital World** is simultaneously:
- A **public interactive 3D portfolio** visited by hiring managers, founders, and engineers, AND
- Sudeep’s **private Second Brain** containing personal journals (`daily/`), contacts (`people/`), unannounced startup blueprints, and private repositories,

**client-side hiding ("if !loggedIn return null") is strictly forbidden.** Any asset or JSON bundled into `apps/world/dist/` is considered 100% public.

```mermaid
sequenceDiagram
    actor Visitor as Public Visitor / Sudeep
    participant World as 3D World Client (apps/world)
    participant API as Jarvis Gateway (services/jarvis-core)
    participant Vault as Encrypted Vault Store (AES-256-GCM)

    Note over Visitor,World: Public World Loads Statically (0 Private Data in dist/)
    Visitor->>World: Walks up to Biometric Vault Door in Zone 1 / Zone 6
    alt Public Visitor (No Owner Passkey)
        World->>Visitor: Shows Sealed Holo-Lock ("Owner Biometric Clearance Required")
    else Owner (Sudeep Taps "Biometric Scan")
        World->>API: POST /api/v1/vault/challenge
        API-->>World: Cryptographic Nonce (32 bytes, 60s TTL)
        World->>Visitor: Prompts FaceID / TouchID / Windows Hello (WebAuthn Passkey)
        Visitor-->>World: Signed Hardware Assertion
        World->>API: POST /api/v1/vault/verify (Assertion + Nonce)
        API->>API: Verify Public Key + Origin + Counter (Anti-Replay)
        API-->>World: Short-Lived HttpOnly Session + Ephemeral WSS Ticket
        World->>API: WSS Stream /vault/room/<room_id>
        API->>Vault: Decrypt Room Graph & SecondBrain Notes in Memory
        Vault-->>World: Streams 3D Interior Nodes & Private Holograms Live
    end
```

---

## 2. Three Types of "Doors, Vaults & Secrets" in the World

| Gate Type | Visual Design in 3D | Who Can Open It | What Lies Inside |
|---|---|---|---|
| **Type 1: Milestone / Easter-Egg Doors (Public Gamified Secrets)** | Glowing rune/circuit doors hidden behind waterfalls, campus rooftops, or under Nexus stairs | Any player who solves an AI architecture puzzle or visits all 4 Career Odyssey eras | Bonus 3D mini-exhibits, Sudeep’s engineering philosophy holograms, rare Light-Wings trail shader |
| **Type 2: Goal-Locked Vaults (Real-World Achievement Gates)** | Heavy titanium doors with live progress rings (e.g., `"Unlocks at 250 Shipped Commits"` or `"MSc Thesis Defense Complete"`) | Opens automatically once real telemetry in `world-data` hits the milestone | Celebratory 3D trophy chambers & retrospective walkthroughs |
| **Type 3: Owner Biometric Vaults (True Privacy World — Zone 6)** | Obsidian airlocks with palm/iris holo-scanners (`Biometric_Unlock` animation) | **Strictly Sudeep Only** via hardware **WebAuthn Passkey (FaceID / Fingerprint / Windows Hello / YubiKey)** | • Full `SecondBrain` (`00-inbox`, `daily/`, `people/` CRM)<br>• Private GitHub repos & stealth startup rooms<br>• Live `Claude CLI` / `Antigravity CLI` terminal deck<br>• Encrypted personal reflections & financial/life KPIs<br>• **Memory Cinema**: every video you watched and kept, with TL;DR and key moments ([14 §4.5](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)) |

---

## 3. Defense-in-Depth Controls

1. **Encryption at Rest:** All files inside `private_vault/` are encrypted with **AES-256-GCM** using keys derived via Argon2id / OS Keychain (DPAPI on Windows, Keychain on macOS/iOS), never stored in plaintext on disk in cloud deployments.
2. **Hardware-Bound WebAuthn (FIDO2):** Passkey public-key verification prevents phishing, password stuffing, and token theft.
3. **Strict `.gitignore` + Pre-Commit Hook (`SDT-OPS-001`):** Blocks `private_vault/`, `private_inputs/`, `.env*`, `*.pem`, `*.key`, and personal vault paths before `git commit` can even succeed.
4. **Automated Build Leak Gate (`scripts/privacy-scan.mjs` in `SDT-QA-001` v0 and `SDT-QA-003` full):** Runs on every `npm run verify`, scanning every `.js`, `.css`, `.html`, `.json`, and `.glb` metadata block in `apps/world/dist/` against canary tokens and private path patterns.
5. **OWASP LLM Top 10 Isolation:** Public Twin RAG retrieval connects *exclusively* to the `public_index` collection—the vector store physically separates `public_index` and `owner_vault_index` into distinct databases/collections so prompt injection in Public Visitor Mode can **never** retrieve a single chunk from `owner_vault_index`.
