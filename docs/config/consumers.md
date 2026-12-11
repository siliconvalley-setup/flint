---
type: Component
title: Consumers
description: Systems that use flint (silicon-valley) and how changes reach them.
tags: [config, consumers, release]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-11-07T16:26:14Z }
---

# Consumers

Edits here propagate. Repo private: consumer needs read access. Decision: ADR [0001](../adr/0001-extraction-and-vendored-pin.md).

| Consumer | Takes | Update path |
|---|---|---|
| silicon-valley | whole config, `main`; clone on agent account at `~/flint` (shared text names skill files there, #286; elsewhere `./install.sh` warns); ships a stack pack named in `FLINT_STACK_PACK` ([ADR 0016](../adr/0016-stack-packs.md)) with skills `toolchain-installed` and `web-search` (flint has no copy) and MCP server `search-bridge` (`mcp.json`, silicon-valley#340; agent `web-research` searches and reads only through it, #277; in `agy` too, as a flint plugin subagent, #271) | `git pull && ./install.sh` on `update` |

Former consumer: vmCODE dropped flint 2026-08-30 (vmCODE `4bbad85`, #165); it ships its own style hook. No pinned-tag consumer remains: flint ships no style hook or ruleset since ADR [0011](../adr/0011-remove-style-hook-and-windows.md).

## Rules

- Edit here only; a consumer never edits its clone in place.
