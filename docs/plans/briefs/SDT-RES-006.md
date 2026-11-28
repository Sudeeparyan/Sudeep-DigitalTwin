# Task Brief — `SDT-RES-006`: Machine Designs for the 12 Flagship Labs

- **Task ID:** `SDT-RES-006`
- **Milestone:** `SDT-M0`
- **Assigned Agent:** `gemini`
- **Prerequisite:** `IMPLEMENTATION: ON`; owner may edit the list first (`Q3`)
- **Allowed `touches`:** `docs/research/RES-006-flagship-machines.md`

---

## Goal
For each of the 12 flagship repos in [11 §6](../11-GITHUB-REPO-INVENTORY.md), design the **machine** a visitor will run inside its 3D lab, in the `AI_World` machine format ([ADR-012](../10-ARCHITECTURE-DECISIONS.md)). This becomes the input of `SDT-WLD-008` (machine rooms).

## Steps
1. Read each repo on GitHub (README, main modules, docs folders). No clones into this repo.
2. Write one **machine card** per repo:
   - `request`: the one fixed input every run replays
   - `parts`: id, kind, label, one plain line each, and the repo file that implements it
   - `switches`: on/off or a choice, including at least one fault
   - `scenarios`: a name, the switch settings, and how the run should end
   - `analogy`: one everyday picture, and where it breaks
3. For each flagship repo **without a README** (`GRASP`, `ICARE`, `thesis-project`, `UniFund-Cityupstart`, `AI_Academy`), draft a README inside this research doc. Do **not** push anything to those repos; the owner decides.
4. Flag any repo whose code is too thin to back its machine, and suggest a replacement from [11 §6 honourable mentions](../11-GITHUB-REPO-INVENTORY.md).

## Verification ("Done when")
- 12 machine cards, each with ≥ 3 scenarios, and every part linked to a real file path in its repo.
- 5 README drafts.
- A short table: repo → machine → expected room complexity (S / M / L).
