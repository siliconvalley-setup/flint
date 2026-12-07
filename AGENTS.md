# AGENTS.md

flint = operator's agent config repo (Claude Code, Antigravity, OpenCode). Every trap in linked docs = bug already shipped.

## Every task

- Procedure: [CONTRIBUTING.md](CONTRIBUTING.md). Terms: [GLOSSARY.md](GLOSSARY.md).
- Before ship: `sh test/test.sh` must end `ALL PASS`. CI = ubuntu + shellcheck; macOS not in CI. Windows unsupported (ADR [0011](docs/adr/0011-remove-style-hook-and-windows.md)).
- Docs index: [docs/index.md](docs/index.md). Code and docs disagree → code wins; fix doc in same change.

## Read before you touch

| Touch | Read first |
|---|---|
| `install.py`, `settings*.json`, `env.sh` | [installer](docs/config/installer.md): ownership only from `.flint-state.json` |
| `test/`, `.github/` | [testing](docs/testing.md): CI traps |
| `mods/`, `tools/` | [mods and tools](docs/config/tools.md) |

## Hard don'ts

- No bashisms in `sh` scripts.
