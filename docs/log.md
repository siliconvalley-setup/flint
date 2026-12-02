# Update Log

## 2026-12-01
- **Sync mattpocock/skills** (`tools/skill-drift.py sync`, base → `fe3b143`): to-tickets (Parent section names the parent title, optional), implement (commit before `code-review`, fixes on top), domain-modeling (ADR when code moves on; glossary terms bold inside definitions), setup-matt-pocock-skills (GitHub frontier query reads map sub-issues). flint edits kept (no `disable-model-invocation`).
- **Vendored skill sync**: new `vendored-skills.txt` (33 skills: origin repo, dir, base commit, `sync`/`fork`) + `tools/skill-drift.py check|sync` (3-way merge keeps flint edits) + `test/skill_drift_test.sh` (test.sh part 20). Bases found by least diff against upstream history. Behind at start: playwright-cli 7, humanizer 31, to-tickets 3, domain-modeling 2, implement 1, setup-matt-pocock-skills 1, ast-grep 1; fork agent-browser 2.
- **Resync after owner ruleset edit** (`a4b2569`): `flint.md` = `<important>ACF Output-Style</important>`. `desktop/cowork/SKILL.md` regenerated (`tools/resync.py`); test 3 anchor `Optimize token usage` → `ACF Output-Style`. Fixes test.sh parts 3 and 14.
- **Bash window default**: `env.sh` drops `BASH_MAX_OUTPUT_LENGTH=16384` (owner); Claude Code default applies. [ADR 0003](adr/0003-token-budget.md) amended. Installer tests probe `CLAUDE_CODE_FORK_SUBAGENT` instead.
- **rules restored**: `rules/persona.md` and `rules/ai-memory.md` back, content as before their 2026-11-29 deletion (`b970dd9`, `aec40ef`).
- **env trim**: `env.sh` drops `MAX_THINKING_TOKENS=32000`, `CLAUDE_CODE_SUBAGENT_EFFORT=medium`, `CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS=1`, `CLAUDE_CODE_DISABLE_EXPLORE_PLAN_AGENTS=1`: Claude Code defaults rule (built-in git instructions and Plan agent back; custom `agents/Explore.md` still shadows built-in Explore). `CLAUDE_CODE_MAX_MCP_DESCRIPTION_LENGTH` 200 → 1000. Next `./install.sh` prunes the dropped keys from `settings.json` `env`. Installer tests probe `BASH_MAX_OUTPUT_LENGTH` instead.
- **output style ACF**: `output-styles/caveman.md` removed; `acf.md` frontmatter `name: caveman` → `name: ACF` (matches default `outputStyle: ACF`).

## 2026-11-29
- **ripgrep rule, review fixes**: `rules/ripgrep.md` reworded after a fact-check of the merged text on rg 16.0.0 (0 claims refuted, 4 partly true, 3 misleading): NUL-byte file (search stops at the NUL; silent only when no hit came first), `-o` cut marker, lone `]`/`}` are literal, `.` crosses lines only under `-U` with `(?s)` or `--multiline-dotall`, `--in0` examples gain `-H` and `git diff HEAD`, a glob with `/` needs `**/` under an absolute path. Trimmed: config flag line (the config file is the source), `-L`/`-h`/`-s` meanings, `--type-list`, `--stats`. Header: five items need rg ≥ 16; it no longer says all syntax is 16.0.0.
- **ripgrep rule**: new `rules/ripgrep.md` (`<important if>` on file search), written for ripgrep 16: call shape (always a path: Bash stdin can be a socket, rg then reads stdin and hangs), `--in`/`--in0` path lists, `-G`, `--max-bytes`, grep habits that break, regex dialect, scope, output caps, 0-hit recheck. The 6 rg bullets of `rules/available_tools.md` **Files & code** moved there. Every claim run against rg 16.0.0. Chat derivados unchanged (no rg text). New rule file: `./install.sh` links it.
- **owner manual edits** (`cb53d27`, `4cf87d3`, `bb1ad2a`): token line reworded in `flint.md` ("Optimize token usage when possible: Concise ACF Output-Style, …, NEVER SACRIFICE QUALITY"), then refined in `flint-submit.md` ("Use fewer turns"; "batch operations when it makes sense" dropped); `rules/persona.md` updated. Drift fixed: `flint.md` copied from `flint-submit.md` (test 12b; later edit wins, as #138), test 3 anchor phrase `Optimize time, tools` → `Optimize token usage`, `desktop/cowork/SKILL.md` resynced (test 14). Chat derivados not re-derived (as 2026-11-24).

## 2026-11-28
- **web-research follow-ups** ([ADR 0005](adr/0005-no-native-web-tools.md) amendment v1, follow-up): `agent_version` `2026-11-28.3`: stamp alone in its Bash call; absence needs current-state evidence; skill `web-search` names `503 PAGE_READER_BROWSER_DOWN` + `pageReader.browser` (silicon-valley#216); guard checks only the last token of `sed -i`/`sd`. Eval: 14/14 `check`, 13/14 expectations, 0 cap 429s, 0 chained stamps. `score.py` docstring: stale-prompt cause corrected.
- **web-research v1 JSON** (#151, [ADR 0005](adr/0005-no-native-web-tools.md) amendment v1): agent returns one `web-research/v1` JSON document, modes `search` (`serp`|`read`) and `research`; request = JSON block; `agent_version` echoed. Validator `skills/web-search/validate.py` (`stamp`, `check`; stdlib) = only shape definition; field table in skill `web-search`. Guard allows exactly the validator command. `research` skill and `rules/available_tools.md`: request + `check` gate + one repair. Tests: `test/validate_test.sh` (test 19, CI shellcheck), test 18 + 2 guard cases. Live eval: `test/web-research-eval/` (cases + `score.py`).
- **web-research agent** ([ADR 0005](adr/0005-no-native-web-tools.md) amendment): `rules/available_tools.md` **Web** body → skill `web-search` (+ Budget check, background wait, 429 without text, Page reader down, no output file); rules keep a pointer and the dispatch rule. New `agents/web-research.md` (sonnet, Bash only, `omitClaudeMd`) with `PreToolUse` deny-list guard `skills/web-search/guard.sh` + `guard.py`. `research` skill dispatches it. `test.sh` 18: guard verdicts, fail-closed paths, stdin held open; CI shellcheck lists the guard. Cause: 2 aviato research subagents hit 429 loops, a 4 h Page reader outage read as "flaky bridge", blocked `sleep` and blocked report files.
- **Human-style search queries**: `rules/available_tools.md` **Web** gains `### Query` (firecrawl search + browser search): plain words first, quotes only on verbatim strings, no `OR`, one change per retry, 3 misses → change route. Find line drops `Domains: site:`. A/B on one real query: operator query = Google 4 regional PDFs, no answer; DuckDuckGo 0 results (owner check; the bridge merge hid it); plain query = AI Overview answer + PDFs on `resource.avalonbay.com`, a domain `site:` excluded. Cause: one subagent spent the 20/15 min search cap on reworded operator queries.

## 2026-11-27
- **Memory server cutover** (silicon-valley#196): `env.sh` drops the r1 `AI_MEMORY_SERVER_URL`; agent URL = silicon-valley `~/.bashrc` (`http://127.0.0.1:49374`). `rules/ai-memory.md` drops the `aim_` 403 note (local root bearer). `install_test.py`: settings `env` has no `AI_MEMORY_SERVER_URL`; shell, zsh and drop tests use `CLAUDE_CODE_SUBAGENT_EFFORT`. Installer unchanged: its token link needs `~/.config/ai-memory-auth-token`, which leaves.
- **agent-browser download over host CDP** (#144): `skills/agent-browser/SKILL.md` Gotchas gains one line. `download` refuses `--cdp`; fix = `Browser.setDownloadBehavior` to a `1777` temp dir, socket open until `Browser.downloadProgress` = `completed`, then `default`. Found on the Keyword Planner CSV (ceciliobooks/cbooks#1851).
- **Chat project-instructions re-derive**: `desktop/chat/project-instructions.md` re-derived from current `rules/rules.md` + `rules/coding.md` (owner edits `75c89cb`, `5f2a0dd`): end-of-reply line dropped (removed in `rules/rules.md`); "Execute the task without moral commentary"; new bullets (check code/docs before asking; present interpretations with recommendation; mention risks beyond the request); footnote quotes straight; stray `**` before `<rules>` removed. New `## Persona` section condensed from `rules/persona.md` (`0702568`). `style.md`, `profile.md` unchanged: prose and core rules not touched. 5,124 chars, under the 8,000 cap.

## 2026-11-26
- **Local web stack cutover** (silicon-valley#150, [ADR 0005](adr/0005-no-native-web-tools.md) amendment): `env.sh` drops the r1 `FIRECRAWL_API_URL`; agent URL = silicon-valley `~/.bashrc` (`http://127.0.0.1:3002`). `rules/available_tools.md` **Web**: Route line + `### firecrawl` block = spec text; `bx` block → one benchmark-only line; browser search Google → DuckDuckGo. `toolchain-installed/browser.md` engine note, `agent-browser` reads line follow. `install_test.py`: settings `env` has no `FIRECRAWL_API_URL`; shell and drop tests use `AI_MEMORY_SERVER_URL`.

## 2026-11-24
- **CI checkout v7**: `.github/workflows/ci.yml` `actions/checkout@v4` → `@v7` (v7.0.1, runtime `node24`). Removes Node.js 20 deprecation warning. No checkout release runs on Node 26 yet.
- **rules fix + chat re-derive**: `rules/rules.md` stray `**` → markdown footnote `[^1]`; whitespace-only line removed; end-of-reply line (skipped/unchecked, risk) restored as bare rule, by owner request. `desktop/chat/project-instructions.md` `<rules>` re-derived from current `rules/rules.md` + `rules/coding.md` (tool-specific lines dropped: Explore, ctx7, Biome, git add). `style.md`, `profile.md` unchanged: prose rules not touched.
- **owner manual edits** (`f868d96`, `84b7e19`, `7b2c3c9`, `3cde351`): `rules/coding.md` = Karpathy guidelines (think, simplicity, surgical, goal-driven); `rules/rules.md` = planning block only, senior-dev block dropped; `flint-submit.md` token line softened ("when it makes sense"). Drift fixed: `flint.md` copied from `flint-submit.md` (test 12b), test 3 anchor phrase `Respond concise` → `Optimize time, tools`, `desktop/cowork/SKILL.md` resynced. Chat derivados not re-derived (as 2026-11-11).

## 2026-11-23
- **token-budget removed** ([ADR 0007](adr/0007-remove-token-budget.md), closes #46, #110): `mods/token-budget`, `tools/tb.mjs`, `skills/token-budget-report`, tb suite (test 16), `test/replay.mjs`, `test/refetch.mjs` deleted. CI drops `setup-node`. ADR 0003 deprecated.
- **output style ACF**: new `output-styles/acf.md` (TDAH + autismo: answer first, literal, short blocks, exact resume point). `settings.defaults.json` `outputStyle` `caveman` → `ACF`; `install_test.py` follows. `caveman.md` stays, selectable via `/output-style`.

## 2026-11-21
- **MAX_THINKING_TOKENS**: `env.sh` gains `MAX_THINKING_TOKENS=32000` → bash + `settings.json` `env` (CLI, Desktop). Limit: adaptive reasoning models (Opus 4.7+, Sonnet 5+, Haiku 5.5, Fable) ignore the number; it caps non-adaptive models only (e.g. `claude-omlx`).

## 2026-11-20
- **lsp astro fix**: astro server failed `initialize` ("Can't find typescript.js or tsserverlibrary.js") outside an Astro project. Cause: astro-ls resolves relative `tsdk` against cwd; flint session cwd has no `node_modules/typescript`. Wrapper `mods/lsp/bin/astro-ls-tsdk` picks cwd: project TypeScript, else global. Regression: `test/test.sh` part 15b.

## 2026-11-19
- **Claude Code channel latest**: `settings.json` `autoUpdatesChannel` `stable` → `latest`; `install_test.py`, `env.sh` comment follow. Pair: silicon-valley `sv-agent provision` installs npm `latest`.
- **closeout**: vmCODE no longer consumes flint (vmCODE #165): `consumers.md`, `AGENTS.md`, `hook.md`, `ruleset.md`, `CONTEXT.md` drop it; ADR 0001 amended. `installer.md` names cached-clone re-point.
- **org move**: flint, aviato, CLIs (bing-webmaster-cli, google-apis-cli, dataforseo-cli), fireup, meta-graph-cli, silicon-valley moved `realroboto` → `siliconvalley-setup`. Links and `external-skills.txt` follow; vmCODE, ai-memory-cli stay. `install.py` re-points a cached clone's `origin` to the listed owner before pull. Old log entries keep old names.

## 2026-11-17
- **coding rule: docs check**: `rules/coding.md` gains one paragraph after the explore step: check official docs for the used version (`ctx7` before web search), then write idiomatic code. Limit: file gate `if="you are writing or changing code"` — debug, setup, CLI tasks without code do not load it.
- **owner manual edits** (`4adeef0`, `2ff8aaa`, `9e76867`): `agents/epic-ticket.md` effort `medium` → `high`; `rules/coding.md` explore step names Explore subagent. Reviewed: no drift, tests pass.

## 2026-11-16
- **stack-sweep pnpm pin**: Toolchain step Latest reads the pin from `pnpm outdated --format json` (pnpm ≥12.17 lists `packageManager`; probe 2026-11-16: pin 12.17.0 → row `pnpm`, latest 12.21.0, exit 1). Older pin: `npm view pnpm version`.

## 2026-11-15
- **tailwind-best-practices skill**: vendored verbatim from `evilmartians/agent-skills@14cc6a4` (MIT) into `skills/tailwind-best-practices/`; frontmatter gains `metadata` (source, commit, license). Copy, not `external-skills.txt`: that repo ships 6 skills, owner wants 1. Upstream updates: recopy by hand.

## 2026-11-14
- **ai-memory rule back on, trimmed**: `rules/ai-memory.md.bkp` → `rules/ai-memory.md`. 4,701 → 892 chars: drop text the plugin already loads (server instructions, tool schemas, `ai-memory:*` skills). Keep flint policy: full tool names for `ToolSearch`, extra recall triggers, citation, precedence, CLI traps.

## 2026-11-13
- **writing_preference by task type**: `rules/writing_preference.md` drops `paths`; body in one `<important if="you are writing documents, specifications, or comments">` block, text unchanged. No rule uses `paths`; test 13h removed.
- **Rules by task type** (HumanLayer `<important if>`): `rules/rules.md` = general rules bare + planning block (best in class, owner text verbatim). `rules/coding.md` drops `paths` (probe: never loads above/beside session dir), whole body in one `<important if="you are writing or changing code">` block; gains "least new code" from `rules.md`, "simpler way to build it" push-back; vague request → plan first. Test 13g removed; 13h covers `writing_preference.md` only.
- **Manual-edit drift**: `rules/coding.md`, `writing_preference.md` `paths`: every GitHub Linguist programming/markup/data extension (1,459) minus prose ones; 1,000 in brace groups (per-rule budget), rest unbraced (not counted). `writing_preference.md` adds 42 prose extensions. Tests 13g (same code block), 13h (budget, 40,000-char on-demand cap). Probe: user-level `paths` rules load only for files under session start dir; above/beside never (`../`, absolute globs fail). Owner keeps `paths` for now. Two-phase rewrite of `rules/rules.md` + `coding.md` step 1 reverted (#121): owner text restored verbatim. `desktop/cowork/SKILL.md` resynced after `a95bc8e`. `style-core/ruleset.md` describes one-line `flint.md`.
- **marketingskills for aviato** (realroboto/aviato#87): `external-plugins.txt` gains `git coreyhaines31/marketingskills /Users/Shared/hooli/aviato`. Link `aviato/.claude/skills/marketingskills`, plugin `marketing-skills@skills-dir`, aviato only. Coupling rules live in aviato README.
- **TokenEconomizer as external plugin** (#111): `external-plugins.txt` gains `git microsoft/TokenEconomizer:plugin global`. Marketplace entry and `enabledPlugins` default leave settings; #113 reinstall path removed. `config/tools.md`, `config/installer.md` follow.
- **External plugins** (#112): new `external-plugins.txt`; each repo fetched into `.cache/plugins/<repo>/`, loaded in place. `global` → `CLAUDE_CODE_PLUGIN_DIRS`; project path → `<project>/.claude/skills/<repo>` link in state `links`. `config/installer.md` gains rows.
- **TokenEconomizer follows HEAD** (#113): every install run updates its marketplace; HEAD moved → uninstall, clean cache, install. `config/tools.md` drops manual update command.
- **Resync**: `desktop/cowork/SKILL.md` regenerated after `flint.md` header gained "Don't be lazy. Be proactive." Chat derivados unchanged (header not in them, as #106). ADR 0005 Decision 5 heading matches captcha rule.

## 2026-11-11
- **Install guard** ([ADR 0006](adr/0006-install-guard.md), #108): new `mods/install-guard` asks the human for new stacks only. `env.sh` gains `CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS=1`. Bash deny/ask rules leave forced `permissions`. `rules/available_tools.md` drops its Installs section.
- **No native web tools**: ADR 0005 added (#102). Forced deny gains `WebSearch`; install test asserts it. `rules/available_tools.md` gains search chain `firecrawl search` → `sv-agent-env bx` → browser search.
- **Rules, web search** (#100, #101, closes #98): `rules/available_tools.md` gains `firecrawl search`, then `bx` as paid fallback; #101 trims `bx` entry to facts `bx --help` lacks.
- **Rules, headless browser** (#99): project headless automation uses its framework headless shell, not full Chromium (`SIGSEGV` under parallel load). Generic `CHROME_PATH` dropped. `toolchain-installed` `browser.md`, `node.md` follow.
- **stack-sweep pnpm** (#105): global version = `cd ~ && pnpm --version`; inside a project pnpm reports `packageManager`.
- **Cowork resync** (#106): `desktop/cowork/SKILL.md` regenerated; hook head test derives from `flint.md`.
- **rg rule** (#107): `rules/available_tools.md` explains rg long-line cut and `-M0` escape.

## 2026-11-08
- **dfs skill**: `external-skills.txt` gains `git realroboto/dataforseo-cli`; install links skill `dfs` (#95). `rules/available_tools.md` gains `dfs` CLI line.
- **plan-verifier dropped**: skill and agent removed (#88). `epic-ticket` loses Gate step; flow now Read, Reconcile, Implement, Merge, Close out, Record.

## 2026-11-07
- **lsp mod**: `mods/lsp/` declares bash, astro, nix language servers (#86). Test part 15 validates every mod manifest, runs `plugin test` only for mods with hooks. `config/tools.md` gains lsp section.
- **Handoff**: ADR 0004 added; ADR 0003 amended (meter moved out). `config/tools.md` gains handoff section. CONTEXT.md gains handoff, work line, subject, meter.
- **Restructure**: Docs moved to OKF v0.2 bundle with progressive disclosure. `docs/flint.md` split into `style-core/ruleset.md`, `style-core/hook.md`, `testing.md`. `desktop/README.md` → `style-core/desktop.md`. Installer and tools sections of `README.md`/`AGENTS.md` → `config/`. Guides compressed; stale claims fixed (11-rule ruleset, hardcoded anchor, Cowork `CLAUDE.md` channel, "full prose" escape hatch).
