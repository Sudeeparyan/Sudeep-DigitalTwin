# RES-005 — Avatar Likeness Pipelines: Comparison and Recommendation for Q1

> **Task:** `SDT-RES-005` · **Worker:** `sonnet` (branch `lane/sonnet/SDT-RES-005`) · **Date:** 2026-11-28 · **Status:** for lead review
> **Basis:** desk research only. No owner photos exist yet. Nothing was uploaded, installed, cloned or run; web pages were only read, local reference repos were only read. Every figure without a source is an **[EST]** (estimate by the worker, no benchmark behind it). **[UNVERIFIED]** marks a fact I could not confirm from a primary page. Section 5 lists every source with its status.

---

## 0. Answer in brief and the constraints used

**Recommendation for Q1** (full reasoning in section 3):

1. **Primary: Pipeline B, strengthened with Pipeline E's local scoring loop.** Start from the CC0 MPFB2 / MakeHuman base human in Blender, fit it to the photos, project a de-lit photo texture, sculpt what the sliders cannot reach, then export `sudeep.vrm`. Photos never leave the machine, the base is CC0, and MPFB2 already generates the viseme and face shape keys that VRM 1.0 needs.
2. **Fallback: Pipeline C, scoped to the head only.** Commission (or author) just the head/face sculpt and texture on the B topology so the rig, visemes and LOD chain are inherited. Trigger it if the owner has not accepted the likeness after 3 review rounds.
3. **Not recommended as primary or fallback: A and D** (photos go to a cloud provider, generated meshes have no morph targets, output must be rebuilt). They are acceptable only as an optional, owner-approved *reference-shape generator* under the conditions in section 3.3.

**Constraints the comparison is scored against**

| Constraint | Value | Source |
|---|---|---|
| Triangle budgets | Mobile LOD1 `<= 6,500` · Standard `<= 15,000` · Desktop LOD0 `<= 30,000` | `docs/plans/02-AVATAR-AND-AI-ROBOT-CREW.md` §4 (the task text repeats them) |
| Materials / draw calls | LOD0: 2 PBR materials, `<= 2` draw calls, 2048² each; LOD1: 1 merged atlas; any zone `< 100` draw calls | 02 §1; `AGENTS.md` R14 |
| Format | VRM 1.0 `sudeep.vrm`; 18 preset expressions incl. visemes `aa ih ou ee oh` | 02 §1, §5; VRM spec (section 5) |
| Only human | Sudeep only; every agent is a robot | `AGENTS.md` R15 |
| Photos | `private_inputs/photos/`, git-ignored, never in `apps/world/dist/`; public likeness needs Q9 sign-off | R16; 02 §4; `BOARD.md` Q9 |
| Licences | every asset needs a CC0 / MIT / Apache-2.0 / owner-authored entry in `licences.json` + `CREDITS.md`; *Pattern* repos give ideas only | R19, R24, ADR-014 |
| Owner location (affects licence territory) | Ireland | `docs/plans/09-PLAN-AUDIT-AND-IMPROVEMENTS.md` C6 |
| Local hardware (affects local-ML feasibility) | `NVIDIA GeForce GTX 1650` (WMI reports ~4 GB) + Intel UHD 630, read with a local read-only query on 2026-11-28. **[UNVERIFIED]** that this is the owner's main machine. | local query |

---

## 1. Comparison table

All likeness, effort and fit ratings are **[EST]** unless a source is named. Legend: effort = AI-worker hours (not owner time) · "rounds" = owner likeness-review rounds (each round = owner sees renders next to photos and sends a gap list).

| Criterion | **A. Blender MCP `generate_3d` + retopo + VRM rig** | **B. CC0 base human + photo texture + face sculpt** | **C. Commissioned / owner-authored sculpt** | **D. Multi-photo to 3D service (Meshy)** | **E. Own pipeline modelled on `3d-car`** |
|---|---|---|---|---|---|
| **Approach** | `generate_3d` picks a cloud provider (Tripo, Hunyuan3D, Hyper3D Rodin or Meshy) and imports a fused mesh; rebuild topology, rig, face morphs by hand | MPFB2 (MakeHuman) base mesh, slider fit + sculpt, photo texture projected on the base UVs, VRM export | Artist (or owner) sculpts to a spec sheet; we validate on delivery | Meshy `multi-image-to-3d` (1-4 photos) then same rebuild as A | Python photo-matching loop (silhouette masks, parametric fit, scored renders) driving a CC0 base; 3d-car pattern extended to a head and body |
| **Likeness quality [EST]** | Medium-High. Resembles the photo in volume; face detail soft, baked lighting risk. Quality depends on provider. | Medium-High. Shape fidelity is bounded by the base mesh's morph space; sculpt + projected texture close the gap. | **Highest.** Artist can correct what no tool can. | Medium-High, slightly better than single-image (more angles), same class as A. | Medium (plan's own rating). Strong on proportions, weak on skin. 3d-car has no human precedent. |
| **Effort [EST]** | 12-24 h · 3-4 rounds · ~3-5 days | 24-45 h · 3-5 rounds · ~1-2 weeks | Commission: 40-100 artist hours (no quote obtained) · 2-3 reviews x 4 milestones · 3-6 weeks. Owner-authored: owner's own time. | 10-20 h · 3-4 rounds · ~3-5 days | 40-80 h · 4-6 rounds · ~2-3 weeks |
| **Cost** | Provider credits; only Meshy researched (see D). Tripo / Hunyuan / Rodin costs not researched. | ~0: Blender, MPFB2, VRM Add-on are free. Optional face-fit add-on FaceBuilder (KeenTools) is paid; its 2026 price list was not found **[UNVERIFIED]** (2024 report: $18/month or $179/year). | Unknown until quotes. Ask 2-3 artists for a head-only and a full-character quote. | Meshy Pro: EUR 11.4/month billed yearly (card shows listed EUR 19; page is inconsistent), 1,000 credits/month. Multi-image costs **30 credits** textured (20 mesh-only) on meshy-6/7.1, so ~33 textured runs per 1,000 credits. 5 runs ~ EUR 1.7-2.9 of plan value **[EST: plan price / credits]**. Free plan cannot use multi-image. | 0 licences; local compute and ~2x B's worker hours |
| **Licence / IP risk** | **Medium.** Output ownership depends on provider and plan. Meshy free plan: Meshy owns outputs, you get CC BY 4.0 (not an R19 licence). Tripo free tier: "no explicit restriction" on training use (secondary source). Check each provider. | **Lowest.** MPFB2 core assets are CC0 (assets licence file is the CC0 legal text). Caveat: MPFB asset packs are mixed CC0 / CC-BY, so each pack needs its own `licences.json` entry; use core + owner-authored only. | Low if the contract is **work-for-hire with written IP assignment** and a disclosure that no AI-generated base was used. | **Medium.** Paid plan: customer owns outputs. ToS lets Meshy train on non-Enterprise inputs/outputs unless you opt out by email. Skill code in the owner's `kevinbadi` fork has **no licence** (pattern only, R24). | **Lowest for code** (owner-authored). But 3d-car's base body is **CC BY-NC 4.0** (Thingiverse 3192801) and cannot be reused (R19). FLAME / DECA / EMOCA are non-commercial research licences; avoid. |
| **Privacy: do photos leave the machine?** | **YES.** Sent to the chosen provider; "Premium" mode brokers through blender-mcp's service (routing undocumented). | **NO.** Fully local in Blender. (FaceBuilder local processing not confirmed **[UNVERIFIED]**.) | Owner-authored: NO. Commission: **YES**, to the artist (needs NDA, private channel, deletion on delivery). | **YES.** Skill base64-encodes photos and POSTs them to `api.meshy.ai`. Results kept 3 days; **input-image retention not documented**; ToS training clause and API FAQ disagree (section 1.2). | **NO.** |
| **VRM 1.0 + blendshape / viseme readiness** | **Poor out of the box.** Fused mesh, no humanoid rig, no morph targets. Must add 15 required bones and the `aa ih ou ee oh` + blink shape keys by hand, usually by wrapping a template head (which turns A into B). | **Good.** MPFB2 "Export copy" can add 15 Meta-format visemes, 22 Microsoft-format visemes and 54 ARKit face units as shape keys; its GameEngine rig is documented as a 100% Unity-Mechanim mapping. Bind to VRM expressions in the VRM Add-on. Eyes, teeth, tongue still to verify. | Whatever the spec demands; the spec in section 2.C makes VRM 1.0 + 18 expressions an acceptance gate. | Same as A. Meshy offers auto-rigging (5 credits) but not VRM. | **Poor.** 3d-car outputs STL / OBJ / 3MF with no skin or morphs; everything after the likeness fit is new work. |
| **Mobile LOD fit** | Needs retopo. Meshy default `target_polycount` is 30,000 (range 100-300,000), i.e. Desktop only. | Base mesh ~14.8k quads (~29.5k tris if all quads, older doc, helpers included) **[UNVERIFIED]**. Clean quad topology decimates and deforms predictably. Needs LOD chain to 15k and 6.5k. | High when delivered to spec (LOD0 / Standard / LOD1 in the brief). | Same as A. | High: own control over decimation (3d-car already uses `fast_simplification` via trimesh). |
| **Tools** | Blender >= 4.2, `blender-mcp` (MIT), provider account, VRM Add-on, arjun988 skills (MIT) | Blender >= 4.2, MPFB2 v2.0.18, VRM Add-on v4.10.5, arjun988 skills; optional FaceBuilder | Blender / ZBrush / Maya (artist's choice), spec sheet + acceptance script | Meshy API (Pro+), Blender, VRM Add-on, arjun988 skills | Python 3.12 (numpy, scipy, trimesh, OpenCV), Node + headless Chrome renders, Blender, MPFB2 base |

### 1.1 Weighted scorecard (judgement, not measurement)

Scores 1-5 (5 best) **[EST]**. Weights are the worker's proposal; the owner can re-weight.

| Criterion (weight) | A | B | C | D | E |
|---|:-:|:-:|:-:|:-:|:-:|
| Likeness (25%) | 3 | 4 | 5 | 3 | 3 |
| Privacy (25%) | 1 | 5 | 3 | 1 | 5 |
| VRM / viseme readiness (15%) | 2 | 4 | 3 | 2 | 1 |
| Mobile LOD fit (10%) | 3 | 4 | 4 | 3 | 4 |
| Effort (10%, higher = less) | 3 | 2 | 3 | 3 | 1 |
| Licence (10%) | 3 | 5 | 4 | 3 | 4 |
| Cost (5%) | 3 | 5 | 1 | 3 | 4 |
| **Weighted total** | **2.35** | **4.20** | **3.60** | **2.35** | **3.25** |

Sensitivity: C overtakes B only if likeness carries more than about half of the total weight (crossover ~53%, computed from the table above with the other weights scaled proportionally). A and D tie because they differ only in who writes the upload code.

### 1.2 Findings that drive the ranking

**F1 — Pipeline A is a cloud pipeline.** The `blender-mcp` README (MIT) describes `generate_3d` as "one call to generate and import a model with Tripo, Hunyuan3D, Hyper3D Rodin or Meshy". Reference-image input is stated for Tripo and Meshy only; Hunyuan3D and Rodin image input is not stated. The add-on's socket server has no authentication or encryption (keep it on localhost). Opt-in telemetry "may be used to ... train AI models". Provider terms differ: Tripo's help text (secondary summary) says paid inputs/outputs are excluded from training while free-tier content has "no explicit restriction"; Rodin's training and ownership terms could not be resolved **[UNVERIFIED]**.

**F2 — Meshy (Pipeline D) data terms, as read on 2026-11-28.**
- ToS section 2.9: Meshy "may use Customer Inputs and Customer Outputs from non-Enterprise Customers to train, validate, test, or improve Services unless otherwise agreed"; opt-out "by contacting support@meshy.ai". The English page shows "Last Updated: December 4, 2026", a date later than the fetch date, so treat the revision state as uncertain.
- Section 3.2: on free plans **Meshy owns** the output and offers it under CC BY 4.0; on paid plans the customer owns it. CC BY is not an R19-approved licence, so free-plan outputs would need a lead ruling.
- Section 2.2: inputs must not include "personally identifiable information about yourself or any third party". My reading: a face photo arguably is such information; ask Meshy support for written confirmation before any upload (not legal advice).
- The API FAQ (secondary snippet) says API inputs and outputs are "never used for training". The ToS says they may be. **The two disagree**; the ToS is the binding text.
- Retention: API results are deleted after at most 3 days (non-Enterprise). Uploaded-image retention is not documented. The privacy policy does not mention biometric data and says data may be "stored anywhere in the world".
- Multi-image-to-3D is **not available on the Free plan**; API access needs Pro or higher.
- The owner's `kevinbadi` skill sends `ai_model: "meshy-6"` with texturing on. Current docs say `meshy-6` returns `400` for textured multi-image requests (while their price table lists a textured meshy-6 price), and `meshy-7` is retired on 2026-12-31. Another sign the skill is a pattern, not a drop-in.

**F3 — A privacy-preserving local image-to-3D is not practical here.** Hunyuan3D 2.1's licence territory excludes the EU, UK and South Korea (text read on a third-party mirror, **[UNVERIFIED]** against the official file); the owner lives in Ireland. TRELLIS.2 is MIT but third-party sources quote 16-24 GB VRAM and Linux-only testing; the detected GPU reports ~4 GB. FLAME, DECA and EMOCA are non-commercial research licences (FLAME 2023 Open is CC BY 4.0, but the DECA/EMOCA code is not).

**F4 — VRM 1.0 needs morph targets and a full humanoid rig that generated meshes do not have.** The spec defines exactly **18** preset expressions (5 emotion: happy angry sad relaxed surprised; 5 lip-sync: aa ih ou ee oh; 3 blink; 4 gaze; neutral) and **55** humanoid bone names, of which **15** are required. A generated fused mesh has neither. MPFB2 ships viseme and ARKit face-unit shape keys, which is the main reason B beats A and D on readiness.

**F5 — 3d-car is a useful pattern, not a head-start.** It is a scripted, 11-step, photo-matched pipeline for a **rigid 160 mm car**: hand-traced silhouette seeds + GrabCut (`photo_silhouette.py`), pinned dependencies, headless renders, a scored likeness report (final 88.4 %, 22/22 features, roof/deck profile within 0.58 mm, by a metric written for that car) and print-file validation. Its own README says the model is "a simplified miniature derived from an existing Mustang model ... not an exact 3D scan", built on a CC BY-NC source body, with outputs that carry no rig. What transfers: the **render-and-score loop** and the **per-step validators**. What does not: the metric, the body, the hand-traced outlines, and anything about faces.

**F6 — Licence reality for "CC0 base" in the plan.** `02 §3` says "VRoid / MakeHuman CC0 export". Only MakeHuman / MPFB2 core assets are CC0 (the MakeHuman licence page: "All core assets are shared under Creative Commons, CC0"; MPFB code is GPL). VRoid Studio assets are *permissive under VRoid's own terms* (the guidelines allow commercial use of VRoid-provided mesh/texture/presets unless special clauses apply; pages returned 403, so this rests on a search snippet and the Steam listing **[UNVERIFIED]**), which is **not** on the R19 list. MPFB asset packs are CC0 and CC-BY mixed.

**F7 — The mobile budget is the hard part, whatever the source.** arjun988's `polycount-budgets.md` lists "Mobile hero 15,000-30,000" triangles; Sudeep's LOD1 budget (6,500) is 2-4x stricter. Its retopology skill says auto-retopo "without manual cleanup" is a MUST NOT for hero assets. Meshy defaults to 30,000 triangles. So every pipeline needs a dedicated retopo + normal-bake step; none gets there for free.

**F8 — Other photo-to-avatar services were looked at and excluded.** Ready Player Me ended its public services on 2026-01-31 after a Netflix acquisition (multiple sources agree). Avaturn's pricing page shows only a USD 800/month PRO plan and no export/licence detail; docs were empty to the fetcher, so VRM export and terms are **[UNVERIFIED]**. MetaHuman (Epic) is heavy (not a mobile-budget fit), its Face Mesh is processed in Epic's cloud ("Epic does not retain the Face Mesh after it is processed"; the scan itself is not uploaded), and its licence page needs a login. None of these produces a VRM 1.0 under the plan's budgets without a rebuild step, and all are cloud.

---

## 2. Step-by-step outline of each pipeline to `sudeep.vrm`

### 2.0 Budget and quality gates (referenced as G0-G6 below)

| Gate | What is checked | Where it runs | Pass condition |
|---|---|---|---|
| **G0 Intake & consent** | Photos only in `private_inputs/photos/`; Q1 answered; no photo sent anywhere unless the owner says so | Lead / owner | Owner entry on `BOARD.md` Q1 |
| **G1 Triangles** | Count of the *evaluated, triangulated* mesh per LOD | Blender script before export, then again on the exported VRM in a Node/Vitest check **(proposed new check, does not exist yet)** | LOD0 `<= 30,000` · Standard `<= 15,000` · Mobile LOD1 `<= 6,500` |
| **G2 Materials / draw calls / textures** | glTF `materials` and mesh primitives count; texture sizes | Same two places + `npm run shots` (R14) | LOD0 `<= 2` materials / `<= 2` draw calls, 2048² KTX2/WebP; LOD1 1 atlas; zone `< 100` |
| **G3 VRM validity** | 15 required humanoid bones present with positive scale; expressions `aa ih ou ee oh blink blinkLeft blinkRight happy angry sad relaxed surprised neutral lookUp/Down/Left/Right` present; `<= 4` bone influences per vertex; `meta` licence fields set | VRM Add-on in Blender, then the loader in `apps/world` (`@pixiv/three-vrm`) | Loads, all 18 expressions move the face |
| **G4 Likeness review** | Reference-match loop: reference analysis, camera match, silhouette, screenshot compare, gap list, repeat (arjun988: `max 3 passes`), then owner round | Worker, then owner | Owner approves; entry in `BOARD.md` |
| **G5 Privacy** | No photo, EXIF, `.blend` source or turnaround in `apps/world/dist/`, including source maps | `npm run privacy:scan` (R16, R21) | Scan green |
| **G6 Licence** | Every base mesh, pack, texture and tool output has a `licences.json` + `CREDITS.md` entry; VRM `meta` matches | Lead review (R19, R24) | Entries present, only CC0 / MIT / Apache / owner-authored |

Notes that apply to every pipeline:
- VRM 1.0 has **no LOD mechanism in the spec pages I read** (expressions, humanoid). `02` calls the file `sudeep.vrm` (singular) while §4 defines three tiers. Decision for `SDT-AVT-001`: ship tier files or swap meshes at runtime **[open question for the lead]**.
- MToon outlines are normally an extra render pass; avoid them on the Mobile tier **[UNVERIFIED, check in `SDT-AVT-001`]**.
- VRM Add-on for Blender v4.10.5 (2026-11-11) supports Blender 4.2+ (extension) and 2.93-4.1 (classic) and adds Blender 5.3 support; a v4.10.2 fix mentions expression binding on VRM 1 import. **VRM 1.0 *export* completeness (expressions, spring bones, constraints) was not confirmed from a primary page**; confirm in the first `SDT-AVT-001` spike.

### 2.A Pipeline A — Blender MCP `generate_3d` + retopology + VRM rig

1. **G0.** Pick face crops (front, 3/4) at >= 1,024 px, plain background. Record owner consent for the chosen provider's terms (section 1.2 F1).
2. Call `generate_3d` with a reference image (Tripo or Meshy). Ask for an A- or T-pose; set polycount target (Meshy default 30,000).
3. Import to Blender, fix scale (1 unit = 1 m) and orientation.
4. **G4 loop** against the photos (arjun988 `reference-image-match.md`): analysis, camera match, silhouette tier, screenshot compare, gap list, `max 3 passes`. Correct face proportions by sculpt.
5. **Retopology (G1 enforced here).** Manual or shrinkwrap retopo for the head; quad-remesh + cleanup for the body (arjun988 `retopology`). Build **LOD0 <= 30k, Standard <= 15k, LOD1 <= 6.5k**, eye/mouth loops for expressions.
6. **UV + bake (G2).** One 2048² atlas for LOD1, two 2048² sets for LOD0; bake normals from the generated mesh to the retopo mesh; remove baked lighting.
7. **Rig (G3).** Humanoid armature with VRM bone names, weights limited to 4 influences, test T-pose / arms up / crouch / jaw open (arjun988 `rigging`).
8. **Face morphs (G3).** Hand-author `aa ih ou ee oh`, blink and emotion shape keys, or wrap a template head over the retopo mesh to transfer them (this step is why A converges on B).
9. Export VRM 1.0 with the VRM Add-on; fill `meta`.
10. **G1, G2, G3** re-check on the exported file in `apps/world`; **G5**, **G6**; owner round.

### 2.B Pipeline B — CC0 base human + photo texture + face sculpt (recommended)

1. **G0.** Photos set (section 3.4). Note height and build.
2. In Blender >= 4.2, create the character with **MPFB2**. Set macro sliders, then face targets. Put the photos in orthographic reference views.
3. **G4 loop** (reference-match): fit, render, compare in the same camera, gap list, `max 3 passes`, then **owner round 1**. Add the local score from section 3.2 (E-lite) so progress is measured, not guessed.
4. Sculpt pass for jaw, nose bridge, brow, ears, keeping topology; stylise toward "GTA-realism" (Q1 default) with modest exaggeration.
5. **Texture.** Project the photos onto the head UVs (Blender camera/projection painting; or FaceBuilder, paid, to fit and unwrap **[UNVERIFIED]**). De-light, paint stubble/brows, add eyes, teeth, hair (cards or stylised mesh), outfit as separate meshes (arjun988 `character-artist`: clothing is a separate mesh, not sharing UVs). **Only CC0 core assets or owner-authored** (R19).
6. **LOD chain (G1).** Use MPFB2 "Export copy": bake shape keys, remove helpers, bake or remove subdivision; then decimate or use a proxy to reach 15k and 6.5k; bake normals from LOD0; protect face loops with vertex groups.
7. **Atlas (G2).** LOD1 single atlas; LOD0 two materials, 2048² each, KTX2/WebP.
8. **Rig + expressions (G3).** Use the MPFB2 *GameEngine* rig (documented as a 100% Unity Mechanim mapping) and map it to the VRM humanoid. In Export copy enable the **Meta-format visemes (15)** and **ARKit face units (54)** and "Interpolate visemes and faceunits" to push them to child meshes. Bind in the VRM Add-on: `viseme_aa` to `aa`, the Meta `I/U/E/O` visemes to `ih/ou/ee/oh`, ARKit `eyeBlinkLeft/Right` to `blinkLeft/blinkRight`, emotions as combinations **[mapping names are the Oculus/Meta lip-sync convention; verify against the generated keys]**. Add tongue/teeth if missing.
9. Export VRM 1.0; fill `meta`.
10. **G1-G3** on the exported file; **G5**; **G6** (one `licences.json` row per pack used); **owner rounds 2-3**; Q9 sign-off before anything public.

### 2.C Pipeline C — owner-commissioned or owner-authored sculpt

1. **G0.** Decide: owner-authored (owner's Blender time) or commission. Write the **spec sheet**: budgets (G1, G2), VRM 1.0 with the 18 expressions and 15 required bones (G3), A-pose, 2048² textures, LOD0 / Standard / LOD1, delivery of source `.blend`, textures and the exported VRM.
2. Contract: **work-for-hire / IP assignment**, declaration of no AI-generated base or stock mesh without a licence, NDA, photos shared over a private channel only and deleted at delivery. Milestones: blockout silhouette, head sculpt (owner round 1), full body and outfit (round 2), topology + UV + bake, rig + VRM.
3. Photos handed over per section 3.4; nothing committed to git.
4. **Acceptance = G1-G3 + G6 run by the lead** before the final payment.
5. We run **G5** and the loader check in `apps/world`; owner approves (G4, Q9).
6. *Scoped variant (recommended fallback):* the artist delivers only the **head + face texture on the B topology**, and the rest is inherited from B.

### 2.D Pipeline D — multi-photo to 3D service (Meshy)

1. **G0.** Explicit owner consent, **paid** Meshy plan (multi-image needs Pro+), and **before any upload** an email to `support@meshy.ai` opting out of training use (ToS 2.9) plus a question on input-image retention and PII (ToS 2.2).
2. Pick 2-4 face crops (no background, no other people). `POST /openapi/v1/multi-image-to-3d` with `image_urls` (data URIs), `ai_model: latest`, `pose_mode`, `target_polycount`, texturing on. Use the current docs, not the fork's payload (F2).
3. Poll; **download within 3 days** (results are deleted after that).
4. Import via `execute_blender_code`; then steps 4-10 of Pipeline A (reference-match loop, retopo, atlas bake, rig, face morphs, VRM export, gates).
5. Log credits used (30 per textured run) in the task `RESULT.md`.

### 2.E Pipeline E — own pipeline modelled on `3d-car`

1. **G0.** Photo set (section 3.4) with a known scale object or measured height.
2. **Base:** MPFB2 CC0 base mesh (not 3d-car's CC BY-NC body).
3. **Targets from photos.** Silhouette masks (OpenCV GrabCut with manual seeds, as in `photo_silhouette.py`) and landmark measurements; a local landmark detector is a candidate (MediaPipe Face Landmarker, licence and fit **[UNVERIFIED]**).
4. **Parametric fit.** A script adjusts MPFB2 target weights (or direct displacement) to minimise silhouette and landmark error.
5. **Render-and-score loop** (3d-car steps 5-7): headless renders from fixed cameras, a `validate_likeness`-style report, promote the best iteration. This is the **G4 machine check** that precedes each owner round.
6. Texture projection, hair, outfit: **new work** (3d-car's per-triangle colour regions do not apply to a face).
7. Steps 6-10 of Pipeline B (LOD chain, atlas, rig, VRM, gates).
8. Bonus: a 3D-printable figurine via 3d-car's watertight/orientation validators (F-10).

---

## 3. Recommendation for Q1

### 3.1 Primary and fallback

**Primary: Pipeline B + E-lite scoring gate.** Reasons:
1. **Privacy by construction.** No photo leaves the machine; no provider terms to police (R16). A and D both send the owner's face to a third party under terms that disagree with each other (F1, F2).
2. **Readiness for VRM 1.0.** MPFB2 produces the visemes (15 / 22) and ARKit units (54) as shape keys and a game-engine rig; A, D and E must build these by hand (F4).
3. **Licence cleanliness.** CC0 core assets and owner-authored textures satisfy R19 with one `licences.json` row; A and D depend on provider terms and the free-plan CC BY / Meshy-owns clause (F2, F6).
4. **Budget control.** Clean quad topology decimates to 15k / 6.5k predictably; generated meshes need retopo first (F7).
5. **Reuses the owner's own know-how safely.** E's render-and-score loop becomes the objective check before each owner round, without taking on E's cost of building a whole pipeline.
6. **Cost:** about zero licences.

**Fallback: Pipeline C, head-only (section 2.C variant).** Trigger: the owner has not accepted the likeness after **3 owner rounds**, or wants a more distinctive GTA-grade face. It inherits the rig, visemes and LOD chain from B, so only the face sculpt and skin texture are outsourced. Get 2-3 quotes first.

**If Q1's style answer is "semi-realistic cel-PBR"** (the other option in `07` §1A): a **VRoid Studio** base (VRM 1.0 export since v1.20 per VRoid's notice, native VRM expressions) becomes the fastest B-variant. It needs a lead ruling because VRoid's terms are not on the R19 list, and it does not fit the GTA-realism look.

### 3.2 Tripwires and measurable gates

| Trigger | Action |
|---|---|
| Owner round 3 without "recognisably me" | Start fallback C (head-only) |
| Exported VRM fails G1 / G2 on Mobile LOD1 | Remove outfit detail first, then hair cards, then face loops last; never exceed 6,500 |
| Any request to upload a photo | Stop; needs explicit owner consent logged on the board, and D's section 2.D conditions |
| A CC-BY asset pack is proposed | Lead ruling first (R19); default is not to use it |

E-lite = render fixed cameras, compare silhouette and a short list of landmark ratios (eye distance / nose width / jaw width) against the photo masks, print one score per iteration. Estimated 6-10 worker hours once photos exist **[EST]**.

### 3.3 When D or A may be used at all

Only as an **optional shape-reference generator**, never as shipped geometry, and only if all hold: the owner opts in; a paid plan; the training opt-out is acknowledged by Meshy in writing; only 2-4 tightly cropped face photos (no body, no outfit, no background, nobody else in frame); results downloaded and deleted at the provider; the generated mesh is used only as a sculpt reference for B and not redistributed (so the free-plan CC BY clause never applies).

### 3.4 Required photos and inputs

`docs/plans/07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md` **Batch 1, section 1A** asks for 3-5 photos: (1) front neutral, (2) 45 degree three-quarter, (3) side profile 90 degrees, (4) full-body in signature outfit, plus the Q1 style answer. That is enough to start B. For a strong likeness the following additions are **recommended [EST]**:

| Need | Why |
|---|---|
| 3/4 view from **both** sides, profile from both sides | Faces are not symmetric; one side only forces guesses |
| Neutral expression, even soft daylight, no flash, no beauty filter, face >= 1,500 px tall | Clean de-lit skin texture, true proportions |
| Hairline from the front, top and back of head | Hair mesh/cards and scalp texture |
| One smile with teeth, one mouth-open shot | Teeth shape; viseme sanity check |
| Glasses on **and** off (if worn) | Decide whether glasses are separate geometry |
| Height, shoe size, build note; a known-size object in one full-body photo | Scale and proportion targets (E-lite) |
| Full-body photo in the signature outfit (already in 1A) | Outfit design |
| Only the owner in frame; stored only in `private_inputs/photos/` | R16; third-party privacy |

Also needed from the owner before any pipeline starts: Q1 style, the "no photo leaves the machine" decision (section 3.5), and Q9 stays gated (public likeness needs sign-off).

### 3.5 Open questions for the owner

1. **Style (Q1):** GTA-style stylised realism or semi-realistic cel-PBR? It decides the base (MPFB2 vs VRoid).
2. **May any photo ever leave your machine** (D, A, or a commissioned artist)? Default assumed: **no**.
3. **Budget and deadline** for the head-only commission fallback; do you want quotes gathered now?
4. **How many review rounds** will you give (assumed 3-5), and who approves?
5. **Which signature look** must the avatar keep (glasses, stubble, hairstyle)? Add photos accordingly.
6. **Hardware:** is the machine with the GTX 1650 your main machine? (decides whether any local ML is realistic).
7. **Q9:** confirm the 3D likeness stays private until you sign off.

### 3.6 Plan inconsistencies the lead may want to fix (found while reading)

- `02 §1` says LOD0 `<= 14,500` triangles; `02 §4` says Desktop LOD0 up to 30,000, Standard `<= 15,000`, Mobile LOD1 `<= 6,500`. This report uses §4.
- `02 §1` diagram says "VRM 1.0 Humanoid (52 Bones)"; the spec lists **55** bone names, 15 required.
- `02 §3` says "VRoid / MakeHuman CC0 export"; only MakeHuman / MPFB2 core assets are CC0 (F6).
- `02 §3` rates Pipeline A's licence risk "Low"; provider terms make it **Medium** (F1, F2).
- `briefs/SDT-RES-005.md` title says "3 pipelines" while its steps list five.
- ADR-001 pins `@pixiv/three-vrm` 3.5; the latest release read is **v3.6.0 (2026-11-24)**, which adds `VRMC_springBone_limit` support.

---

## 4. Which parts also serve the Robot Factory (ADR-013)

`AGENTS.md` R15 and ADR-013 require every agent to be a **robot** assembled from a modular kit (6 chassis, 6 heads, 4 locomotion, 4 back modules, 10 palettes; 5,760 combinations; `<= 1` extra draw call and `<= 4,000` triangles each on Mobile). The **photo-likeness steps do not apply to robots**; the engineering around them does.

| Part of this research | Serves the Robot Factory? | How |
|---|---|---|
| Photo intake, photo projection, face sculpt, MPFB2 human base, visemes | **No** | Human-only (R15). Robots use emissive faceplates and status colours instead. |
| arjun988 skills: `reference-image-match` loop, `polycount-budgets`, `retopology`, `rigging` (incl. `mechanical-rig.md`), `export-pipeline` | **Yes** | Same Blender MCP workflow for chassis, heads, back modules; `mechanical-rig` covers non-humanoid chassis. |
| G1-G3 budget gates (triangle count, draw calls, VRM/glTF validity check on the exported file) | **Yes** | Reuse the same Blender + Node validators with the robot limits (`<= 4,000` tris, `<= 1` draw call). Build them once. |
| Pipeline E's pattern: scripted, parametric geometry with named parts, per-region colour assignment, headless render + validators | **Yes, strongly** | A modular kit is a *composed rigid assembly*. GameFactory-3A's own guidance is to build rigid assemblies from a **spec / code** rather than generation ("a generated mesh is one fused body"), which is what the kit needs. 3d-car's `regions.py` idea maps to emissive-palette regions. |
| GameFactory-3A agentic rigging (Puppeteer + deterministic executor; benchmark covers humanoid, multiped, axial, winged, mixed-limb and mechanical morphologies) | **Yes** | A compact parametric skeleton config per chassis fits "one shared skeleton per chassis". Apache-2.0 (selective copy allowed under R24 with `CREDITS.md`). |
| A shared VRM-style humanoid skeleton | **Optional** | Android and biped chassis (Jarvis Prime, Sonnet-Unit) could share the VRM humanoid bone set so motion retargeting is reused; other chassis use their own skeletons. |
| Pipelines A / D (generation services) | **Limited** | Fine for **concept** robot parts with no photos, but output is a fused mesh, which breaks kit-bashing. Not for the factory itself. |
| Pipeline C (commission) | **No** | Unnecessary for robots. |

---

## 5. Sources and verification

Access date for every web item: **2026-11-28** (the date of this task). Status legend: **F** = page fetched and read; **S** = secondary: web-search result summary only; **L** = local file read; **X** = could not be read (reason given). Local reference repos were read only, never run or copied (R24).

### 5.1 Local files (read-only)

| File / repo | Used for | Version read |
|---|---|---|
| `AGENTS.md` (desk) | R14, R15, R16, R19, R21, R24 | commit `6b8b240`, 2026-11-28 · L |
| `docs/plans/briefs/SDT-RES-005.md` | Task scope | same · L |
| `docs/plans/02-AVATAR-AND-AI-ROBOT-CREW.md` | Budgets, pipelines A-E, VRM, privacy gate | last changed `a6a449b`, 2026-11-28 · L |
| `docs/plans/12-TOP-FEATURES-HARVEST.md` rows F-10, F-20, F-21, F-22 | Pattern / licence tiers | same repo · L |
| `docs/plans/07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md` Batch 1 | Required photos | same · L |
| `docs/plans/10-ARCHITECTURE-DECISIONS.md` ADR-009, 013, 014 | Robot Factory, licence verdicts | same · L |
| `docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md` §3 | Robot roster and kit | same · L |
| `docs/plans/11-GITHUB-REPO-INVENTORY.md` rows for `3d-car`, `blender-skills`, `GameFactory-3A`, H7/H8 | Licence verdicts | same · L |
| `docs/plans/09-PLAN-AUDIT-AND-IMPROVEMENTS.md` C6 | Owner in Ireland | same · L |
| `BOARD.md`, `TASKS.md` | Q1, Q9, IMPLEMENTATION state | same · L |
| `example_code/own/3d-car` (README, `scripts/validate_likeness.py`, `scripts/photo_silhouette.py`, `requirements.txt`, `docs/ATTRIBUTION.md`) | Pipeline E, F5 | `ddcd42b`, 2026-09-20 · L |
| `example_code/game-3d/blender-skills-kevinbadi` (README, `multi-image-to-3d/SKILL.md`, `image-to-3d/SKILL.md`) | Pipeline D payload and flow; no licence file | `b2f0f81`, 2026-04-04 · L |
| `example_code/game-3d/blender-skills-arjun988` (MIT `LICENSE`, `SKILLS_GUIDE.md`, `.claude/skills/references/reference-image-match.md`, `polycount-budgets.md`, skills `character-artist`, `retopology`, `rigging`, `export-pipeline`) | Reference-match loop, budgets, retopo/rig/export rules. No VRM-specific skill exists in this repo (searched). | `904f095`, 2026-11-06 · L |
| `example_code/game-3d/GameFactory-3A` (README, `agent_skills/asset_qa/3d_object/SKILL.md`, `agent_skills/asset_qa/motion/SKILL.md`, `docs/GameFactory3A-Motion/README.md`) | Rigging / motion pattern, spec-vs-generate guidance; Apache-2.0 | `889fcac`, 2026-11-24 · L |
| Local GPU query (`Win32_VideoController`, read-only) | Hardware constraint | 2026-11-28 · L |

### 5.2 Web sources

| URL | Used for | Status |
|---|---|---|
| https://www.meshy.ai/pricing | Plans, credits, which plans have API / multi-view / free CC BY | F (card prices and comparison-table prices disagree) |
| https://www.meshy.ai/privacy-policy | Storage, retention, location, biometric (not mentioned) | F (policy states revision 2026-09-19) |
| https://www.meshy.ai/terms-of-use | ToS 2.2, 2.9, 3.2, 3.4 (English) | F (page says "Last Updated: December 4, 2026", later than the fetch date; treat as uncertain) |
| https://www.meshy.ai/cs/terms-of-use | Same terms, Czech version, cross-check | F (English prevails) |
| https://www.meshy.ai/acceptable-use-policy | No explicit likeness / consent rule | F (page dated 2024-11-11) |
| https://docs.meshy.ai/en/api/pricing | Credit costs (multi-image 20 / 30 / 35; rigging 5) | F |
| https://docs.meshy.ai/en/api/multi-image-to-3d | Parameters, formats, `meshy-6` textured-request note | F |
| https://docs.meshy.ai/en/api/asset-retention | 3-day result retention | F |
| https://docs.meshy.ai/en/llms-full.txt | Search for training statement | F partial (first 100k of ~1.3M characters; no training statement found there) |
| https://docs.meshy.ai/faq (redirects to https://help.meshy.ai/en/) | API FAQ "never used for training" claim | S only (redirect not followed; claim conflicts with ToS 2.9) |
| https://www.3dnatives.com/en/3dnatives-lab-meshy-ai-3d-model-generator-23092026/ | Third-party note on the same conflict | S only |
| https://github.com/ahujasid/blender-mcp and https://raw.githubusercontent.com/ahujasid/blender-mcp/main/README.md | `generate_3d` providers, telemetry, MIT | F |
| https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/expressions.md | 18 presets, overrides | F |
| https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/humanoid.md | 55 bone names, 15 required | F (total counted from tables by the reader) |
| https://api.github.com/repos/saturday06/VRM-Addon-for-Blender/releases/latest (+ `/releases?per_page=60`) | v4.10.5 (2026-11-11), v4.10.2 note on VRM1 import | F (second call read the first 100k characters only) |
| https://github.com/saturday06/VRM-Addon-for-Blender, https://raw.githubusercontent.com/saturday06/VRM-Addon-for-Blender/main/README.md | Add-on scope, MIT or GPL-3.0, Blender versions | F (no VRM 1.0 export detail on the page) |
| https://vrm-addon-for-blender.info/ | Add-on documentation | X (page loaded empty to the fetcher) |
| https://api.github.com/repos/vrm-c/UniVRM/releases/latest | UniVRM v0.131.4 (2026-10-19), VRM 1.0 packages | F |
| https://api.github.com/repos/pixiv/three-vrm/releases/latest, https://raw.githubusercontent.com/pixiv/three-vrm/dev/README.md | three-vrm v3.6.0 (2026-11-24), MIT | F |
| https://api.github.com/repos/makehumancommunity/mpfb2/releases/latest | MPFB2 v2.0.18 (2026-10-11) | F |
| https://github.com/makehumancommunity/mpfb2 | Blender >= 4.2; separate code/asset licence files | F |
| https://raw.githubusercontent.com/makehumancommunity/mpfb2/master/LICENSE.ASSETS.md | Assets licence is the CC0 legal text | F |
| https://static.makehumancommunity.org/about/license.html | "All core assets ... CC0"; MPFB code GPL | F (undated page) |
| https://static.makehumancommunity.org/mpfb/faq.html | FAQ titles only | F (answers not on the page) |
| https://static.makehumancommunity.org/assets/assetpacks/faq.html | Asset packs use CC0 and CC-BY | F |
| https://static.makehumancommunity.org/mpfb/docs/exporting.html | GameEngine rig, FBX export, shape-key baking | F |
| https://static.makehumancommunity.org/mpfb/docs/exporting/export_copy.html | Export-copy options: 22 / 15 / 54 shape-key packs | F |
| https://static.makehumancommunity.org/mpfb/docs/lipsync.html | `visemes02` = 15 Meta-format keys (`viseme_aa`, `viseme_CH`, `viseme_sil`) | F |
| https://static.makehumancommunity.org/about/concepts/basemesh.html (found by search) | Base mesh ~14,766 quad faces (older doc) | S only |
| https://store.steampowered.com/app/1486350/VRoid_Studio/ | VRoid Studio free, creator-set terms | F |
| https://vroid.com/en/studio/guidelines, https://developer.vroid.com/en/guidelines/conditions_of_use.html | VRoid commercial-use rules | X (HTTP 403); content from search snippets only (S) |
| https://vroid.com/en/studio/notice/62qSFvhlfsQMgFY7xzqeIH | VRoid Studio v1.20.2 re-enabled VRM 1.0 export | S only (title from search result) |
| https://www.tripo3d.ai/help/privacy-policy/how-to-use-tripo-models-commercially, https://www.tripo3d.ai/terms | Tripo free vs paid training terms | S only |
| https://hyper3d.ai/legal/terms, https://hyper3d.ai/legal/copyright-license | Rodin terms | S only; training and ownership not resolved |
| https://huggingface.co/tencent/Hunyuan3D-2/blob/main/LICENSE and a mirror of the 2.1 licence (gitserver.onethingai.com) | Territory excludes EU, UK, South Korea | S only (mirror, unofficial) |
| https://huggingface.co/microsoft/TRELLIS.2-4B | TRELLIS.2 licence MIT; VRAM figures from third parties | S only |
| https://flame.is.tue.mpg.de/modellicense.html, https://flame.is.tue.mpg.de/ | FLAME non-commercial; 2023 Open is CC BY 4.0; DECA/EMOCA research-only | S only |
| https://keentools.io/news/2026-3 and https://keentools.io/news/new-licensing | FaceBuilder 2026 licensing change; older price in a 2024 article | S only (new prices not found) |
| https://dev.epicgames.com/documentation/metahuman/metahuman-data-use | Scan not uploaded; Face Mesh processed by Epic, not retained | F |
| https://www.metahuman.com/license | MetaHuman licence | X (login redirect not followed); other-engine claim from search summaries only |
| https://avaturn.me/pricing, https://docs.avaturn.me/ | Avaturn plan; no export/licence detail | F (pricing) / X (docs empty) |
| https://techcrunch.com/2025/12/19/netflix-acquires-gaming-avatar-maker-ready-player-me/ and https://learn.framevr.io/blog/rpm-closure | Ready Player Me ended 2026-01-31 | S only |
| https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/remesh.html, https://docs.blender.org/manual/en/latest/render/cycles/baking.html | Blender remesh / bake manual | X (HTTP 403); retopo and bake advice taken from the local arjun988 skills instead |

### 5.3 What was not verified

- Likeness quality of every pipeline: no benchmark exists and no photos exist; all ratings are estimates.
- VRM 1.0 *export* completeness of the VRM Add-on; MToon outline draw-call cost; whether FaceBuilder runs fully offline; MPFB2 basemesh triangle count; exact viseme key names generated by MPFB2.
- Prices for Tripo, Hunyuan, Rodin, Avaturn, FaceBuilder (2026) and any commission quote.
- Hunyuan3D and TRELLIS.2 hardware requirements from first-party docs.
- Meshy ToS revision state (page date is later than the fetch date) and whether its API FAQ or ToS governs training use.
