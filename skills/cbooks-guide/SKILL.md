---
name: cbooks-guide
description: Create, rewrite, audit or translate a Cecilio Books Guide (cbooks `src/i18n/guides`, en, es, pt). The six-step gate as the owner runs it, her working rules, where first-hand facts live, and the build and preview checks. Use before any Guide work.
---

# cbooks Guide work

The cbooks **ledger** (`cbooks/docs/guides/README.md` and its parts) sets every editorial rule. This skill sets how the work runs with the owner, Debora. Ledger wins on any rule; this file wins on process and on her working preferences. Chat with her in pt-BR; issue records in English.

Learned on #1854 (Desktop → Online migration Guide, 2026-11-30 to 2026-12-02), after two rejected rewrites of the same Guide (PR #1749). Both failed the same way: sources skimmed, inferences written as facts, approvals pushed.

## Her working rules

Each rule is hers, dated on the Guide issue where she set it. Apply all of them on every turn.

1. **Read in full, then speak.** Read every input end to end before any proposal: ledger parts, brand, voice, copy-lexicon, the voice model, the whole issue thread, the epic, the audit, the source log, sibling issues with newer decisions. Context recon runs in your own context, no subagent ("nao use subagents nesse reconhecimento de contexto"). Web research of 3+ pages still goes to `web-research` agents, validator-checked.
2. **Source or silence.** Every sentence about the reader, a tool or a number carries a source: a source-log line, a Reddit pain, measured data, or a recorded first-hand fact. An inference about what readers see or feel is a fabrication ("não invente inferências como essa novamente").
3. **No cut without her.** Any fact or claim you would drop: bring the evidence and the reason, offer options with your pick, and she decides ("nao corte nada sem minha autorização. fundamente e justifique e eu tomo uma decisao").
4. **Experience directs depth.** Her e-mails with clients point to where a reader needs a deeper explanation. They enter the text where data or research back them, as practical facts, never as a story (BR1, R11).
5. **qbcli records are proven facts.** What Claude Code recorded in the qbcli repo (Box runs, Sandbox and real-company probes) is her first-hand experience.
6. **Full rewrite, not revision.** Build the outline from the reader, the ledger and the latest decisions, never from the old text. Keep the Guide complete: an item of the old Guide stays, at least as a short sourced mention, unless she drops it ("cite rapidamente para manter o guia completo").
7. **Headings from data.** H2 = a measured keyword, word for word; no two H2 alike; one intent per Guide (B5). H3 = a logged Reddit pain or a real client experience; a child keyword of an H2 becomes an H3 inside it.
8. **Calm cadence.** One decision per message, with evidence and your pick. She answers when ready. Never re-ask a settled point ("nao pergunte novamente"). Quality over speed ("não se apresse. pense.").
9. **Her voice.** Singular "I" for what she checked, measured or recommends. Vary the lead-ins ("in my experience", "in some migrations I've done", "when I ran the tool"); the precision of a test (sample file, trial company, dates) lives in its footnote.
10. **Passive own path.** Where it fits, one quiet line that she has a path the reader lacks (her app on Intuit's SDK and API). No sales pressure (BR4).

## Steps

The gate is ledger README "Gate". These steps add what she expects at each one.

1. **Ground.** Read per rule 1. Run ai-memory recall for the topic (`memory_query`, global). Check sibling issues for newer owner rules that supersede older ones (on #1854, #1888 had removed every Service page link to the Guide).
   Done when: you can list each input read in full, and the one fact each changed in your plan.
2. **Step 0 data and plan.** Terms per locale with tool and date, top 10, Reddit pain log (≥ 10 threads), then the plan: H1, Standfirst, H2/H3 with origin, pain map, exclusions. She approves the plan; record her words verbatim on the issue.
   Done when: every H2 traces to a measured term and every pain has a place or a stated exclusion.
3. **Facts record (gate step 3).** Collect first-hand facts from her e-mails, the qbcli records and her answers. One line each: fact, evidence, the section it feeds. She confirms; post it on the issue. A fact she adds later joins as F-next.
   Done when: every first-person sentence you plan traces to a record line.
4. **Source log (gate step 1, again as needed).** Add each new source before its text: URL, page date, read date, verbatim quote, claim. When Intuit pages conflict or a limit changed, read the archive history (rule in [sources.md](sources.md)).
   Done when: every claim you plan has a log line, or is listed as "not found" for her decision.
5. **Text (gate step 4).** Write en first, per the ledger, voice.md and the voice model. Run the checker and the full build ([checks.md](checks.md)). Commit by path on the Guide branch.
   Done when: checker prints `issues 0`, `pnpm build` exits 0, and the preview page loads.
6. **Her read.** Send the preview link and a short list: your calls she should check, the items you kept or dropped with reasons, the open decisions. Apply her review; record each decision verbatim on the issue.
   Done when: every point of her review is applied or answered.
7. **es and pt.** Each written for its own reader from the approved en, not line by line (S6). Same checks.
8. **Independent review (gate step 5)** by a fresh agent on the built pages, then her fact-check and written approval in the PR (gate step 6). Then the aviato Decision per locale (S10).

## Traps met on #1854

- A planning outline that cites an old owner rule can be stale: the newest issue comment wins.
- An audit finding can be wrong: check it against the qbcli records before acting (the "mockup numbers" were real test data; the QuickBooks mark finding was invalid).
- A support chat answer or a video line is not a source: chats repeat old scripts, videos never update. Use the dated help page; for phone numbers, the official contact path.
- A help page holds several products: quote the section for the reader's product (the "Get a Phone Number" option was Accountant Suite only).
- Each sentence serves the reader's task now: a past date that frames nothing ("Desktop 2023 lost support") goes, or turns into what it means for this reader.
- Prices and offers carry their read date; an offer is a dated example, never "the current offer" (#1888).
- A posted record found wrong: edit the comment, mark "Corrected <date>", tell her.
- No client data anywhere: no name, address, amount, bank or vendor, in records or text. Run `rg -i '<client name>'` on each record before posting.

Where facts live: [sources.md](sources.md). Build, preview, checker and repo gotchas: [checks.md](checks.md).
