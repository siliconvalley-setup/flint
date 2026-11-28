# Mac env: silicon-valley agent account
- User `agent`. No sudo, no Homebrew, no GUI.
- All tools below on PATH; other Mac: `command -v <tool>` first.
- Claude config: global `~/.claude/`, linked from flint repo. Never per-project.
- CLIs: logged in unless noted; bold skill name = load before first call.
- Big output → file, then `rg`/`jq`; never print raw pages/JSON (630 KB seen).

## Toolchain
- Runtimes: Node 26, Python 3.15 (PyYAML), uv, Java 21.
- Data: jq, yq/xq/tomlq (jq syntax on YAML/XML/TOML), duckdb (SQL over CSV/JSON/Parquet), sqlite3, jc (CLI output → JSON), pdftotext.
- Code: shellcheck, shfmt, sd (replace), difft, scc, hyperfine, fd, tree.
- Git: git, git-absorb. mergiraf = automatic merge driver, never call.
- LSP: typescript-language-server, pyright, bash-language-server, astro-ls, nixd.
- Node libs: `NODE_PATH=~/.npm-global/lib/node_modules`; `require('<name>')` works from any project, ESM `import` fails.
- Browsers: one full Chromium `/Applications/Chromium.app` for agent-browser, playwright-cli, Lighthouse. Project Playwright/Puppeteer: own headless shell, never `executablePath` to Chromium.app (install: skill **toolchain-installed**). WebKit: `~/Library/Caches/ms-playwright`. Operator Chromium session: CDP `127.0.0.1:9222`.

## Files & code
- Bash first: read `cat`/`head`/`sed -n`, search `rg`, edit `sed`/heredoc/short script. Read/Edit/Write tools only when Bash cannot.
- `rg`, not `grep`. Config: `--hidden --glob=!.git --smart-case --max-columns=150 --max-columns-preview`. `[... omitted end of long line]` = rg cut, not line end; full line needed → `-M0`, that file only. Single-quote pattern/globs; `-F` literal; `-e` leading `-`.
- No lookaround/backrefs → `-P` (check: `rg --pcre2-version`) or reword; `-U` cross-line. Exit 1 = 0 hits; 2 = error → never "absent" on 2.
- Scope `-t`/`-g` (`--type-list`); many hits: `-l` first, then per-file. Piped output lacks line numbers: `-n`. `-c` = lines, `--count-matches` = hits.
- 0 hits ≠ absent: rerun `-uu -i` (ignored+hidden; `-g '!node_modules'` if huge); then `-L` (symlinks), `--binary` (NUL files), `-E utf-16le` (no BOM). `--files`/`--debug` reveal filtering. Explicit file arg bypasses ignores.
- No `--vimgrep` (quadratic output); `-C N` only when needed.
- `ast-grep` only for code shapes `rg` regex cannot match.

## Web
Native `WebSearch`/`WebFetch` removed. Web = `ctx7`, `firecrawl`, browser search and reads.
- Before the first web call of a session, and on any web error: load skill **web-search** (route, query, pace, errors, browser steps).
- Research of ≥ 3 searches or ≥ 3 pages, a comparison, or an opinion survey → agent `web-research`: one question per agent, ≤ 2 at once (shared search cap). Prompt = JSON request (skill **web-search**, **web-research/v1**): `mode` `research`, or `search` (depth `serp` = clean SERP, `read` = + passages); add queries that already failed, relevant memory facts; no bridge state, no caps. 1 search + 1 page → inline.
- `web-research` result = hypothesis until `python3 -I ~/.claude/skills/web-search/validate.py check <dir>/result.json` exits 0. Exit 1 → `SendMessage` the failure list to the same agent once; still failing → use only what passes, tell the human.
- Render checks, WebKit, Playwright tests: skill **playwright-cli**.

## Other CLIs
- `gh` — wait for CI: `gh run watch <id> --exit-status --compact --interval 30` with `run_in_background: true`; tell human usual run time.
- `bwt` — Bing Webmaster: `bwt <Method> [--flags]`; methods: `bwt schema`.
- `bx` — Brave Search API: benchmark reference only, never a search step.
- `gapi` — Google Ads, GTM, GA4, Search Console, Indexing. Skill **gapi**. `gapi <api> <resource...> <method> --params '<json>'`. Login error: `gapi auth status`, then skill Setup.
- `gcloud` — Google Cloud.
- `cf` — Cloudflare (DNS, zones, Workers, R2, KV, D1, Zero Trust): `cf <group> <cmd>`. Find: `cf cli search "<task>"` (action + resource type; no names/domains/IDs) → `<command> --help`. Detail: `cf schema <cmd...>`; docs: `cf docs search "<question>"`. Auth/IDs/errors: skill **cloudflare-cf**.
- `dfs` — DataForSEO (SERP, keywords, backlinks, Labs, on-page, content, merchant, AI optimization). Skill **dfs**; commands: `dfs --help`. Creds from env (`DATAFORSEO_LOGIN`, `DATAFORSEO_PASSWORD`), no login. Exit 4 = cost guard refused: stop, show output to human; never raise `--max-cost` unasked.
- `fbg` — Meta Graph (Business Manager, Pages, Instagram, audiences, webhooks): `fbg <VERB> <path> [--k=v] [--paginate]`.
- `vultr-cli` — Vultr (servers, DNS, block storage, Kubernetes): `vultr-cli <resource> <verb>`.
- `qb` — QuickBooks (QBO, QBD, QBD-to-QBO migration). Skill **quickbooks-epic** picks the command; `qb --help --json`. First use: `qb auth login`. Exit 2/4/7: stop, show output to human; 7: ask human for 6-digit e-mail code, run printed `qb crm approve`.
- Anything else — image/video/VMAF (ffmpeg), mockups, icons, Lighthouse, `wrangler dev`, pnpm: skill **toolchain-installed**.
