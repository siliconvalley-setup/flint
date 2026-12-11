#!/bin/sh
# guard.sh — PreToolUse Bash hook of agent web-research (agents/web-research.md
# frontmatter; in agy, run_command with FLINT_TARGET=antigravity, #271).
# Rules: guard.py. Courtesy gate, not a security boundary.
#
# Invariants (docs/guides/hook-engineering.md):
# - Exit 0 every path; verdict = PreToolUse JSON on stdout. A deny blocks the
#   call in every permission mode, bypassPermissions included.
# - Stdin = hook payload. guard.py acts on the first complete JSON parse,
#   64 KB cap, never waits for EOF.
# - python absent, guard.py missing, or payload not parsed → deny with a loud
#   marker. Fail closed: an unchecked command is the risk this guard exists for.
set -u
trap '' PIPE

deny() {
    why="WEB-RESEARCH GUARD ERROR: $1. Command not checked; report this to the user."
    if [ "${FLINT_TARGET:-}" = antigravity ]; then   # agy's verdict shape (#271)
        printf '{"decision":"deny","reason":"%s"}\n' "$why" 2>/dev/null || :
    else
        printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"%s"}}\n' "$why" 2>/dev/null || :
    fi
    exit 0
}

PYBIN="$(command -v python3 2>/dev/null || command -v python 2>/dev/null)"
[ -n "$PYBIN" ] || deny 'python3/python not on PATH (hooks run under non-interactive /bin/sh)'

GUARD="$(dirname "$0" 2>/dev/null)/guard.py"
[ -s "$GUARD" ] || deny 'guard.py not found next to guard.sh'

"$PYBIN" -I "$GUARD" 2>/dev/null || deny 'hook payload not parsed'
exit 0
