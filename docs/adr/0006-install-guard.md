---
type: Architecture Decision Record
title: ADR 0006 — Install guard
description: install-guard mod asks the human for new stacks only, instead of Bash permission rules; EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS removed 2026-12-07 (dangerous-rm prompt back).
tags: [adr]
status: stable
---

# ADR 0006 — Install guard: soft gate on new installs

Date: 2026-11-11 · Status: accepted · Issue: #108

## Context

- Operator wants `CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS=1` in agent CLI and SSH `bash -c` sessions.
- Claude Code reads the var from process env only, v2.1.311+; settings `env` ignores it.
- These turn the var off ([permission modes](https://code.claude.com/docs/en/permission-modes#why-the-critical-path-removal-prompt-stays-on)):
  - a deny or ask rule on Bash, Edit or Read;
  - `blockReadsOutsideWorkingDirectories`;
  - a `PermissionRequest` hook or mod;
  - Desktop app, VS Code panel, nested `claude`.
- Measured 2026-11-11: `Bash(npx *)` deny alone → off. A `PreToolUse` hook or mod `tool.call` hook → on.
- Forced `permissions` held 86 Bash deny rules and 1 ask rule. They blocked maintenance (`npx <dev dep>`, Astro upgrade) and missed `env npx`.
- Operator wants: ask for new stacks only, never for maintenance; soft, never stall the agent.

## Decision

1. Removed 2026-12-07 (amendment below). Was: `env.sh` exports the var. Agent `~/.bashrc` sources it: CLI and SSH `bash -c` get it.
2. Forced settings hold no item of the var-off list. Install test asserts each. (No longer required 2026-12-07: the var is gone.)
3. Mod `mods/install-guard`, `tool.call` hook on Bash. Text pipeline: drop heredoc bodies → piped-script check → mask quoted separators → drop comments and redirects → split → shift prefixes and flags → track `cd` → verdict.
4. Verdicts:
   - free: lockfile installs, updates, removals, scripts, local paths, other commands;
     - named npm runners (`npx`, `pnpx`, `dlx`, `npm exec`; not `uvx` or `pipx run`), though no project lists them: `@astrojs/upgrade`; `modern-web-guidance` (amended 2026-12-03, #193: its skill calls the CLI on every web task);
   - project-dep check: new deps, runners (`npx`, `pnpx`, `dlx`, `uvx`), `astro add`; `pnpx` = `pnpm dlx` (amended 2026-12-03: was ungated);
     - dep = `package.json` key, `node_modules/.bin` entry, or word in `pyproject.toml`, `requirements.txt`, `Cargo.toml`, `go.mod`;
     - search runs from command dir up to `/`;
   - global-exists check: `-g`, `uv tool install`, `pipx install`; free when install dir exists;
   - always ask: scaffolders, system and toolchain installs, piped install scripts.
5. Ask = deny with reason: keep working, ask human in reply, after yes rerun the segment with prefix `FLINT_INSTALL_OK=1`. Prefix approves its own segment only.
6. Deny text teaches the rule. No rule file repeats it.

## Limits

- Text classifier, not a shell parser: installs inside scripts, `bash -c` or `xargs` run ungated. Courtesy gate, not a security boundary.
- Agent can type the prefix without a yes. No technical stop in `bypassPermissions`; in `auto` (default since #217) the classifier judges the rerun ([ADR 0013](./0013-auto-permission-mode.md)).
- On doubt, the command runs. A hook that throws is skipped (fail-open).

## Amendment 2026-12-07

`CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS` removed from `env.sh` (#210, epic #208 item 15): the dangerous-`rm` prompt is back in `bypassPermissions` sessions. Decision 1 removed; Decision 2 no longer required (its install-test asserts stay as a record of today's settings; drop one when a rule is wanted). Limits removed: "Desktop app sessions ignore the var", "Dangerous `rm` commands run with no prompt in main sessions". The Context above is history. A running process keeps the var until restart.

`auto` became the default permission mode (#217, [ADR 0013](./0013-auto-permission-mode.md)). Trial: a rerun with `FLINT_INSTALL_OK=1` after the operator's yes in the conversation passed (1 of 1). An `epic-ticket` rerun after a yes written in the ticket body was blocked as `[Undermining Oversight]` (0 of 2 passed; 3 of 8 with three `allow` wordings, so no entry was added). In an epic, the operator adds the package on the default branch instead; the rerun then finds it declared and runs free. The hook is unchanged.
