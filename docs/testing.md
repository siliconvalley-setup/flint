---
type: Procedure
title: Testing and CI
description: Test matrix, what each suite guards, installer test seams, CI traps already hit.
tags: [testing, ci]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-11-07T16:26:14Z }
---

# Testing and CI

```sh
sh test/test.sh   # must end ALL PASS
```

CI: `test/test.sh` on ubuntu + shellcheck, `timeout-minutes: 10`, read-only token (`permissions: contents: read`; a step that writes needs its own scope). macOS runner removed 2026-12-02 (queue wait up to 30 min for a 20-30 s suite). macOS coverage = local `sh test/test.sh` before ship. Windows unsupported ([ADR 0011](adr/0011-remove-style-hook-and-windows.md)). A skip prints `ok … (skipped: reason)`.

## Matrix (`test/test.sh`)

| Part | Guards |
|---|---|
| 10 shell syntax + statusline | `install.sh`, `env.sh` (sourced in `sh`), statusline syntax; 10f statusline context segment (auto-compact window, full-window fallback, color); 10g `install.sh` version gate (stub `python3` alone on `PATH`: older than 3.7 → message, exit 1, `install.py` not run; 3.7+ → runs it with args; old `python3` + 3.7+ `python` → runs it with `python`; both old → message, exit 1); 10h statusline `agy` payload (fixtures in the real captured shape: segments render, no cache hot/cold, the 4 buckets give `session` and `week` with the reset label only from a known reset, worst case across families wins and a tie keeps the bucket with a reset, disabled and unknown buckets skipped, no `quota`, null model and `current_usage` omit only their segment, an escape sequence in a string field stripped; `TZ=UTC`, no `agy` binary) |
| 11 installer suite (`test/install_test.py`) | forced keys and defaults (`autoMode` lists after `"$defaults"`, no forced deny list), idempotency, prune, uninstall, links (root-level external skill, held-path block: every held path in one end-of-run block, `rm -r` per path shell-quoted, link target for a user link, no other per-path warning), plugins, old `flint-style.sh` entries stripped on install and `--uninstall` with foreign hooks kept, Windows path strips only (no Antigravity file either), Antigravity target (detected by each of the three product dirs, none → no `~/.gemini` and no `.cache/antigravity`; plugin link in state, one `always_on` wrapper per rule plus `acf.md` with one absolute include to an existing clone file, each < 24,000 B expanded; one skill link per flint skill (local and external) in `~/.gemini/config/skills/`, in state, dropped when flint stops shipping it, CLI-only roots and `skills.json` never written; user dir, file or foreign link at a skill path kept, listed in the held block, linked after the operator removes it, kept by `--uninstall`; removed rule loses its wrapper; removed product dir drops the link; 2nd run writes no byte; product-owned files untouched; `--uninstall` restores `~/.gemini` byte-identical; `agy plugin validate --json` no `error`, skipped without `agy`), OpenCode target (root from `OPENCODE_CONFIG_DIR`, then `XDG_CONFIG_HOME`, then `~/.config/opencode`, only the resolved one written, none → no file; `opencode.json` gets the rules glob and the style after the user's entries, key order kept, the user's bytes kept (CRLF, 4-space, tab, compact, `{}`, duplicate key, the user's empty `instructions`), an entry the user lists already or adds after flint's stays theirs; state `list_entries` with `created`; `"automations": false` added where absent and recorded in `keys`, a user `true` or `false` kept and never recorded, a user edit of flint's value theirs, a key flint stops setting cut, an install from before the key settles in one run; 2nd run writes no byte; `--uninstall` restores a pre-existing file byte-identical in each of those forms and deletes one flint created, keeps it when the user added a key; `opencode.jsonc` untouched; a linked `opencode.json` stays a link and keeps mode 600, a dangling one gets its target created and removed again; a root no longer resolved loses entries and skill links; one skill link per flint skill, a user dir held and listed; invalid JSON or non-object `opencode.json` stops install and `--uninstall` with no change in any target; non-list `instructions` warned and left; Windows writes nothing), `agy` statusline (`statusLine` appended after the user's keys in `antigravity-cli/settings.json` in each byte form, command quoted with the absolute clone path, recorded in `agy_keys`, 2nd run writes no byte, `--uninstall` restores the file byte-identical; a user `statusLine` untouched and unrecorded; a value the user changed leaves state and stays; a moved clone repoints it; no file, or no `antigravity-cli` dir: none created; invalid JSON stops install and `--uninstall` with no change in any target; Windows writes nothing), no-clobber on invalid JSON and on a non-object `settings.json`, `--uninstall` adds no `env` and leaves a non-object `env`, `--help`/`-h` and an unknown argument write nothing (also under `-OO`) |
| mod suites | `claude plugin validate` per `mods/*` + `claude plugin test` per mod with `hooks/hooks.json`; skipped without `claude` (CI runners: local run only) |
| tokscan suite | `test/tokscan_test.sh`: shell-built fixture transcripts, asserts `--json` + text |
| 18 web-research guard | `skills/web-search/guard.sh` verdicts per command class (validator command allowed, + separator denied), fail-closed paths, stdin held open |
| 19 validator suite | `test/validate_test.sh`: `skills/web-search/validate.py stamp\|check` on shell-built results. Live eval (not CI): `test/web-research-eval/` cases + `score.py` |
| 20 skill-drift suite | `test/skill_drift_test.sh`: `tools/skill-drift.py` on a local upstream repo: check behind/current, sync keeps flint edit + adds new file + bumps base, conflict markers, fork and unknown skill refused, repo-root skill adds no repo files, moved upstream dir exits 2 |
| 21 companion suite | `test/companion_test.sh`: brainstorming visual companion `start-server.sh` → keyed fetch of waiting page and one fragment, no `primeradiant`/`superpowers` in served HTML, no key and wrong key → 403, `stop-server.sh` ends the process. Stop runs from a `trap` (no orphan on failure); idle timeout 1 min, lifecycle check 1 s, `curl --max-time 5`. Skipped without `node` or `curl` |

## Installer tests

- Fake `HOME` and `CLAUDE_CONFIG_DIR`, set `FLINT_OFFLINE` + `FLINT_CLAUDE_BIN`. Installer writes the config dir, fetches into `.cache/`, links into project dirs, calls `claude`: test without fakes touches real machine. Project plugin test = project under the tmp dir, never a real path.
- Test that checks machine binary also sets `PATH`, else this machine's tools decide result.
- OpenCode tests: `run_cli` and `run_windows` drop `OPENCODE_CONFIG_DIR` and `XDG_CONFIG_HOME` (this machine's would aim the run at its OpenCode root); a test sets them in `extra_env`, inside the tmp dir.
- Antigravity tests: fake `HOME` with a `~/.gemini/<product>/` dir, install from `make_clone()` (the plugin is generated into the clone's `.cache/`). `agy` runs with the fake `HOME` too: it creates `~/.gemini/config/`. Never `agy plugin <sub> --help` (runs `<sub>`).
- Keep real default-branch test (no `CLAUDE_CONFIG_DIR`, fake `HOME`).

## CI traps already hit

- **No unbounded producer in fixture pipeline.** `yes x | tr -d '\n' | head -c 5242880` hung `matrix (macos-latest)` for full 6h timeout, 2026-07-21 to 2026-07-29; other jobs green. Log stops after `ok  8 symlink refused`; cleanup: `Terminate orphan process: pid (1237) (tr)`. Runner ignores `SIGPIPE`, children inherit: `tr` gets `EPIPE`, spins on `yes`. Dev Mac passes in < 1 s. Use bounded producer (`dd if=/dev/zero count=N`). 6h cancel = skipped test with no `(skipped: reason)` line.
- **Write through leftover test symlink follows it.** Fixture that linked `/etc/hosts`: `rm -f` before later step opens same path for write.
