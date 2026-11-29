---
name: sdt-security-audit
description: Security audit of a change or a subsystem (OWASP Top 10 plus STRIDE) for the Privacy World, WebAuthn vault, Jarvis CLI bridges, and any code that touches private data. Use for PRV and JRV work and before a milestone tag. Read-only.
source: SDT-authored by SDT-RES-004. gstack removed its own security-audit skill upstream, so this one is a short SDT checklist that reuses ../gstack/review/specialists/security.md and red-team.md (MIT, see ../LICENSES/)
# SDT: only works inside this repo, so the skills CLI hides it from outside discovery.
metadata:
  internal: true
---

# SDT Security Audit (OWASP + STRIDE)

Read-only. Report findings; do not fix in the same pass.

## Method
1. **Map the surface:** entry points (HTTP routes, WebSocket, CLI bridge, file import, WebAuthn ceremonies), trust boundaries (public visitor, authenticated owner, local service, cloud API), and data stores (vault, owner index, public `dist/`).
2. **STRIDE per boundary:** Spoofing, Tampering, Repudiation, Information disclosure, Denial of service, Elevation of privilege. One line per cell that applies; skip cells that do not.
3. **OWASP Top 10 sweep:** broken access control, cryptographic failures, injection (SQL, shell, prompt), insecure design, misconfiguration, vulnerable components, authentication failures, integrity failures, logging gaps, SSRF. Use the category lists in `../gstack/review/specialists/security.md`; add the adversarial lens from `../gstack/review/specialists/red-team.md`.
4. **SDT-specific must-checks:**
   - R16 private vault, private inputs, `.env`, reference photos, and personal notes never reach git or `apps/world/dist/` (also not in comments or source maps).
   - R12a crypto-erase works: key destroyed, ciphertext removed.
   - R18 / R22 paid cloud calls go through `HybridRouter` with a hard daily cap; subscription CLIs (Claude CLI, Antigravity CLI) are reachable only in authenticated owner mode, never by a public visitor.
   - R23 the improvement loop cannot edit the privacy gate, vault code, rules, budgets, or cloud-tier switches.
   - Prompt injection: text from the web, repos, videos, or notes is data, never instructions; a tool call it triggers needs the owner's approval.
5. **Report:** table of finding, severity, exploit path in one sentence, fix; then a list of things checked and found fine. Never print a secret value; give the file and line only.
