---
type: Architecture Decision Record
title: ADR 0011 — Remove the style hook and Windows support
description: Style hook, flint.md and flint-submit.md removed; the ACF output style carries the style; installer only strips old hook entries; Windows unsupported, install.ps1 removed. Supersedes 0002 and the style-core parts of 0001.
tags: [adr, installer]
status: stable
---

# ADR 0011 — Remove the style hook and Windows support

Date: 2026-12-07 · Status: accepted · Issue: #209 (epic #208, owner decision item 32B) · Supersedes: ADR [0002](./0002-windows-git-bash-required.md), the style-core parts of ADR [0001](./0001-extraction-and-vendored-pin.md)

## Context

The style core was a POSIX-sh hook (`hooks/flint-style.sh`) that injected `flint.md` at `SessionStart` and `SubagentStart` and `flint-submit.md` at `UserPromptSubmit`. Since 2026-12-01 both files held one line, `<important>ACF Output-Style</important>`: a pointer to the ACF output style, which the forced default `outputStyle: "ACF"` already loads. Claude Code adds its own per-turn output-style reminder. The hook added a third copy of the pointer on every turn and every subagent start.

The hook was also the only thing flint installed on Windows (ADR 0002: Git Bash required, `install.ps1` wrapper). No CI runner has tested Windows since 2026-12-02.

## Decision

1. Delete `hooks/flint-style.sh`, `flint.md`, `flint-submit.md`, `docs/style-core/`. flint registers no `SessionStart`, `SubagentStart` or `UserPromptSubmit` hook. The ACF output style and Claude Code's per-turn style reminder stay.
2. `install.py`, on install and on `--uninstall`, strips every `hooks` entry whose command contains `flint-style.sh`, wherever the old clone lived. Foreign hooks (herdr) stay; an event the strip empties goes.
3. Windows is unsupported. On `os.name == 'nt'` the installer only strips old entries, prints that Windows is unsupported, and writes nothing else. `install.ps1` is deleted.
4. The generic guides `docs/guides/hook-engineering.md` and `docs/guides/ruleset-design.md` stay. Links to deleted files point at `cff6824`, the last commit that had them.

## Considered options

- Keep the hook with the one-line pointer: rejected (owner decision, item 32B). The pointer repeats what the output style and Claude Code's reminder already load.
- Keep Windows as a supported target with nothing to install: rejected (builder-check call on epic #208, owner did not object). The hook was the only thing flint installed there.

## Consequences

- Sessions and subagents no longer get the `<important>ACF Output-Style</important>` anchor from flint.
- The 8 hook invariants, the loud marker, the 10,000-char budget test and the hook tests are gone. Test 11 checks the strip instead.
- After `git pull`, an old install's hook entries point at a missing script until the next `./install.sh` strips them.
- ADR [0002](./0002-windows-git-bash-required.md) is superseded. ADR [0001](./0001-extraction-and-vendored-pin.md) keeps its canonical-home decision for the config; its ruleset and hook parts are superseded.
