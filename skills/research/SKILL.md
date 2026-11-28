---
name: research
description: Investigate a question against high-trust primary sources and capture the findings as a Markdown file in the repo. Use when the user wants a topic researched, docs or API facts gathered, or reading legwork delegated to a background agent.
---

Dispatch agent **`web-research`** in the background for the web part, so you keep working while it reads. One question per agent; ≤ 2 at once. Library or API docs only → `ctx7` inline, no agent.

Its job: investigate the question against **primary sources** (official docs, source code, specs, first-party APIs), not a secondary write-up of them. Follow every claim back to the source that owns it.

Your job when its report lands:

1. Check each quote you keep in its raw file (`rg -c -F '<quote>' <file>` ≥ 1); drop what fails.
2. Write the findings to a single Markdown file, citing each claim's source. The agent returns text only: Claude Code blocks report files from subagents.
3. Save it where the repo already keeps such notes; match the existing convention, and if there is none, put it somewhere sensible and say where.
