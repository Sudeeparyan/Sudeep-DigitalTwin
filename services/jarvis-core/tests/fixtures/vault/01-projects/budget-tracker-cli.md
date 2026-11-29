---
title: Budget tracker CLI in Rust
type: project
status: active
tags: [rust, finance]
created: 2026-07-11
updated: 2026-07-11
visibility: public
---
# Budget tracker CLI in Rust

My first real Rust program: reads the CSV export from my bank and sorts spending into categories.

- `rusqlite` keeps the transactions in a local SQLite file.
- Categories come from a TOML rules file (`"TESCO" -> groceries`).
- `clap` for the command line; `budget month 2026-10` prints the month's totals.
- Lesson: the borrow checker forced me to stop passing the whole state struct around; smaller functions came out
  of it.

See [[learning]], [[finances]].
