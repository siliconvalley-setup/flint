# flint

Operator's agent config (Claude Code, Antigravity, OpenCode) in one repo — skills, agents, rules, output styles, settings policy, plugins, mods, statusline, env — laid out like `~/.claude`, applied by one idempotent `./install.sh`.

Targets ([ADR 0015](docs/adr/0015-multi-product-targets.md)): Claude Code (CLI, Desktop Code tab) always; Antigravity (`agy`, App, IDE) when installed: flint rules and the ACF style as an always-on flint plugin, plus flint agents as its subagents, off with `agy plugin disable flint`; flint skills under their plain names; in `agy` the flint statusline, through one `statusLine` key in its `settings.json` (set only where absent), and with a stack pack one `permissions.allow` entry per sandbox need and per MCP tool ([ADR 0016](docs/adr/0016-stack-packs.md)). OpenCode (CLI, TUI, desktop) when its config root exists: flint rules and the ACF style as two `instructions` entries in `opencode.json`, plus `"automations": false` where the key is absent; flint skills linked into its `skills/`. A stack pack named in `FLINT_STACK_PACK` adds its skills and its MCP servers (`mcp.json`) to every target: Claude Code user scope, `agy` `mcp_config.json`, OpenCode `mcp.servers`.

macOS/Linux. Windows is unsupported: there the installer only removes old flint hook entries.

## Install

Needs Python 3.7+ and git on PATH.

```sh
git clone https://github.com/siliconvalley-setup/flint.git ~/flint
cd ~/flint
./install.sh
sh test/test.sh       # verify: must end ALL PASS
```

Keep the clone at `~/flint`: config dir links point at it, and agents, rules and skills name skill files under `~/flint/skills/` (the one path every product's sandbox reads). A clone elsewhere: `./install.sh` warns. Uninstall: `./install.sh --uninstall`.

## Docs

[docs/index.md](docs/index.md) — OKF bundle: [config](docs/config/index.md), [testing](docs/testing.md), [guides](docs/guides/index.md), [ADRs](docs/adr/index.md). Agents: [AGENTS.md](AGENTS.md).

## Credits & license

MIT. The [hook engineering](docs/guides/hook-engineering.md) and [ruleset design](docs/guides/ruleset-design.md) guides derive from [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman) and [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) (both MIT).
