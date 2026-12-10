---
type: Architecture Decision Record
title: ADR 0012 — Native web tools back, routed by task
description: WebFetch and WebSearch leave forced deny; route by task: docs → ctx7, quick lookup → native tools, research or walled site → agent web-research (unchanged), native failure → firecrawl and browser chain. Supersedes 0005.
tags: [adr, settings, web]
status: stable
---

# ADR 0012 — Native web tools back, routed by task

Date: 2026-12-07 · Status: accepted · Issue: #212 (epic #208, owner decision item 19, owner choice C) · Supersedes: ADR [0005](./0005-no-native-web-tools.md)

## Context

ADR 0005 put `WebFetch` and `WebSearch` in forced `permissions.deny`, so every web call went through one chain: `ctx7`, then `firecrawl search` on the Local web stack, then browser search. Its amendments moved the chain into skill `web-search` and added agent `web-research` with the `web-research/v1` JSON contract, the validator and the guard.

In the config review the owner chose to allow both native tools again and route by task (option C). The firecrawl chain stays for research and walled sites, where it reads pages that native tools cannot reach and where quotes get stamped against the fetched file.

Facts from the Claude Code tools reference (code.claude.com `tools-reference`, read 2026-12-07):

- `WebSearch` queries Anthropic's search backend. It returns titles and URLs and does not fetch pages. The backend cannot be configured. Permission rules take no specifier. An interactive session may make 200 calls (`CLAUDE_CODE_MAX_WEB_SEARCHES_PER_SESSION`), and the count refills at about 100 per hour. Under `claude -p` the limit is per turn.
- `WebFetch` usually does not hand the page to the model. A separate model call reads the page and answers a question about it. WebFetch refuses `localhost`, keeps a copy of a page for 15 minutes, and gives up on a download after 5 minutes.
- The `web-fetch` subagent is off when Claude Code does not fetch feature flags, and `DISABLE_TELEMETRY` is named as one such setup. flint's `env.sh` sets that variable and `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`. As a result, `WebFetch` runs directly and the background-task model reads the page.

## Decision

1. Remove `WebFetch` and `WebSearch` from forced `permissions.deny`. The other entries stay. The installer replaces the forced `deny` list whole, so `./install.sh` prunes both tools from the user's settings.
2. Route by task:

   | Task | Route |
   |---|---|
   | library or API docs | `ctx7` |
   | quick lookup (one search, or one known page) | native `WebSearch` / `WebFetch` |
   | research of 3+ searches or pages, a comparison, an opinion survey, or a walled site (Reddit, LinkedIn, X, Facebook) | agent `web-research`, unchanged: Bash-only firecrawl path, validator-stamped quotes |
   | native tool fails or is blocked | firecrawl and browser chain, as before |

3. The routing appears as one line in `rules/available_tools.md` **Web** and one line in skill `web-search`. Everything else in both files is unchanged (owner item 42). Agent `web-research` keeps `tools: Bash`. The skill line says the agent always takes the firecrawl path, because it preloads the skill and cannot call native tools.
4. Everything from ADR 0005 and its amendments that this ADR does not replace stays in force as written there: the Local web stack chain, the pace and caps, the captcha rule, the CDP 9222 rule, the `web-research/v1` contract, the validator, the guard and the eval suite.

## Considered options

- Keep the deny (ADR 0005): rejected by the owner (item 19).
- Native tools for all web work, firecrawl only as fallback: not chosen. Native search is US-only (ADR 0005), its backend cannot be configured, it cannot reach walled sites, and `WebFetch` returns an answer rather than the page text, so a quote cannot be checked against a file.
- Route by task (option C): chosen.

## Consequences

- A quick lookup is one native call instead of a firecrawl Bash command. It does not spend the shared Search bridge cap.
- `WebFetch` answers come from the background-task model, not from the page text. A claim that needs a verbatim quote goes to `web-research`.
- Native `WebSearch` cost on the owner's plan was not verified.
- The install test asserts that neither tool is in forced deny after an install that started with both in the user's list. A later edit cannot put them back silently.
- `rules/available_tools.md` still says to load skill `web-search` before the first web call of a session (owner item 42 keeps that rule).

## Amendment 2026-12-10 — web-research on the MCP tools (#277)

Agent `web-research` no longer keeps `tools: Bash` only: it adds the `search`, `read` and `map` tools of MCP server `search-bridge`, and the guard denies the `firecrawl` CLI to it. The **Web** fallback row now reads: native tool fails or is blocked → MCP `search`, `read`, `map`, then browser search and reads; `firecrawl` CLI for scripts and humans. Details: [ADR 0005](./0005-no-native-web-tools.md), amendment 2026-12-10 (#277). The skill `web-search` line on the agent's route belongs to the silicon-valley stack pack (silicon-valley#344).

## Rollback

Add `WebFetch` and `WebSearch` back to `settings.json` `permissions.deny`, invert the assert in `test/install_test.py`, restore the two route lines, then run `./install.sh`.
