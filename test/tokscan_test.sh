#!/bin/sh
# tokscan suite: one seam, the CLI. Fixture config dir built by shell (native
# Windows python cannot open Git Bash POSIX paths); tokscan runs from inside
# the fixture with a RELATIVE CLAUDE_CONFIG_DIR, so no path conversion applies.
# Usage: sh test/tokscan_test.sh   (prints ok/FAIL lines, exits 1 on any FAIL)
set -u
cd "$(dirname "$0")/.." || exit 1
ROOT="$(pwd)"
PY="$(command -v python3 2>/dev/null || command -v python 2>/dev/null)"
FAILS=0
ck() { if [ "$1" -eq 0 ]; then echo "ok  $2"; else echo "FAIL $2"; FAILS=$((FAILS+1)); fi; }
FX="$(mktemp -d)"
P="$FX/cfg/projects/-w-flint"
mkdir -p "$P/s1/subagents"
L() { printf '%s\n' "$2" >> "$1"; }

# Main thread s1. TZ=BRT3 (UTC-3): 2026-11-07T02:30Z is local 2026-11-06,
# 2026-11-06T02:00Z is local 2026-11-05.
M="$P/s1.jsonl"
L "$M" '{"type":"user","timestamp":"2026-11-06T12:00:00Z","cwd":"/w/flint","message":{"role":"user","content":"fix the bug please"}}'
L "$M" '{"type":"assistant","timestamp":"2026-11-06T12:00:01Z","cwd":"/w/flint","message":{"id":"m1","model":"claude-opus-5-5","content":[{"type":"tool_use","id":"t1","name":"Bash","input":{"command":"cd x && sed -n 1,9p f.md"}}],"usage":{"input_tokens":100,"cache_creation_input_tokens":1000,"cache_creation":{"ephemeral_5m_input_tokens":0,"ephemeral_1h_input_tokens":1000},"cache_read_input_tokens":0,"output_tokens":10}}}'
L "$M" '{"type":"assistant","timestamp":"2026-11-06T12:00:02Z","cwd":"/w/flint","message":{"id":"m1","model":"claude-opus-5-5","content":[{"type":"tool_use","id":"t2","name":"Read","input":{"file_path":"/w/flint/x/f.md"}}],"usage":{"input_tokens":100,"cache_creation_input_tokens":1000,"cache_creation":{"ephemeral_5m_input_tokens":0,"ephemeral_1h_input_tokens":1000},"cache_read_input_tokens":0,"output_tokens":10}}}'
L "$M" '{"type":"user","timestamp":"2026-11-06T12:00:03Z","cwd":"/w/flint","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t1","content":"0123456789012345678901234567890123456789"},{"type":"tool_result","tool_use_id":"t2","content":[{"type":"text","text":"ab"}]}]}}'
L "$M" '{"type":"assistant","timestamp":"2026-11-06T12:01:00Z","cwd":"/w/flint","message":{"id":"m2","model":"claude-opus-5-5","content":[{"type":"tool_use","id":"t3","name":"Bash","input":{"command":"timeout 30 gh pr list"}},{"type":"tool_use","id":"t4","name":"Bash","input":{"command":"cat x/f.md"}},{"type":"tool_use","id":"t5","name":"Read","input":{"file_path":"/w/flint/shot.png"}},{"type":"tool_use","id":"t6","name":"Bash","input":{"command":"A=1 rg foo ."}},{"type":"tool_use","id":"t7","name":"Bash","input":{"command":"cat > o.txt <<'"'"'EOF'"'"'\nsed -n 1p x/f.md\nEOF"}},{"type":"tool_use","id":"t8","name":"Bash","input":{"command":"B(){ agent-browser --cdp 9 \"$@\"; }; B snapshot"}},{"type":"tool_use","id":"t9","name":"Bash","input":{"command":"echo \"a && cat x/f.md"}}],"usage":{"input_tokens":10,"cache_creation_input_tokens":200,"cache_read_input_tokens":2000,"output_tokens":20}}}'
L "$M" '{"type":"user","timestamp":"2026-11-06T12:01:05Z","cwd":"/w/flint","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t3","content":"ok"},{"type":"tool_result","tool_use_id":"t4","content":"0123456789"},{"type":"tool_result","tool_use_id":"t5","content":[{"type":"image","source":{"type":"base64","data":"AAAA"}}]},{"type":"tool_result","tool_use_id":"t6","content":"x"}]}}'
L "$M" '{"type":"system","subtype":"compact_boundary","timestamp":"2026-11-06T12:02:00Z","cwd":"/w/flint"}'
L "$M" '{"type":"assistant","timestamp":"2026-11-07T02:30:00Z","cwd":"/w/flint","message":{"id":"m3","model":"claude-opus-5-5","content":[{"type":"text","text":"done"}],"usage":{"input_tokens":1,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":1}}}'
L "$M" '{"type":"assistant","timestamp":"2026-11-06T02:00:00Z","cwd":"/w/flint","message":{"id":"m4","model":"claude-opus-5-5","content":[{"type":"text","text":"old"}],"usage":{"input_tokens":1000,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":0}}}'
# Subagent of s1.
S="$P/s1/subagents/agent-a1.jsonl"
printf '%s\n' '{"agentType":"code-review","description":"Fresh review"}' > "$P/s1/subagents/agent-a1.meta.json"
L "$S" '{"type":"user","timestamp":"2026-11-06T13:00:00Z","cwd":"/w/flint","isSidechain":true,"message":{"role":"user","content":"Axis: Standards"}}'
L "$S" '{"type":"assistant","timestamp":"2026-11-06T13:00:01Z","cwd":"/w/flint","isSidechain":true,"message":{"id":"m5","model":"claude-sonnet-5-5","content":[{"type":"text","text":"ok"}],"usage":{"input_tokens":0,"cache_creation_input_tokens":0,"cache_read_input_tokens":1000,"output_tokens":100}}}'

# Weighted units (x base input), by hand from the pricing page ratios:
#   m1 opus  100 + 1000*2 (1h write) + 10*5          = 2150
#   m2 opus  10 + 200*1.25 (no split) + 2000*0.05 + 20*5 = 460
#   m3 opus  1 + 1*5                                 = 6
#   m5 sonnet 1000*0.05 + 100*5                      = 550   -> 2026-11-06 total 3166
#   m4 opus  1000 (local 2026-11-05)                 = 1000
TZ=BRT3 "$PY" -I -c 'import sys,time; sys.exit(time.timezone != 10800)'
ck $? "17 python honors TZ=BRT3 (UTC-3; the date cases depend on it)"
run() { (cd "$FX" && TZ=BRT3 CLAUDE_CONFIG_DIR=cfg "$PY" -I "$ROOT/tools/tokscan.py" "$@"); }
run 2026-11-06 --json > "$FX/r.json"; ck $? "17a json run exits 0"
j() { "$PY" -c "import json,os,sys; d=json.load(sys.stdin); sys.exit(0 if ($1) else 1)" < "$FX/r.json" 2>&1; }

j 'd["totals"]["requests"] == 4 and d["totals"]["input"] == 111 and d["totals"]["output"] == 131'
ck $? "17b one request per message id"

j 'd["totals"]["weighted"] == 3166 and d["models"]["claude-sonnet-5-5"]["weighted"] == 550'
ck $? "17c weighted: 1 h write 2x, unsplit write 1.25x, 5.5 read 0.05x"

j 'abs(d["totals"]["usd"] - 0.011564) < 1e-9'
ck $? "17d USD from base price per model"

run 2026-11-05 --json > "$FX/r.json"
j 'd["totals"]["requests"] == 1 and d["totals"]["weighted"] == 1000'
ck $? "17e local-date filter across midnight UTC"

run 2026-11-06 --json > "$FX/r.json"
j '[(s["requests"], s["main_requests"], s["sub_requests"], s["compactions"], s["max_context"], s["weighted"], s["prompt"], s["project"], s["sub_weighted"]) for s in d["sessions"]] == [(4, 3, 1, 1, 2210, 3166, "fix the bug please", "flint", 550)]'
ck $? "17f session row: main vs subagent split, compactions, max context"

j '[(a["type"], a["model"], a["requests"], a["weighted"]) for a in d["subagents"]] == [("code-review", "claude-sonnet-5-5", 1, 550)]'
ck $? "17g subagent row from meta.json"

j 'sorted((p, b["calls"], b["chars"]) for p, b in d["bash"].items()) == [("agent-browser", 1, 0), ("cat", 2, 10), ("echo", 1, 0), ("gh", 1, 2), ("rg", 1, 1), ("sed", 1, 40)]'
ck $? "17h Bash program after cd &&, timeout N, A=1, shell function"

j 'd["categories"]["read file"] == {"calls": 5, "chars": 52, "tokens": 13, "images": 1} and d["categories"]["github"]["calls"] == 1 and d["categories"]["search"]["calls"] == 1'
ck $? "17i categories: Read + sed/cat in read file, image counted"

j 'd["rereads"] == [{"session": "-w-flint/s1", "path": os.path.normpath("/w/flint/x/f.md"), "count": 3}]'
ck $? "17j re-read >= 3 per session (Read, sed -n, cat; cd and cwd resolved; heredoc body and unparsable quote ignored)"

j '(d["largest"][0]["chars"], d["largest"][0]["tool"]) == (40, "Bash:sed")'
ck $? "17k largest tool result first"

run --compare 2026-11-05 2026-11-06 --json > "$FX/r.json"
j 'd["a"]["totals"]["weighted"] == 1000 and d["b"]["totals"]["weighted"] == 3166 and d["delta"]["weighted"] == 2166 and d["delta"]["requests"] == 3 and d["delta"]["subagent weighted"] == 550 and d["delta"]["read file calls"] == 5'
ck $? "17l compare deltas (B - A), metric absent in A counts 0"
run --compare 2026-11-06 2026-11-05 --json > "$FX/r.json"
j 'd["delta"]["read file calls"] == -5'
ck $? "17l2 compare: metric absent in B counts 0"
run --compare 2026-11-05 2026-11-06 > "$FX/c.txt"
grep -q '^weighted .* +2,166' "$FX/c.txt"; ck $? "17m compare text shows delta"

# --json parity: every value the JSON holds for the headline rows is printed as text.
run 2026-11-06 > "$FX/r.txt"; ck $? "17n text run exits 0"
run 2026-11-06 --json > "$FX/r.json"
"$PY" -c 'import json,sys; d=json.load(sys.stdin); t=d["totals"]; w, u, h = t["weighted"], t["usd"], t["cache_write_1h"]
print("\n".join([f"{w:,.0f}", f"{u:.4f}", f"{h:,}"]
 + [s["prompt"] for s in d["sessions"]] + [a["type"] for a in d["subagents"]]
 + [r["path"] for r in d["rereads"]] + list(d["bash"]) + list(d["categories"])))' < "$FX/r.json" > "$FX/want.txt"
tr -d '\r' < "$FX/want.txt" > "$FX/want.lf"   # Windows python writes CRLF
MISS=0; while IFS= read -r w; do grep -qF -- "$w" "$FX/r.txt" || { echo "  missing in text: $w"; MISS=1; }; done < "$FX/want.lf"
RC=1; [ -s "$FX/want.txt" ] && [ "$MISS" -eq 0 ] && RC=0; ck "$RC" "17o --json parity with text"

run 2026-11-06 --no-prompts > "$FX/r.txt"
! grep -qF -e 'fix the bug please' -e 'sed -n 1,9p' -e 'Fresh review' "$FX/r.txt"; ck $? "17p --no-prompts hides prompt and input previews"

# Batching: main s2 on local 2026-11-08, one call per request. Runs of read-only
# requests: m21-m23 and m27-m28; write redirect (with heredoc) and sed -i end a run;
# s2's subagent request between m21 and m22 runs on its own.
M2="$P/s2.jsonl"
mkdir -p "$P/s2/subagents"
R() { L "$M2" '{"type":"assistant","timestamp":"2026-11-08T12:00:'"$1"'Z","cwd":"/w/flint","message":{"id":"m'"$1"'","model":"claude-opus-5-5","content":['"$2"'],"usage":{"input_tokens":1,"cache_creation_input_tokens":0,"cache_read_input_tokens":'"$3"',"output_tokens":1}}}'; }
B() { printf '{"type":"tool_use","id":"u%s","name":"Bash","input":{"command":"%s"}}' "$1" "$2"; }
R 21 '{"type":"tool_use","id":"u21","name":"Read","input":{"file_path":"/w/flint/a.md"}}' 0
L "$P/s2/subagents/agent-a2.jsonl" '{"type":"assistant","timestamp":"2026-11-08T12:00:21Z","cwd":"/w/flint","isSidechain":true,"message":{"id":"m40","model":"claude-sonnet-5-5","content":[{"type":"tool_use","id":"u40","name":"Read","input":{"file_path":"/w/flint/z.md"}}],"usage":{"input_tokens":1,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":1}}}'
R 22 "$(B 22 'rg -n foo src | head -5')" 0
R 23 "$(B 23 'cat a.md b.md; echo ----; sed -n 1,9p c.md')" 1000
R 24 "$(B 24 'cat > o.txt <<EOF\nx\nEOF')" 0
R 25 "$(B 25 'sed -i s/a/b/ f.md')" 0
R 26 "$(B 26 'ls > list.txt')" 0
R 27 "$(B 27 'ls 2>/dev/null; head -3 a.md 2>&1')" 0
R 28 '{"type":"tool_use","id":"u28","name":"Read","input":{"file_path":"/w/flint/b.md"}}' 2000
R 29 '{"type":"text","text":"done"}' 0
run 2026-11-08 --json > "$FX/r.json"
j 'd["batching"] == {"tools_per_request": {"0": 1, "1": 9}, "read_runs": 2, "batchable_requests": 3, "batchable_cache_read_weighted": 150}'
ck $? "17q batching: runs of one-call read-only requests per agent; write redirect, sed -i end a run; cache read 0.05x"
run 2026-11-08 > "$FX/r.txt"
grep -q '^runs of one-call read-only requests: 2 runs, 3 batchable requests, cache read 150 weighted' "$FX/r.txt"; ck $? "17r batching line in text"

# Cache lifetime: s3 on local 2026-11-10. Main lane asks 1h, opus; subagent lane
# "claude" asks 5m, sonnet; one local-model response inside the main chain.
M3="$P/s3.jsonl"
mkdir -p "$P/s3/subagents"
C() { L "$1" '{"type":"assistant","timestamp":"2026-11-10T'"$2"'Z","cwd":"/w/flint","promptCacheRequested":"'"$4"'","message":{"id":"'"$3"'","model":"'"$5"'","content":[{"type":"text","text":"x"}],"usage":{"input_tokens":1,"cache_creation_input_tokens":0,"cache_creation":{"ephemeral_5m_input_tokens":'"$6"',"ephemeral_1h_input_tokens":'"$7"'},"cache_read_input_tokens":'"$8"',"output_tokens":1}}}'; }
C "$M3" 12:00:00 m31 1h claude-opus-5-5 0 10000 0         # first: no gap
C "$M3" 12:02:00 m32 1h claude-opus-5-5 500 0 10000       # 2 min; asked 1h, wrote 5m
C "$M3" 12:32:00 m33 1h claude-opus-5-5 0 400 10500       # 30 min, warm: under 5m it re-writes 10500
C "$M3" 13:00:00 m3q 1h Qwen3.8-27B-oQ4e-mtp 0 5000 0     # local model: out of the section
C "$M3" 13:42:00 m34 1h claude-opus-5-5 0 11000 0         # 70 min, cold under any TTL
L "$M3" '{"type":"system","subtype":"compact_boundary","timestamp":"2026-11-10T13:50:00Z","cwd":"/w/flint"}'
C "$M3" 14:00:00 m35 1h claude-opus-5-5 0 11500 0         # 18 min, cold although 1h covered it
printf '%s\n' '{"agentType":"claude","description":"helper"}' > "$P/s3/subagents/agent-a3.meta.json"
C "$P/s3/subagents/agent-a3.jsonl" 12:10:00 m36 5m claude-sonnet-5-5 2000 0 0
C "$P/s3/subagents/agent-a3.jsonl" 12:20:00 m37 5m claude-sonnet-5-5 2100 0 0   # 10 min, cold: 1h would read it
printf '%s\n' '{"agentType":"Explore"}' > "$P/s3/subagents/agent-a4.meta.json"
C "$P/s3/subagents/agent-a4.jsonl" 12:00:00 m38 1h claude-opus-5-5 0 1000 0
C "$P/s3/subagents/agent-a4.jsonl" 12:10:00 m39 1h claude-sonnet-5-5 0 1000 0   # 10 min, cold at 1h: model switch
# Cache weighted by hand (write 5m 1.25, 1h 2.0, read 0.05):
#   main actual 20000 + (625+500) + (800+525) + 22000 + 23000 = 67450
#   main if 5m  33400*1.25 + 500 + 10500*1.25 (m33 goes cold)  = 55375
#   main if 1h  33400*2.0 + 500 + 525                          = 67825
#   main ratio  10500 at stake / 33400 written if 1h = 0.3144; break-even 0.75/1.2 = 0.625
#   claude actual = if 5m 4100*1.25 = 5125; if 1h 2000*2.0 + 2100*0.05 = 4105
#   claude ratio 2100 / 2000 = 1.05
run 2026-11-10 --json > "$FX/r.json"
j 'set(d["cache"]) == {"main", "claude", "Explore"}'
ck $? "17s cache lanes: main + agent type; local model adds none"
j '(lambda c: (c["requests"], c["written"], c["requested"], c["mismatch"], c["gaps"]) == (5, {"5m": 500, "1h": 32900}, {"1h": 5}, 1, {"<=5m": 1, "5-60m": 2, ">60m": 1}))(d["cache"]["main"])'
ck $? "17t main lane: written vs requested TTL, mismatch, gap buckets (local response skipped)"
j '(lambda c: c == {"5-60m": {"warm": 1, "cold": 1, "cold_at_1h": 1, "recached": 11500}, ">60m": {"warm": 0, "cold": 1, "cold_at_1h": 0, "recached": 11000}})(d["cache"]["main"]["resumes"])'
ck $? "17u main lane: warm and cold resumes per bucket, re-cached tokens, cold under 60 min at 1h"
j 'd["cache"]["main"]["cold_at_1h_causes"] == {"compaction": 1, "model": 0, "other": 0} and d["cache"]["Explore"]["cold_at_1h_causes"] == {"compaction": 0, "model": 1, "other": 0}'
ck $? "17u2 cold at 1h attributed: compaction boundary, model switch"
j '(lambda c: all(abs(a - b) < 1e-6 for a, b in [(c["weighted"], 67450), (c["if_5m"], 55375), (c["if_1h"], 67825), (c["at_stake"], 10500), (c["ratio"], 10500 / 33400), (c["break_even"], 0.625)]))(d["cache"]["main"])'
ck $? "17v main lane: what-if cost under 5m and 1h, break-even ratio"
j '(lambda c: (c["written"], c["requested"], c["gaps"], c["resumes"]["5-60m"]) == ({"5m": 4100, "1h": 0}, {"5m": 2}, {"<=5m": 0, "5-60m": 1, ">60m": 0}, {"warm": 0, "cold": 1, "cold_at_1h": 0, "recached": 2100}) and all(abs(a - b) < 1e-6 for a, b in [(c["weighted"], 5125), (c["if_5m"], 5125), (c["if_1h"], 4105), (c["ratio"], 1.05)]))(d["cache"]["claude"])'
ck $? "17w subagent lane at 5m: cold after 10 min, 1h what-if reads it"
run 2026-11-10 > "$FX/r.txt"
# One text row per lane, every JSON field in column order (ERE, fields split by spaces).
"$PY" -c 'import json,sys; c=json.load(sys.stdin)["cache"]
for lane, x in c.items():
  r, g = x["resumes"], x["gaps"]
  print(" +".join(["^" + lane, str(x["requests"]), *(format(x["written"][k], ",") for k in ("5m", "1h")), " ".join(f"{k}:{v}" for k, v in sorted(x["requested"].items())), str(x["mismatch"]),
   *map(str, g.values()), *(str(r["5-60m"][k]) for k in ("warm", "cold", "cold_at_1h")), "/".join(map(str, x["cold_at_1h_causes"].values())), str(r[">60m"]["warm"]), str(r[">60m"]["cold"]),
   str(x["missed"]), "/".join(map(str, x["ticks"].values())),
   format(sum(v["recached"] for v in r.values()), ","), *(format(x[k], ",.0f") for k in ("weighted", "if_5m", "if_1h")), *(format(x[k], ".2f") for k in ("ratio", "break_even"))]) + "$")' < "$FX/r.json" | tr -d '\r' > "$FX/want.lf"
MISS=0; while IFS= read -r w; do grep -qE -- "$w" "$FX/r.txt" || { echo "  missing in text: $w"; MISS=1; }; done < "$FX/want.lf"
grep -q '^main  *5 .* 67,450  *55,375  *67,825  *0.31  *0.62$' "$FX/r.txt" || MISS=1
RC=1; [ "$(wc -l < "$FX/want.lf")" -eq 3 ] && [ "$MISS" -eq 0 ] && RC=0; ck "$RC" "17x cache lifetime text rows = --json, every field"
run --compare 2026-11-08 2026-11-10 --json > "$FX/r.json"
j 'd["delta"]["cache main re-cached"] == 22500 and d["delta"]["cache main cold >60m"] == 1 and d["delta"]["cache claude cold 5-60m"] == 1 and d["b"]["cache"]["main"]["requests"] - d["a"]["cache"]["main"]["requests"] == d["delta"]["cache main requests"] and d["delta"]["cache claude if 1h"] == 4105'
ck $? "17y compare: cache lifetime metrics per lane"

# Keep-alive: main s4 on local 2026-11-12. m41 arms a tick (background bare sleep)
# and an agent; a background notice wakes each later request but m45 (human).
M4="$P/s4.jsonl"
K() { L "$M4" '{"type":"assistant","timestamp":"2026-11-12T'"$1"'Z","cwd":"/w/flint","promptCacheRequested":"1h","message":{"id":"'"$2"'","model":"claude-opus-5-5","content":['"$3"'],"usage":{"input_tokens":1,"cache_creation_input_tokens":0,"cache_creation":{"ephemeral_5m_input_tokens":0,"ephemeral_1h_input_tokens":'"$4"'},"cache_read_input_tokens":'"$5"',"output_tokens":1}}}'; }
N() { L "$M4" '{"type":"user","timestamp":"2026-11-12T'"$1"'Z","cwd":"/w/flint","origin":{"kind":"task-notification"},"message":{"role":"user","content":"<task-notification>\n<task-id>b'"$2"'</task-id>\n<tool-use-id>'"$2"'</tool-use-id>\n<status>completed</status>\n</task-notification>"}}'; }
G() { printf '{"type":"tool_use","id":"%s","name":"Bash","input":{"command":"%s","run_in_background":true}}' "$1" "$2"; }
K 12:00:00 m41 "$(G u41 'sleep 3000'),"'{"type":"tool_use","id":"u42","name":"Agent","input":{"subagent_type":"epic-ticket","description":"ticket 1"}}' 10000 0
N 12:50:00 u41
K 12:50:02 m42 "$(G u43 'sleep 3000')" 200 10000            # tick wake, warm
N 13:30:00 u42
K 13:30:00 m43 "$(G u44 'sleep 5; pnpm build')" 300 10200  # agent notice, 40 min, warm; u44 is no tick
N 14:45:00 u44
K 14:45:00 m44 '{"type":"text","text":"x"}' 11000 0          # job notice after 75 min, cold: keep-alive missed
L "$M4" '{"type":"user","timestamp":"2026-11-12T16:00:00Z","cwd":"/w/flint","message":{"role":"user","content":"go on"}}'
K 16:00:00 m45 '{"type":"text","text":"x"}' 11500 0          # human after 75 min, cold: idle, no miss
N 17:10:00 u43
K 17:10:00 m46 '{"type":"text","text":"x"}' 12000 0          # tick wake after 70 min, cold
# Subagent lane of s4: its notices carry a text prefix; a stopped tick's notice is no tick wake.
mkdir -p "$P/s4/subagents"
A4="$P/s4/subagents/agent-a5.jsonl"
printf '%s\n' '{"agentType":"epic-ticket"}' > "$P/s4/subagents/agent-a5.meta.json"
KS() { L "$A4" '{"type":"assistant","timestamp":"2026-11-12T'"$1"'Z","cwd":"/w/flint","isSidechain":true,"promptCacheRequested":"1h","message":{"id":"'"$2"'","model":"claude-opus-5-5","content":['"$3"'],"usage":{"input_tokens":1,"cache_creation_input_tokens":0,"cache_creation":{"ephemeral_5m_input_tokens":0,"ephemeral_1h_input_tokens":'"$4"'},"cache_read_input_tokens":'"$5"',"output_tokens":1}}}'; }
NS() { L "$A4" '{"type":"user","timestamp":"2026-11-12T'"$1"'Z","cwd":"/w/flint","isSidechain":true,"origin":{"kind":"task-notification"},"message":{"role":"user","content":"[SYSTEM NOTIFICATION - NOT USER INPUT]\n<task-notification>\n<task-id>b'"$2"'</task-id>\n<tool-use-id>'"$2"'</tool-use-id>\n<status>'"$3"'</status>\n</task-notification>"}}'; }
KS 12:00:00 m51 "$(G u51 'sleep 3000')" 5000 0
NS 12:50:00 u51 completed
KS 12:50:01 m52 "$(G u52 'sleep 3000')" 100 5000            # tick wake, warm
NS 13:00:00 u52 failed
KS 13:00:01 m53 '{"type":"text","text":"x"}' 100 5100         # stopped tick: no tick wake
run 2026-11-12 --json > "$FX/r.json"
j 'd["cache"]["main"]["ticks"] == {"warm": 1, "cold": 1} and d["cache"]["epic-ticket"]["ticks"] == {"warm": 1, "cold": 0}'
ck $? "17z1 keep-alive tick wakes per lane, warm and cold; prefixed notice; stopped tick no wake"
j '(lambda c: (c["missed"], c["resumes"][">60m"]["cold"]) == (1, 3))(d["cache"]["main"])'
ck $? "17z2 missed: cold after > 60 min woken by a background notice; human or tick wake is no miss"
run 2026-11-12 > "$FX/r.txt"
grep -qE '^main +6 .* 0 +3 +1 +1/1 +' "$FX/r.txt"; ck $? "17z3 text row: cold>60, missed, tick wakes warm/cold"
run --compare 2026-11-10 2026-11-12 --json > "$FX/r.json"
j '(d["delta"]["cache main missed >60m"], d["delta"]["cache main tick wakes warm"], d["delta"]["cache main tick wakes cold"]) == (1, 1, 1)'
ck $? "17z4 compare: missed and tick wakes per lane"

rm -rf "$FX"
[ "$FAILS" -eq 0 ]
