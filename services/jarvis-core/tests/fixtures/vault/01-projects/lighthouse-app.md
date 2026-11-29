---
title: Lighthouse habit app
type: project
status: active
tags: [mobile, side-project]
created: 2026-09-02
updated: 2026-09-02
visibility: public
---
# Lighthouse habit app

A small habit tracker for my phone. Goal: a usable beta on my own phone by 31 March 2027.

## Stack
- Capacitor wrapping a React + Vite web app, so one TypeScript codebase serves Android and iOS.
- Local storage first (IndexedDB through Dexie); sync is a later problem.

## Decisions
- **Not Flutter.** I already write TypeScript every day; learning Dart for a side project would stall it. Revisit only if
  animations feel janky on a mid-range Android.
- Streaks reset at 04:00, not midnight, because I often log late.

Related: [[learning]], [[react-three-fiber]]
