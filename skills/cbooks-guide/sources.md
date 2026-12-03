# Where Guide facts live

Disclosed reference of [SKILL.md](SKILL.md). Paths are on the operator Mac. Client material stays outside every repo; quote facts, never client data. "Owner and project records" and "Official pages" hold for every Guide; the qbcli and screens sections are for QuickBooks topics.

## Owner and project records

| Material | Path | Use |
|---|---|---|
| Guide issue thread | `gh issue view <n> -R ceciliobooks/cbooks --json comments` → file, then `jq` per comment | Step 0 data, audit, source log, plans, step 3 record, owner decisions. Save to a file first: threads pass 150 KB. |
| Epic and inventory | cbooks #1850 (audit and rewrite epic), #1842 (Guide inventory) | Order, procedure, test windows |
| Voice model | cbooks branch `prototype/migration-copy-zero` @ `9a59b6a3`, `docs/prototypes/1888-migration-page-copy.md` | How the text sounds; Service page decisions in #1888 |
| Owner e-mails with clients | `/Users/Shared/hooli/ceciliobooks/<topic folder>/emails-*.md` (migration: `MIGRATE-POST/`) | First-hand practice; context that directs depth. Notification threads can hold vendor e-mails (Intuit's "Company migrated successfully") |
| ACF dossier | `MIGRATE-POST/ACF — Adaptive Cognitive Formatting.md` | Source of ledger rows A1–A19; §12–§13 |
| ai-memory | `memory_query` global, projects `ceciliobooks`, `realroboto-aviato` | Past sessions, gotchas (Intuit limits drift) |

## QuickBooks topics: qbcli records, proven first-hand facts

Repo `/Users/Shared/hooli/ceciliobooks/qbcli`. Start at `docs/research/index.md` (one line per note).

- Intuit migration tool runs on the Box (Intuit sample file Rock Castle, Enterprise 24.0): `docs/research/2026-10-22-intuit-migration-tool-on-the-box.md`, `2026-10-24-oracle-realm-purge-and-cancel.md`, `2026-10-30-intuit-migration-tool-guide-capture-run.md`. Screens, cleanup, run time, tie-out (253 checks), what did not arrive, Upgrade Summary.
- Simple Start probes on a production trial: `docs/research/2026-10-19-qbo-partenza-simple-start-probes.md`.
- Consolidated knowledge: `skills/quickbooks-epic/migration/` (`intuit-tool.md`, `what-moves.md`, `verify.md`, `scoping.md`, `choose-path.md`, `mapping.md`); Condense effects: `skills/quickbooks-epic/desktop/data-repair.md`.
- Own app path: `qb extract … --cutover <date>` sets a start date the Intuit tool lacks.

## QuickBooks topics: screens

`/Users/Shared/hooli/qbcli-work/guide-shots/` with `index.md` (each screen, run order, what it shows). Files are 3024 × 1890: shrink before viewing, `sips -Z 1100 <in>.png --out /tmp/shots/<in>.png`, then read the copy. A screen can show client names (company list): use the fact, never the name.

## Official pages

- Current page: read it on the work date, record "Updated" and the read date. Vendors rewrite help pages often, and their pages disagree with each other (Intuit, 2026-11-05: targets 4,000,000 → 5,000,000; menu labels renamed).
- Older wording: the Wayback Machine; for Intuit pages also the qbcli page cache `/Users/Shared/hooli/.cache/qbcli/quickbooks-epic/` (header line gives `fetched:` date). History question → `web-research` agent with Wayback CDX over the help URL; cite the archived copy with its date.
- Contact and support: a vendor's contact page can hold one section per product (Intuit's does); quote the reader's product section.
- Developer tools for the own-app mention on QuickBooks topics: Desktop SDK `developer.intuit.com/app/developer/qbdesktop/docs/get-started/before-you-start`; Online API `…/qbo/docs/learn/rest-api-features`.
