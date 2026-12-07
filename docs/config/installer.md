---
type: Component
title: Installer (install.py)
description: What install.sh writes to the Claude config dir, ownership rules, plugins, edit loop, uninstall.
tags: [config, installer]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-11-07T16:26:14Z }
---

# Installer (`install.py` via `install.sh`)

Applies config to `$CLAUDE_CONFIG_DIR` (default `~/.claude`). Idempotent. Needs Python 3.7+ and git on PATH (`install.sh` tries `python3`, then `python`, and starts `install.py` with the first one that is 3.7+); npm (`@reallroboto/qb` skill) and `claude` (plugins) optional: run warns, re-run completes. Clone must stay: everything points at it. `"${FLINT}"` in settings string = clone path.

## What lands where

| Repo | Config dir |
|---|---|
| `skills/<name>/`, `agents/*.md`, `rules/*.md`, `output-styles/*.md` | one symlink each, to clone |
| `external-skills.txt` | each source fetched into `.cache/` (git or `npm pack`), its `skills/*/` linked. Git repo with root `SKILL.md` → one skill `skills/<repo>`. Local skill of same name wins, run warns. Cached clone `origin` follows owner in list |
| `external-plugins.txt` | each repo fetched into `.cache/plugins/<repo>/`, loaded in place. `global` → `env.CLAUDE_CODE_PLUGIN_DIRS` (`<name>@inline`). Project path → link `<project>/.claude/skills/<repo>` (`<name>@skills-dir`, needs workspace trust). No manifest or no project dir → warn, skip. Project and its `.gitignore` never touched |
| `settings.json` | **forced** keys; dict merges per sub-key, other sub-keys stay |
| `settings.defaults.json` | set only where absent (user `/model`, statusline win); `enabledPlugins` per entry |
| `env.sh` | every `export` copied into `settings.json` `env` |
| `mods/<name>/` | appended to `env.CLAUDE_CODE_PLUGIN_DIRS` |
| `statusline/` | default `statusLine` command |

Plus:
- `claude plugin install` for each enabled plugin missing. Warning names missing machine binary (`typescript-language-server`, `pyright`, `ai-memory`).
- ai-memory plugin updated only while older than `ai-memory` binary: plugin must not run ahead of its server client. No blanket update.
- One cached version per flint plugin; dedupe touches flint plugins with install record only.

## Ownership

- `<config dir>/.flint-state.json` = only source of ownership: forced keys/sub-keys, defaults flint set (with value), env, plugin dirs, links (project plugin links too). Prune and `--uninstall` touch nothing outside it. Never prune by guess.
- Next run removes what flint stopped shipping. User files, keys, hooks (e.g. herdr) and links never touched.
- Old style hook (removed, ADR [0011](../adr/0011-remove-style-hook-and-windows.md)): install and `--uninstall` strip every `hooks` entry whose command contains `flint-style.sh`, any clone path; an event left empty goes. flint registers no hook.
- Default = flint's only while it holds flint's value. User edit → user's. Never overwrite.
- User file where flint wants link stays; run warns. User link at a flint skill path (e.g. → `~/.agents/skills/`) shadows flint's skill: run ends with one block, each skill and its link target.
- ai-memory `auth-token`: not flint's (ai-memory 3.7.x manages it). Old state key `ai_memory_link` ignored, dropped on next install; its link untouched.
- User `settings.json` must be a JSON object: invalid JSON or any other top-level value ends install and `--uninstall` with a message, nothing written.
- `env`: created only to write a value. Install replaces an `env` that is not an object (forced from `env.sh`); `--uninstall` leaves it as it is. An `env` left empty after flint removes its own keys goes, whoever created it (empty `env` sets nothing; state does not record who created it).
- Write order: settings before network/CLI steps, state right after them. Crash in fetch or `claude plugin` must not leave settings without state that names them.
- Windows unsupported (`WINDOWS` gate, `os.name == 'nt'`): install and `--uninstall` only strip old style-hook entries, print that Windows is unsupported, write nothing else.

## Edit loop

| Changed | Action |
|---|---|
| skill, agent, rule, output style, mod, statusline | none, live at once (link) |
| new or removed skill, agent, rule, output style | `./install.sh` (one link each) |
| `settings.json`, `settings.defaults.json`, `env.sh`, `external-skills.txt`, `external-plugins.txt` | `./install.sh` |
| external skill or plugin upstream | `./install.sh` (pulls HEAD) |
| other machine | `git pull && ./install.sh` |
| shell tools outside Claude | `. ~/flint/env.sh` in shell rc |

## Uninstall and arguments

`./install.sh --uninstall` (or `python3 uninstall.py`): removes exactly what flint added. Installed plugins stay. `--help` or `-h` prints the command list (stdout, exit 0). Any other argument: `flint install: unknown argument <arg>` plus the list on stderr, exit 2. Both write nothing. The list is `USAGE` in `install.py`, not the docstring: `python3 -OO` strips docstrings.

## Test seams

`FLINT_OFFLINE`, `FLINT_CLAUDE_BIN` = test seams, not user switches. See [testing](../testing.md#installer-tests).
