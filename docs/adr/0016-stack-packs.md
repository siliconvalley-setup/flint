---
type: Architecture Decision Record
title: ADR 0016 — Stack packs
description: flint owns the product channels and the product-neutral agent config; a consumer owns its stack facts and ships them as a stack pack (skills, sandbox needs, MCP servers) that the installer distributes to every target. rules/available_tools.md stays in flint. Amends ADR 0015 Decision 6.
tags: [adr, installer]
status: stable
---

# ADR 0016 — Stack packs

Date: 2026-12-10 · Status: accepted · Issue: #267 (owner decision 2026-12-10) · Amends: Decision 6 of ADR [0015](./0015-multi-product-targets.md) · Amended: 2026-12-10, Decisions 2 and 4: MCP servers (#276, silicon-valley#335)

## Context

#267: in the `agy` terminal sandbox, `rg` fails with `operation not permitted`. Probe on `agy` 1.5.28, 2026-12-10: one script, run by `agy --sandbox -p`, once without and once with `--settings` allow rules (session only, nothing written). No run asked to leave the sandbox.

| Check | No allow rule | `read_file(/nix/store)`, `read_file(~/.npm-global)`, `read_file(~/.config/ripgrep)`, `read_url(127.0.0.1)` |
|---|---|---|
| `rg --version` | exit 127 (not found); by store path exit 126 `Operation not permitted` | `ripgrep 16.0.0` |
| `jq --version`, `node --version` | `jq-1.7.1-apple`, `v26.15.0`: other binaries, no error | `jq-1.8.2`, `v26.14.0`: the stack's |
| `/etc/gitconfig` (link into `/nix/store`) | `Operation not permitted` | readable |
| `~/.config/ripgrep/ripgreprc` | `Operation not permitted` | readable |
| `~/.npm-global/bin` | `Operation not permitted` | readable |
| Search bridge `http://127.0.0.1:3002/health` | no network (curl exit 7) | HTTP 400; 200 outside the sandbox |
| `~/.ssh` | blocked | blocked |

The sandbox mounts the workspace, temp dirs and system dirs; anything else is invisible (antigravity.google `docs/sandbox`). A `read_file(<path>)` allow rule mounts the path read-only, and its binaries run.

The consumer silicon-valley installs the toolchain with Nix, so every tool resolves into `/nix/store`. Paths like these are **stack** facts, and silicon-valley's Facts file holds them. flint holds other stack facts too: skill `toolchain-installed`, and the Local web stack half of skill `web-search` (caps, `/health`, error texts, Walled sites). A stack change then needs a second change in flint: silicon-valley #329 and flint #265 were one change in two repos.

## Decision

1. **Boundary.** flint owns the product channels: how each target receives rules, skills, agents and sandbox grants. It also owns the product-neutral agent config: style, working rules, process skills, agents, the `web-research/v1` contract with its validator and guard, `env.sh`. A consumer owns its stack facts: what is installed, where, which services and ports, and what an agent needs to reach them.
2. **Stack pack.** A consumer ships its stack facts as a stack pack: one directory with `skills/<name>/SKILL.md`, `sandbox.json` and `mcp.json`. `sandbox.json` lists the **sandbox needs**: `read` and `write` (absolute paths), `net` (hosts). `mcp.json` lists the stack's MCP servers (#276): `{"servers": {"<name>": {"type": "http", "url": "<full URL>", "tools": ["<tool>", ...]}}}`. The pack is built with the stack, so it describes the applied stack, not a repo HEAD. silicon-valley builds it as a Nix package at a stable profile path, never a store path: a store path changes with each generation.
3. **Hand-off.** The consumer names the pack in `FLINT_STACK_PACK`, set in the agent `~/.bashrc` like `FIRECRAWL_API_URL`. Unset means no pack. flint knows nothing else about the consumer.
4. **Distribution.** The installer treats the pack like its own config:
   - Each pack skill gets one link per target, like a flint skill. A flint skill of the same name wins, and the installer warns, as for external skills. A consumer can ship a skill before flint drops its copy, with no gap.
   - MCP servers (#276) map to each target's MCP channel, under the pack's server name, so tool names match in every product (`mcp__search-bridge__search` in Claude Code):
     - `claude`: user scope, a member of `mcpServers` in `.claude.json` (`$CLAUDE_CONFIG_DIR`, else `~`), `{"type": "http", "url"}`; only when the file exists, since Claude Code writes it on first start.
     - `antigravity`: a member of `mcpServers` in the global `~/.gemini/config/mcp_config.json` (read by `agy`, App and IDE), `{"serverUrl"}`. Plus one `permissions.allow` entry `mcp(<server>/<tool>)` per tool in the `agy` `settings.json`, no wildcard: an unlisted MCP tool asks (antigravity.google `docs/mcp`).
     - `opencode`: a member of `mcp.servers` in `opencode.json`, `{"type": "remote", "url"}` (the shape `opencode mcp add` 2.4.5 writes).
     - Same ownership as sandbox needs: entries recorded in the state file, cut when the pack drops them and on `--uninstall`. A server the user already holds under that name stays theirs, gets no allow rule, and the run warns. Not a flint plugin's `mcp_config.json`: `agy` renames a plugin server to `flint_<server>`.
   - Sandbox needs map to each target's sandbox channel. `antigravity`: one `permissions.allow` entry per need in `~/.gemini/antigravity-cli/settings.json` (`read_file(<path>)`, `write_file(<path>)`, `read_url(<host>)`), only when the file exists. Entries are recorded in the state file and removed on `--uninstall`, or when the pack drops them; a user entry is never touched. `claude` and `opencode`: no OS sandbox in use (ADR [0013](./0013-auto-permission-mode.md)), so no mapping.
5. **Placement, owner decision 2026-12-10.**
   - `rules/available_tools.md` stays in flint, whole.
   - To the silicon-valley pack: skill `toolchain-installed`, and the Local web stack half of skill `web-search` (the skill name moves with it).
   - Stay in flint: agent `web-research`, the `web-research/v1` contract, `validate.py`, the guard, `rules/ripgrep.md`. Also the `USE_BUILTIN_RIPGREP` and `ANTIGRAVITY_DISABLE_EMBEDDED_RIPGREP` flags: they enforce the precondition of `rules/ripgrep.md`, and the stack only satisfies it.

## Considered options

- **flint writes the stack's allow rules itself** (`read_file(/nix/store)`): rejected. Stack facts would live in flint.
- **silicon-valley writes the product configs itself**: rejected. Two writers per file and two ownership records; it would re-implement the targets.
- **silicon-valley in `external-skills.txt`**: rejected. The repo is private, and the fetch is anonymous HTTPS. It would also fetch HEAD, not the applied stack.
- **Manual grants by the operator**: rejected. Not declarative; lost on a new Mac.
- **A rule that reruns a failed command outside the sandbox**: rejected. Every call fails first, and `jq` and `node` do not fail at all: they run other binaries.
- **Sandbox off on the agent account**: not chosen. `agy` `auto` mode needs the sandbox; without it, every command asks or none does.
- **Managed policy file** `/Library/Application Support/Antigravity/admin_settings.json`: rejected. Its permissions schema is undocumented.
- **Moving the inventory part of `rules/available_tools.md` to the pack**: rejected by the owner.

## Consequences

- One `read` need, `/nix/store`, makes every Nix tool visible. silicon-valley points `RIPGREP_CONFIG_PATH` at a stable profile path that resolves into `/nix/store` (silicon-valley#334), so no need covers `~/.config`, where the secrets registry writes, and a shell opened before an apply keeps a live path.
- flint's own scripts that an agent runs in the sandbox (validator, guard) need the clone readable. flint declares that need through the same mapping.
- The Antigravity App and IDE keep permissions outside `settings.json` (undocumented). The mapping covers the `agy` CLI only, until that store is known.
- A `net` need cannot reach a local service: the `agy` sandbox proxy refuses a direct IP (`400 Direct IP access is not allowed`) and an unlisted port (`403`), by design (silicon-valley#330). Agent `web-research` in `agy` reaches the Search bridge through MCP tools instead (silicon-valley#335, #276, #277). Since #271 it is an `agy` subagent of the flint plugin: `inheritMcp` gives it those tools, and its guard and validator run from the clone through `~/.gemini/config/skills/`, which the sandbox reads (`~/.claude` it does not).
- Distribution (Decision 4) landed with #269: [installer](../config/installer.md), section Stack pack. flint maps its own need only when a pack is set, so a run without a pack writes what it wrote before.
- MCP servers (Decisions 2 and 4) landed with #276: [installer](../config/installer.md), section Stack pack. A pack without `mcp.json` changes no MCP file. flint edits `.claude.json` as text, like `agy`'s `settings.json`: Claude Code rewrites that file at runtime, so a session open during `./install.sh` can write its old copy back.
- Placement (Decision 5) landed with #270. flint deleted its `toolchain-installed` and `web-search` skills, so the pack's copies are linked with no `shadowed` warning. The `web-research/v1` section, `validate.py` and the guard moved unchanged to flint skill `web-research-contract`. Agent `web-research` preloads both `web-search` and `web-research-contract`. A machine without a pack has neither stack skill.
