---
name: research
description: Investigate a question against high-trust primary sources and capture the findings as a Markdown file in the repo. Use when the user wants a topic researched, docs or API facts gathered, or reading legwork delegated to a background agent.
---

Dispatch agent **`web-research`** in the background for the web part, so you keep working while it reads. One question per agent; ≤ 2 at once. Library or API docs only → `ctx7` inline, no agent.

Its job: investigate the question against **primary sources** (official docs, source code, specs, first-party APIs), not a secondary write-up of them. Follow every claim back to the source that owns it.

Prompt = one JSON request block (skill **web-research-contract**, section **web-research/v1**): `mode: research`, `question`, plus `named_sources`, `evidence`, `answer_shape` and limits when they matter. Add queries that already failed and relevant memory facts as plain text below the block.

Your job when its result lands:

1. Gate: `python3 -I ~/.claude/skills/web-research-contract/validate.py check <dir>/result.json` (`dir` from the reply). Exit 1 → `SendMessage` to the same agent with the failure list, once. Still failing → use only the statements whose evidence passes; tell the human.
2. Write the findings to a single Markdown file from the JSON: each answer statement with its evidence quote and source URL. The agent returns text only: Claude Code blocks report files from subagents.
3. Save it where the repo already keeps such notes; match the existing convention, and if there is none, put it somewhere sensible and say where.
