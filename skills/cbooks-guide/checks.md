# Guide checks, build and preview

Disclosed reference of [SKILL.md](SKILL.md). The cbooks README lists the verify commands; this file adds what a Guide rewrite meets.

## Where to work

- One worktree per Guide: `git -C /Users/Shared/hooli/ceciliobooks/cbooks worktree add ../cbooks.wt/<slug> -b feat/<slug>`. An existing worktree: `git merge --ff-only origin/master` before you start.
- Guide files: `src/i18n/guides/<locale>/<slug>.mdx`. Frontmatter schema: `src/lib/guides/guide-schema.ts`. Tool copy lives in `src/i18n/{en,pt,es}.ts` (`guides.*`); tool rules in `src/lib/guides/*.ts` with tests beside them.
- Model of an approved rewrite: `src/i18n/guides/en/how-to-get-itin-number.mdx` (#1875): opening without heading, `howTo` steps, FAQ in frontmatter, `[^id]` footnotes, "## Sources" with read dates.

## Checker

`python3 -I ~/.claude/skills/cbooks-guide/scripts/check-guide.py <file.mdx>` reports sentences over 25 words, paragraphs over 50 (body, list items, FAQ answers, HowTo steps), BR9/BR10 words, unused or undefined footnotes, title over 60 and description over 160 characters. Target: `issues 0`. It counts words; meaning and sources stay your job.

## Build and tests

- Full gate: `CI=true pnpm build` in the worktree, in the background (several minutes). Read the tail and `ℹ fail` lines of the log.
- Tool rule change: write the failing test first (skill `tdd`), see it fail, then fix (`node --test src/lib/guides/<name>.test.ts`).
- Gotcha: `src/lib/qbd-scene.test.ts` holds the heading of the migration Guide's report check per locale and needs each report of the hero card (`TIE_OUT`) as a list line starting with its exact name. A renamed heading or list → update the test's heading and keep the names (Trial Balance, Balance Sheet, Profit and Loss, A/R Aging Summary).
- A footnote with no reference, or a reference with no footnote, breaks the build or leaves a dead note: the checker flags both.
- Frontmatter `howTo` steps are plain text: no link, no footnote.

## Preview for the owner

1. Stop a running preview before any build (a build rewrites `dist/` under it): `pkill -f '[w]rangler dev --config wrangler.jsonc'`, in its own Bash call. A call that also starts `wrangler dev` holds the pattern text, so `pkill` kills its own shell.
2. After the build: `nohup pnpm exec wrangler dev --config wrangler.jsonc --local --ip 0.0.0.0 --port 8787 > /tmp/preview.log 2>&1 &`.
3. Wait for HTTP 200 on `http://127.0.0.1:8787/<guide path>/?cb_internal=1`, and check every in-page anchor id exists in the HTML.
4. Send her `http://<Mac LAN IP>:8787/<guide path>/?cb_internal=1` (`ipconfig getifaddr en0`). Tools on the page that still carry old copy: say so.

## Records on the issue

- Post with `gh issue comment <n> -R ceciliobooks/cbooks --body-file <file>`; fix with `gh api -X PATCH repos/ceciliobooks/cbooks/issues/comments/<id> -F body=@<file>`.
- Each comment opens with "Claude Code posts this comment at the owner's request, <date>" and quotes her words verbatim in pt-BR.
- Links to earlier comments: take the real URL from `gh api …/comments --jq`, never a guessed id.

## Measure and publish (S10)

- Decision: in the aviato checkout, `aviato decision add CB <draft.md>`. The draft is the front matter without `id`, `date` and `site`. The command commits on local `main`; push it before the session ends (aviato CONTRIBUTING).
- Brief: `aviato brief CB <id>` prints the facts. Save them as `sites/CB/briefs/<id>.md` with a pointer to the Guide issue, through an aviato PR.
- Issue: in cbooks, title `<id>: …`, body links the brief and the decision at their commits and holds the brief's review gate. Post "Revisado: ok, Debora Cecilio, <date>" from her words (aviato `METHOD.md`, Content plan step 3).
- A missing brief or issue raises "Peça incompleta: <id>" from the next day. `publish+Nd` counts from the New York day the issue closes as completed; while it stays open, the check date never comes.
- A merge does not deploy. The Guide goes live when a pushed `v*` tag runs `deploy.yml`; close the issue on that day.
