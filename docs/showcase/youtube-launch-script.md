# YouTube Launch Script — Sudeep's Digital World (`SDT-GEN-002`)

- **Target Runtime:** 7 minutes 15 seconds (16:9 landscape, 1080p/4K 60fps capture)
- **Editorial Standard:** Verified ground-truth facts only (`AGENTS.md` R19, R25); public non-fork repositories only; zero private vault data or personal contact info.
- **Production Pipeline:** Designed for `tools/brag-studio/` (F-90–F-92) with deterministic 60fps capture (`window.__world.captureBegin/captureStep/captureEnd`).

---

## [00:00 – 00:25] Cold Open — The Hook

**[VISUAL]:** Smooth 60fps orbital sweep over **Command Nexus (Zone 1)** at `1440x900`. Sudeep's VRM 1.0 protagonist (`sudeep.vrm`) sprints across the neon-slate plaza while 232 glowing repository islands orbit overhead and the 5 stylized non-human Hero Robots (`Jarvis`, `Opus`, `Gemini`, `Sonnet`, `Librarian`) stand on watch.
**[LOWER-THIRD]:** `232 Public Repos · 8 3D Zones · 62 WebGL Draw Calls`

**NARRATION:**
> "Everyone has a static portfolio website. I wanted to see if I could turn all **232 of my public GitHub repositories**, my career timeline, and a local-first team of **13 AI agents** into a single playable 3D world that runs in a browser and on a phone — under **100 WebGL draw calls** and with a **$0.00 daily cloud API cap**. Welcome to Sudeep's Digital World."

---

## [00:25 – 01:25] Act 1 — Command Nexus & The 62 Draw-Call Engineering Budget

**[VISUAL]:** Cut to desktop `1440x900` HUD telemetry (`62 draw calls`, `112,450 triangles`) -> split-screen with mobile portrait `390x844` (`54 draw calls`) and mobile landscape `844x390` (`64 draw calls`). Show the Radar Minimap top-left and press `M` to open the **World Fast-Travel Map** revealing all 8 canonical zones.
**[LOWER-THIRD]:** `R14 Budget: 54–64 Draw Calls (< 100 Ceiling)`

**NARRATION:**
> "Most browser 3D sites collapse on mobile because every mesh creates a new draw call. From day one, we enforced a strict **under-100 draw-call budget** across all eight zones — **62 on desktop** and **54 on mobile portrait**.
> How? Every single one of the **232 public GitHub repo islands** renders through GPU instancing (`InstancedMesh`), merged static geometry, and shared poster atlases. Even the 13 flagship trailer billboards share one instanced poster atlas and at most one reusable `VideoTexture` slot that only streams after explicit owner approval."

---

## [01:25 – 02:40] Act 2 — Repo Archipelago & Lite Lab 3D Codebase Dioramas

**[VISUAL]:** Fast-travel via `WorldMapModal` to **Repo Archipelago (`z3-archipelago`)** (`50 draw calls`). Open **Repo Explorer (`Repos`)**, type `TRACE` into the instant search bar, highlight the 12 flagship labs (`AI_Academy`, `TRACE`, `ICARE`, `GRASP`, `accessibility-auditor`, `thesis-project`, `DSW-Local-RAG`, `UniFund-Cityupstart`, `Sudeep_final_submission`, `SecondBrain`, `template-resume-automation`, `DSA`), and fly into a **Lite Lab 3D Codebase Diorama** built from static Tree-sitter AST graphs.
**[LOWER-THIRD]:** `12 Flagship Labs · 97 Tree-sitter AST Repo Graphs`

**NARRATION:**
> "In the **Repo Archipelago**, my 232 public repos aren't just cards in a grid — they're physical islands sized by repository footprint and color-coded by language.
> For **97 repositories**, we extracted static Tree-sitter AST dependency graphs offline and turned them into walkable **Lite Lab 3D Codebase Dioramas** — districts, module towers, and dependency arcs — all generated deterministically with zero runtime AST overhead. And if you prefer a keyboard-first view or screen reader, the **2D `/#portfolio`** route and **Repo Explorer** give instant millisecond search with **zero axe-core WCAG 2.1 AA violations**."

---

## [02:40 – 03:45] Act 3 — One Human, Thirteen Stylized Non-Human AI Robots

**[VISUAL]:** Teleport to **Agent Office (`z7-agent-office`)** (`61 draw calls`). Pan across the **3D Skill Wall** (displaying the 94 audited Agent Hub skills) and open the **Agent Workforce** HUD drawer showing all 13 robotic agents. Show the modular **Robot Factory** silhouettes (5 Hero Robots + 6 Operator Agents + 2 Builders).
**[LOWER-THIRD]:** `R15 Visual Rule: 1 Human (sudeep.vrm) · 13 Non-Human Robots · 6,912 Factory Combos`

**NARRATION:**
> "Here's an architecture rule we never compromise on: **Sudeep (`sudeep.vrm`) is the only human avatar in the entire world.** Every AI agent — from the five Hero Robots (`Jarvis`, `Opus`, `Gemini`, `Sonnet`, `Librarian`) to the six background operators like `Reel-Scout` and `Studio-Cam` — is a visibly **stylized non-human robot** generated deterministically by our modular 15-part **Robot Factory**, capable of **6,912 distinct chassis combinations**.
> Right behind them is the **3D Skill Wall**, backed by our **Agent Hub** with **94 audited skills**, pinned CLI checks, and zero telemetry."

---

## [03:45 – 04:55] Act 4 — Local-First OpenJarvis, Chrono Mirror & Self-Improving Harness²

**[VISUAL]:** Teleport to **Skill Forge (`z4-forge`)**, **Future Horizon (`z5-horizon`)**, and **Chrono Mirror Chamber (`z6-chrono-mirror`)**. Open **Jarvis Twin** and **Voice HUD**, highlighting the `Public Synthetic Voice (Owner Clone Locked)` badge and the 5-viseme VRM 1.0 lip-sync bars (`aa / ee / ih / oh / ou`). Cut briefly to terminal showing `203 passed` on Harness² guardrails.
**[LOWER-THIRD]:** `4-Tier HybridRouter ($0.00 Cloud Cap) · 175 Harness² Red-Team Tests`

**NARRATION:**
> "Powering the world's twin intelligence is **OpenJarvis**, routed through a **4-tier HybridRouter**: local Ollama inference first, then authenticated owner-only CLI tiers, with cloud API spend hard-capped at **$0.00 per day** by default.
> Visitors can chat with the public twin, inspect the **Chrono Mirror** goal trajectories, and test **5-viseme lip-sync** with **Audio-Description Mode** — while owner voice cloning stays strictly locked to authenticated owner sessions.
> Even better, the agent workforce runs **Harness²**, a safe self-improvement loop that can tune prompts and retrieval settings only inside an immutable security fence — verified by **175 automated red-team guardrail tests** that block every attempt to touch privacy rules, vault code, or spend caps."

---

## [04:55 – 05:55] Act 5 — Zero-Leak Biometric Privacy Vaults

**[VISUAL]:** Approach **Biometric Privacy Vaults (`z6-privacy`)** in visitor mode. Show the sealed Sentinel blast doors and the World Map `Sealed` badge. Overlay clean architecture diagram: public static bundle (`apps/world/dist`) -> `privacy-scan.mjs` (0 findings across 77 files) -> WebAuthn Passkey challenge/verify -> ephemeral E2EE chamber streaming -> immediate memory purge on lock.
**[LOWER-THIRD]:** `216 Privacy Boundary Penetration Tests · 0 Findings in dist/`

**NARRATION:**
> "A real digital twin holds both public work and private life — and mixing them is unacceptable. That's why **Zone 6, the Biometric Privacy Vaults**, is strictly fail-closed.
> Zero private notes, zero ciphertexts, and zero personal diaries are ever bundled into `apps/world/dist`. Our automated privacy scanner enforces zero leaks on every single build, and our **216-test privacy penetration suite** plus STRIDE/OWASP LLM threat model tests cross-boundary isolation, WebAuthn lockout, and memory purge on reseal. For public visitors, the airlock simply stays sealed."

---

## [05:55 – 06:45] Act 6 — Mobile Multi-Touch, 3-Lane Spline Runner & Capacitor 7 App

**[VISUAL]:** Split-screen of `phone-390x844` and `phone-landscape-844x390` live captures: simultaneous left-thumb floating joystick + right-thumb camera look + concurrent 3rd-finger Jump button. Tap **Runner** to launch **Temple Run 3-Lane Spline Runner Mode**, swiping Left/Right/Up/Down while score and distance climb cleanly at 48–66 draw calls. Briefly flash `apps/mobile/` Capacitor 7 Android wrapper & offline Service Worker rules.
**[LOWER-THIRD]:** `PUBG Multi-Touch · 3-Lane Spline Runner · Capacitor 7 Android/iOS`

**NARRATION:**
> "On mobile, a desktop WASD control scheme isn't enough. We built **PUBG-style simultaneous multi-touch controls** — floating left thumbstick, right-side camera drag, and concurrent Jump — plus a **3-Lane Spline Runner Mode** with 4-way touch swipes and accessible fallback buttons.
> Everything wraps cleanly into a **Capacitor 7 mobile shell** with haptics, associated-domain passkeys, lock-screen-redacted briefing notifications, and an offline Service Worker that precaches public 3D assets while strictly refusing to cache any privacy or vault route."

---

## [06:45 – 07:15] Outro & Call to Action

**[VISUAL]:** Pull camera back out to full panoramic view of all 8 zones glowing in Deep Space Slate & Telemetry Cyan. Overlay GitHub repo link and `2D /#portfolio` + `/#hub` cards.
**[LOWER-THIRD]:** `github.com/Sudeeparyan/Sudeep-DigitalTwin`

**NARRATION:**
> "All **232 public repositories**, **8 navigable 3D zones**, **13 non-human robot agents**, **94 audited skills**, and hundreds of automated security and performance tests — built end to end and open to explore in the link below. Tell me in the comments which zone you'd build first, and I'll see you inside the Nexus."
