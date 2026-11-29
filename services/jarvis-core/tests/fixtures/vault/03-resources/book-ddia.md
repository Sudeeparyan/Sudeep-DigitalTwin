---
title: Designing Data-Intensive Applications
type: resource
status: active
tags: [books, distributed-systems]
created: 2026-02-20
updated: 2026-02-20
visibility: public
---
# Designing Data-Intensive Applications

Reading notes, chapters 5 to 9.

- Leader-based replication: writes go to the leader; followers can lag, so "read your own writes" needs care.
- Quorums: with n replicas, w + r > n means a read sees the latest write.
- Consensus (Raft, chapter 9) is what you need for a single leader that survives failures.
- Favourite idea: logs as the source of truth, everything else a derived view.

Part of [[learning]].
