# 03 — Mobile-First Controls (PUBG / Free Fire + Temple Run) & Spatial HUD Spec

> **Related Tasks:** `SDT-WLD-001` (basic joystick), `SDT-MOB-001`, `SDT-MOB-002`, `SDT-MOB-003`, `SDT-UI-002`, `SDT-UI-004`, `SDT-QA-002`, `SDT-OWN-002`.

---

## 1. Design Goal: Native Mobile Action-Game Feel

Browser 3D portfolios usually fail on mobile because of tiny buttons, awkward pinch-zoom cameras, or accidental page scrolling. **Sudeep’s Digital World** implements two battle-tested mobile game control paradigms that switch automatically (or with one tap) depending on where Sudeep is in the world:

1. **Mode A — Tactical Third-Person Free-Roam (PUBG Mobile / Free Fire Ergonomics):** Full 360° movement + camera aim + radial thumb action cluster when exploring plazas, campuses, repo interiors, and vaults.
2. **Mode B — High-Speed Pathway Runner (Temple Run / Subway Surfers Ergonomics):** Effortless one-handed swipe navigation when crossing long sky-bridges between life eras (**Vijayawada → Amrita → NCI → Soliton → Future Horizon**) or skimming through the **230 Floating GitHub Repos**.

---

## 2. Mode A: PUBG / Free Fire Tactical Touch Layout

### Landscape (`844×390`) & Portrait (`390×844`) Screen Partition

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ [Avatar LVL + XP Bar]      [Compass + Active Quest]       [Minimap (Tap=Map)]│
│ [Mode: Twin | Jarvis]                                     [Runner | Gear ⚙️] │
│                                                                              │
│                                                       (Right 55% Touch Zone: │
│   (Left 45% Touch Zone:                                Free-Look 3D Camera   │
│    Dynamic Floating Stick)                             Drag + Gyro Option)   │
│                                                                              │
│        [🔒 Sprint Lock]                                       [🔍 3D Graph]  │
│             ▲                                            [🎙️ Jarvis]         │
│           ◄ ● ►                                     [⚡ Dash]    [🖐️ Open/E] │
│             ▼                                                 [🪽 Jump/Glide]│
└──────────────────────────────────────────────────────────────────────────────┘
```

### Precision Touch Mechanics (`src/core/mobileControls.ts`)
- **Multi-Touch Pointer Tracking (`pointerId` isolation):** Left thumb (`movePointerId`) and right thumb (`lookPointerId`) are tracked independently via `PointerEvent.pointerId` so sprinting, rotating the camera, and tapping `Jump/Glide` simultaneously **never steal or drop touches**.
- **Auto-Sprint Latch (PUBG Style):** Dragging the left thumbstick past `115%` radius upward reveals a glowing **Sprint-Lock** icon; releasing there locks continuous sprint so your thumb rests on long runs.
- **Context-Sensitive Primary Action (`🖐️ Open / Inspect`):** Glows dynamically when within `3.0m` of a Repo Docking Pad, Career Exhibit, Terminal, or Biometric Vault Door, with subtle `navigator.vibrate(12)` / Capacitor Haptics feedback.
- **Gyroscope Camera Assist (Optional Toggle):** Uses `DeviceOrientationEvent` (with iOS permission prompt) for subtle camera pitch/yaw aiming just like PUBG Mobile.
- **Custom HUD Layout Editor:** Slider in `Settings` for button scale (`80%–130%`), opacity (`40%–100%`), and Left-Handed swap.

---

## 3. Mode B: Temple Run Spline Pathway Mode

Triggered automatically when stepping onto a **Sky-Bridge Accelerator Pad** (with an instant `Exit to Free-Roam` pill always visible):
- **3 Glowing Lanes (`Left = -2.2m`, `Center = 0m`, `Right = +2.2m`):** Smooth critically-damped lateral snap (`< 140ms` response).
- **Gesture Vocabulary (`>= 28px` swipe threshold):**
  - `Swipe Left / Right` (or `A / D`): Lane switch with banked body roll.
  - `Swipe Up` (or `Space`): Jump; `Swipe Up` again at apex unfolds **Light-Wings** to soar across broken bridge gaps and collect high-altitude **Repo Orbs**.
  - `Swipe Down` (or `S`): Quick tech-slide under low security laser gates.
  - `Tap Nearby Repo Card`: Triggers `0.25×` slow-motion preview card with two buttons: **`Keep Running`** or **`Enter 3D Repo Lab`**.
- **Portrait One-Handed Perfection:** Works effortlessly with a single thumb on a commute while reviewing daily Jarvis briefings or browsing Sudeep’s career & 230 repos.

---

## 4. Desktop Cursor, Keyboard & Gamepad Parity

| Action | Desktop Keyboard + Mouse | Gamepad (Xbox / DualSense) |
|---|---|---|
| Move | `W A S D` / Arrow Keys | Left Stick |
| Camera Orbit / Look | Pointer-Lock Mouse Look (toggle `Right-Click` or `V`) + Wheel Zoom | Right Stick |
| Sprint / Walk | `Shift` (Sprint) / `C` (Slow Walk) | `L3` |
| Jump / Light-Wings Glide | `Space` (press again in air to glide) | `A` / `Cross` |
| Interact / Open Vault Door | `E` or Click 3D Highlighted Object with Cursor | `X` / `Square` |
| Summon Jarvis Voice / Chat | `Tab` or `/` (Chat) · Hold `T` (Push-to-Talk) | `Y` / `Triangle` |
| World Map & 230-Repo Search | `M` (Map) · `Cmd/Ctrl + K` (Instant Repo Command Palette) | `View / Select` |

---

## 5. Accessible Non-3D `/portfolio` Route

Following `AI_World` Rule 11:
- Visiting `#/portfolio` (or automatic fallback if WebGL2 fails / `Save Battery` mode is toggled) opens a blazing-fast, responsive 2D Cyber-Portfolio interface powered by the **exact same `biography.json`, `repos-230.json`, and `skills-constellation.json` bundles**, with one-click deep links back into any 3D Zone (`#/zone/soliton`, `#/repo/OpenJarvis`).
