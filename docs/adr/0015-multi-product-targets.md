---
type: Architecture Decision Record
title: ADR 0015 — Multi-product targets
description: flint serves Claude Code, Antigravity and OpenCode, CLI and desktop (seven surfaces). The installer writes one target per product through its native channel, with live pointers to the clone. Supersedes Decision 1 of ADR 0010.
tags: [adr, installer]
status: stable
---

# ADR 0015 — Multi-product targets

Date: 2026-12-07 · Status: accepted · Issue: #239 (epic #97, owner decision 2026-12-07) · Supersedes: Decision 1 of ADR [0010](./0010-claude-code-only.md) · Amended: 2026-12-08, Decision 6 (#255, spec #254); 2026-12-10, Decision 6 (ADR [0016](./0016-stack-packs.md)); 2026-12-10, Decisions 3 and 4: agents reach `antigravity` (#271); 2026-12-10, Decision 8: shared text names skill files by the clone path (#286)

## Context

The operator works in three agent products, each as a CLI and as a desktop app. Owner decision 2026-12-07: flint must serve all of them.

| Product | Surfaces | Version (2026-12-07) | Config root |
|---|---|---|---|
| Claude Code | CLI, Desktop Code tab | `claude` 2.1.337 | `$CLAUDE_CONFIG_DIR`, default `~/.claude` |
| Antigravity | CLI `agy`, App, IDE | `agy` 1.5.26 | `~/.gemini/config/`, read by CLI, App and IDE |
| OpenCode | CLI/TUI, desktop | `opencode` 2.4.4 | `$OPENCODE_CONFIG_DIR`, else `$XDG_CONFIG_HOME/opencode`, else `~/.config/opencode`; one background service serves CLI, TUI and desktop |

Before this ADR, Antigravity had no flint style or rules, and its `~/.gemini/config/skills/` held 38 hand-copied skill dirs: 15 of the 25 that share a flint skill name already differed from flint. OpenCode had no flint style or rules, and `~/.agents/skills/` outranks `~/.claude/skills/` there.

ADR 0010 dropped Chat and Cowork because flint fed them derivados: lossy copies that needed a re-sync after each ruleset edit. The new products read the host filesystem, so they can point at the clone instead.

## Decision

1. flint serves seven surfaces: Claude Code CLI and Desktop Code tab, `agy`, Antigravity App, Antigravity IDE, OpenCode CLI and desktop. Chat and Cowork stay out: they have no host filesystem (ADR 0010 Decisions 2 and 3 stand).
2. The installer writes **targets**: one config root per product. `claude` is always written. `antigravity` is written when any of `~/.gemini/{antigravity-cli,antigravity,antigravity-ide}/` exists. `opencode` is written when its resolved config root exists. Detection is by directory, not by binary on `PATH`: CI has no product binary. An absent product gets no file and no dir.
3. Each target uses the product's native channel, and every entry is a live pointer to the clone (link, include, path entry). flint makes no copies, so an edit is live without a reinstall or a re-sync.

   | Concern | `claude` | `antigravity` | `opencode` |
   |---|---|---|---|
   | Rules `rules/*.md` | one link each in `rules/` | flint plugin: one wrapper rule per file | `instructions` entry `<clone>/rules/*.md` (glob) |
   | Style `output-styles/acf.md` | link + default `outputStyle: ACF` | one more wrapper in the plugin | `instructions` entry `<clone>/output-styles/acf.md` |
   | Agents `agents/*.md` | one link each in `agents/` | flint plugin: one subagent each, body and preloaded skills by wrapper rule (Decision 4) | none |
   | Skills | one link each in `skills/` | one link each in `~/.gemini/config/skills/` | one link each in `<root>/skills/` |
   | Off switch | `--uninstall` | `agy plugin disable flint`, or `--uninstall` | `--uninstall` |

4. The Antigravity plugin is generated on each install into `<clone>/.cache/antigravity/flint/` (gitignored) and linked as `~/.gemini/config/plugins/flint`. It holds `plugin.json` (`{"name": "flint"}`) and `rules/<file>.md` wrappers. Each wrapper is `trigger: always_on` frontmatter and one include, `@[<name>](<absolute clone path>)`. agy strips the included file's frontmatter.
   - Absolute paths: agy resolves a relative include from the rule file's folder. Through the link that folder is `~/.gemini/config/plugins/flint/rules/`, so `../../../rules/x.md` would land on `~/.gemini/config/rules/x.md`.
   - One wrapper per file: agy cuts a rule file at 24,000 B after it expands the includes. The largest source today is `rules/available_tools.md`, 6,250 B.
   - Include targets stay outside the plugin's `rules/`: agy loads every file there as a rule, and a file without `trigger` never applies.
   - Agents (amended 2026-12-10, #271): `agents/<name>.md` per flint agent, frontmatter mapped to agy's (subagent only, tools, model tier, skills, hooks). agy expands includes in rules, not in an agent body (probe on #271), so the agent's `rules:` key names generated wrappers in `agent-rules/<name>/`, one for the agent file and one per preloaded skill. The live pointer holds for body and skill text; a frontmatter edit needs `./install.sh`, like a new rule. Its `PreToolUse` hooks go to `agent-hooks/<name>.json`, named by the agent's `hooks:` key, so they run for that subagent only. Detail: [installer](../config/installer.md), Antigravity agents.
5. `.flint-state.json` in the Claude config dir stays the only ownership record for every target. Its `links` hold any absolute path, so the Antigravity link and the skill links need no new key. OpenCode adds one key, `list_entries`, for the `instructions` entries flint appends; its per-file record also holds the top-level keys flint sets where absent (`keys`, #249). `agy` adds `agy_keys` for its `statusLine` key (Decision 6) and, since ADR [0016](./0016-stack-packs.md), for its `permissions.allow` entries. The stack pack MCP servers (ADR 0016, #276) add `mcp_servers` for `.claude.json` and `mcp_config.json`, and the keys `mcp` and `mcp_created` in the OpenCode record.
6. flint never writes files that belong to a product or to another tool:
   - Antigravity: `~/.gemini/config/config.json`, `hooks.json`, `plugins.json`, `skills.json`, `import_manifest.json`, and `~/.gemini/antigravity-cli/settings.json` except its `statusLine` key. flint sets that one key where absent (a user value is never touched), only when the file exists, and removes it on `--uninstall` while it still holds flint's value. State: `agy_keys`. Since ADR [0016](./0016-stack-packs.md), flint also appends the `permissions.allow` entries that sandbox needs map to, and removes only its own. Since #276 it also sets the stack pack MCP servers in `~/.gemini/config/mcp_config.json` (`mcpServers` members only).
   - OpenCode: `opencode.jsonc`, `cli.json`, `service.json`, `AGENTS.md`, `plugins/`.
7. No `--target` flag: no story needs it, and `agy plugin disable flint` is the native toggle. The Windows gate (ADR [0011](./0011-remove-style-hook-and-windows.md)) is unchanged: no target is written there.
8. Shared text (agents, rules, skills) names a skill file by the clone path, `~/flint/skills/<skill>/…`, never by a product's skill link (`~/.claude/skills/…`, `~/.gemini/config/skills/…`). The README fixes the clone at `~/flint`; `./install.sh` warns when the clone resolves elsewhere. The installer translates no path for a product (amended 2026-12-10, #286). Probe 2026-12-10, `agy --sandbox`, `gemini-4-hydrogen-low`:

   | Path | `agy` sandbox |
   |---|---|
   | `~/.claude/skills/…` | denied |
   | `~/.agents/skills` | denied |
   | `~/.config/opencode` | denied |
   | link under `~/.local/share/` to the clone | denied |
   | `~/.gemini/config/skills/…` | read |
   | `~/flint/skills/…` (clone) | read |

   Only the clone path works in every product: `~/.gemini/config/skills/` is Antigravity's own dir. Before this, #271 mapped `~/.claude/skills/` to `~/.gemini/config/skills/` in a preface line and in the hook command; the `web-research` subagent still ran the literal `~/.claude/…` stamp first and lost one turn per run.

Slices (epic #97): Antigravity rules and style landed with #239, Antigravity skill links with #240, the `opencode` target with #241. All three rows above are live; `docs/config/installer.md` lists what the installer writes in detail. Runtime checks on the signed-in surfaces are probes P1 to P4 (#242).

## Considered options

- **Per-target class hierarchy** (`TargetInstaller`): rejected. `install.py` is functional; a target is a list of link pairs that joins the one `apply_links()` call.
- **Antigravity `plugins.json` entry**: rejected. `agy plugin list` and `disable` do not see `plugins.json` plugins.
- **`agy plugin install <dir>`**: rejected. It copies the plugin, and the copy goes stale.
- **Plugin-bundled skills**: rejected. agy names them `<plugin>:<skill>` (`flint:brainstorming`), but the rules call skills by plain name.
- **Relative includes** in a static plugin: rejected (Decision 4).
- **One concatenated `AGENTS.md`** in the plugin: rejected. All sources together are 16,208 B today, and every new rule moves one file toward the 24,000 B cap.
- **`trigger` frontmatter in the repo rules**, linked directly: rejected while the wrappers work; it is the fallback if probe P1 (#97) shows that the wrappers or their includes do not load. Claude Code ignores the field; OpenCode would send it raw.
- **OpenCode `~/.config/opencode/AGENTS.md`**: rejected. It is the user's file, and writing it turns off OpenCode's `~/.claude/CLAUDE.md` fallback.
- **OpenCode agent `system` prompt**: rejected. It replaces OpenCode's whole base prompt.
- **OpenCode TypeScript plugin** with a `context` hook: rejected. Code to maintain, where a config entry does the job.
- **`--target <name>`**, **`--dry-run`**: rejected. No story needs them.
- **Translating a shell policy** to the new products: out of scope. `settings.json` has no `Bash(...)` rule left (ADR [0013](./0013-auto-permission-mode.md), [0014](./0014-remove-install-guard.md)); each product keeps its own permission defaults until a product-neutral policy lands.

## Consequences

- ADR 0010 Decision 1 ("flint serves Claude Code only") is superseded; its derivado argument holds, because targets use live pointers.
- One clone location (Decision 8): a clone outside `~/flint` installs, with one warning per run, but every skill file path in shared text (the `web-research` validator and guard among them) misses it. Claude Code then refuses every `web-research` Bash call (`onFailure: block` on the guard hook); `agy` documents no fail-closed hook setting.
- A product that the operator installs later is picked up by the next `./install.sh`.
- Never run `agy plugin <sub> --help`: `agy` runs `<sub>` with `--help` as its argument (on 2026-12-07 `agy plugin uninstall --help` ran an uninstall). Use `agy help plugin`.
- Runtime checks that need a signed-in product (probes P1 to P4 on #97) are operator work after the target slices merge. Tests cover the files only, with a fake `HOME` and no product binary; `agy plugin validate --json` runs only where `agy` is on `PATH`.
- Claude-only config (`mods/`, Claude plugins, `settings*.json`) does not reach the new targets; `agents/` reaches `antigravity` since #271, not `opencode`. `statusline/` left this list on 2026-12-08: `agy` has a native `statusLine` command (spec #254).
- The statusline reaches the `agy` CLI only: the App and the IDE do not read `statusLine`. It replaces `agy`'s built-in status line; `/statusline` or `"enabled": false` brings it back.
