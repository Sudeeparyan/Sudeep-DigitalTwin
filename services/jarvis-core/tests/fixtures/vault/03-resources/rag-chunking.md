---
title: Chunking for retrieval
type: resource
status: active
tags: [rag, llm]
created: 2026-06-02
updated: 2026-06-02
visibility: public
---
# Chunking for retrieval

- Fixed-size chunks are simple and surprisingly strong; semantic chunking helps when documents have clear sections.
- Overlap of 10-20% keeps sentences that straddle a boundary findable.
- Smaller chunks give better precision but lose context; attach the section heading to each chunk.
- Always evaluate on your own questions: published benchmarks rarely match your documents.

Used in [[thesis-retrieval]].
