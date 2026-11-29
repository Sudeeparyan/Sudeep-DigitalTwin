# EXAMPLE_CODE.md — Local Reference Code (`example_code/`)

> **What this is:** read-only, shallow clones (latest commit only) of the repos the plans reuse, downloaded on 2026-11-28 at the owner's request.
> **Not on GitHub:** `example_code/` is listed in `.gitignore`. Only this index is committed, so any machine can re-create the folder (§3).
> **Nothing installed or run:** no `npm install`, no `pip install`, no scripts. Treat the code as untrusted until a task brief says otherwise.
> **Not vendoring:** the must-have repos are vendored separately into `vendor/` as filtered snapshots (`vendor/sync.py`, `SDT-OPS-002`). The old portfolio is **not** vendored (since 2026-11-29, `AGENTS.md` R16): its local clone here is the only copy this project reads.

---

## 1. How to Use It

| Tier | Count | Meaning |
|---|---:|---|
| ✅ Use in the app | 46 | Licence allows reuse **and** the plan reuses it. Copy only what a task brief asks for, credit it in `CREDITS.md` |
| 💡 Ideas only | 11 | Read to learn the design; **copy no code** (AGPL, no licence, or the plan says *Pattern*) |
| 🔬 Research first | 4 | A research task decides first (`SDT-RES-008`, `SDT-RES-009`) |

Rules: `AGENTS.md` **R24** (licence verdicts in [11 §4](plans/11-GITHUB-REPO-INVENTORY.md) are binding). Feature IDs `F-nn` point to [12-TOP-FEATURES-HARVEST.md](plans/12-TOP-FEATURES-HARVEST.md).

---

## 2. What Is Downloaded (64 repos)

### 1. The 4 must-have repos (4)

| Folder | Source | Commit | Licence | Tier | Used for |
|---|---|---|---|---|---|
| `example_code/core/SecondBrain` | [Sudeeparyan/SecondBrain](https://github.com/Sudeeparyan/SecondBrain) | `378fe7987887` (2026-09-19) | your own code | ✅ Use in the app | Memory engine (F-01): PARA vault, `brain.py`, skills, librarian |
| `example_code/core/OpenJarvis` | [Sudeeparyan/OpenJarvis](https://github.com/Sudeeparyan/OpenJarvis) | `9c03f6c9a37f` (2026-11-28) | Apache-2.0 | ✅ Use in the app | Jarvis backend spine: agents, memory, scheduler, speech, MCP, evals, traces (F-71) |
| `example_code/core/billion-context` | [Sudeeparyan/billion-context](https://github.com/Sudeeparyan/billion-context) | `65b1a32cab53` (2026-11-28) | MIT (LICENSE file) | ✅ Use in the app | Context compression for dev desks and Jarvis's lifetime thread (F-45) |
| `example_code/core/portfolio-legacy` | [Sudeeparyan/sudeeparyan.github.io](https://github.com/Sudeeparyan/sudeeparyan.github.io) | `87bc39ee5c0d` (2026-11-21) | your own code | ✅ Use in the app | Biography + 2D `/portfolio` content (`SDT-DATA-002`) |

### 2. Your own repos reused by the Twin (18)

| Folder | Source | Commit | Licence | Tier | Used for |
|---|---|---|---|---|---|
| `example_code/own/Sudeep-wiki` | [Sudeeparyan/Sudeep-wiki](https://github.com/Sudeeparyan/Sudeep-wiki) | `ef9aa4779eb9` (2026-04-06) | your own code | ✅ Use in the app | Ingest-time wiki compilation idea file (F-02) |
| `example_code/own/Sudeep_final_submission` | [Sudeeparyan/Sudeep_final_submission](https://github.com/Sudeeparyan/Sudeep_final_submission) | `221863c3998f` (2026-08-15) | your own code | ✅ Use in the app | Converter with confidence scores (F-03) |
| `example_code/own/UniFund-Cityupstart` | [Sudeeparyan/UniFund-Cityupstart](https://github.com/Sudeeparyan/UniFund-Cityupstart) | `9e6a6db00806` (2026-06-17) | your own code | ✅ Use in the app | Twin level grows with context + connectors (F-04) |
| `example_code/own/ICARE` | [Sudeeparyan/ICARE](https://github.com/Sudeeparyan/ICARE) | `83a19bde91fd` (2025-11-15) | your own code | ✅ Use in the app | Visible hierarchical agents (F-05); flagship machine room |
| `example_code/own/TRACE` | [Sudeeparyan/TRACE](https://github.com/Sudeeparyan/TRACE) | `5f9bb8ae2c9b` (2026-02-02) | your own code | ✅ Use in the app | Detect → fix → verify self-healing (F-06); flagship machine room |
| `example_code/own/AWS_Integration` | [Sudeeparyan/AWS_Integration](https://github.com/Sudeeparyan/AWS_Integration) | `055b0df7be13` (2025-11-01) | your own code | ✅ Use in the app | MCP server deployment + deploy verifier (F-06) |
| `example_code/own/thesis-project` | [Sudeeparyan/thesis-project](https://github.com/Sudeeparyan/thesis-project) | `4b0c67435c83` (2026-02-24) | your own code | ✅ Use in the app | Intention sharing + seeded A/B runs (F-07, F-61); flagship |
| `example_code/own/GRASP` | [Sudeeparyan/GRASP](https://github.com/Sudeeparyan/GRASP) | `5bb0e6989f51` (2026-09-06) | your own code | ✅ Use in the app | Driving simulation; flagship machine room |
| `example_code/own/DSA` | [Sudeeparyan/DSA](https://github.com/Sudeeparyan/DSA) | `09b408cb96d4` (2026-11-17) | your own code | ✅ Use in the app | Compute-once 3D replays + Code Realm (F-08, F-09); flagship |
| `example_code/own/3d-car` | [Sudeeparyan/3d-car](https://github.com/Sudeeparyan/3d-car) | `ddcd42b8e2d9` (2026-09-20) | your own code | ✅ Use in the app | Photos → 3D model pipeline; avatar option E (F-10) |
| `example_code/own/template-resume-automation` | [Sudeeparyan/template-resume-automation](https://github.com/Sudeeparyan/template-resume-automation) | `bb3e1d4c5bf7` (2026-11-21) | your own code | ✅ Use in the app | Career agent that never sends (F-11); flagship |
| `example_code/own/public-resume-builder` | [Sudeeparyan/public-resume-builder](https://github.com/Sudeeparyan/public-resume-builder) | `8b4ef43171af` (2026-03-29) | your own code | ✅ Use in the app | Public vs private template split (F-12) |
| `example_code/own/accessibility-auditor` | [Sudeeparyan/accessibility-auditor](https://github.com/Sudeeparyan/accessibility-auditor) | `1a2c46fae84d` (2026-02-17) | your own code | ✅ Use in the app | Rules + LLM hybrid checker (F-13); flagship |
| `example_code/own/Sustainify` | [Sudeeparyan/Sustainify](https://github.com/Sudeeparyan/Sustainify) | `7918428d3926` (2026-05-23) | your own code | ✅ Use in the app | AI-readable project guide format (F-14) |
| `example_code/own/VisionIreland_DUB14` | [Sudeeparyan/VisionIreland_DUB14](https://github.com/Sudeeparyan/VisionIreland_DUB14) | `fcba9326c209` (2026-01-18) | your own code | ✅ Use in the app | Audio narration for blind users (F-15) |
| `example_code/own/AgentMarketPlace` | [Sudeeparyan/AgentMarketPlace](https://github.com/Sudeeparyan/AgentMarketPlace) | `46ad83f91fe0` (2026-03-11) | your own code | ✅ Use in the app | Agent leaderboard + phased plan (F-16) |
| `example_code/own/DSW-Local-RAG` | [Sudeeparyan/DSW-Local-RAG](https://github.com/Sudeeparyan/DSW-Local-RAG) | `27bc92bc3164` (2026-05-13) | your own code | ✅ Use in the app | Local RAG; the pilot RAG machine room; flagship |
| `example_code/own/AI_Academy` | [Sudeeparyan/AI_Academy](https://github.com/Sudeeparyan/AI_Academy) | `a14e67608e14` (2025-02-20) | your own code | ✅ Use in the app | Soliton career exhibit; flagship machine room |

### 3. Game and 3D (6)

| Folder | Source | Commit | Licence | Tier | Used for |
|---|---|---|---|---|---|
| `example_code/game-3d/Claude-Code-Game-Studios` | [Donchitos/Claude-Code-Game-Studios](https://github.com/Donchitos/Claude-Code-Game-Studios) | `abc0de79d6ce` (2026-11-09) | MIT | 💡 Ideas only | Game brief → build → `/cut` flow (F-30) |
| `example_code/game-3d/awesome-gamedev-agent-skills` | [gamedev-skills/awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) | `c6ca6c41c839` (2026-11-12) | Apache-2.0 | ✅ Use in the app | Copy three.js / camera / joystick / HUD skills (F-31) |
| `example_code/game-3d/GameFactory-3A` | [OpenDCAI/GameFactory-3A](https://github.com/OpenDCAI/GameFactory-3A) | `889fcac0dd97` (2026-11-24) | Apache-2.0 | ✅ Use in the app | Rigging + motion chain; copy selectively (F-22) |
| `example_code/game-3d/blender-skills-arjun988` | [arjun988/blender-skills](https://github.com/arjun988/blender-skills) | `904f095d8f36` (2026-11-06) | MIT | ✅ Use in the app | 94 Blender skills, reference-match loop (F-21) |
| `example_code/game-3d/blender-skills-kevinbadi` | [kevinbadi/blender-skills](https://github.com/kevinbadi/blender-skills) | `b2f0f816d320` (2026-04-04) | none | 💡 Ideas only | Multi-photo → 3D; no licence (F-20) |
| `example_code/game-3d/the-delegation` | [arturitu/the-delegation](https://github.com/arturitu/the-delegation) | `16c97c43d1c3` (2026-04-04) | see LICENSE file | 💡 Ideas only | 3D agent office design (F-32) |

### 4. Agents, orchestration and self-improvement (10)

| Folder | Source | Commit | Licence | Tier | Used for |
|---|---|---|---|---|---|
| `example_code/agents/harness2` | [google-research/harness2](https://github.com/google-research/harness2) | `686881751887` (2026-11-01) | Apache-2.0 | ✅ Use in the app | Propose → Probe → Compose improvement loop (F-70) |
| `example_code/agents/paperclip` | [paperclipai/paperclip](https://github.com/paperclipai/paperclip) | `629281b1e8a4` (2026-11-28) | MIT | 💡 Ideas only | Budgets, org chart, approvals (F-80) |
| `example_code/agents/ruflo` | [ruvnet/ruflo](https://github.com/ruvnet/ruflo) | `df1204f53829` (2026-11-27) | MIT | 💡 Ideas only | Swarm hand-offs, PII strip before outbound work (F-86) |
| `example_code/agents/gstack` | [garrytan/gstack](https://github.com/garrytan/gstack) | `5bf787370cab` (2026-11-28) | MIT | ✅ Use in the app | Copy review / QA / security skills (F-82) |
| `example_code/agents/timon` | [ai-timon/timon](https://github.com/ai-timon/timon) | `7704affce750` (2026-11-28) | AGPL-3.0 | 💡 Ideas only | Quota fallback, lessons memory (F-76, F-81). **AGPL: never copy code** |
| `example_code/agents/llm-council` | [karpathy/llm-council](https://github.com/karpathy/llm-council) | `92e1fccb1bdc` (2025-11-22) | none | 💡 Ideas only | Model council for simulations (F-60); no licence |
| `example_code/agents/AgentPilot` | [HKUDS/AgentPilot](https://github.com/HKUDS/AgentPilot) | `e5a81e763500` (2026-11-12) | MIT | 🔬 Research first | Strategy model for next experiment (F-72) |
| `example_code/agents/agent-lightning` | [microsoft/agent-lightning](https://github.com/microsoft/agent-lightning) | `6d7f272806d0` (2026-11-26) | MIT | 🔬 Research first | RL on agent traces, later (F-73) |
| `example_code/agents/agency-agents` | [msitarzewski/agency-agents](https://github.com/msitarzewski/agency-agents) | `8ae6164602c9` (2026-11-08) | MIT | 💡 Ideas only | Specialist robot personas (F-26) |
| `example_code/agents/spec-kit` | [github/spec-kit](https://github.com/github/spec-kit) | `f2010547121b` (2026-11-25) | MIT | 💡 Ideas only | Brief templates (F-85) |

### 5. Skill packs (5)

| Folder | Source | Commit | Licence | Tier | Used for |
|---|---|---|---|---|---|
| `example_code/skills/mattpocock-skills` | [mattpocock/skills](https://github.com/mattpocock/skills) | `bbadaa631c37` (2026-11-27) | MIT | ✅ Use in the app | Copy engineering skills incl. `/retro` (F-75, F-83) |
| `example_code/skills/agent-rules-books` | [mattpocock/agent-rules-books](https://github.com/mattpocock/agent-rules-books) | `a7d764904450` (2026-05-13) | MIT | ✅ Use in the app | Copy `nano` rule sets for desks (F-84) |
| `example_code/skills/anthropic-skills` | [anthropics/skills](https://github.com/anthropics/skills) | `e4bb5d960d87` (2026-11-16) | none | ✅ Use in the app | Copy docs / PDF / XLSX skills; check each skill's licence |
| `example_code/skills/modern-web-guidance` | [GoogleChrome/modern-web-guidance](https://github.com/GoogleChrome/modern-web-guidance) | `2b4aa13a72dd` (2026-11-23) | Apache-2.0 | ✅ Use in the app | Copy web-quality skill (F-35) |
| `example_code/skills/vercel-skills` | [vercel-labs/skills](https://github.com/vercel-labs/skills) | `e7fd0e9e52f0` (2026-11-27, v1.9.1) | MIT | ✅ Use in the app | Agent Hub tool ([15](plans/15-AGENT-HUB.md)); added 2026-11-29 |

### 6. Design and UI (4)

| Folder | Source | Commit | Licence | Tier | Used for |
|---|---|---|---|---|---|
| `example_code/design/impeccable` | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | `2fc5e1459efb` (2026-11-26) | Apache-2.0 | ✅ Use in the app | Slop detector in CI (F-34) |
| `example_code/design/taste-skill` | [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | `952435f63ace` (2026-11-27) | MIT | ✅ Use in the app | Art-direction skill for HUD / 2D route |
| `example_code/design/emil-skills` | [emilkowalski/skills](https://github.com/emilkowalski/skills) | `64eb3deb9a5f` (2026-11-15) | MIT | ✅ Use in the app | Animation and motion skills (F-36) |
| `example_code/design/pretext` | [chenglou/pretext](https://github.com/chenglou/pretext) | `6ed1edd29469` (2026-11-18) | MIT (LICENSE file) | ✅ Use in the app | Text layout library for 3D labels (F-37) |

### 7. Voice, sound and video (8)

| Folder | Source | Commit | Licence | Tier | Used for |
|---|---|---|---|---|---|
| `example_code/voice-video/voicebox` | [jamiepine/voicebox](https://github.com/jamiepine/voicebox) | `a24f8ad99e02` (2026-11-27) | MIT | ✅ Use in the app | Local voice clone service (F-23), owner-only by default |
| `example_code/voice-video/personaplex` | [NVIDIA/personaplex](https://github.com/NVIDIA/personaplex) | `16419a2ef7b9` (2026-11-05) | MIT | 🔬 Research first | Full-duplex talk (F-24); model licence separate |
| `example_code/voice-video/earshot` | [Leonxlnx/earshot](https://github.com/Leonxlnx/earshot) | `7a7f7c5c70d4` (2026-11-20) | MIT | ✅ Use in the app | Game sound pack generator (F-33) |
| `example_code/voice-video/claude-code-video-toolkit` | [digitalsamba/claude-code-video-toolkit](https://github.com/digitalsamba/claude-code-video-toolkit) | `463f7be001e5` (2026-11-27) | MIT | ✅ Use in the app | Devlog / launch video tool (F-90) |
| `example_code/voice-video/video-editing-skill` | [social-media-skills/video-editing-skill](https://github.com/social-media-skills/video-editing-skill) | `f94d0517d717` (2026-11-11) | MIT | ✅ Use in the app | Talking-head edit tool (F-91) |
| `example_code/voice-video/youtube-agent-skill` | [Jakeschincariol/youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill) | `a2feb2104981` (2026-09-16) | MIT | ✅ Use in the app | Copy YouTube skills (F-92) |
| `example_code/voice-video/claude-watch` | [taoufik123-collab/claude-watch](https://github.com/taoufik123-collab/claude-watch) | `7711231e4c47` (2026-07-24) | MIT | ✅ Use in the app | `/watch` + Video Memory (F-93–F-95, [14](plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)); added 2026-11-28 |
| `example_code/voice-video/brag` | [latent-spaces/brag](https://github.com/latent-spaces/brag) | `06379432a924` (2026-11-15) | MIT (music CC BY 4.0) | ✅ Use in the app | `/brag-slim` Brag Studio (F-96–F-98, [14](plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)); added 2026-11-28; 113 MB, mostly sample videos and sounds |

### 8. Ingestion, code graphs and tools (4)

| Folder | Source | Commit | Licence | Tier | Used for |
|---|---|---|---|---|---|
| `example_code/ingestion/markitdown` | [microsoft/markitdown](https://github.com/microsoft/markitdown) | `ed178952a667` (2026-11-06) | MIT | ✅ Use in the app | File → Markdown converter (F-40) |
| `example_code/ingestion/code-review-graph` | [tirth8205/code-review-graph](https://github.com/tirth8205/code-review-graph) | `bbdda4b9e4b4` (2026-11-12) | MIT | ✅ Use in the app | Code graph per repo for Lite Labs (F-42) |
| `example_code/ingestion/mcp-servers` | [modelcontextprotocol/servers](https://github.com/modelcontextprotocol/servers) | `b502fd9fc711` (2026-11-27) | see LICENSE file | ✅ Use in the app | Jarvis MCP tool belt (F-44) |
| `example_code/ingestion/last30days-skill` | [mvanhorn/last30days-skill](https://github.com/mvanhorn/last30days-skill) | `5aabbc227096` (2026-11-27) | MIT | ✅ Use in the app | Research Radar robot skill (F-51) |

### 9. Career and growth agents (4)

| Folder | Source | Commit | Licence | Tier | Used for |
|---|---|---|---|---|---|
| `example_code/career/career-ops` | [career-ops-hq/career-ops](https://github.com/career-ops-hq/career-ops) | `e1987a979163` (2026-11-28) | MIT | 💡 Ideas only | Career robot flow (F-50) |
| `example_code/career/ai-job-search` | [ai-job-search-dev/ai-job-search](https://github.com/ai-job-search-dev/ai-job-search) | `f8934a4134a3` (2026-11-28) | MIT | 💡 Ideas only | Career robot flow (F-50) |
| `example_code/career/linkedin-agent-skill` | [Jakeschincariol/linkedin-agent-skill](https://github.com/Jakeschincariol/linkedin-agent-skill) | `add2c23882fe` (2026-09-07) | MIT | ✅ Use in the app | Copy LinkedIn skills for Studio-Cam (F-52) |
| `example_code/career/founder-skill` | [Jakeschincariol/founder-skill](https://github.com/Jakeschincariol/founder-skill) | `fd9385b0cfe1` (2026-10-06) | MIT | ✅ Use in the app | Copy Founder Board skills (F-53) |

### 10. Training (1)

| Folder | Source | Commit | Licence | Tier | Used for |
|---|---|---|---|---|---|
| `example_code/training/Soup` | [MakazhanAlpamys/Soup](https://github.com/MakazhanAlpamys/Soup) | `c19834b384d4` (2026-11-28) | Apache-2.0 | 🔬 Research first | Persona LoRA later, only if prompting fails (F-74) |

---

## 3. Re-create the Folder on Another Machine

Run from the repo root in Git Bash. It clones the same repos at their latest commit (the commits above are what was downloaded on 2026-11-28).

```bash
while read group name repo; do
  git -c core.longpaths=true clone --depth 1 --single-branch --no-tags \
    "https://github.com/$repo.git" "example_code/$group/$name"
done <<'EOF'
core SecondBrain Sudeeparyan/SecondBrain
core OpenJarvis Sudeeparyan/OpenJarvis
core billion-context Sudeeparyan/billion-context
core portfolio-legacy Sudeeparyan/sudeeparyan.github.io
own Sudeep-wiki Sudeeparyan/Sudeep-wiki
own Sudeep_final_submission Sudeeparyan/Sudeep_final_submission
own UniFund-Cityupstart Sudeeparyan/UniFund-Cityupstart
own ICARE Sudeeparyan/ICARE
own TRACE Sudeeparyan/TRACE
own AWS_Integration Sudeeparyan/AWS_Integration
own thesis-project Sudeeparyan/thesis-project
own GRASP Sudeeparyan/GRASP
own DSA Sudeeparyan/DSA
own 3d-car Sudeeparyan/3d-car
own template-resume-automation Sudeeparyan/template-resume-automation
own public-resume-builder Sudeeparyan/public-resume-builder
own accessibility-auditor Sudeeparyan/accessibility-auditor
own Sustainify Sudeeparyan/Sustainify
own VisionIreland_DUB14 Sudeeparyan/VisionIreland_DUB14
own AgentMarketPlace Sudeeparyan/AgentMarketPlace
own DSW-Local-RAG Sudeeparyan/DSW-Local-RAG
own AI_Academy Sudeeparyan/AI_Academy
game-3d Claude-Code-Game-Studios Donchitos/Claude-Code-Game-Studios
game-3d awesome-gamedev-agent-skills gamedev-skills/awesome-gamedev-agent-skills
game-3d GameFactory-3A OpenDCAI/GameFactory-3A
game-3d blender-skills-arjun988 arjun988/blender-skills
game-3d blender-skills-kevinbadi kevinbadi/blender-skills
game-3d the-delegation arturitu/the-delegation
agents harness2 google-research/harness2
agents paperclip paperclipai/paperclip
agents ruflo ruvnet/ruflo
agents gstack garrytan/gstack
agents timon ai-timon/timon
agents llm-council karpathy/llm-council
agents AgentPilot HKUDS/AgentPilot
agents agent-lightning microsoft/agent-lightning
agents agency-agents msitarzewski/agency-agents
agents spec-kit github/spec-kit
skills mattpocock-skills mattpocock/skills
skills agent-rules-books mattpocock/agent-rules-books
skills anthropic-skills anthropics/skills
skills modern-web-guidance GoogleChrome/modern-web-guidance
skills vercel-skills vercel-labs/skills
design impeccable pbakaus/impeccable
design taste-skill Leonxlnx/taste-skill
design emil-skills emilkowalski/skills
design pretext chenglou/pretext
voice-video voicebox jamiepine/voicebox
voice-video personaplex NVIDIA/personaplex
voice-video earshot Leonxlnx/earshot
voice-video claude-code-video-toolkit digitalsamba/claude-code-video-toolkit
voice-video video-editing-skill social-media-skills/video-editing-skill
voice-video youtube-agent-skill Jakeschincariol/youtube-agent-skill
voice-video claude-watch taoufik123-collab/claude-watch
voice-video brag latent-spaces/brag
ingestion markitdown microsoft/markitdown
ingestion code-review-graph tirth8205/code-review-graph
ingestion mcp-servers modelcontextprotocol/servers
ingestion last30days-skill mvanhorn/last30days-skill
career career-ops career-ops-hq/career-ops
career ai-job-search ai-job-search-dev/ai-job-search
career linkedin-agent-skill Jakeschincariol/linkedin-agent-skill
career founder-skill Jakeschincariol/founder-skill
training Soup MakazhanAlpamys/Soup
EOF
```

Refresh one repo: `git -C example_code/<group>/<name> pull --depth 1`.
