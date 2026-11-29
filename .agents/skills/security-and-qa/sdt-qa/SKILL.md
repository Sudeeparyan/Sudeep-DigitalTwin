---
name: sdt-qa
description: Test a running web build of the world or the 2D /portfolio route like a user, find bugs, and write a report. Use for QA tasks, regression passes, and the milestone gates SDT-M0..M7. Uses gstack's QA issue taxonomy and report templates.
source: SDT-authored by SDT-RES-004; it reads the MIT-licensed gstack files under ../gstack/qa/ (see ../LICENSES/)
# SDT: only works inside this repo, so the skills CLI hides it from outside discovery.
metadata:
  internal: true
---

# SDT QA

1. **Scope and tier:** Quick (smoke), Standard (every page and flow in the task), or Exhaustive (milestone gate). State the tier in the report.
2. **Viewports (mandatory, R6):** `1440x900` desktop, `390x844` mobile portrait, `844x390` mobile landscape. Look at every screenshot yourself; a passing script is not a visual check.
3. **Explore:** drive the app in a real browser (Playwright is the project's tool), walk each flow, watch the console and network panel, and try bad input and the back button.
4. **Classify each issue** with `../gstack/qa/references/issue-taxonomy.md` (severity levels and the 7 categories: Visual/UI, Functional, UX, Content, Performance, Console/Errors, Accessibility). Add the world-specific checks below.
5. **Report** with `../gstack/qa/templates/qa-report-template.md` (or `functional-report-template.md` for a functional-only pass). Put real command output and screenshot paths in the report; never invent results (R19).

## World-specific checks
- Draw calls per zone stay under 100 (R14); `npm run shots` fails the build otherwise.
- Touch controls work on a phone-sized viewport; the HUD does not cover the joystick or look pad.
- Privacy: `npm run privacy:scan` is clean and `apps/world/dist/` holds no private path, vault name, or source-map leak (R16, R21).
- The 2D `/portfolio` route works without WebGL and with keyboard only.

Do not edit application code while in QA mode; file findings, then fix in a separate task.
