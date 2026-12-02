#!/bin/sh
# skill-drift suite: tools/skill-drift.py check|sync against a local upstream
# repo built here. Runs from inside the fixture with RELATIVE paths (native
# Windows python cannot open Git Bash POSIX paths, docs/testing.md).
# Usage: sh test/skill_drift_test.sh   (prints ok/FAIL lines, exits 1 on any FAIL)
set -u
cd "$(dirname "$0")/.." || exit 1
ROOT="$(pwd)"
PY="$(command -v python3 2>/dev/null || command -v python 2>/dev/null)"
FAILS=0
ck() { if [ "$1" -eq 0 ]; then echo "ok  $2"; else echo "FAIL $2"; FAILS=$((FAILS+1)); fi; }
FX="$(mktemp -d)"
G() { git -C "$FX/up" -c user.name=t -c user.email=t@t "$@"; }
# d <verb> [skill]: run the tool in the flint fixture, output -> $FX/d.out, exit code -> $RC.
d() { (cd "$FX/fl" && "$PY" -I "$ROOT/tools/skill-drift.py" --root . "$@") > "$FX/d.out" 2>&1; RC=$?; }

# Upstream: skills/demo/SKILL.md, 3 lines. Flint copy: same + its own edit on line 3.
mkdir -p "$FX/up/skills/demo" "$FX/fl/skills/demo"
git init -q "$FX/up"
printf 'one\ntwo\nthree\n' > "$FX/up/skills/demo/SKILL.md"
G add skills && G commit -q -m base
BASE="$(G rev-parse HEAD)"
printf 'one\ntwo\nthree flint\n' > "$FX/fl/skills/demo/SKILL.md"
printf '# comment\ndemo ../up skills/demo %s sync\nforked ../up skills/demo %s fork\n' "$BASE" "$BASE" > "$FX/fl/vendored-skills.txt"
mkdir -p "$FX/fl/skills/forked" && cp "$FX/up/skills/demo/SKILL.md" "$FX/fl/skills/forked/"

# Upstream moves on: line 1 changes, a new reference file lands.
printf 'ONE\ntwo\nthree\n' > "$FX/up/skills/demo/SKILL.md"
printf 'ref\n' > "$FX/up/skills/demo/ref.md"
G add skills && G commit -q -m 'upstream edit line one'

# 1: check -> exit 1, names the upstream commit and the new file.
d check demo
[ "$RC" -eq 1 ] && grep -q 'behind 1' "$FX/d.out" && grep -q 'upstream edit line one' "$FX/d.out" && grep -q 'new upstream file: ref.md' "$FX/d.out"
ck $? "1 check: behind, commit and new file listed"

# 2: sync -> upstream change and flint edit both kept, new file added, base bumped.
d sync demo
[ "$RC" -eq 0 ] && [ "$(cat "$FX/fl/skills/demo/SKILL.md")" = "$(printf 'ONE\ntwo\nthree flint')" ] && [ -f "$FX/fl/skills/demo/ref.md" ] && grep -q "^demo ../up skills/demo $(G rev-parse --short=12 HEAD) sync" "$FX/fl/vendored-skills.txt"
ck $? "2 sync: 3-way merge keeps flint edit, adds file, bumps base"

# 3: check after sync -> current, exit 0.
d check demo
[ "$RC" -eq 0 ] && grep -q 'current' "$FX/d.out"
ck $? "3 check: current after sync"

# 4: upstream edits flint's edited line -> conflict markers, exit 1.
printf 'ONE\ntwo\nthree upstream\n' > "$FX/up/skills/demo/SKILL.md"
G commit -q -am 'upstream edit line three'
d sync demo
[ "$RC" -eq 1 ] && grep -q 'CONFLICT: SKILL.md' "$FX/d.out" && grep -q '^<<<<<<< flint' "$FX/fl/skills/demo/SKILL.md"
ck $? "4 sync: conflict leaves markers, exit 1"

# 5: fork -> sync refused, file untouched.
d sync forked
[ "$RC" -ne 0 ] && grep -q 'fork' "$FX/d.out" && [ "$(cat "$FX/fl/skills/forked/SKILL.md")" = "$(printf 'one\ntwo\nthree')" ]
ck $? "5 sync: fork refused"

# 6: skill not in the manifest -> error.
d check nosuch
[ "$RC" -eq 2 ] && grep -q 'not in vendored-skills.txt' "$FX/d.out"
ck $? "6 unknown skill refused, exit 2"

# 7: repo-root skill (dir .): merges its own file, never adds other repo files.
printf 'top\n' > "$FX/up/top.md"
G add top.md && G commit -q -m 'root file'
mkdir -p "$FX/fl/skills/rootsk" && printf 'top\n' > "$FX/fl/skills/rootsk/top.md"
printf 'rootsk ../up . %s sync\n' "$(G rev-parse HEAD)" >> "$FX/fl/vendored-skills.txt"
printf 'TOP\n' > "$FX/up/top.md"; printf 'x\n' > "$FX/up/extra.md"
G add top.md extra.md && G commit -q -m 'root edit'
d sync rootsk
[ "$RC" -eq 0 ] && [ "$(cat "$FX/fl/skills/rootsk/top.md")" = TOP ] && [ ! -e "$FX/fl/skills/rootsk/extra.md" ] && [ ! -e "$FX/fl/skills/rootsk/skills" ]
ck $? "7 sync root skill: own file merged, repo files not added"

# 8: upstream dir moved away -> error exit 2, copy and manifest untouched.
G mv skills/demo skills/moved && G commit -q -m 'move demo'
cp "$FX/fl/vendored-skills.txt" "$FX/m.before"
d sync demo
[ "$RC" -eq 2 ] && grep -q 'moved upstream' "$FX/d.out" && cmp -s "$FX/m.before" "$FX/fl/vendored-skills.txt"
ck $? "8 moved upstream dir: exit 2, manifest untouched"

[ "$FAILS" -eq 0 ] || cat "$FX/d.out"
rm -rf "$FX"
[ "$FAILS" -eq 0 ]
