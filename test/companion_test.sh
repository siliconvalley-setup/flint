#!/bin/sh
# brainstorm companion suite: skills/brainstorming/scripts start-server.sh /
# stop-server.sh seam. Starts a real server in a temp project, fetches with and
# without the session key, stops it. Needs bash, node, curl; test.sh skips the
# suite on Windows and without node or curl (docs/testing.md).
# Usage: sh test/companion_test.sh   (prints ok/FAIL lines, exits 1 on any FAIL)
set -u
cd "$(dirname "$0")/.." || exit 1
S="$(pwd)/skills/brainstorming/scripts"
FAILS=0
ck() { if [ "$1" -eq 0 ]; then echo "ok  $2"; else echo "FAIL $2"; FAILS=$((FAILS+1)); fi; }
P="$(mktemp -d)"
# Stop every session of this run on any exit, failed assertion or signal
# included: no orphan server.
STATE=""
cleanup() {
    [ -n "$STATE" ] && bash "$S/stop-server.sh" "${STATE%/state}" >/dev/null 2>&1
    for d in "$P"/.brainstorm/*/; do
        [ -d "$d/state" ] && bash "$S/stop-server.sh" "${d%/}" >/dev/null 2>&1
    done
    rm -rf "$P"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
C() { curl -s --max-time 5 "$@"; }
J() { node -e 'process.stdout.write(String(JSON.parse(require("fs").readFileSync(0, "utf8"))[process.argv[1]]))' "$1" < "$P/start.json"; }

# 1: start in the project dir; short idle timeout and a 1 s lifecycle check
# bound the server even if every stop below fails.
BRAINSTORM_LIFECYCLE_CHECK_MS=1000 bash "$S/start-server.sh" --project-dir "$P" --idle-timeout-minutes 1 > "$P/start.json" 2>&1
URL="$(J url)"; STATE="$(J state_dir)"; SCREEN="$(J screen_dir)"
case "$STATE" in "$P"/.brainstorm/*/state) R=0 ;; *) R=1; cat "$P/start.json" ;; esac
ck "$R" "21 start: session under <project>/.brainstorm/"
BASE="${URL%%\?*}"
PID="$(cat "$STATE/server.pid" 2>/dev/null)"

# 2: keyed fetch. The ?key= load sets the cookie; the bare URL then serves the page.
C -c "$P/jar" "$URL" > /dev/null
C -b "$P/jar" "$BASE" > "$P/wait.html"
grep -q 'Waiting for the agent' "$P/wait.html"; ck $? "21 waiting page with the key"
printf '<h2>Pick a layout</h2>\n<div class="options"><div class="option" data-choice="a" onclick="toggleSelect(this)">A</div></div>\n' > "$SCREEN/layout.html"
C -b "$P/jar" "$BASE" > "$P/frame.html"
grep -q 'Pick a layout' "$P/frame.html" && grep -q 'toggleSelect' "$P/frame.html"; ck $? "21 fragment served in the frame"
[ -s "$P/wait.html" ] && [ -s "$P/frame.html" ] && ! grep -qi -e primeradiant -e superpowers "$P/wait.html" "$P/frame.html"; ck $? "21 no primeradiant, no superpowers branding"

# 3: no key, wrong key -> 403.
C -o /dev/null -w '%{http_code}' "$BASE" | grep -qx 403; ck $? "21 request without the key refused"
C -o /dev/null -w '%{http_code}' "$BASE?key=0000" | grep -qx 403; ck $? "21 request with a wrong key refused"

# 4: stop ends the process.
bash "$S/stop-server.sh" "${STATE%/state}" | grep -q '"stopped"' && [ -n "$PID" ] && ! kill -0 "$PID" 2>/dev/null
ck $? "21 stop ends the server process"

[ "$FAILS" -eq 0 ]
