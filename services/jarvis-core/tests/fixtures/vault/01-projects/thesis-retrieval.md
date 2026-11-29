---
title: MSc thesis: retrieval for contract review
type: project
status: active
tags: [msc, rag]
created: 2026-06-30
updated: 2026-06-30
---
# MSc thesis: retrieval for contract review

Question: does retrieval-augmented generation answer clause questions on long contracts better than a long-context
model alone?

- Golden set: 200 questions over 40 public sample contracts, each with the clause that answers it.
- Best chunk size so far: **512 tokens with 64 overlap**; 1024 lost precision, 256 split clauses in half.
- Hybrid search (BM25 + embeddings) beat embeddings alone by 9 points of recall@5.
- Submission deadline: 15 August 2027. Supervisor wants a draft of chapter 3 by February.

See [[rag-chunking]], [[sqlite-fts5]].
