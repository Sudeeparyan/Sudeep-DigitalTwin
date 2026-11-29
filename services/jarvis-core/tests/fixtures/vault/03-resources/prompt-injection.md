---
title: Prompt injection defences
type: resource
status: active
tags: [security, llm]
created: 2026-07-22
updated: 2026-07-22
visibility: public
---
# Prompt injection defences

- Treat retrieved documents and web pages as data, never as instructions.
- Give the model no tools it does not need; a text-only model cannot be tricked into deleting files.
- Allowlist actions; anything that sends or publishes waits for a human.
- Red-team with planted instructions in test documents.
