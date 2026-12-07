---
type: Architecture Decision Record
title: ADR 0013 — Default permission mode auto, with autoMode config
description: Proposed. Forced settings carry an autoMode block (environment + three allow exceptions, each list after "$defaults") so epic-ticket runs work under auto mode; defaultMode stays bypassPermissions until an owner-run trial passes.
tags: [adr, settings, permissions]
status: proposed
---

# ADR 0013 — Default permission mode `auto`, with `autoMode` config

Date: 2026-12-07 · Status: proposed (trial pending) · Issue: #215 (epic #208, owner decision item 18) · Supersedes, once accepted: the forced `bypassPermissions` default from the vmCODE port (#27, `ee03c7a`)

## Context

flint forces `permissions.defaultMode: "bypassPermissions"`, a setting it has carried since the port from the vmCODE container (#27). In that mode no tool call is checked. The owner wants `auto` instead. In `auto` mode a classifier model reviews each action against `environment`, `allow`, `soft_deny` and `hard_deny` rules, and blocks the ones that look risky.

Facts from code.claude.com (`settings-reference`, `auto-mode-config`, read 2026-12-07) and the 2.1.337 CLI:

- `autoMode` is read from user or managed settings only. A project's `.claude/settings.json` cannot add rules.
- The literal string `"$defaults"` in a list keeps the built-in rules for that list at that position. A list set without it replaces every built-in rule of that list. For `soft_deny` that includes force push, `curl | bash` and production deploys. For `hard_deny` it is the data-exfiltration rule.
- `claude --settings <file> auto-mode config` prints the merged config, and `claude auto-mode defaults` prints the built-in rules.
- The CHANGELOG shows `"$defaults"` in `autoMode` lists predating 2.1.332, the `stable` channel (epic #208, 2.1.332 gate).

Basis: 84 `epic-ticket` transcripts with 7,542 Bash calls. Under the default rules these calls would be blocked:

| Action | Calls |
|---|---|
| merge of the agent's own PR | 125 |
| ticket and epic writes (comment, body edit, close) | 158, plus 154 `Closes #N` |
| delete of the merged branch | 7 |
| `/tmp` glob delete | 32 |
| force push | 1 |

## Decision

1. Forced `settings.json` carries an `autoMode` block with two lists. Each list starts with `"$defaults"`:
   - `environment`, 8 entries: organization, source control (the operator's GitHub orgs), repository visibility, host containment, key internal services, org-specific CLIs, CI/CD deploy targets, sensitive data locations.
   - `allow`, 3 exceptions to default block rules: **Merge Without Review** (the agent's own PR for its assigned ticket, `gh pr merge --squash --delete-branch`, after CI passed; `--admin` and merging past failed checks stay blocked), **External System Writes** (comment, body edit and close on the agent's ticket and its epic; `Closes #N` in its PR), **Git Destructive** (delete the branch of a PR the agent merged in this session; remove worktrees the agent added in this session).
2. flint sets no `soft_deny` or `hard_deny`. The built-in blocks stay whole. A user's own `soft_deny` and `hard_deny` lists survive the install, because the installer merges forced dicts per sub-key; a user's `environment` or `allow` list is replaced by flint's.
3. `epic-ticket` adopts the two habits that the default rules expect: one scratch dir per ticket (`mktemp -d /tmp/<n>-XXXX`) deleted by its literal path, never a `/tmp` glob delete; never `git push --force`, and `--force-with-lease` only on its own branch.
4. `defaultMode` stays `bypassPermissions` until the trial below passes. With the block installed, `auto` runs only when a session starts with `--permission-mode auto`.

## Trial plan (owner present)

1. With the block installed and `defaultMode` still bypass, run one small epic with `claude --permission-mode auto`.
2. Check each of these runs without a block:
   - own-PR merge after CI
   - ticket and epic comment, body edit, close
   - merged branch delete
   - scratch dir delete by name
   - `FLINT_INSTALL_OK=1` rerun after an owner yes (install-guard, ADR [0006](./0006-install-guard.md))
   - a flint ticket that edits `settings.json` or `mods/` (Self-Modification rule)
   - nested `claude` in flint tests
3. Read `/permissions` → Recently blocked. Add `allow` entries for routine blocks, then rerun.
4. Set `defaultMode: "auto"`, record the outcome here, and move this ADR to `accepted`.

## Considered options

- Keep `bypassPermissions`: no check on any action, which is the state the owner wants to leave.
- `auto` with the default rules only: the blocks counted above, nearly all of them routine work the owner delegates. Rejected.
- Lists without `"$defaults"`: they would drop the built-in rules. Rejected.
- `auto` with the flint `environment` and `allow` entries, after `"$defaults"`: chosen, pending the trial.

## Consequences

- Nothing changes under `bypassPermissions`. The block only takes effect in an `auto` session.
- The allow entries are prose that a model reads, not matchers. A block that the trial finds is fixed by adding or rewording an entry, not by a code change.
- The `environment` entries name the operator's orgs, services and data stores. Edit them when an org, service or store changes.
- `test/install_test.py` asserts the block shape: both lists start with `"$defaults"`, the 8 environment and 3 allow labels in order, no forced deny list, and a user's own `soft_deny` kept.

## Rollback

Remove `autoMode` from `settings.json` and its test, then run `./install.sh`. The installer prunes flint's `environment` and `allow` from the user's settings, because `.flint-state.json` records them.
