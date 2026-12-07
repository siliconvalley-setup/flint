---
type: Architecture Decision Record
title: ADR 0001 — flint extracted from vmCODE
description: This repo is canonical home; consumers vendor pinned copy, never edit in place.
tags: [adr]
status: stable
---

# ADR 0001 — flint extracted from vmCODE; consumers vendor a pinned copy

Date: 2026-07-21 · Status: accepted; ruleset and hook parts superseded by ADR [0011](./0011-remove-style-hook-and-windows.md)

## Context

flint was born inside vmCODE (a container build system), entangled with its
seed and Containerfile. Installing on new devices was manual. The ruleset's wording is load-bearing
(benchmark-validated upstream), so two editable copies would be an
instruction-drift hazard — the same class of bug that motivated flint's
creation (marketplace clones running 35 commits behind).

## Decision

This repo is flint's single canonical home: ruleset, hook, installer,
tests, docs. vmCODE (and any future consumer) vendors a **pinned
copy** — pin recorded in the consumer's version manifest, updated by explicit
ref-bump, never edited in place. Cutover was immediate: no window with two
masters.

## Consequences

- Ruleset/hook edits happen here, propagate by `git pull` (devices) and
  ref-bump (consumers).
- The hook resolves the ruleset across all consumer geometries (baked path →
  clone → vmCODE vendored layout), so one script ships everywhere.
- A consumer's local edit to a vendored copy is a bug by definition.

## Amendment 2026-11-19

vmCODE dropped flint 2026-08-30 (vmCODE `4bbad85`, #165): no vendored-pin consumer remains. Decision stays for any future consumer.
Repo moved to `siliconvalley-setup` org.

## Amendment 2026-12-06

Chat and Cowork derivados removed ([ADR 0010](./0010-claude-code-only.md)): flint serves Claude Code only (widened to Antigravity and OpenCode by [ADR 0015](./0015-multi-product-targets.md)). Superseded context: "Claude Desktop surfaces had nothing" was one reason to extract flint.

## Amendment 2026-12-07

Style hook and ruleset removed ([ADR 0011](./0011-remove-style-hook-and-windows.md)). Superseded: the ruleset and hook in the Decision, the first two Consequences (ruleset/hook propagation, the three-geometry ruleset lookup) and the wording-drift reason in Context. The canonical-home rule stays for the config.

## Alternatives rejected

- vmCODE stays canonical, new repo mirrors: public repo lags a private build
  system; two masters in practice.
- Independent fork: guaranteed wording drift.
- Git submodule in consumers: off-pattern for vmCODE's vendoring convention,
  checkout friction in container builds.
