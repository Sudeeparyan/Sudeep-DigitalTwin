# 02 — Protagonist Avatar ("Sudeep") & Multi-Style AI Robot Crew Spec

> **Related Tasks:** `SDT-OWN-001`, `SDT-RES-005`, `SDT-IMG-001`, `SDT-AVT-001`, `SDT-BLD-001`, `SDT-AVT-002`.
> **Hard Rule (`AGENTS.md` R15):** Sudeep is the **only human character** in the world. Every AI agent working for Sudeep is rendered as a **distinct, non-human stylized robot/drone/mech**.

---

## 1. Playable Human Protagonist: Sudeep (GTA-Inspired Stylized Realism)

### Visual Direction
- **Genre Target:** GTA-VI / Cyberpunk-Clean Stylized Realism — accurate facial bone structure, jawline, eyebrows, hairstyle, skin tone, glasses/accessories (if worn in reference photos), and smart-casual Forward-Deployed Engineer attire (fitted tech bomber jacket with subtle cyan telemetry trim, dark tailored joggers/denim, clean sneakers).
- **Mobile GPU Budget:**
  - **LOD0 (Close-up / Dialogue / Desktop):** `<= 14,500` triangles, 2 PBR materials (Body/Outfit `2048×2048` KTX2/WebP atlas + Head/Hair/Eyes `2048×2048` with crisp rim-light shader), `<= 2` draw calls.
  - **LOD1 (Mobile wide camera):** `<= 6,500` triangles, 1 merged atlas.

### Photo-to-Playable VRM 1.0 Production Pipeline

```mermaid
flowchart LR
    P1["1. Reference Intake\n3–5 Photos of Sudeep\n(private_inputs/photos/)"] --> P2["2. Turnaround Generation\nFront / 45° / Side / Back\n(Gemini Art Direction Gate Q1)"]
    P2 --> P3["3. 3D Sculpt & Topology\nAntigravity Blender MCP +\narjun988/blender-skills"]
    P3 --> P4["4. Rigging & Blendshapes\nVRM 1.0 Humanoid (52 Bones) +\n18 Facial Expressions & Visemes"]
    P4 --> P5["5. Motion Retargeting\nGameFactory-3A + CC0 Motion\n(motion.json Retarget)"]
    P5 --> P6["6. Runtime Integration\napps/world/public/avatars/sudeep.vrm\n(60Hz Deterministic Crossfades)"]
```

### Protagonist Animation State Machine (`sudeep.vrm`)
| Clip State | Trigger | Details |
|---|---|---|
| `Idle_Breathing` | Speed `= 0` | Subtle weight shift, natural blink, head micro-look toward nearest interactive terminal or Jarvis Prime |
| `Walk` | Speed `0.1 – 2.8 m/s` | Grounded stride matched to footstep velocity (zero foot-sliding) |
| `Run` / `Sprint` | Speed `2.8 – 7.5 m/s` (Shift or Stick Sprint-Lock) | Athletic forward lean, camera FOV widens `55° → 64°` |
| `Jump` & `LightWings_Glide` | `Space` / Jump Tap in air | Launches upward; holding/tapping again unfolds holographic **Cyber-Wings** from jacket back-pack |
| `Interact_Terminal` | `E` / Interact Button near console | Right hand projects holo-interface / types on floating keyboard |
| `Biometric_Unlock` | At Zone 6 Vault Door | Places palm on biometric scanner; visor scan ring sweeps green (owner passkey verified) or amber-locked (visitor) |
| `Talk_Visemes` | Jarvis / Twin Voice Mode active | Driven by real-time audio amplitude + VRM `aa, ih, ou, ee, oh` visemes |

---

## 2. The Multi-Style AI Agent Robot Crew

To visually embody your multi-agent architecture (`ai_world` + `OpenJarvis` + `SecondBrain`), each agent role has an unmistakable **robotic silhouette**, movement locomotion, and emissive status color:

| Robot ID | Maps To | Silhouette & Visual Style | Locomotion | Live In-World Behavior |
|---|---|---|---|---|
| **1. `Jarvis-Prime`** | `OpenJarvis` 24/7 Co-Pilot | Sleek humanoid **Android Steward** (matte obsidian titanium plates, floating cyan halo-visor, chest arc-core, articulated mechanical hands). | Smooth hover-stride alongside Sudeep (or stationed at Nexus center). | Speaks briefings, highlights nearby repo insights, projects 3D architecture holograms on command. |
| **2. `Opus-01`** | `claude` (Claude Code Opus Lead) | Heavy ** Precision Architect Mech** (brushed gold & charcoal chassis, dual shoulder holo-projectors, multi-axis manipulator arms). | Grounded heavy mech step at the Command Nexus Architecture Bay & active Repo Construction pads. | Visibly assembles 3D node graphs when `claude` has an `in_progress` task; raises a green merge beacon on `--no-ff` merges. |
| **3. `Gemini-Scout`** | `gemini` (Antigravity Research & 3D Art) | Levitating **Dual-Gyro Reconnaissance Drone** (pearlescent white & electric blue rings, central optical lens, particle thruster trail). | Fast aerial orbit between the Floating GitHub Archipelago and Nexus Research Desk. | Scans repo islands with a light beam during GitHub syncs; projects generated art boards. |
| **4. `Sonnet-Unit`** | `sonnet` (Fast QA & UI Worker) | Compact, agile **Bipedal Striker Bot** (brushed silver, twin antenna ears, crisp emerald digital faceplate displaying `PASS` / `TEST` icons). | Brisk sprint patrol across shrines, portals, and Vault doors. | Runs laser integrity scans on shrines and doors, symbolizing Playwright E2E and `privacy-scan` checks. |
| **5. `Librarian-L5`** | `SecondBrain` Autonomous Librarian | Warm **Brass & Glass Hover-Curator** (floating spherical chassis surrounded by orbiting crystalline memory shards). | Gentle float inside the Skill Forge, Knowledge Graph chamber, and Owner Privacy Vault. | Connects glowing threads between related notes, repos, and career milestones. |

### Dynamic Scalability for Subagents
When multiple parallel subagents spin up (e.g., 3 `sonnet` or `gemini` sub-tasks), `RobotCrew.tsx` spawns lightweight **GPU-instanced Mini-Drone Helpers** (`0` extra draw calls) tethered to their parent robot!

### Emissive Telemetry Color Code (Universal Across All Robots)
- **Cyan Pulse:** Active / Working (`in_progress`)
- **Gold Spin:** Reviewing / Synthesizing (`review`)
- **Emerald Flash:** Task Merged / Check Passed (`done`)
- **Soft Violet Breathe:** Idle / Standing By (`waiting`)
- **Amber Dim:** Sleeping Until CLI Quota Reset (`paused`)

---

## 3. Likeness Pipelines (Evaluated in `SDT-RES-005`, Owner Picks in `Q1`)

Because photo-to-3D likeness quality varies significantly across tools, `SDT-RES-005` evaluates three concrete pipelines before `SDT-IMG-001` / `SDT-AVT-001` begin, and the owner picks the winner in `Q1`:

| Pipeline | Approach | Likeness Quality | Effort | Licence Risk | Mobile Fit |
|---|---|---|---|---|---|
| **Option A** | Image-to-3D via Blender MCP `generate_3d`, followed by retopology, VRM 1.0 rig, and PBR texture cleanup | Medium–High (depends on input angles; may show mesh artifacts before retopo) | Medium (automated base + manual cleanup) | Low (owner reference photos; check `generate_3d` provider terms) | High after retopology to LOD0/LOD1 budgets |
| **Option B** | CC0 base humanoid (e.g., VRoid / MakeHuman CC0 export) + photo-projected face texture + manual sculpt of facial bone shape | Medium–High (clean topology guaranteed; facial fidelity depends on sculpt pass) | Medium–High | **Lowest** (100% CC0 base mesh + owner textures) | **Highest** (clean game-ready topology & blendshapes out of the box) |
| **Option C** | Owner-commissioned or owner-authored character sculpt | Highest (exact likeness & bespoke GTA stylization) | High (external artist or dedicated sculpting time) | Low (work-for-hire / owner-authored IP) | High when delivered to spec |

---

## 4. Quality Tiers & Likeness Privacy Gate

To reconcile GTA-inspired visual fidelity on desktop with smooth 60 fps mobile rendering, the protagonist rig ships with explicit LOD tiers (replacing a single `< 15k` limit):
- **Desktop / Ultra (`LOD0`):** up to **30,000 triangles**, `2048×2048` PBR + rim-light materials.
- **Standard:** `<= 15,000 triangles`.
- **Mobile (`LOD1`):** `<= 6,500 triangles`, single merged texture atlas.
- **Likeness Consent (`Q9`):** Making the 3D likeness public requires explicit owner sign-off (`Q9`). Raw reference photos remain strictly in `private_inputs/` and never ship in `apps/world/dist/`.
