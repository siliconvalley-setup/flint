# GLOSSARY — ubiquitous language

Glossary only. No implementation details.

- **surface** — one CLI or desktop app of an agent product. flint serves
  seven: Claude Code CLI and Desktop Code tab, `agy`, Antigravity App,
  Antigravity IDE, OpenCode CLI and desktop. Claude Chat and Cowork are out
  of scope (ADR [0010](docs/adr/0010-claude-code-only.md),
  ADR [0015](docs/adr/0015-multi-product-targets.md)).
- **target** — a config root the installer writes: `claude`, `antigravity`,
  `opencode`. One target serves one or more surfaces; a target whose product
  is absent is not written.
- **canonical home** — this repo. Edits happen here only; a consumer never
  edits a vendored copy in place.
- **consumer** — a repo/system that uses flint: clones flint and runs the
  installer (silicon-valley, on its agent account). It may ship a stack pack.
- **config** — what flint ships: skills, agents, rules, output styles,
  settings policy, plugins, mods, statusline, env.
- **stack** — the tools and services a consumer installs for the agents
  (silicon-valley: Nix toolchain, Local web stack, Memory server). Not config:
  stack facts live with the stack (ADR [0016](docs/adr/0016-stack-packs.md)).
- **stack pack** — the agent-facing part of a stack, shipped by its consumer:
  skills about the stack, its sandbox needs and its MCP servers. The
  installer distributes it to every target.
- **sandbox need** — a path or host that agent commands must reach inside a
  product's terminal sandbox, declared by a stack pack or by flint.
- **statusline** — `statusline/statusline-usage.sh`: one script, one palette,
  for the Claude Code payload and the `agy` CLI payload.
- **installer** — `install.py` (via `install.sh`): applies the config to
  each target it detects; `claude` is always one.
- **forced key** — a `settings.json` key flint owns; rewritten every run.
- **default** — a `settings.defaults.json` key set only where absent; the
  user's value wins.
- **state file** — `.flint-state.json` in the Claude config dir: what flint
  wrote in every target, the only input to prune and uninstall.
- **held path** — a path where flint would put a link, but the user's file,
  dir or link is there. flint keeps it and lists it at the end of the run.
- **env file** — `env.sh`: the one source for environment values, read by the
  installer and sourceable by a shell.
- **external skill** — a skill fetched from another repo or npm package
  (`external-skills.txt`) into `.cache/`.
- **external plugin** — a Claude Code plugin fetched from another repo
  (`external-plugins.txt`) into `.cache/plugins/`, loaded in place globally
  or in one project.
- **vendored skill** — a skill copied from another repo into `skills/<name>/`,
  edited here, tracked in `vendored-skills.txt` (base commit, `sync` or `fork`).
- **handoff** — a document that lets a new session continue a work line with
  no access to the old session. One per work line; open until the owner
  closes it.
- **work line** — one task, research or decision thread that spans sessions.
  The unit a handoff tracks; never split over two handoffs.
- **subject** — the short, specific name of a work line, by which the owner
  finds and resumes its handoff.
- **lane** — one stream of model requests for cache accounting: the main
  conversation, or one agent type. `tokscan` reports cache lifetime per lane.
- **keep-alive tick** — a background `sleep 3000` that the main conversation
  or a 1h agent arms when its own wait may pass 50 min; its wake turn keeps
  the 1h prompt cache warm. `tokscan` counts its wakes and the waits that went
  cold without one (ADR [0008](docs/adr/0008-prompt-cache-lifetime.md)).
