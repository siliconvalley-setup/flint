# shellcheck shell=sh
# flint env — one file for every environment value.
# install.sh copies each export into the `env` of ~/.claude/settings.json (Claude
# sees it in CLI and Desktop); a shell may also source this file so tools run
# outside Claude see the same values. Plain `export KEY=value` lines only.
# Edit, then re-run ./install.sh.

# Claude Code runtime flags (from vmCODE claude-flags.env; facts checked on 2.1.337,
# code.claude.com/docs/en/env-vars). Auto-compact, idle compaction, subagent
# auto-background, MCP description limits and the dangerous-rm prompt: Claude Code
# defaults (epic #208).

# Off: telemetry, error reporting, release notes, the auto-updater and feature-flag
# fetching. Updates come from silicon-valley `sv-agent provision`, not Claude Code.
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
# Foreground Bash cap 4 min (default 10): a subagent's foreground wait stays under
# its 5-min prompt cache, and caps how long the session cannot hear the operator.
# A command that reaches its timeout moves to the background, unless it starts
# with `sleep`.
export BASH_MAX_TIMEOUT_MS=240000
# No built-in auto memory: Claude does not create or load auto memory files.
export CLAUDE_CODE_DISABLE_AUTO_MEMORY=1
# Equals the default today (MCP tools deferred). Pinned against a default switch to
# `auto`: 10% of a 1M window = ~100k tokens of tools loaded upfront.
export ENABLE_TOOL_SEARCH=true
# Subagents running at once per session (default 20 or more).
export CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS=3
# No fast mode.
export CLAUDE_CODE_DISABLE_FAST_MODE=1
# No grayed-out prompt predictions. Redundant today (feature flags are off), kept so
# it does not depend on CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC.
export CLAUDE_CODE_ENABLE_PROMPT_SUGGESTION=false
# No session recap, whatever /config says.
export CLAUDE_CODE_ENABLE_AWAY_SUMMARY=0
# No session-scoped scheduled tasks (`/loop`, CronCreate).
export CLAUDE_CODE_DISABLE_CRON=1
# System `rg` (ripgrep 16, rules/ripgrep.md), not the bundled one.
export USE_BUILTIN_RIPGREP=0
# Antigravity CLI (`agy` 1.5.26+): the same for agy, counterpart of USE_BUILTIN_RIPGREP
# above. agy reads it when started from a shell that sources this file; inert in Claude.
export ANTIGRAVITY_DISABLE_EMBEDDED_RIPGREP=true
# Subagents start fresh (no fork of the parent context) (issue #47).
export CLAUDE_CODE_FORK_SUBAGENT=0

# FIRECRAWL_API_URL: silicon-valley agent ~/.bashrc (Local web stack, ADR 0005), not here.
# AI_MEMORY_SERVER_URL: silicon-valley agent ~/.bashrc (local Memory server), not here.

# Modern Web Guidance CLI: no usage telemetry to Google (it opts out on 1 or true only).
# Claude Code: also turns off its telemetry and feature-flag fetching, so dropping
# CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC alone does not bring feature flags back.
export DISABLE_TELEMETRY=1

# TokenEconomizer plugin (env wins over its config files): loop guard only.
# Tool pruning off; micro-skills and history import stay at their default, off.
export TE_TOOLPRUNE=off
