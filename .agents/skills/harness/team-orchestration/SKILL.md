---
name: team-orchestration
description: Run a goal that is too big for one pass as a small team of agents - a lead that plans, briefs, gates and merges, specialists that each own one story with disjoint files, and an independent critic. Covers splitting work into ready stories, choosing a model tier per story, one-page briefs, parallel runs, PASS / CONCERNS / FAIL gates with evidence, story-done checks and escalation. Use when a task needs several specialists, parallel workers, subagents, or a multi-step build that must not lose quality between handoffs.
---

# Team Orchestration

One lead owns the result. Workers own one story each. Nothing counts as done until a check someone actually ran says so.

## 1. Frame the deliverable

Write down, before splitting anything:

- **Deliverable:** what exists at the end (files, a running app, a video, a report).
- **Done when:** 3-7 checks that a stranger could run and see pass (commands, screenshots at named sizes, a test count, a file that validates). Vague checks ("works well") are rewritten until they can fail.
- **Out of scope:** what this round will not do.

## 2. Split into ready stories

A story is one worker's job, small enough to finish in one session. Each story has: an ID, a goal, the files or folders it may touch (**disjoint** from every other story running at the same time), its own done-when checks, and its dependencies.

A story is **ready** only when: the acceptance checks are concrete, no question is open, its dependencies are merged, and its files do not overlap another running story. Stories that are not ready wait; do not start them "to save time".

## 3. Choose a tier per story

| Tier | Gets | Examples |
|---|---|---|
| High (strongest model, or the lead itself) | architecture, contracts, security and privacy, risky changes, every review and merge | API design, auth, data migrations |
| Mid | building with a clear brief | a UI panel, a test suite, an extractor |
| Low | mechanical work with an exact recipe | renames, manifests, formatting, data entry from a document |

A story that fails review twice at its tier goes one tier up. Security, privacy and contract work never goes down a tier.

## 4. Brief each worker in one page

```
ID / goal (one sentence)
Read first: <the 2-4 files or docs that matter>
You may change: <paths>; nothing else
Steps: <only where the order matters>
Done when: <the checks, as commands>
Return: what you changed, the real output of every check, anything you could not do and why
Stop and report if: a check fails twice the same way; you need a file outside your paths; anything needs money, an account or a public action
```

Workers start cold: the brief carries every fact they need. Do not send a worker the whole conversation.

## 5. Run

- Independent stories run in parallel, each in its own branch or worktree; dependent ones run in order.
- Keep at most as many workers as you can review the same day.
- A worker that stalls writes a resume note (what is done, what is next) so another session can continue.

## 6. Gate every result

For each returned story, the lead (or a critic who did not build it) writes a verdict:

- **PASS:** every done-when check was run and its output is in the report; the diff touches only the allowed paths; nothing in it contradicts the brief.
- **CONCERNS:** works, but with named risks; list each with a fix or an owner decision.
- **FAIL:** a check did not run or did not pass, paths were exceeded, or evidence is missing. Send a `<ID>-FIX1` brief with the exact failure.
- **NOT ASSESSED:** the gate could not be run; say why. Never round this up to PASS.

Read the evidence, not the summary: re-run at least one check yourself for every story you merge.

## 7. Story done, then integrate

- A story is done when each acceptance check is verified with real output and its merge leaves the full suite green.
- Merge one story at a time, in dependency order, and re-run the full suite after each merge.
- After the round: a short retro (what slowed us, which briefs were unclear, which checks caught real bugs) and one or two rules for the next round.
