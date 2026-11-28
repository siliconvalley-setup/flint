#!/bin/sh
# web-research validator suite: one seam, the CLI (skills/web-search/validate.py
# stamp|check). Fixtures built by shell; the validator runs from inside the
# fixture dir with RELATIVE paths (native Windows python cannot open Git Bash
# POSIX paths, docs/testing.md). Cases = flint#151 Testing Decisions, each one
# a failure already seen or a core path.
# Usage: sh test/validate_test.sh   (prints ok/FAIL lines, exits 1 on any FAIL)
#
# Literal `$5` in single quotes is page text, not an expansion.
# shellcheck disable=SC2016
set -u
cd "$(dirname "$0")/.." || exit 1
ROOT="$(pwd)"
PY="$(command -v python3 2>/dev/null || command -v python 2>/dev/null)"
FAILS=0
ck() { if [ "$1" -eq 0 ]; then echo "ok  $2"; else echo "FAIL $2"; FAILS=$((FAILS+1)); fi; }
FX="$(mktemp -d)"
# v <verb> <result>: run the validator, failure list -> $FX/v.out, exit code -> $RC.
v() { (cd "$FX" && "$PY" -I "$ROOT/skills/web-search/validate.py" "$1" "$2") > "$FX/v.out" 2>&1; RC=$?; }
# rule <id>: the failure list names rule <id>.
rule() { grep -q "\"rule\": \"$1\"" "$FX/v.out"; }

# Page file: 3 wrapped lines, curly apostrophe (U+2019) as on the page.
mkdir -p "$FX/wr-1"
printf '# Workers pricing\nWorkers Paid costs $5 per month\nand includes 10 million\nrequests. It\342\200\231s billed per account.\n' > "$FX/wr-1/p-1.md"

# research <file> <quote> <statement evidence ids> <url>
research() {
    printf '{"schema":"web-research/v1","agent_version":"test-1","request":{"mode":"research","question":"Workers Paid price?"},"mode":"research","asked_at":"2026-11-28T12:00:00Z",
"answer":{"statements":[{"text":"Workers Paid costs $5 per month.","evidence":[%s]}],"confidence":"high"},
"sources":[{"id":"s1","url":"%s","final_url":null,"title":"Workers pricing","tier":"T1","page_date":"2026-11-20","rank":1,"via":"firecrawl","file":"wr-1/p-1.md","serp":null}],
"evidence":[{"id":"e1","source":"s1","claim":"price","quote":"%s"}],
"queries":[],"coverage":[],"gaps":[],"warnings":[],
"cost":{"searches":0,"http_429":0,"reads":{"firecrawl":1,"walled":0,"browser":0,"api":0,"curl":0,"failed":0},"elapsed_s":4},"dir":"wr-1"}\n' \
        "$3" "$4" "$2" > "$FX/$1"
}
U=https://developers.cloudflare.com/workers/platform/pricing/

# 1: valid research result -> stamp exit 0, span and sha256 written; check agrees.
research r1.json '$5 per month' '"e1"' "$U"
v stamp r1.json; [ "$RC" -eq 0 ]; ck $? "19.1 research stamp exit 0"
grep -q '"span": \[' "$FX/r1.json" && grep -Eq '"sha256": "[0-9a-f]{64}"' "$FX/r1.json"; ck $? "19.1 span and sha256 written"
v check r1.json; [ "$RC" -eq 0 ]; ck $? "19.1 check exit 0 after stamp"

# 2: valid search serp result (no files, no evidence) -> exit 0.
printf '{"schema":"web-research/v1","agent_version":"test-1","request":{"mode":"search","question":"workers pricing","depth":"serp"},"mode":"search","asked_at":"2026-11-28T12:00:00Z","answer":null,
"sources":[{"id":"s1","url":"%s","final_url":null,"title":"Pricing","tier":null,"page_date":null,"rank":1,"via":null,"file":null,"serp":{"query_ids":["q1"],"engines":["google","duckduckgo"],"snippet":"Workers Paid plan pricing."}}],
"evidence":[],"queries":[{"id":"q1","text":"cloudflare workers pricing","engines":["google","duckduckgo"],"results":8,"warning":null}],
"coverage":[],"gaps":[],"warnings":[],"cost":{"searches":1,"http_429":0,"reads":{"firecrawl":0,"walled":0,"browser":0,"api":0,"curl":0,"failed":0},"elapsed_s":3},"dir":"wr-1"}\n' "$U" > "$FX/r2.json"
v stamp r2.json; [ "$RC" -eq 0 ]; ck $? "19.2 search serp exit 0"

# 3: quote absent from its file (seen: JSON rebuilt with jq) -> exit 1.
research r3.json 'costs $6 per month' '"e1"' "$U"
v stamp r3.json; [ "$RC" -eq 1 ] && rule quote-not-found; ck $? "19.3 quote absent -> exit 1"

# 4: straight apostrophe for the curly one on the page (seen) -> exit 1.
research r4.json "It's billed per account." '"e1"' "$U"
v stamp r4.json; [ "$RC" -eq 1 ] && rule quote-not-found; ck $? "19.4 straight apostrophe -> exit 1"

# 5: quote across wrapped source lines (seen: Federal Register text) -> exit 0.
research r5.json 'and includes 10 million requests.' '"e1"' "$U"
v stamp r5.json; [ "$RC" -eq 0 ]; ck $? "19.5 quote across wrapped lines -> exit 0"

# 6: answer statement with no evidence id (seen: press-only date) -> exit 1.
research r6.json '$5 per month' '' "$U"
v stamp r6.json; [ "$RC" -eq 1 ] && rule statement-evidence; ck $? "19.6 statement without evidence -> exit 1"

# 7: file edited after stamp -> check exit 1.
cp "$FX/r1.json" "$FX/r7.json"
printf 'Edited later.\n' >> "$FX/wr-1/p-1.md"
v check r7.json; [ "$RC" -eq 1 ] && rule file-changed; ck $? "19.7 file edited after stamp -> check exit 1"

# 8: Google search / AI Overview URL as a source, or a tracking parameter -> exit 1.
research r8a.json 'and includes 10 million' '"e1"' 'https://www.google.com/search?q=workers+pricing'
v stamp r8a.json; [ "$RC" -eq 1 ] && rule url-google; ck $? "19.8 Google search URL as source -> exit 1"
research r8b.json 'and includes 10 million' '"e1"' "${U}?utm_source=x"
v stamp r8b.json; [ "$RC" -eq 1 ] && rule url-tracking; ck $? "19.8 tracking parameter -> exit 1"

# Usage error -> exit 2.
v stamp missing.json; [ "$RC" -eq 2 ]; ck $? "19 unreadable input -> exit 2"

rm -rf "$FX"
[ "$FAILS" -eq 0 ] || exit 1
