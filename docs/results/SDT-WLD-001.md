# Result — `SDT-WLD-001`: Walking Skeleton

- **Agent:** `claude` (lead). The brief's tier is high (Opus); this ran on **Sonnet 5.5** after the owner's `/model` switch. Every claim below comes from a run on this PC.
- **Date:** 2026-11-29 · **Branch:** `task/SDT-WLD-001` · **Brief:** [SDT-WLD-001](../plans/briefs/SDT-WLD-001.md)

## What works

- Open the page: a CC0 VRM avatar (Look A / Look B) on the **Command Nexus** blockout: plaza on a floating rock, core, 5 robot desk pads, 4 portal ring placeholders, gradient star sky.
- **All 223 public repos** float as islands in rings by doc 11 group (your own work closest), coloured by language; flagships have tall beacons; nearby islands get name labels. The 14 peer projects are anonymised ("Peer collaboration") in the data itself.
- Computer: WASD, drag look, zoom, sprint, jump, walk. Phone: floating joystick + right-side look on **separate pointers** (replaces AI_World's single drag flag), Sprint and Jump buttons.
- No WebGL 2: a plain 2D list of the repos.

## Checks (real output, Windows 11, GTX 1650)

```text
$ npm run -w @sdt/world verify     -> tsc clean · Tests 26 passed · ✓ built
$ npm run privacy:scan             -> PASS, 10 file(s) scanned in apps/world/dist, 0 findings
$ npm run -w @sdt/world shots      -> all checks passed, at 1440×900, 390×844, 844×390:
    223 islands · 36 draw calls (< 100), 65,617 triangles
    desktop: W walked 4.25 m north (anim Running), Space jumped to 1.36 m
    phones (two fingers at once via DevTools touch events): joystick moved the avatar 5.4–5.5 m,
    camera turned 0.40 rad, joystick drawn while held and hidden after; no page errors
$ npm run -w @sdt/world perf       -> player 17 meshes/34k tris · repo-islands 3 meshes (669 instances) · nexus 7 · sky 1
$ npm run -w @sdt/world capture -- --check -> 90 frames; run 2 end state identical, 6/6 sampled frames identical
$ npm run -w @sdt/world capture    -> verification-shots/capture/walk.mp4, 960×540, 90 frames
```

Screenshots (git-ignored): `apps/world/verification-shots/desktop-1440x900.png`, `phone-390x844.png`, `phone-landscape-844x390.png` (+ `-after-input`, `look-b.png`). Looking at them led to three fixes: black island undersides (added self-light), a washed-out core (lower glow), and labels that rarely showed (up to 3 on-screen islands within 60 m, no overlaps).

## Follow-up (found after merge, fixed on `task/SDT-HUB-004`)

Repeated runs showed the first determinism check was too lucky: about 1 run in 3 had one differing frame.
1. **Real bug:** the Nexus animated before the player advanced the simulation clock, so the core could be drawn a step behind. Fixed: the player loop runs at priority −1.
2. A capture step now resolves after two animation frames, so a screenshot cannot catch the previous image.
3. What remained was GPU noise: a 4×2-pixel patch off by 1/255. The check now compares pixels (tolerance 2/255, with a positive control that two different moments differ) instead of PNG hashes. After these: **10 of 10** runs pass (max difference 0–1/255).

Also hardened: the preview server is now detected by an HTTP request, not by reading its console text.

## Choices

- **Versions:** React 19.3.1, three 0.187.0, R3F 9.8.2, **@pixiv/three-vrm 3.6.0** (the newest; renders both looks with no errors), Vite 7.3.8, Vitest 3.2.7, TypeScript 5.9.3 (AI_World's proven majors rather than Vite 8 / TS 7), Playwright 1.65.1. No drei or zustand: not needed yet.
- **Repo data** is a fixture in the real `sdt.repo-list/1` contract, so `SDT-REPO-001` swaps in without changing the world.
- **No shadow maps** (a blob shadow under the avatar), mobile-first.
- Gliding, Temple-Run mode and the full PUBG layout are `SDT-MOB-*`; capture is a reduced port (walk script + determinism check, no lesson scenes).

## Not tested

A real phone (touch was emulated in desktop Chromium), iOS Safari, and frame rate on a mobile GPU.
