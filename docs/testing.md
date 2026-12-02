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

CI: `test/test.sh` on ubuntu + shellcheck, `timeout-minutes: 10`. macOS and Windows runners removed 2026-12-02 (queue wait up to 30 min for a 20-30 s suite). macOS coverage = local `sh test/test.sh` before ship. Windows (Git Bash path) has no automated coverage: keep Windows skips printed as `(skipped: reason)` and the Windows traps below in mind.

## Matrix (`test/test.sh`)

| Part | Guards |
|---|---|
| hook contract | JSON per event, loud markers, empty/unreadable ruleset marker, argv whitelist, symlink refusal, 64 KB cap, EPIPE, stdin-open termination (6b), shell syntax (10x) |
| 11 installer suite (`test/install_test.py`) | registration, idempotency, re-pointing, foreign-hook preservation, no-clobber on invalid JSON, registered command run end-to-end through bash |
| 12 / 12b | per-turn anchor = `flint-submit.md`; `flint-submit.md` = `flint.md` |
| 13a–13f budgets | envelope ≤ 9,300 · profile ≤ 1,500 · project instructions ≤ 8,000 · chat style ≤ 8,000 · cowork skill ≤ 64 KB |
| 14 parity | `desktop/cowork/SKILL.md` = header + `unwrap(flint.md)` (`tools/resync.py --check`). Chat derivados not byte-checked |
| mod suites | `claude plugin validate` per `mods/*` + `claude plugin test` per mod with `hooks/hooks.json`; skipped without `claude` (CI runners: local run only) |
| tokscan suite | `test/tokscan_test.sh`: shell-built fixture transcripts, asserts `--json` + text |
| 18 web-research guard | `skills/web-search/guard.sh` verdicts per command class (validator command allowed, + separator denied), fail-closed paths, stdin held open |
| 19 validator suite | `test/validate_test.sh`: `skills/web-search/validate.py stamp\|check` on shell-built results, relative paths (Windows python). Live eval (not CI): `test/web-research-eval/` cases + `score.py` |
| 20 skill-drift suite | `test/skill_drift_test.sh`: `tools/skill-drift.py` on a local upstream repo: check behind/current, sync keeps flint edit + adds new file + bumps base, conflict markers, fork and unknown skill refused, repo-root skill adds no repo files, moved upstream dir exits 2 |
| 21 companion suite | `test/companion_test.sh`: brainstorming visual companion `start-server.sh` → keyed fetch of waiting page and one fragment, no `primeradiant`/`superpowers` in served HTML, no key and wrong key → 403, `stop-server.sh` ends the process. Stop runs from a `trap` (no orphan on failure); idle timeout 1 min, lifecycle check 1 s, `curl --max-time 5`. Skipped on Git Bash and without `node` or `curl` |

## Installer tests

- Fake `HOME` and `CLAUDE_CONFIG_DIR`, set `FLINT_OFFLINE` + `FLINT_CLAUDE_BIN`. Installer writes under HOME (ai-memory link), fetches into `.cache/`, calls `claude`: test without fakes touches real machine.
- Test that checks machine binary also sets `PATH`, else this machine's tools decide result.
- Fake home sets `HOME` and `USERPROFILE`: `Path.home()` ignores `$HOME` on Windows. Keep real default-branch test (no `CLAUDE_CONFIG_DIR`).

## CI traps already hit

- **Native Windows python cannot resolve Git Bash POSIX paths.** `python -c 'open("/tmp/...")'` passes on unix, `FileNotFoundError` on Windows. Build fixtures with `printf`/`dd`/`tr`; pass content by pipe, not path.
- **No unbounded producer in fixture pipeline.** `yes x | tr -d '\n' | head -c 5242880` hung `matrix (macos-latest)` for full 6h timeout, 2026-07-21 to 2026-07-29; ubuntu, Windows, shellcheck green. Log stops after `ok  8 symlink refused`; cleanup: `Terminate orphan process: pid (1237) (tr)`. Runner ignores `SIGPIPE`, children inherit: `tr` gets `EPIPE`, spins on `yes`. Dev Mac passes in < 1 s. Use bounded producer (`dd if=/dev/zero count=N`). 6h cancel = skipped test with no `(skipped: reason)` line.
- **`env -i` not faithful on MSYS.** Stripping `SYSTEMROOT` breaks process spawn; "interpreter missing" probe false-fails. Gate on `uname -s` (`MINGW*|MSYS*|CYGWIN*` → `ok … (skipped)`).
- **`ln -s` on Git Bash may copy, not link.** Symlink test checks `[ -L ]` first, else skip.
- **Write through leftover test symlink follows it.** Fixture that linked `/etc/hosts`: `rm -f` before later step opens same path for write.
