# Architecture decisions

- [0001 — flint extracted from vmCODE](./0001-extraction-and-vendored-pin.md) - This repo is canonical home; consumers vendor pinned copy, never edit in place.
- [0002 — Windows requires Git Bash](./0002-windows-git-bash-required.md) - Superseded by 0011. One POSIX-sh hook; Windows needs Git for Windows; no PowerShell port.
- [0003 — Token budget](./0003-token-budget.md) - Deprecated by 0007. Placeholders for large tool results before storage; tb CLI in clone, not MCP; fail open, loudly.
- [0004 — Handoff catalog](./0004-handoff-catalog.md) - Standalone handoff mod + /handoff skill; one doc per work line under the config dir; meter 250k/300k; no ai-memory.
- [0005 — No native web tools](./0005-no-native-web-tools.md) - Forced deny removes native WebSearch, WebFetch; one search chain: firecrawl search (Local web stack, amended 2026-11-26) → agent-browser; rules in skill web-search, agent web-research (amended 2026-11-28); web-research/v1 JSON + validator + eval suite (amended 2026-11-28, #151).
- [0006 — Install guard](./0006-install-guard.md) - install-guard mod asks the human for new stacks only, instead of Bash permission rules; EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS removed 2026-12-07 (dangerous-rm prompt back).
- [0007 — Remove token budget](./0007-remove-token-budget.md) - token-budget mod, tb CLI, report skill removed; large results go to model whole or as core preview.
- [0008 — Prompt cache lifetime](./0008-prompt-cache-lifetime.md) - Lane gets 1h only past tokscan break-even; keep-alive tick on any own wait > 50 min (global rule, adopted 2026-12-06); epic-ticket keeps cacheTtl 1h until plan weighting of 1h vs 5m writes is measured; no global subagentPromptCacheTtl.
- [0009 — Brainstorming fronts the mattpocock chain](./0009-brainstorming-front-door.md) - Forked `brainstorming` finds intent and gates approval, then hands off by size to `implement`, `to-spec` + `to-tickets`, or the owner's `/implement-spec` / `/wayfinder`; all glue lives in the fork and the rule, never in `sync` skills.
- [0010 — Claude Code only](./0010-claude-code-only.md) - flint serves Claude Code (CLI, Desktop Code tab) only; Chat and Cowork derivados, resync and unwrap tools, their tests and the "Payload verbatim" rule removed.
- [0011 — Remove the style hook and Windows support](./0011-remove-style-hook-and-windows.md) - Style hook, flint.md, flint-submit.md, install.ps1 removed; installer strips old `flint-style.sh` entries only; Windows unsupported. Supersedes 0002 and the style-core parts of 0001.
