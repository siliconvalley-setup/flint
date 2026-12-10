---
type: Component
title: Installer (install.py)
description: What install.sh writes to each target (Claude config dir, Antigravity, OpenCode), stack pack input and sandbox mapping, ownership rules, held-path block, files flint never writes, plugins, edit loop, uninstall.
tags: [config, installer]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-11-07T16:26:14Z }
---

# Installer (`install.py` via `install.sh`)

Applies config to each target it detects (ADR [0015](../adr/0015-multi-product-targets.md)); the Claude config dir `$CLAUDE_CONFIG_DIR` (default `~/.claude`) is always one. Idempotent. Needs Python 3.7+ and git on PATH (`install.sh` tries `python3`, then `python`, and starts `install.py` with the first one that is 3.7+); npm (`@reallroboto/qb` skill) and `claude` (plugins) optional: run warns, re-run completes. Clone must stay: everything points at it. `"${FLINT}"` in settings string = clone path.

## Targets

| Target | Detected when | Surfaces | flint writes |
|---|---|---|---|
| `claude` | always | Claude Code CLI, Desktop Code tab | `$CLAUDE_CONFIG_DIR`: table below |
| `antigravity` | any of `~/.gemini/antigravity-cli/` (CLI `agy`), `~/.gemini/antigravity/` (App), `~/.gemini/antigravity-ide/` (IDE) exists | `agy`, App, IDE | one link `~/.gemini/config/plugins/flint` → `<clone>/.cache/antigravity/flint/`; one link per flint skill (local and external) and per stack pack skill in `~/.gemini/config/skills/`; in `~/.gemini/antigravity-cli/settings.json`, only when that file exists (CLI only): the `statusLine` key (where absent) and, with a stack pack, one `permissions.allow` entry per sandbox need |
| `opencode` | its config root exists: `$OPENCODE_CONFIG_DIR`, else `$XDG_CONFIG_HOME/opencode`, else `~/.config/opencode` (OpenCode's own order; with `OPENCODE_CONFIG_DIR` set only that dir is written) | OpenCode CLI, TUI, desktop (one shared background service) | two `instructions` entries and `"automations": false` (where absent) in `<root>/opencode.json`; one link per flint skill (local and external) and per stack pack skill in `<root>/skills/` |

Not detected → no file, no dir for that target. Detection by dir, not binary on `PATH` (CI has none).

**Antigravity plugin.** Generated each install into `<clone>/.cache/antigravity/flint/` (gitignored): `plugin.json` = `{"name": "flint"}`, `rules/<file>.md` = one wrapper per `rules/*.md` plus `acf.md` for `output-styles/acf.md`. Wrapper = `trigger: always_on` frontmatter + one include `@[<name>](<absolute clone path>)`; agy strips the included file's frontmatter. Absolute path: a relative include resolves from the link's folder, `~/.gemini/config/plugins/flint/rules/`. agy cuts a rule file at 24,000 B after includes (test). Equal bytes not rewritten; wrapper of a deleted rule goes. Off switch: `agy plugin disable flint` (agy writes that to its `config.json`), or `--uninstall`.

**Antigravity skills.** One link `~/.gemini/config/skills/<name>` per flint skill, local and external, the same set as `claude` `skills/`. CLI, App and IDE read that dir, so skills keep plain names (`brainstorming`, not plugin-style `flint:brainstorming`) and the rules' skill calls resolve. Links in state `links`: a skill flint stops shipping loses its link next run. `~/.gemini/skills/` and `~/.gemini/antigravity-cli/skills/` (CLI-only) and the `skills.json` manifest are never written. User copy at a flint skill path stays and is listed in the held-path block (operator's first run: 25 stale copies).

**Antigravity statusline.** `~/.gemini/antigravity-cli/settings.json` gets `"statusLine": {"type": "command", "command": "\"<clone>/statusline/statusline-usage.sh\""}` (absolute clone path, quoted inside, with `\`, `"`, `$` and a backtick in the path escaped: `agy` runs it with `sh -c` and expands only a leading `~`). Same text edit and ownership rule as the OpenCode keys (`apply_keys`): set only where the key is absent, appended after the user's members, every other byte unchanged (`agy` rewrites the file at runtime, so flint never re-serializes it). A user `statusLine` (a script, `"enabled": false`, any value) is never touched or recorded. flint never creates the file: `agy` creates it on first run, and the next `./install.sh` sets the key. No file, no `antigravity-cli` dir (App or IDE only), or Windows: nothing written, nothing recorded. State `agy_keys`: `{"<abs path>": {"keys": {"statusLine": <value>}}}`, written before the file. A key stays flint's while it holds flint's value; a user edit makes it theirs and it leaves state on the next run; a moved clone repoints it. `--uninstall` cuts exactly flint's bytes while the file holds flint's value. Invalid JSON or a non-object file: install and `--uninstall` stop with a message, nothing written in any target. One script serves both products (Claude and `agy` payloads), so a script edit is live in both. It replaces the built-in `agy` status line (`/statusline` or `"enabled": false` brings it back) and reaches the CLI only: App and IDE do not read `statusLine`. Install with `agy` closed (a session open during `./install.sh` may rewrite `settings.json` from memory); a running `agy` reads a changed command after a restart or `/clear`.

**Stack pack** (ADR [0016](../adr/0016-stack-packs.md)). Input: env `FLINT_STACK_PACK` = absolute path of the pack dir, set by the consumer (silicon-valley: agent `~/.bashrc`). Unset or empty: no pack, every file and every output line as before the pack existed. Any other value that is not an absolute dir path: one warning `FLINT_STACK_PACK=<value> is not an absolute dir path; no stack pack`, then the run goes on without a pack. Pack shape: `skills/<name>/SKILL.md`, optional `sandbox.json`.
- **Skills.** Each `skills/<name>/` with a `SKILL.md` gets one link per written target (`claude` `skills/`, Antigravity `~/.gemini/config/skills/`, OpenCode `<root>/skills/`), exactly like a flint skill: live link to the pack path, in state `links`, pruned when it leaves the pack or the pack is unset, removed by `--uninstall`, held paths listed in the held-path block. A pack skill named like a flint skill (local or external) is not linked: flint's link stays, one warning `stack pack skill <name> shadowed by flint's`.
- **Sandbox needs.** `sandbox.json` = `{"read": [absolute paths], "write": [absolute paths], "net": [hosts]}`, each key optional, other keys ignored. No file: no pack needs. Invalid JSON, a non-object, a non-list value, a relative path or a value that is no host (whitespace, `(`, `)`, `*` or `/`; `*` would allow every host): one warning `stack pack <file>: <why>; no needs taken from it`, no need from the pack, the rest of the install goes on. flint adds its own need after the pack's, through the same mapping: `read` of the clone (agents run its validator and guard in the sandbox). Only with a pack: without one flint maps nothing, so a run without a pack writes what it wrote before.
- **Mapping.** `antigravity` only, only when `~/.gemini/antigravity-cli/settings.json` exists (never created, same rule as `statusLine`): one entry per need appended to `permissions.allow`, after the user's entries, in the order pack `read`, `write`, `net`, then flint's: `read_file(<path>)` (mounts the path read-only in the sandbox), `write_file(<path>)` (read-write), `read_url(<host>)` (adds the host to the sandbox network allowlist; antigravity.google `docs/permissions`). Duplicates are written once. `claude` and `opencode`: no mapping (no OS sandbox in use, ADR [0013](../adr/0013-auto-permission-mode.md)).
- **Ownership.** Same text edit and rules as OpenCode `instructions` (`apply_list_entries`), one level down (`apply_allow`): an entry the user already lists is not added and not claimed, so it stays when the pack drops that need and on `--uninstall`; flint's entries move back to the end each run. `permissions` and `allow` are created only to write; a key flint created goes when flint's removal empties it. A non-object `permissions` or non-list `allow` is the user's: warned (``<file>: `permissions` is not an object with an `allow` list; left as is``), left as is. Without a pack (nothing to add or cut) flint does not read `permissions` at all and warns nothing. State `agy_keys` records per file `allow` (the entries flint added), `created_key` (`allow`), `created_parent` (`permissions`), next to `keys`. A need that leaves the pack, a pack that is unset, a moved clone (new clone entry) and `--uninstall` cut exactly flint's bytes. Antigravity App and IDE permissions: not mapped (store undocumented).

**OpenCode instructions.** `<root>/opencode.json` (plain JSON) gets two `instructions` entries, appended after the user's: `<clone>/rules/*.md` (glob: a new rule is live without a reinstall) and `<clone>/output-styles/acf.md`. OpenCode sends the rule frontmatter raw. An entry the user already lists is not added again and stays theirs; an entry the user adds after flint's keeps its order, flint's move back to the end. Key and file created only to write. State `list_entries` records, per file, the entries flint added and whether flint created the file (`created`) and the key (`created_key`). flint edits the file as text: it inserts its entries with the separator the list already uses and leaves every other byte (indent, line ends, escapes, key order) as it was. A linked `opencode.json` (dotfiles) is written at its target, the link stays; the file keeps its mode (it can hold provider keys). `--uninstall` cuts exactly those bytes, so a pre-existing file ends byte-identical, and deletes the file when flint created it and `{}` is left. A key flint created goes when flint's removal empties it; the user's key stays, even empty. With a duplicate `instructions` key (the last wins) an emptied list stays, so the earlier one does not take over. Invalid JSON or a non-object: install and `--uninstall` stop with a message, nothing written in any target. A non-list `instructions` is the user's: warned, left as is. A user `opencode.jsonc` is never written; OpenCode loads `opencode.json`, then `opencode.jsonc`, and concatenates their `instructions`.

**OpenCode keys.** `OPENCODE_KEYS` in `install.py`, each the counterpart of an `env.sh` line: `"automations": false` = `CLAUDE_CODE_DISABLE_CRON=1` (OpenCode 2.4.4 defaults it to `true`: prompts, shell commands or Code Mode actions on a timer, a cron schedule or MCP push events). Set only where the key is absent, appended after the user's members and before flint's own `instructions` key (that one is re-appended each run, so the bytes stay stable). A user value, `true` or `false`, is never touched and never recorded. State `list_entries` `keys` records the keys flint set, with value: a key stays flint's while it holds that value; a user edit makes it theirs. A key flint stops shipping and `--uninstall` cut exactly flint's bytes. A non-list `instructions` does not stop the keys.

**OpenCode skills.** One link `<root>/skills/<name>` per flint skill, the same set as `claude` `skills/`. `<root>/skills/` outranks `~/.agents/skills/` and `~/.claude/skills/`, so flint's version wins on a shared name. Links in state `links`; held paths go to the held-path block.

**OpenCode root via the service.** An `OPENCODE_CONFIG_DIR` set only with `opencode service set env` is invisible to `./install.sh`: export it in the shell too before you run it, else flint writes the default root.

## What lands where (`claude`)

| Repo | Config dir |
|---|---|
| `skills/<name>/`, `agents/*.md`, `rules/*.md`, `output-styles/*.md` | one symlink each, to clone |
| `external-skills.txt` | each source fetched into `.cache/` (git or `npm pack`), its `skills/*/` linked. Git repo with root `SKILL.md` → one skill `skills/<repo>`. Local skill of same name wins, run warns. Cached clone `origin` follows owner in list |
| `external-plugins.txt` | each repo fetched into `.cache/plugins/<repo>/`, loaded in place. `global` → `env.CLAUDE_CODE_PLUGIN_DIRS` (`<name>@inline`). Project path → link `<project>/.claude/skills/<repo>` (`<name>@skills-dir`, needs workspace trust). No manifest or no project dir → warn, skip. Project and its `.gitignore` never touched |
| `settings.json` | **forced** keys; dict merges per sub-key, other sub-keys stay |
| `settings.defaults.json` | set only where absent (user `/model`, statusline win); `enabledPlugins` per entry |
| `env.sh` | every `export` copied into `settings.json` `env`; lines for another product (`ANTIGRAVITY_DISABLE_EMBEDDED_RIPGREP=true`: `agy` uses the system `rg`, like `USE_BUILTIN_RIPGREP=0`) are inert there and reach that product through a shell that sources `env.sh` |
| `mods/<name>/` | appended to `env.CLAUDE_CODE_PLUGIN_DIRS` |
| `statusline/` | default `statusLine` command (Antigravity: see above) |

Plus:
- `claude plugin install` for each enabled plugin missing. Warning names missing machine binary (`typescript-language-server`, `pyright`, `ai-memory`).
- ai-memory plugin updated only while older than `ai-memory` binary: plugin must not run ahead of its server client. No blanket update.
- One cached version per flint plugin; dedupe touches flint plugins with install record only.

## Ownership

- `<config dir>/.flint-state.json` = only source of ownership, for every target: forced keys/sub-keys, defaults flint set (with value), env, plugin dirs, links (project plugin links, the Antigravity plugin and skill links, the OpenCode skill links too), list entries (OpenCode `instructions` and keys, per file, with `created`), `agy_keys` (the Antigravity `statusLine` and flint's `permissions.allow` entries, per file). Prune and `--uninstall` touch nothing outside it. Never prune by guess. A product that disappears: its links go on the next run.
- Never written (product- or tool-owned): Antigravity `~/.gemini/config/config.json` (plugin on/off, permission grants), `hooks.json` (herdr, ai-memory), `plugins.json`, `skills.json`, `import_manifest.json`, `~/.gemini/antigravity-cli/settings.json` (rewritten by `agy` at runtime; flint sets only its `statusLine` key and its `permissions.allow` entries, see above), CLI-only skill roots `~/.gemini/skills/` and `~/.gemini/antigravity-cli/skills/`. No `agy plugin install`: it copies, the copy goes stale. OpenCode `opencode.jsonc`, `cli.json`, `service.json`, `AGENTS.md` (writing it turns off OpenCode's `~/.claude/CLAUDE.md` fallback), `plugins/`.
- **Trap:** never run `agy plugin <sub> --help`. `agy` runs `<sub>` with `--help` as its argument: on 2026-12-07 `agy plugin uninstall --help` ran an uninstall. Help: `agy help plugin`.
- Next run removes what flint stopped shipping. User files, keys, hooks (e.g. herdr) and links never touched.
- Old style hook (removed, ADR [0011](../adr/0011-remove-style-hook-and-windows.md)): install and `--uninstall` strip every `hooks` entry whose command contains `flint-style.sh`, any clone path; an event left empty goes. flint registers no hook.
- Default = flint's only while it holds flint's value. User edit → user's. Never overwrite.
- User file, dir or link where flint wants a link stays, unlinked, not in state; its version loads, flint's does not. **Held-path block:** the run ends with one warning block, every such path in every target (Claude config dir, project plugin links, Antigravity, OpenCode), sorted, one `rm -r <path>` per line (shell-quoted); a user link adds `# -> <its target>`. No other per-path warning. After the operator removes them, the next run links. flint never deletes a held path.
- ai-memory `auth-token`: not flint's (ai-memory 3.7.x manages it). Old state key `ai_memory_link` ignored, dropped on next install; its link untouched.
- User `settings.json` must be a JSON object: invalid JSON or any other top-level value ends install and `--uninstall` with a message, nothing written.
- `env`: created only to write a value. Install replaces an `env` that is not an object (forced from `env.sh`); `--uninstall` leaves it as it is. An `env` left empty after flint removes its own keys goes, whoever created it (empty `env` sets nothing; state does not record who created it).
- Write order: settings before network/CLI steps, state right after them, then `opencode.json` and the `agy` `settings.json` (a crash leaves state naming entries not yet written, never the reverse). Crash in fetch or `claude plugin` must not leave settings without state that names them.
- Windows unsupported (`WINDOWS` gate, `os.name == 'nt'`): install and `--uninstall` only strip old style-hook entries, print that Windows is unsupported, write nothing else, in no target.

## Edit loop

| Changed | Action |
|---|---|
| skill, agent, rule, output style, mod, statusline | none, live at once (link; Antigravity: skill link, rule include re-read before each turn, the statusline script runs fresh on each refresh; OpenCode: skill link, `instructions` files reloaded on change) |
| new or removed skill, agent, rule, output style | `./install.sh` (one link each; Antigravity: one skill link or wrapper each; OpenCode: one skill link each, a new rule needs none: the glob covers it) |
| Antigravity installed or removed, `agy` first run (creates `settings.json`) | `./install.sh` (adds or drops the plugin and skill links; sets the `statusLine` key where the file exists) |
| OpenCode installed or removed, `OPENCODE_CONFIG_DIR` changed | `./install.sh` (adds or drops the `instructions` entries, the OpenCode keys and skill links; a root no longer resolved loses them) |
| `settings.json`, `settings.defaults.json`, `env.sh`, `external-skills.txt`, `external-plugins.txt` | `./install.sh` |
| stack pack: `FLINT_STACK_PACK`, a skill added or removed, `sandbox.json` | `./install.sh` (a pack skill's content is live: link) |
| external skill or plugin upstream | `./install.sh` (pulls HEAD) |
| other machine | `git pull && ./install.sh` |
| shell tools outside Claude | `. ~/flint/env.sh` in shell rc |

## Uninstall and arguments

`./install.sh --uninstall` (or `python3 uninstall.py`): removes exactly what flint added, in every target; every file and link in `~/.gemini/config/` ends byte-identical to before install, user skill copies included (a `plugins/` or `skills/` dir flint created stays, empty); `agy` `settings.json` loses the `statusLine` key and the `permissions.allow` entries flint set; stack pack skill links go; the OpenCode root loses flint's `instructions` entries, the keys flint set and skill links (`opencode.json` as above, a `skills/` dir flint created stays, empty). The generated plugin in `.cache/` stays. Installed plugins stay. `--help` or `-h` prints the command list (stdout, exit 0). Any other argument: `flint install: unknown argument <arg>` plus the list on stderr, exit 2. Both write nothing. The list is `USAGE` in `install.py`, not the docstring: `python3 -OO` strips docstrings.

## Test seams

`FLINT_OFFLINE`, `FLINT_CLAUDE_BIN` = test seams, not user switches. `FLINT_STACK_PACK` is a user input (above); the tests drop this machine's value. See [testing](../testing.md#installer-tests).
