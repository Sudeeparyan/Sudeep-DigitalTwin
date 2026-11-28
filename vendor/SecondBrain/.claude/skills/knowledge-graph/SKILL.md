---
name: knowledge-graph
description: Build and explore the knowledge graph (Level 4). Use when the user says "build my knowledge graph", "show connections", "how are these notes related", "what connects to X", "find hidden links/patterns", or wants the visual map. Extracts notes, [[links]] and tags into a graph + Mermaid diagram.
---

# Knowledge Graph Skill

## Purpose
Map the **relationships** between notes — Level 4. Turns the vault into a graph of nodes
(notes, tags) and edges (`[[wiki-links]]`, shared tags) to surface hubs, clusters, and
non-obvious connections.

## Steps
1. Build the graph:
   ```bash
   python scripts/brain.py graph
   ```
   Outputs:
   - `.index/graph.json` — full machine-readable graph (nodes + edges).
   - `maps/knowledge-graph.md` — human-readable Mermaid diagram + the most-connected "hub" notes.
2. To answer "what connects to X" / "what's related to X":
   - Read `.index/graph.json`, find node `X`, and walk its edges (direct + 2-hop neighbours).
   - Report the connection paths, e.g. `land-ai-job → resume-system → rag-pipelines`.
3. To find **insights**: look for hub notes (high degree), bridge notes (connect two
   clusters), and shared-tag clusters. Summarize patterns the user might not have noticed.
4. View the diagram by opening `maps/knowledge-graph.md` (Mermaid renders in VS Code /
   GitHub / Obsidian).

## Rules
- Rebuild the graph after adding notes/links (or run `sync-brain`).
- Graph quality depends on `[[wiki-links]]` — if it's sparse, run `link-check` first and
  encourage linking (or use `new-note`, which links automatically).
- When reporting connections, cite the actual node ids/paths from `graph.json`.
