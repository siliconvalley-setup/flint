---
type: Component
title: Ruleset (flint.md)
description: Style ruleset — structure, history, edit rules, size cap.
tags: [style-core, ruleset]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-11-07T16:26:14Z }
---

# Ruleset (`flint.md`)

Product. One `<important>` line: token economy. No heading. Output style: `ACF`, `output-styles/acf.md` (default, only one). Coding rules: `rules/coding.md`, always loaded, one `<important if>` block. Delivery: [hook](./hook.md).

## History

- 2026-11-02 `9f5a8f4`: replaced caveman + ponytail merge (8.8 KB). Old rules + old provenance table: `git show 9f5a8f4^:flint.md`, `git show 9f5a8f4^:docs/flint.md`.
- 2026-11-02 `9f5a8f4`: "full prose" escape hatch removed, by owner intent. No off path exists, not even behavioral. Do not re-add.
- 2026-11-03: context7-first + LSP clauses removed from per-turn anchor. Anchor = `flint-submit.md`.
- 2026-11-06 `62d90c3`, `b9a19bd`: owner cut 11 numbered rules to 8 bullets. Dropped: answer first, articles optional, one idea per sentence, bounded tool status, never perform caveman. Added: quality-over-speed.
- 2026-11-08 `bbae140`, 2026-11-11 `0a6a041`: owner cut 8 bullets to one `<important>` token-economy line. Chat derivados not re-derived.
- 2026-11-12 to 2026-11-28: 13 direct commits edited the line (`5efdf70` to `4cf87d3`; list: `git log -- flint.md flint-submit.md`). Drift between the two files fixed twice: `flint.md` copied from `flint-submit.md` (#138 `d2b1bb3`, #155 `d0c2404`). Chat derivados not re-derived.
- 2026-12-01 `1c7eccb`, `ece32ac`, `a4b2569`: owner cut the line to `<important>ACF Output-Style</important>`. Style rules now live in output style `output-styles/acf.md`. Cowork re-derived, test 3 anchor = `ACF Output-Style` (#166). Chat derivados not re-derived.
- 2026-12-06: Chat and Cowork derivados deleted, with `tools/resync.py`, `tools/unwrap.py` and tests 13b, 13c, 13d, 13f, 14 ([ADR 0010](../adr/0010-claude-code-only.md)). Rule "Payload verbatim" (caveman #670), last kept in Chat project instructions, dropped. Old provenance table: `git show 4e3cb93:docs/style-core/ruleset.md`.

## Hard rules

- `flint-submit.md` = exact copy of `flint.md`. Edit both. Test 12b fails on drift.
- Real size ceiling: 10,000 chars of hook output, not 64 KB. Over cap, Claude Code swaps text for preview + file path: ruleset arrives as pointer, no error, no loud marker. Test 13a guards JSON envelope at 9,300. `head -c 65536` in hook = memory guard only.
- `.gitattributes` pins `eol=lf`. Keep it: CRLF checkout doubles cost of each escaped `\r\n` on Windows only; no local LF run catches it.
- No state machinery: no flag files, config files, slash commands, badges, on/off switch. No sentence in `flint.md` that phrases off-switch as command (ponytail #161/#162: "add a normal mode toggle" silently turned ponytail off).

## Why no state

Ancestor plugins: ~1,141 lines JS, only job state. Each piece shipped bugs: natural-language triggers (`'turn caveman mode off' used to ACTIVATE caveman`; ponytail #161), mode flag files (symlink attacks, stale `.prev` chains), intensity filter swallowed rule bullets (twice, 4 weeks apart), slash-command arg parse clobbered state on typo. Fixed point deletes these classes. Do not add state back.

## Recipe: edit ruleset

1. Edit `flint.md`, copy to `flint-submit.md`. Live next session on every device that pulled.
2. Run `sh test/test.sh`.
3. Tag release ([consumers](../config/consumers.md)).
