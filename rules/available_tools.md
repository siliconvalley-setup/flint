# Mac env: silicon-valley agent account
- User `agent`. No sudo, no Homebrew, no GUI.
- All tools below on PATH; other Mac: `command -v <tool>` first.
- Claude config: global `~/.claude/`, linked from flint repo. Never per-project.
- CLIs: logged in unless noted; bold skill name = load before first call.
- Big output → file, then `rg`/`jq`; never print raw pages/JSON (630 KB seen).
- Keep-alive tick, in the main conversation or an agent told its prompt cache lives 1 h (other agents: 5 min, past a tick's reach): your wait on a background job or agent may pass 50 min → also run Bash `sleep 3000` with `run_in_background: true`; your 1 h prompt cache stays warm. On its notice: wait still running → arm a new tick, no text. Wait over → stop the tick (`TaskStop`). Why: [flint ADR 0008](https://github.com/siliconvalley-setup/flint/blob/main/docs/adr/0008-prompt-cache-lifetime.md).

## Toolchain
- Runtimes: Node 26, Python 3.15 (PyYAML), uv, Java 21.
- Data: jq, yq/xq/tomlq (jq syntax on YAML/XML/TOML), duckdb (SQL over CSV/JSON/Parquet), sqlite3, jc (CLI output → JSON), pdftotext.
- Code: shellcheck, shfmt, sd (replace), difft, scc, hyperfine, fd, tree.
- Git: git, git-absorb. mergiraf = automatic merge driver, never call.
- LSP: typescript-language-server, pyright, bash-language-server, astro-ls, nixd.
- Node libs: `NODE_PATH=~/.npm-global/lib/node_modules`; `require('<name>')` works from any project, ESM `import` fails.
- Browsers: one full Chromium `/Applications/Chromium.app` for agent-browser, playwright-cli, Lighthouse. Project Playwright/Puppeteer: own headless shell, never `executablePath` to Chromium.app (install: skill **toolchain-installed**). WebKit: `~/Library/Caches/ms-playwright`. Operator Chromium session: CDP `127.0.0.1:9222`.

## Web
Route by task: library or API docs → `ctx7`; quick lookup (one search, or one known page) → native `WebSearch`/`WebFetch`; research of ≥ 3 searches or pages, a comparison, an opinion survey, or a walled site (Reddit, LinkedIn, X, Facebook) → agent `web-research`; native tool fails or is blocked → MCP tools `search`, `read`, `map` (server `search-bridge`), then browser search and reads; `firecrawl` CLI for scripts and humans.
- Before the first web call of a session, and on any web error: load skill **web-search** (route, query, pace, errors, browser steps).
- Research of ≥ 3 searches or ≥ 3 pages, a comparison, or an opinion survey → agent `web-research`: one question per agent, ≤ 2 at once (shared search cap). Prompt = JSON request (skill **web-research-contract**, **web-research/v1**): `mode` `research`, or `search` (depth `serp` = clean SERP, `read` = + passages); add queries that already failed, relevant memory facts; no bridge state, no caps. 1 search + 1 page → inline.
- `web-research` result = hypothesis until `python3 -I ~/.claude/skills/web-research-contract/validate.py check <dir>/result.json` exits 0. Exit 1 → `SendMessage` the failure list to the same agent once; still failing → use only what passes, tell the human.
- Render check after a render-code edit: `ocr-render-check <url>` (skill **toolchain-installed**, visual.md). WebKit, Playwright tests: skill **playwright-cli**.

## Other CLIs
**Never use for tasks that result in charges without explicit authorization.**
- `gh` — wait for CI: `gh run watch <id> --exit-status --compact --interval 30` with `run_in_background: true`; tell human usual run time.
- `bwt` — Bing Webmaster: `bwt <Method> [--flags]`; methods: `bwt schema`.
- `bx` — Brave Search API: benchmark reference only, never a search step.
- `gapi` — Google Ads, GTM, GA4, Search Console, Indexing. Skill **gapi**. `gapi <api> <resource...> <method> --params '<json>'`. Login error: `gapi auth status`, then skill Setup.
- `gcloud` — Google Cloud.
- `cf` — Cloudflare (DNS, zones, Workers, R2, KV, D1, Zero Trust): `cf <group> <cmd>`. Find: `cf cli search "<task>"` (action + resource type; no names/domains/IDs) → `<command> --help`. Detail: `cf schema <cmd...>`; docs: `cf docs search "<question>"`. Auth/IDs/errors: skill **cloudflare-cf**.
- `dfs` — DataForSEO (SERP, keywords, backlinks, Labs, on-page, content, merchant, AI optimization). Skill **dfs**; commands: `dfs --help`. Creds from env (`DATAFORSEO_LOGIN`, `DATAFORSEO_PASSWORD`), no login. Exit 4 = cost guard refused: stop, show output to human; never raise `--max-cost` unasked.
- `fbg` — Meta Graph (Business Manager, Pages, Instagram, audiences, webhooks): `fbg <VERB> <path> [--k=v] [--paginate]`.
- `vultr-cli` — Vultr (servers, DNS, block storage, Kubernetes): `vultr-cli <resource> <verb>`.
- `vectorcraft-cli` / `photocraft-cli` / `figcraft-cli` — vector / raster / UI design + prototype editors (storytold, pinned by silicon-valley). MCP `vectorcraft`, `photocraft`, `figcraft`: read `/Users/Shared/hooli`, write only `~/artcraft` (= `/Users/Shared/hooli/artcraft`). Help: `<cli> --help`; ready workflows: MCP `prompts/list`. No upstream skill.
- `qb` — QuickBooks (QBO, QBD, QBD-to-QBO migration). Skill **quickbooks-epic** picks the command; `qb --help --json`. First use: `qb auth login`. Exit 2/4/7: stop, show output to human; 7: ask human for 6-digit e-mail code, run printed `qb crm approve`.
- `mflux-*` + `hf` — local image generation and LoRA training on MLX (uv tool pinned by silicon-valley; bin dir `~/.local/share/mflux/bin` on PATH): `mflux-generate-<model>`, `mflux-train`, `mflux-save`. Models are managed by you, the agent, by hand: choose, download (`hf download <repo> --revision <commit>`, commit from the reference Procedure; gated repos through `HF_TOKEN`), delete. Find: `mflux-capabilities` (options each command honours), `<cmd> --help`. No skill. Before the first generate or train call, read the reference (rules, this Mac's measured table, procedure): `/Users/Shared/hooli/silicon-valley/docs/usage/image-generation.md`.
  - Run on AC power with the oMLX model unloaded (unload only when no other session uses it).
  - Precision per model from the reference table; quantized = `mflux-save --model <alias> --quantize 8 --path <dir>` once, then `--model <dir> --base-model <alias>`.
  - Memory tight: `--mlx-cache-limit-gb` first, `--low-ram` last.
- Anything else — image/video/VMAF (ffmpeg), mockups, icons, Lighthouse, `wrangler dev`, pnpm: skill **toolchain-installed**.
