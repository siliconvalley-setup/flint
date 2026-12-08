---
name: astro-lan
disable-model-invocation: true
description: "Serve an Astro + @astrojs/cloudflare repo on the LAN: `dev` (default) = astro dev with HMR at :4321, `build` = wrangler dev over the build at :8787. Verifies bind, liveness and images before it reports the URL."
argument-hint: "[dev|build]"
---

# astro-lan — serve the site over the LAN

Hand back `http://<lan-ip>:<port>/` for a phone or tablet. Argument picks the **mode**; none = `dev`.

| Mode | Server | Port | Use |
|---|---|---|---|
| `dev` | `astro dev`, HMR | 4321 | live authoring: an edit shows on reload |
| `build` | `wrangler dev` over `dist/` | 8787 | final review: what production serves |

Run every command from the **repo root**: pidfiles, logs and locks live in the cwd. Repo docs on dev servers (README → its browser-testing or runbook doc) outrank this skill. `wrangler-dev` = `~/.claude/skills/toolchain-installed/scripts/wrangler-dev` (not on PATH; [cloudflare.md](../toolchain-installed/cloudflare.md), "Local dev"). `astro` is not on PATH: `pnpm exec astro`.

## Steps

1. **Port owner.** `lsof -nP -iTCP:<port> -sTCP:LISTEN`. Free → step 2. Held → owner cwd: `lsof -a -p <pid> -d cwd -Fn`.
   - Cwd = this repo root or under it → stop it: `pnpm exec astro dev stop`, `wrangler-dev stop`; still held → [orphan escalation](#orphan-escalation).
   - Cwd = another repo or worktree → **stop the skill**. Report port, pid, cwd, command (`ps -o args= -p <pid>`). Leave that process running.
   Done when the port prints no listener.
2. **LAN IP.** `ipconfig getifaddr en0`; empty → `en1`.
3. **Start.**
   - `dev`: copy the env assignments the `dev` script in `package.json` puts before `astro dev` (e.g. `CLOUDFLARE_ENV=dev`); without them the repo may run the wrong Worker entry. Run `<env> pnpm exec astro dev --background --host --port 4321`.
   - `build`: `pnpm exec astro build` (bare build; `pnpm build` is the full gate, only on request). Config: `preview` script names `--config <file>` → pass it; else pass no `--config` (wrangler follows `.wrangler/deploy/config.json`, which the build writes). Run `wrangler-dev start [--config <file>] --persist-to .wrangler/state --ip 0.0.0.0 --port 8787`. Log: `.wrangler-dev.log`.
4. **Verify**: report only after all three pass.
   - **Bind.** `lsof` shows `*:<port>`, `0.0.0.0:<port>` or `[::]:<port>`. `127.0.0.1` only = LAN-invisible → step 1.
   - **Liveness.** `curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:<port>/`; `000` = booting, retry up to 60 s. **Entry route:** `/` when it answers 200 or redirects to the same host; else (404, or `Location` on another host) the first `.astro` file under `src/pages/` (sorted, no `[` in its path) that answers 200 or a same-host redirect; follow that redirect. Entry route answers 200.
   - **Images.** Every root-relative (`/…`) `src` and `srcset` URL of `<img>` and `<source>` tags in the entry route's HTML (`&amp;` → `&`), fetched via `http://<lan-ip>:<port>` → each 200. No image on the route → say so.
   Fail → read the log (`pnpm exec astro dev logs`, `.wrangler-dev.log`), fix, rerun the step.
5. **Warn** — one line each, only when the repo has it:
   - `"remote": true` in the wrangler config → needs `CLOUDFLARE_API_TOKEN`; unset → the server exits.
   - `services` binding → routes that call that Worker fail until its own dev server runs.
   - `__Host-` or `Secure` cookies in `src/` → login over `http://<lan-ip>` fails (browsers keep them only on HTTPS or `localhost`); test login on the Mac.
   - `d1_databases` → local D1 can be empty; seed per repo runbook.
6. **Report** `http://<lan-ip>:<port>/` + entry route + image count. Teardown: `dev` → `pnpm exec astro dev stop`; `build` → `wrangler-dev stop`.

## Edited a page while serving?

- `dev`: reload the page; HMR serves the edit.
- `build`: a build under the running server wipes `dist/` → 404 on every route. Cycle: `wrangler-dev stop` → step 3 → step 4.

Then check each changed page at 375 and 1440 with `playwright-cli` (screenshot; clipped or overflowing elements) on the **real route of the changed file** (its path under `src/pages/`).

## Orphan escalation

Port held after stop, in this repo: a supervisor the helper does not track respawns it. Kill its process **group**:

1. `ps axo pid,ppid,pgid,args | rg 'wrangler|workerd|astro'` → note the supervisor's PGID. Confirm cwd = this repo (`lsof -a -p <pid> -d cwd -Fn`).
2. `kill -9 -<pgid>` (negative = group; a lone `workerd` kill respawns).
