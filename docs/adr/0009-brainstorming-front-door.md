---
type: Architecture Decision Record
title: ADR 0009 — Brainstorming fronts the mattpocock chain
description: Forked brainstorming finds intent and gates approval, then hands off by size to implement, to-spec + to-tickets, or the owner's /implement-spec and /wayfinder; all glue lives in the fork and the rule, never in sync skills.
tags: [adr, skills]
status: stable
---

# ADR 0009 — Brainstorming fronts the mattpocock chain

Date: 2026-12-01 · Status: accepted · Issues: #175, #177

## Context

The owner wants `brainstorming` from obra/superpowers (`skills/brainstorming` @ `22f0b463e7a5`, MIT) without the superpowers plugin. Upstream hands off to `superpowers:writing-plans`, writes designs to a superpowers path, and is pushed into use only by the plugin's `SessionStart` hook.

flint already carries the mattpocock engineering chain (`grilling`, `domain-modeling`, `prototype`, `research`, `to-spec`, `to-tickets`, `implement`, `implement-spec`, `wayfinder`), vendored in `sync` mode: `tools/skill-drift.py sync` 3-way merges upstream, so every flint edit inside them is a future conflict.

Facts that shape the hand-off:

- `implement-spec` and `wayfinder` set `disable-model-invocation`: no skill can invoke them, only the owner's slash command.
- `to-spec` applies `ready-for-agent` when it publishes. A spec published before approval is a build order on a guess.

Options:

1. Install the full superpowers plugin: rejected, owner wants a personal version without the plugin.
2. Vendor `brainstorming` as `sync`: rejected, flint rewrites the hand-off and paths, so every upstream change would conflict.
3. `fork` + glue only in `brainstorming` and a flint rule: picked.

## Decision

1. `skills/brainstorming/` is a `fork` in `vendored-skills.txt`. Upstream changes are read by hand (`skill-drift.py check brainstorming`), never merged by `sync`.
2. `brainstorming` owns intent discovery: the why, approaches, approval gate. After approval it hands off by size:
   - small change → short design in chat → `implement`
   - project (one session) → draft spec (`to-spec` template) in `.brainstorm/<topic>-spec.md` → builder check → approval → `to-spec` → `to-tickets` → owner runs `/implement-spec`
   - bigger than one session → owner runs `/wayfinder` (Destination = brainstorm result)
3. The draft waits in `.brainstorm/` until approval; `to-spec` publishes only the approved draft.
4. All glue lives in the fork and the flint rule (#179). No `sync` skill names `brainstorming` or is edited to call it.

## Consequences

- mattpocock syncs keep merging clean; the chain runs unchanged after the hand-off.
- Upstream brainstorming changes cost a hand review per `check`.
- The owner types `/implement-spec` and `/wayfinder` themselves: one extra step, by design of those skills.
- Missing tracker config surfaces at hand-off as "run `/setup-matt-pocock-skills`", as in `to-spec`.
