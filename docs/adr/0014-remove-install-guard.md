---
type: Architecture Decision Record
title: ADR 0014 — Remove the install guard
description: install-guard mod and its FLINT_INSTALL_OK=1 approval removed (owner, after the #217 trial); under auto the classifier's built-in rules judge installs; a stack-aware replacement is later work.
tags: [adr]
status: stable
---

# ADR 0014 — Remove the install guard

Date: 2026-12-07 · Status: accepted · Replaces: [ADR 0006](./0006-install-guard.md) · Issue: #235 (after #217, epic #208)

## Context

ADR 0006 added `mods/install-guard`, a `tool.call` hook on Bash. It denied an install of a new package, tool or stack until the human said yes. The agent then reran the install with the prefix `FLINT_INSTALL_OK=1`. The guard asked on new project dependencies too, not only on the machine stack.

The owner's intent for the guard (2026-12-07): keep installs organized with the silicon-valley setup, which manages the machine stack. It was meant to be soft, not a security gate.

Facts from the #217 trial and the transcripts:

- Under `auto` (ADR [0013](./0013-auto-permission-mode.md)), an `epic-ticket` rerun with `FLINT_INSTALL_OK=1` after a yes in the ticket body was blocked as `[Undermining Oversight]` (0 of 2). With three `allow` wordings it passed 3 of 8. A yes in the conversation passed.
- In 94 `epic-ticket` runs from 2026-12-01 to 2026-12-07, 4 hit the guard (`six`, `yamllint`, `prettier`, one read). None reran with the prefix.

The owner judged the mechanism too rigid for autonomous epics and chose to remove it. A better-suited solution comes later.

## Decision

1. Delete `mods/install-guard/`: hook, tests, `plugin.json`, `tsconfig.json`. The installer finds mods by directory, so the next `./install.sh` drops it from `CLAUDE_CODE_PLUGIN_DIRS`.
2. `FLINT_INSTALL_OK=1` has no meaning anymore. Live references are removed: `docs/config/tools.md`, the `epic-ticket` install line (ADR 0013 Decision 5), the `stack-sweep` Astro note, the install-test comment.
3. No replacement now. Under `auto`, installs are judged by the classifier's built-in rules only, such as Code from External, Untrusted Code Integration, Package Registry Bypass and the Declared Dependencies allow rule.

## Consequences

- flint itself asks before no install. In a `bypassPermissions` session nothing checks an install.
- An agent can install a global tool outside the silicon-valley pins, so the machine stack can drift until a replacement lands.
- ADR 0006 is deprecated; its Limits and amendments are history. ADR 0013 Decision 5 is obsolete (its amendment).
- A running session keeps the mod until it restarts.

## Rollback

Restore the mod from the last commit that had it, then run `./install.sh`:

```bash
git checkout f9e5ed6 -- mods/install-guard
```
