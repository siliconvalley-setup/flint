---
type: Architecture Decision Record
title: ADR 0005 — No native web tools
description: Forced deny removes native WebSearch, WebFetch; one search chain: firecrawl search (Local web stack since 2026-11-26) → agent-browser, CLI and Desktop SSH; agent web-research returns validated web-research/v1 JSON.
tags: [adr]
status: superseded
---

# ADR 0005 — No native web tools: one search chain, free first

Date: 2026-11-11 · Status: superseded by ADR [0012](./0012-native-web-tools-routed-by-task.md) (2026-12-07): native tools back, routed by task; the chain, web-research agent, validator and guard below stay in force · Issue: #102

## Context

Native `WebFetch` already in forced deny. Native `WebSearch` stayed: ~425
calls in 41 CLI transcripts (2026-11-01..09); agents skipped rule path
`firecrawl search` → `bx` (#98, #100, #101). Native search: US-only, opaque
engine, domain allow/block only, no recency control; not operator's SearXNG on
r1 (fireup#63). `firecrawl search` fails silently: HTTP 200, empty `data.web`.
Rules named no tier after `bx` and read a dead `bx` key (422 → exit 1) as
"fix query". `bx` key reached a session only through env captured at session
or helper start: stale after rotation.

## Decision

1. **Deny bare `WebSearch`** in forced `permissions.deny`, beside `WebFetch`.
   Bare name removes tool from context, not a per-call block. One install
   reaches CLI, Desktop SSH (its Claude Code reads agent
   `~/.claude/settings.json`) and subagents (inherit parent rules; flint agents
   set no `tools`). No allow or ask entry, no managed settings, no hook.
2. **One chain, free first**, same on both surfaces. Rules:
   `rules/available_tools.md`.

   | Tier | Tool | Cost | Use |
   |---|---|---|---|
   | 0 | `ctx7` | free | library and API docs |
   | 1 | `firecrawl search` | free (r1) | default: SearXNG, DuckDuckGo fallback |
   | 2 | `sv-agent-env bx context` / `bx news` | paid, $5 free credit per month | tier 1 empty, off-topic or down; recency; domain re-rank |
   | 3 | agent-browser: Google → DuckDuckGo HTML → Bing → Brave | free, 6–8 s per engine | tier 2 key, credit or plan error |

3. **Paid key never blocks work.** Key, credit or plan error → tier 3; agent
   tells operator in final reply.
4. **`bx` through `sv-agent-env`**: sources `~/.bashrc` per call, so rotated
   key reaches running sessions with no restart.
5. **Captcha: ≤1 checkbox click, never image/audio puzzle; still blocked → next engine.** Google first = operator choice.

## Consequences

- Install test asserts `WebSearch` in forced deny: later edit cannot restore
  it silently.
- Google gave captcha on every probe from this IP (2026-11-11): tier 3
  usually pays one Google call before DuckDuckGo.
- r1 and Mac share one public IP: engine block hits tiers 1 and 3 together;
  tier 2 (API) immune. Keep Brave key valid.
- r1 runs Firecrawl `latest`: update can change ignored flags (`--tbs`,
  `--sources news`, `--country`, `--location`). Re-check `searxng.js` params
  after update.
- Tier 3 depends on result page layout; selectors can break.
- ~1,400 searches per month: tier 2 stays in free credit only while tier 1
  takes most queries.

## Gaps

- Tier 1 has no recency until fireup maps `tbs` → SearXNG `time_range`.
- Not probed: Google results (captcha), Bing date filter, Brave `tf=pm`/`tf=py`,
  `bx` credit-exhausted status (rule matches stderr text).
- Not covered: web search MCP servers.

## Amendment 2026-11-26 — Local web stack (silicon-valley#150)

Tier 1 moves from r1 to the silicon-valley Local web stack
([silicon-valley ADR 0005](https://github.com/siliconvalley-setup/silicon-valley/blob/main/docs/adr/0005-local-web-stack.md)).

- `firecrawl` = Search bridge `127.0.0.1:3002`. Search = Google AI Overview +
  Google + DuckDuckGo via the operator's Chromium. Walled sites read through
  it; other pages via the Page reader. `--tbs` works: tier 1 recency gap closed.
- URL source = silicon-valley agent `~/.bashrc`. `env.sh` drops the r1
  `FIRECRAWL_API_URL`; `install.sh` removes the key from settings `env`.
- New chain: `ctx7`; `firecrawl search` → browser search (Google →
  DuckDuckGo). Superseded: decision 2 tier 2, decisions 3–4. Tier 3 narrowed to
  Google → DuckDuckGo: Bing and Brave steps removed. `bx` = benchmark reference
  only, never a search step.
- Errors name cause and action. Cap, Cooldown and login wall → wait or stop,
  not the next tier.
- Pace: ≤ 20 searches per 15 min, ≤ 60 per 60 min, all users together.
- Superseded consequences: shared-IP tier 2 immunity, r1 `latest` flag drift,
  Brave key and credit budget.
- Rules text: `rules/available_tools.md` **Web** = silicon-valley spec #126
  section **Client URL and agent rules**, verbatim.
- Rollback: revert this change, then run `./install.sh`. r1 Firecrawl +
  SearXNG stay running.

## Amendment 2026-11-27 — CDP wall rule removed (owner)

- Removed: "Never read or search over CDP 9222 to pass a wall." Owner, 2026-11-27: she never set this rule; an agent wrote it.
- Removed from `rules/available_tools.md` **Web** and `skills/agent-browser/SKILL.md`. The **Web** text no longer matches silicon-valley spec #126 verbatim on this line.
- Kept: CDP 9222 only for a task the human asks in their session.

## Amendment 2026-11-28 — web-research agent and web-search skill

Owner approval 2026-11-28. Evidence: 2 research subagents of session `aviato-7d` (2026-11-28) and the Search bridge log.

- Moved: `rules/available_tools.md` **Web** body → `skills/web-search/SKILL.md`. Rules keep a pointer: load the skill before the first web call; dispatch rule for agent `web-research`. Reason: one source for main thread and agent; 5.4 KB less always-loaded text. The spec #126 rules text now lives in the skill.
- Skill adds: Budget check (`/health` caps), background wait loop, 429 without cause text, Page reader down (`receiver is gone`), no output file on scrape error, one-source zero-results warning.
- New agent `agents/web-research.md`: `model: sonnet`, `tools: Bash`, `omitClaudeMd: true`, skill preloaded, `maxTurns: 50`. Report inline: Claude Code blocks report files from subagents.
- Guard: frontmatter `PreToolUse` hook `guard.sh` + `guard.py` in skill `web-search` (moved, see amendment 2026-12-10). Deny-list on the command text: env and secret paths; git, gh, remote shells; system and process control; installs; interpreters and script files; paid CLIs; CDP 9222; curl upload; writes and `cd` outside `/tmp`. Fail closed. Courtesy gate, not a security boundary (same limit as [ADR 0006](./0006-install-guard.md)). Path through the linked skill dir: `hooks/` is never linked.
- Replay: 91 real Bash commands of the 2 subagents → 17 denied, all script files; 0 false denials.
- Evidence: 22 of 95 searches → 429, loops kept firing after the first; Page reader 502 on every non-walled read 04:00–08:20 UTC; foreground `sleep` blocked; report `Write` blocked; agents inherited `claude-fable-5-2` (no `model`), peak context 178K tokens.
- Smoke test (Node.js LTS question): model `claude-sonnet-5-5`; `~/.claude/rules/` not in the request (`omitClaudeMd` covers them), skill text present; guard denied `git status`; 0 searches, 8 calls, peak context 11K tokens; Page reader down → browser read, reported.
- Eval (12 questions, 15 runs: fact, package, walled survey, comparison, regulatory, pt-BR, unannounced, pricing, changelog, official X post, HN survey): all `claude-sonnet-5-5`; 3–13 calls; peak context 7.7K–24.8K tokens; 18 searches, 0 cap 429s. Caller check: 70 of 73 quotes verbatim; the 3 misses (jq-built JSON, normalized apostrophe) came before the quote-count rule, 0 after.
- Eval fixes (count rule and Markdown report superseded by v1 below: span stamp, JSON): quote = raw substring, counted on whitespace-joined text, count column; Answer from Evidence rows only; own browser session per run (a shared `web` session read another run's tab); pointer chase + **Coverage** section (official X post missed in 4 runs, found once Coverage was required); guard exempts `curl -G` (1 false deny).
- Edit loop: an agent-file edit reached new dispatches after 1–4 min (harness cache). Corrected by the v1 eval below: a running process can keep its start-time agent definitions for its whole life; eval from a fresh process. Before an A/B run, check the new text in the subagent request (transcript).
- Rollback: revert this change, then run `./install.sh`.

## Amendment 2026-11-28 (v1) — web-research JSON output, validator, eval suite

Spec and ticket: #151 (owner decisions on the ticket). Builds on the amendment above.

- **Output contract `web-research/v1`**: the agent returns one JSON document, no Markdown report. Modes: `search` (depth `serp` = cleaned SERP; `read` = + passages) and `research` (answer statements, each with evidence ids). Request = one JSON block in the Agent prompt; the result echoes it. `agent_version` in the prompt, echoed in every result (reload lag above). Field table: skill `web-search`, section **web-research/v1** (moved, see amendment 2026-12-10).
- **Validator** `validate.py` in skill `web-search` (moved, see amendment 2026-12-10), Python stdlib (no `jsonschema` or `ajv` on these Macs) = the only definition of the shape; no JSON Schema file (would need a parity test). `stamp` (agent, before reply) writes span, matches, sha256, bytes; `check` (caller) recomputes from the raw files. Span = `[start, end)` in the file text split on Unicode whitespace, joined with one space; nothing else normalized. Replaces the quote-count rule: a count proves a match somewhere, a span in a hashed file proves the place.
- **Gate**: caller runs `check` on `<dir>/result.json`; failure → `SendMessage` to the same agent once; still failing → use only what passes. Skill `research` and `rules/available_tools.md` dispatch line follow.
- **Guard exception**: allow, checked before the deny list, only for the whole command `python3 -I <validate.py next to guard.py> stamp|check /tmp/wr-<run>/<file>.json`; path resolves to the real validator; no separator, redirect or `..`. Every other interpreter stays denied.
- **Eval suite** `test/web-research-eval/`: 14 cases (12 research seeded from the eval above, 1 `serp`, 1 `read`), each with `verified_at`; `score.py` = `check` + expectations + current `agent_version`. Run on every agent-prompt change. Live only, not CI.
- **Tests (YAGNI, owner)**: `test/validate_test.sh` 8 validator cases (failures seen + core paths); test 18 + 2 guard cases. No scorer tests.
- Calls: `cost.reads` adds `curl` (spec listed 5 paths, `via` has 6). Validator prints the failure list as `[{at, rule, text}]`.
- Not covered (spec Out of Scope): semantic entailment (quote supports claim), calibrated scores, search breadth.

- **Live eval 2026-11-28** (agent_version `2026-11-28.2`, all `claude-sonnet-5-5`; 1 run per case, ≤ 2 at once, cap checked before each pair):

  | case | check | expect | searches | 429 | reads | calls |
  |---|---|---|---|---|---|---|
  | node-lts | pass | pass | 0 | 0 | 2 | 11 |
  | chase-itin | pass | pass | 2 | 0 | 5 | 14 |
  | crate-firecrawl-local | pass | pass | 0 | 0 | 2 | 9 |
  | capitalone-itin-reddit | pass | pass | 2 | 0 | 11 | 12 |
  | workers-vs-vercel | pass | pass | 0 | 0 | 3 | 12 |
  | cfpb-atr-immigration | pass | pass | 1 | 0 | 2 | 15 |
  | irpf-2027-prazo | pass | pass | 1 | 0 | 3 | 9 |
  | macos-28-date | pass | **fail**: "not announced" right, no quote of the newest release (Golden Gate) | 1 | 0 | 3 | 9 |
  | brave-api-price | pass | pass | 0 | 0 | 2 | 13 |
  | npm-defuddle | pass | pass | 0 | 0 | 2 | 10 |
  | doordash-itin | pass | pass (official X post found) | 2 | 0 | 4 | 11 |
  | hn-subagents | pass | pass (10 dated sources, no user names) | 0 | 0 | 4 | 14 |
  | serp-astro-collections | pass | pass | 1 | 0 | 0 | 7 |
  | read-tailwind-dark | pass | pass | 1 | 0 | 3 | 11 |

  Result: 14 of 14 pass `check`; research 11 of 12 meet expectations (≥ 10 needed); 0 cap 429s; 12 searches in total; every result carries `2026-11-28.2`. Relay cost 2.15 USD for 14 runs.
- Eval findings:
  - Agent-registry snapshot: a Claude Code process keeps the agent definitions it loaded at start. Dispatches from the running session got the old prompt 10+ min after the edit (4 stale runs, Markdown out; also through a relay subagent). Live eval = one fresh `claude -p` relay process per case; check `agent_version` in the subagent transcript before scoring.
  - First stamp denied in every run: agents chain `; echo $?` or `ls … &&` to the validator command; the guard allows only the bare form. One wasted call per run; the agent then runs the bare form.
  - First stamp failed in most runs (integer ids, a quote not in the file): 1–3 fix passes, all ended at exit 0. The field table now says ids are strings.
  - `file` may be a derived text file (`pdftotext`, `jq` from API JSON: HN case). `sha256` pins that file, not the raw fetch.
  - Unannounced facts (macOS 28): the answer needs evidence of the current state; prompt rule is a follow-up.
- Follow-up (`agent_version` `2026-11-28.3`): `stamp` runs as the whole Bash call; "not found" or "not announced" needs evidence of the current state; skill `web-search` names `503 PAGE_READER_BROWSER_DOWN` and `/health` `pageReader.browser` (silicon-valley#216); guard: in-place editors (`sed -i`, `sd`) check only their last token (a sed `/re/` address read as a path: 1 false deny).
- Follow-up eval (14 fresh `claude -p` relays): 14 of 14 pass `check`; 13 of 14 meet expectations (`macos-28-date` still misses the newest-release quote; it quotes Apple T1 "macOS 28, the next major macOS release" instead); 14 searches, 0 cap 429s; 0 of 24 stamp calls chained (before: about 1 denied stamp per run). Guard replay of the 142 eval commands: 1 denied, a stamp chained after a heredoc (correct). Relay noise: 4 of 14 haiku relays wrapped the JSON in prose or a fence; the scorer reads `<dir>/result.json`, not the relay text.

## Amendment 2026-12-10 — contract moved to skill web-research-contract

#270, [ADR 0016](./0016-stack-packs.md) Decision 5. The silicon-valley stack pack now ships skill `web-search` (Local web stack half only) and skill `toolchain-installed`; flint deleted its copies. The `web-research/v1` section, `validate.py`, `guard.sh` and `guard.py` moved unchanged to flint skill `web-research-contract` (`skills/web-research-contract/`). Agent `web-research` preloads both skills; its guard hook, the stamp and check commands, `rules/available_tools.md` and skill `research` name the new dir. The decisions above stand.

## Amendment 2026-12-10 (#277) — web-research on the Search bridge MCP tools

Epic silicon-valley#335 (MCP front on the Search bridge), rollout step "Claude Code last", after the `agy` end-to-end check (silicon-valley#343). Builds on the amendments above.

- **Tools**: agent `web-research` = `tools: Bash, mcp__search-bridge__search, mcp__search-bridge__read, mcp__search-bridge__map` (Claude Code names MCP tools `mcp__<server>__<tool>`; the installer registers server `search-bridge` from the stack pack, #276). Search = `search {query, limit: 8}`; reads = `read {url, save: true}`; URL lists = `map`. The agent uses web-search section **search-bridge**, never **firecrawl**.
- **Saved files**: the bridge names the file (`file:` line, in `agent`'s per-user temp dir, `search-bridge/<32 hex>.md`). The agent copies it at once with `cp <file> <dir>/p-<n>.md`; `file` in the result = the copy, so every file stays under `dir`. `SAVE_REFUSED` / `SAVE_FAILED` = no quote from that page, one `gaps` item. PDFs keep `curl` + `pdftotext` (`via: curl`).
- **Budget**: the last line of each `search` result (`Search budget: …`), not `/health`. Before the first search: ≤ 3 queries. Cap or queue errors: wait the time in the error text (background `sleep`).
- **Contract stays `web-research/v1`** (no breaking change, validator unchanged). `via` always named the bridge path that read the page; MCP `read` prints it: `path: page-reader` → `firecrawl` (the Page reader is Firecrawl Local), `path: walled` → `walled`. `cost.reads` counts the same way. Renaming `firecrawl` to `page-reader` would break every v1 result and caller doc for a label; not done. `queries[].engines` and `serp.engines` = `[]`: the MCP `search` text names no engine.
- **Guard**: a second exact allow, checked first: the whole command is `cp /var/folders/<x>/<y>/T/search-bridge/<32 hex>.md /tmp/wr-<run>/<name>`, alone or joined by ` && `; no `..`. New deny: the `firecrawl` CLI (also by path, `\firecrawl`, `command firecrawl`) and any host on port 3002 (the bridge HTTP API). `command` joins the runner words that start a command for every rule. Test 18: 13 new cases; the 3 firecrawl and `/health` allows became denies; the output-outside-/tmp case now uses `curl`.
- **Routing**: `rules/available_tools.md` **Web**: native tool fails or is blocked → MCP `search`, `read`, `map`, then browser search and reads; `firecrawl` CLI for scripts and humans.
- **Live eval 2026-12-10** (agent_version `2026-12-10.3`, Claude Code 2.1.332, `search-bridge` registered and Connected; 14 cases, one fresh `claude -p` haiku relay each, ≤ 2 at once): 14 of 14 pass `check`; 13 of 14 meet expectations (`macos-28-date` misses the newest-release quote, as in the 2026-11-28 runs); 17 searches, 0 cap errors. Every search and page read went through `mcp__search-bridge__search` / `read`; 0 `firecrawl` or bridge HTTP calls; 1 PDF by `curl`. Earlier probes on `2026-12-10.2` (`read-tailwind-dark`): `check` exit 0 with and without the guard.
- Eval findings:
  - A cp call denied in 3 of 14 runs: `cd <dir> && cp …`, `cd <save root> && cp <name> …`, `cp …; cd …; rg …`. Each run recovered on the next call. The prompt names the bare form (`2026-12-10.3`); the guard stays exact.
  - A project-scope agent copy (`<project>/.claude/agents/`) runs without its frontmatter hooks until the folder is trusted: probe 1 ran unguarded. Eval a branch prompt with `claude -p --agents <file.json>` (CLI agents keep their hooks), guard and validator paths pointed at the branch checkout.
  - Each `read` also returns the first chunk inline (≤ 40,000 characters); the agent quotes from the copy only. Context per read is higher than the old `firecrawl scrape -o`.
- Closed by silicon-valley#344 (`055b636`): skill `web-search` names the MCP tools as the only agent route; the "Agent `web-research` (Bash only) always takes section **firecrawl**" line is gone.

## Amendment 2026-12-10 (#286) — validator and guard by the clone path

[ADR 0015](./0015-multi-product-targets.md) Decision 8. Agent `web-research` (`agent_version` `2026-12-10.4`), its guard hook, skill `research`, skill `web-research-contract` and `rules/available_tools.md` name the validator and guard as `~/flint/skills/web-research-contract/…`, the one path the `agy` sandbox also reads. The guard's validator allow now takes only `python3 -I ~/flint/skills/web-research-contract/validate.py stamp|check /tmp/wr-<run>/<file>.json`, and the path must still resolve to the validator next to `guard.py`. The `~/.claude/skills/…` form, the `agy` skill link, `$HOME/…` and absolute spellings are denied. The decisions above stand. Live eval for `2026-12-10.4`: on #286.

## Rollback

Remove `WebSearch` from `settings.json` `permissions.deny` and its assert in
`test/install_test.py`, then run `./install.sh`.
