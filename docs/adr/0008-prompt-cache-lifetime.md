---
type: Architecture Decision Record
title: ADR 0008 — Prompt cache lifetime
description: Lane gets 1h only past tokscan break-even; keep-alive tick on any own wait > 50 min (global rule, adopted 2026-12-06); epic-ticket keeps cacheTtl 1h until plan weighting of 1h vs 5m writes is measured; no global subagentPromptCacheTtl.
tags: [adr, cache, tokscan]
status: stable
---

# ADR 0008 — Prompt cache lifetime

Date: 2026-11-29, re-checked 2026-12-06 · Status: accepted; keep-alive adopted; next re-check due 2026-12-14 · Issue: #160

## Context

Sessions wait on CI, builds, benchmarks, background agents. Warm cache → next turn reads the context at read weight. Cold → it writes the whole context again at write weight.

TTL precedence, Claude Code 2.1.332 (binary + docs), highest first:

1. `FORCE_PROMPT_CACHING_5M`
2. env `CLAUDE_CODE_PROMPT_CACHE_TTL` (main) / `CLAUDE_CODE_SUBAGENT_PROMPT_CACHE_TTL` (everything else)
3. settings `promptCacheTtl` / `subagentPromptCacheTtl`
4. agent frontmatter `experimental.cacheTtl`: honored in 2.1.332 (agent schema; `epic-ticket` lane writes 1h, 0 mismatches); `1h` ignored while a subscription is in overage
5. `ENABLE_PROMPT_CACHING_1H`
6. default: subscriber main thread 1h, rest 5m; usage credits 5m

Values: `5m`, `1h`; no longer TTL. Weights (× base input, `tokscan` `PRICES`): write 5m 1.25, write 1h 2.0, read 0.05 (Opus/Sonnet 5.5) or 0.025 (Fable 5.1).

## Measurements

`python3 -I tools/tokscan.py 2026-11-22..2026-11-29`, section CACHE LIFETIME, taken 2026-11-29. One request per message id; the spec's figures summed transcript lines and run higher. Weighted = cache tokens only, units of base input.

| Lane | Written | 5–60 min warm/cold | cold@1h compaction/model/other | > 60 min warm/cold | Re-cached | Weighted | If 5m | If 1h | Ratio | Break-even |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 1h 29.9M | 317/11 | 8/3/0 | 1/23 | 4.75M | 159.1M | 207.9M | 159.1M | 2.00 | 0.63 |
| epic-ticket | 1h 23.2M | 19/0 | 0/0/0 | 0/3 | 0.41M | 119.8M | 106.6M | 119.8M | 0.15 | 0.63 |
| claude | 5m 8.3M | 1/6 | — | 0/1 | 0.92M | 19.7M | 19.7M | 24.5M | 0.10 | 0.64 |
| code-review, general-purpose, Explore, web-research, impeccable-finish-reviewer | 5m 21.1M | no gap > 5 min | — | — | 0 | 36.9M | 36.9M | 52.8M | 0 | 0.63 |

- Ratio = tokens a 5–60 min gap moves between read (under 1h) and write (under 5m) ÷ writes under 1h. Break-even = (w1h − w5m) ÷ (w5m − read). Ratio > break-even → 1h pays. If-5m and if-1h columns give the exact cost.
- Ratio departs from the spec's literal "re-cached ÷ written": re-cached also holds > 60 min and cold@1h resumes, which no TTL saves, and would overstate 1h. For a 1h lane the moved tokens are the spec's "gaps that stayed warm".
- main: 11 cold resumes under 60 min at 1h are not TTL expiry. 8 follow a compaction (context rewritten; only the ~5k system prefix stays warm), 3 a model switch (cache is per model). Expected cost of `/compact` and `/model`, no fix.
- main > 60 min: 23 cold, 3.97M re-cached. Part is operator idle; the keep-alive targets agent waits only.
- Tick target: `epic-ticket` runs median 15 min, p90 47 min, 11 of 138 > 50 min. In the 12 orchestrating sessions, 8 of 14 main cold resumes > 60 min fell inside a run (0.97M re-cached ≈ 1.9M weighted); ticks for those runs ≈ 0.1M. `epic-ticket`'s own waits > 50 min: none this window.
- epic-ticket: at API weights 1h costs 13.2M (11 %) more than 5m; a keep-alive cannot flip it (≤ 0.8M, 6 % of the premium). Waits > 5 min are rare: 18 in 138 runs (exact request starts, `api-request` entries); code-review runs median 0.8 min, p90 1.2 min, none > 5 min. 46 gaps sit at 4–5 min, on the 5m edge. Its 3 cold > 60 min were coordinator messages after human waits: agent had stopped, no tick could run.
- Before data for the keep-alive: background-agent notifications already woke the orchestrator during waits (accidental keep-alive); they sit in main's 317 warm 5–60 min resumes.

## Options

- Per lane: keep 1h, or default 5m.
- Global `subagentPromptCacheTtl: 1h`: every subagent lane pays the premium.
- Keep-alive tick: covers waits > 1h that no TTL reaches; needs 1h TTL.
- Neither: accept cold resumes.

## Decision

1. A lane gets 1h only when `tokscan` shows ratio > break-even. Main: default 1h stays (2.00 ≫ 0.63).
2. **Keep-alive tick** for waits that may pass 50 min, in every main conversation and in `epic-ticket` (global rule in `rules/available_tools.md` since the re-check; `epic-orchestration` arms one per launched ticket): Bash `sleep 3000` with `run_in_background: true`; on its notice re-arm while the wait runs, else stop. Wake turn: re-arm only, no text. Orchestrator arms at every launch (run length unknown); stopped at return, a tick that never fired costs nothing. sleep-guard already denies foreground sleeps and agent-output polls. 3000 s leaves 10 min under 1h for slow turns and clock skew. Tick cost: one context read (0.05×) per 50 min vs one cold rewrite (2.0×). Useless at 5m TTL. Text only: no script or mod unless the re-check shows agents skip it.
3. `epic-ticket` keeps `experimental.cacheTtl: 1h`. API weights favor 5m, but plans weigh differently (Consequences). With reads ≈ free, 1h wins unless a plan counts a 1h write > 1.15× a 5m write (1 + 3.5M moved ÷ 23.2M written; 1.45× if the 46 edge gaps go cold). At the API ratio (1.6×) 5m saves 9–28 %; at 1.0× 1h saves 13–31 %. Ratio unknown, stakes alike → status quo until measured.
4. Global `subagentPromptCacheTtl` stays unset: 0 of 7 subagent lanes reach break-even. Other agents' frontmatter unchanged.

## Re-check 2026-12-06

Baseline lost: this account's `~/.claude` was recreated 2026-12-01 16:10 EST, so no transcript before it exists and `--compare 2026-11-22..2026-11-29` scans nothing. Baseline = the Measurements table above. After window: `python3 -I tools/tokscan.py 2026-12-01..2026-12-06`, ≈ 5.1 days of data.

| Lane | Req | Written | 5–60 min warm/cold | > 60 min warm/cold | Missed | Ticks w/c | Re-cached | Weighted | If 5m | If 1h | Ratio | Break-even |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | 7,552 | 1h 18.5M | 232/3 | 0/8 | 4 | 5/0 | 1.63M | 113.4M | 146.6M | 113.4M | 2.12 | 0.63 |
| epic-ticket | 7,258 | 1h 13.2M | 34/0 | 0/0 | 0 | 0/0 | 0 | 75.3M | 72.1M | 75.3M | 0.43 | 0.63 |
| claude | 1,295 | 5m 5.6M | 0/3 | 0/0 | 0 | 0/0 | 0.98M | 22.8M | 22.8M | 25.2M | 0.21 | 0.63 |
| code-review, web-research, general-purpose | 2,523 | 5m 12.5M | 0/1 | 0/0 | 0 | 0/0 | 0.10M | 21.6M | 21.6M | 30.8M | ≤ 0.04 | 0.63 |

- New `tokscan` columns: **missed** = cold resume after > 60 min woken by a background task notice (a tick would have kept it warm); **ticks w/c** = wakes by a tick that ran out, after > 5 min idle, warm/cold (a stopped tick's notice and a tick that fires mid-work are left out).
- **Tick works.** 5 tick wakes, 5 warm. Proof: an `epic-orchestration` session (silicon-valley epic 253) waited 131 min (2026-12-02 21:41 → 23:52 UTC) on ticket agents, 2 tick wakes in between, then resumed warm (43.6k read, 0.9k written).
- **main cold > 60 min**: 23 in 8 days (2.9/day) → 8 in 5.1 days (1.6/day). 4 are operator idle (3 prompts, 1 tool result). 4 are **missed**: plain sessions waiting on their own LoRA training jobs (62–124 min), outside the tick text, which named only `epic-orchestration` and `epic-ticket`. Re-cached 0.90M ≈ 1.8M weighted; ticks for those waits ≈ 0.1M.
- **Cross-kill.** `epic-ticket`'s return cleanup listed processes by the text `sleep 3000` and killed the hits: twice it killed the orchestrator's tick (notice `failed`). The orchestrator re-armed: one extra warm wake each, no cold resume.
- Adoption criterion as planned (main `cold >60m` falls and main weighted per request falls): only its first half is testable. The baseline request count was not recorded, so per-request cost is not comparable. Adoption rests on the direct evidence above instead: warm tick wakes, the proof, and the misses.
- `epic-ticket`: 1h costs 4 % more than 5m at API weights (was 11 %). Plan break-even rose to 1h write ≤ 1.43× a 5m write (1 + ratio 0.43). #45756 has no staff answer (last update 2026-06-18). Status quo stands, provisional: no `epic-ticket` wait passed 60 min, so the lane never ran a tick (US 20 needs both levers).
- Subagent lanes: 0 of 5 reach break-even. Global `subagentPromptCacheTtl` stays unset.

Decisions:

1. Keep-alive adopted. Its rule moves to the global `rules/available_tools.md`: the main conversation of every session, and agents told their cache lives 1 h (`epic-ticket`), arm a tick when their own wait on a background job or agent may pass 50 min. Subagents load the global rules; 5m lanes skip the tick (decision 2: useless at 5m). `epic-orchestration` keeps only "one tick per launch", `epic-ticket` only "cache lives 1 h, ticks stay out of the record".
2. `epic-ticket` cleanup stops only its own background tasks: `TaskStop` by task id, `kill` by recorded PID. The caller's tick runs the same `sleep 3000`, so a match on command text kills it.
3. `epic-ticket` keeps `experimental.cacheTtl: 1h` until the next re-check.

## Re-check

- Due 2026-12-14, window 2026-12-07..2026-12-13 (global rule installed): `python3 -I tools/tokscan.py 2026-12-07..2026-12-13`. Transcripts can vanish (`cleanupPeriodDays`, default 30, or an account rebuild): copy each lane's numbers, request count included, into this ADR when you run it.
- Keep-alive holds while main `missed` stays near 0 and `ticks w/c` shows no cold. Missed > 0 → read those sessions: agents skip the rule → move it into a mod (`sleep-guard` on background launches).
- `epic-ticket`: settle the plan ratio by #45756 or an A/B (same large prompt via `claude -p` under `CLAUDE_CODE_PROMPT_CACHE_TTL=5m` vs `1h`, compare 5-hour usage %; spends plan quota, owner approval first). 1h write > 1 + its ratio (1.43× on 2026-12-06) a 5m write → delete its `experimental` block.
- `cold@1h` other > 0 → find the cause (tool set, system prompt change). Live attribution: statusline `prompt_cache.last_miss_cause`.
- Reopen on: Claude Code TTL behavior change (new value, renamed key), price change, or Anthropic publishing how subscription limits weigh 1h vs 5m writes (watch #45756).

## Consequences

- All figures use API weights. Plan-limit weighting of cache tokens is not public (research 2026-11-29: help center says only that cached portions "count less against your limits"; staff follow-up pending in [anthropics/claude-code#45756](https://github.com/anthropics/claude-code/issues/45756)). Community fits (unofficial, single-account): reads ≈ 0, writes ≈ input price.
- Plans already depart from API weights (reads ≈ 0, 5m writes ≈ 1× input), so the API-weighted columns rank lanes but do not settle `epic-ticket`. Counter-hint: Claude Code keeps subagents at 5m inside plan limits, which suggests 1h writes cost more there.
- `tokscan` counts a cold response's whole cache write as re-cached, the new turn's delta included: slight overstatement of 1h savings on 5m lanes.
