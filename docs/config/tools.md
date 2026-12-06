---
type: Component
title: Mods and tools
description: handoff mod, sleep-guard mod, install-guard mod, mod type check, lsp mod, TokenEconomizer plugin, tokscan cost report, skill-drift upstream sync — requirements and use.
tags: [config, mods, tools]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-11-07T16:26:14Z }
---

# Mods and tools

## handoff (`mods/handoff/` + `skills/handoff/`)

Context meter + handoff catalog. Decision: ADR [0004](../adr/0004-handoff-catalog.md).

- Meter: main-thread context past 250k → one warning; past 300k → one order to run `/handoff`. Once per upward crossing; drop or compaction re-arms.
- Session start (not compaction): one line `N open handoffs for this directory: run /handoff list`, only when N > 0.
- Store: `${CLAUDE_CONFIG_DIR:-~/.claude}/handoffs/<working dir, non-alphanumeric → ->/`. One `.md` per work line; `status: open` in frontmatter counts.
- Skill: `/handoff` write or update, `/handoff list [--all]`, `/handoff resume [words|nº]`.
- Missing store or unreadable file → no line, no error. Store that cannot be listed → runtime skips hook and shows the error.

## sleep-guard (`mods/sleep-guard/`)

Wait and stop rules on Bash calls, main conversation and every subagent. Decision lives in vmCODE `docs/adr/sleep-guard.md`.

## install-guard (`mods/install-guard/`)

Soft gate on Bash installs, main conversation and every subagent: [ADR 0006](../adr/0006-install-guard.md).

- New package, tool or stack → deny with reason; agent asks human in reply, reruns the segment with `FLINT_INSTALL_OK=1` after yes.
- Scaffolders, system and toolchain installs, piped install scripts → always ask.
- Install or update of what exists → runs free.
- Named npm runners (`npx`, `pnpx`, `dlx`, `npm exec`) run free though no project lists them: `@astrojs/upgrade`, `modern-web-guidance`.

## Mod type check (`handoff`, `install-guard`, `sleep-guard`)

Each mod `tsconfig.json` extends `.claude-plugin/types/tsconfig.json`. The engine writes that dir (types `claude-code`, `claude-code-tools`, `claude-code-mcp`, own `.gitignore` = `*`): never in git.

- Written only when an interactive session loads the mod from that folder. `claude -p`, `claude plugin test`, `validate`, `details` write nothing (measured 2.1.336).
- Sessions load mods from the install checkout (`CLAUDE_CODE_PLUGIN_DIRS` in `settings.json`). Any other clone has no types: `tsc` fails `TS5083`, LSP shows `Cannot find module 'claude-code'`.
- Stale types hide errors: first line `// Written by Claude Code <version>` older than `claude --version`.
- Write types in a clone: from repo root run the line below, wait for the prompt, `/exit`. No model call. `--settings` empties the env var, else the install checkout's same-named mod loads first and the clone's is skipped.

```sh
claude --settings '{"env":{"CLAUDE_CODE_PLUGIN_DIRS":""}}' --plugin-dir mods
```

- Agent, no TTY (macOS `script`): `timeout 30 script -q /dev/null claude --settings '{"env":{"CLAUDE_CODE_PLUGIN_DIRS":""}}' --plugin-dir mods </dev/null >/dev/null`.
- Check: `(cd mods/<mod> && tsc -p .)` exits 0. `test/test.sh` does not run `tsc`.

## lsp (`mods/lsp/`)

Code intelligence for files no official LSP plugin covers: diagnostics after each edit + `LSP` tool (definition, references, symbols). Servers declared inline in `.claude-plugin/plugin.json` (`lspServers`), so `claude plugin validate` checks them; a `.lsp.json` file is not checked.

| Server | Command | Extensions |
|---|---|---|
| bash | `bash-language-server start` | `.sh`, `.bash` |
| astro | `bin/astro-ls-tsdk --stdio` | `.astro` |
| nix | `nixd` | `.nix` |

- Binaries come from silicon-valley (#32), not flint. `.ts`, `.tsx`, `.py` stay with official `typescript-lsp`, `pyright-lsp`.
- Server starts on first edit of a matching file. Missing binary → one row in `/plugin` Errors, other servers run.
- bash: shellcheck findings come from `shellcheck` on PATH.
- astro: astro-ls resolves relative `tsdk` `node_modules/typescript/lib` against its cwd. Wrapper `bin/astro-ls-tsdk` starts it in `$CLAUDE_PROJECT_DIR` when that dir has `node_modules/typescript`, else beside global TypeScript (resolved from astro-ls install). Astro project in a subdir of session root → global TypeScript, not project version. First diagnostics come one turn after the edit (cold start).
- nix: syntax, undefined variable, unused binding only. Option names need nixd `options` config (flake expression): not in this mod.
- TokenEconomizer never prunes `LSP` (`TE_TOOLPRUNE_PROTECT` in `env.sh`): denied `LSP` also stops diagnostics.
- Check astro: `test/test.sh` part 15b (LSP initialize outside an Astro project).
- Check: edit `echo $1` into a scratch `.sh` → `<new-diagnostics>` with SC2086.

## TokenEconomizer (plugin)

- Hook runs PATH `python3`; below 3.10 it does nothing. Install run warns while the entry is listed.
- Setup from `TE_*` lines in `env.sh`.
- External plugin, target `global` (`external-plugins.txt`): loaded in place from `.cache/plugins/TokenEconomizer/plugin` as `tokeneconomizer@inline`. Every `./install.sh` pulls GitHub HEAD. Reason: manifest pins `"version": "0.1.0"`, so a marketplace copy never updates.
- State in `~/.tokeneconomizer/`, outside every plugin dir: survives the move.
- Old marketplace copy (`tokeneconomizer@tokeneconomizer`): not uninstalled. Prune drops flint's `enabledPlugins` entry and marketplace; same-named `@inline` replaces it.

## Vendored skill sync (`tools/skill-drift.py`)

`vendored-skills.txt` = one line per skill copied from another repo: skill, `owner/repo`, dir in repo (`.` = repo root), base commit, mode.

```sh
python3 -I tools/skill-drift.py check [skill ...]
python3 -I tools/skill-drift.py sync <skill>
```

- `check`: upstream commits since base that touch the copy's files, plus new upstream files. Exit 1 = some skill behind (fork lines count too).
- `sync`: 3-way merge per file (flint copy, base, upstream HEAD): flint edits stay. New upstream files added (not for a repo-root skill: root holds repo files). Base in manifest → upstream HEAD.
- Conflict → `<<<<<<< flint` markers in the named file, exit 1, base still bumped: resolve before commit.
- Exit 2 = error (git failure, bad manifest line, skill dir gone upstream), nothing written.
- `fork` = flint rewrote it (`handoff`, `agent-browser`, `research`, `brainstorming`): `sync` refused. Read upstream commits, take what applies by hand, set base to upstream HEAD.
- Clones in `.cache/upstream/` (blobless, history kept). Network: one `git fetch` per repo per run.
- One PR per upstream repo (owner decision 2026-12-01).
- Base wrong → `check` lists commits already in the copy, `sync` re-applies them as conflicts. Base = upstream commit whose files differ least from the copy.

## Cost report (`tools/tokscan.py`)

```sh
python3 -I tools/tokscan.py 2026-11-06
```

- Prints one report for the day or range: totals per token kind, weighted cost (units of base input price; model ratios from pricing page) + USD, row per session, top subagents, tool use per category, tool calls per request + runs of one-call read-only requests (batchable: 2nd and later of a run, with their cache read cost; dependent calls count too), Bash per program, largest tool results, files read 3+ times per session.
- Cache lifetime per lane (main, or agent type; local models left out). Rules: ADR [0008](../adr/0008-prompt-cache-lifetime.md).
  - Cache writes by TTL vs requested TTL (`promptCacheRequested`); idle gaps ≤ 5 min / 5–60 min / > 60 min; warm and cold resumes; re-cached tokens.
  - Cold under 60 min at 1h by cause: compaction, model switch, other.
  - Cache cost now / if 5m / if 1h; ratio vs break-even.
  - Keep-alive: `missed` = cold after > 60 min woken by a background task notice (no tick ran); `ticks w/c` = wakes by a tick (background bare `sleep N`) that ran out, after > 5 min idle, warm/cold.
- Range `A..B` (local dates). `--compare A..B C..D` = deltas. `--json` = same data. `--no-prompts` hides prompt/input previews.
- Reads `$CLAUDE_CONFIG_DIR` (or `~/.claude`) only, sends nothing.
- Transcripts vanish after `cleanupPeriodDays` (default 30) or an account rebuild (2026-12-01): copy baseline numbers into the ADR that needs them.
