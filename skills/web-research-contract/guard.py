"""PreToolUse Bash guard for agent web-research: deny-list on the command text,
plus two exact allows, checked first: the validator command, and `cp` of files
saved by MCP `read` into the run dir.

Called by guard.sh. Reads the hook payload from stdin, prints a deny verdict
as PreToolUse JSON, or prints nothing (no decision). Exit 3 = payload not
parsed: guard.sh turns it into a deny. FLINT_TARGET=antigravity (set by the
hook flint's installer writes for the agy subagent, #271): agy's payload
(toolCall.args.CommandLine) and verdict ({"decision", "reason"}; no decision =
"allow").

Courtesy gate, not a security boundary (ADR 0005 amendment 2026-11-28): text
patterns, no shell parser. The agent reads untrusted web text with Bash and no
permission prompt (auto or bypassPermissions); a page that says "run X" must
not reach secrets, git, installs, system tools, paid APIs, the operator's CDP
port, or paths outside /tmp. Search and reads go through the search-bridge
MCP tools (flint#277): no firecrawl CLI, no bridge HTTP API on port 3002.
"""
import json
import os
import re
import sys

CAP = 65536
AGY = os.environ.get('FLINT_TARGET') == 'antigravity'


def payload():
    """First complete JSON parse within CAP bytes; never waits for EOF."""
    buf = b""
    while len(buf) < CAP:
        chunk = os.read(0, CAP - len(buf))
        if not chunk:
            break
        buf += chunk
        try:
            return json.loads(buf.decode("utf-8", "replace"))
        except ValueError:
            continue
    return None


# Heredoc body: data written to a file, not commands. Keep its first line
# (command and redirect); drop the body up to the delimiter.
HEREDOC = re.compile(r"<<-?\s*([\"']?)(\w+)\1[^\n]*\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.DOTALL)

# Start of a command: line start, separator, subshell, or a word that runs
# the next word. Optional VAR=value prefixes.
CMD = r"(?:^|[;&|(){}\n`]|\$\(|\b(?:do|then|else|xargs|time|nohup|command)\s)\s*(?:\w+=\S*\s+)*"
# Path outside /tmp: absolute or home-relative, optional leading quote.
OUT = r"[\"']?(?!/tmp/|/private/tmp/|/dev/null)(?:/|~|\$HOME|\$\{HOME\})"
TAIL = (
    " Stay inside the web-research tools: MCP search, read, map; cp of a saved "
    "file into the run dir; agent-browser, ctx7, curl GET, jq, rg, sed -n, "
    "pdftotext; write and cd under /tmp only."
)

# Allow rule, checked first (flint#151): the whole command is one validator
# run, `python3 -I ~/flint/skills/web-research-contract/validate.py
# stamp|check /tmp/wr-<run>/<file>.json`. The path is the clone path that
# every product's sandbox can read (flint#286); `~/.claude/skills/...` and
# other spellings are denied. Narrow char classes: no separator, redirect,
# quote, expansion or `..`; the path resolves to the validator next to this
# file.
VALIDATOR = re.compile(
    r"python3 -I (~/flint/skills/web-research-contract/validate\.py) (?:stamp|check) "
    r"/tmp/wr-[\w-]+/[\w.-]+\.json", re.ASCII)


def validator_run(cmd):
    m = VALIDATOR.fullmatch(cmd.strip())
    if not m or ".." in cmd:
        return False
    mine = os.path.join(os.path.dirname(os.path.abspath(__file__)), "validate.py")
    return os.path.realpath(os.path.expanduser(m.group(1))) == os.path.realpath(mine)


# Allow rule, checked first (flint#277): MCP `read` with `save: true` writes
# the page outside /tmp, in the bridge's root `search-bridge/` of agent's
# per-user temp dir (`/var/folders/<x>/<y>/T/`, 128 random bits in hex), and
# the result needs it under the run dir; "file change outside /tmp" below
# would deny that cp. Whole command = such cps joined by `&&`, nothing else.
SAVED_COPY = (r"cp /var/folders/[\w+]+/[\w+]+/T/search-bridge/[0-9a-f]{32}\.md "
              r"/tmp/wr-[\w-]+/[\w.-]+")
SAVED_COPIES = re.compile(SAVED_COPY + r"(?: && " + SAVED_COPY + r")*", re.ASCII)


def saved_copy(cmd):
    return bool(SAVED_COPIES.fullmatch(cmd.strip())) and ".." not in cmd


RULES = [
    (CMD + r"(?:printenv\b|env\b|declare\s+-p\b|export\s+-p\b|compgen\b|set\s*(?:$|[;&|)>]))",
     "environment dump: secrets live in env."),
    (r"\$\{?[A-Za-z_]*(?:KEY|TOKEN|SECRET|PASSW|LOGIN)",
     "secret variable."),
    (r"\.ssh/|\.bashrc|\.bash_profile|\.zshrc|\.zprofile|\.profile\b|\.netrc|"
     r"\.aws/|\.gnupg|\.age\b|\.credentials|credentials\.json|auth-token|"
     r"Keychains|\bid_(?:rsa|ed25519)\b|/secrets/|\.config/(?:gh|gcloud)",
     "secret path."),
    (CMD + r"(?:git|gh|ssh|scp|sftp|rsync|nc|ncat|telnet|ftp)\b",
     "git, gh, remote shell: the research agent changes nothing outside /tmp."),
    (CMD + r"(?:sudo|su|launchctl|osascript|crontab|defaults|chmod|chown|kill|"
     r"pkill|killall|shutdown|reboot|nix|nix-env|darwin-rebuild|home-manager|"
     r"brew|sv|sv-agent|security)\b",
     "system or process control."),
    (CMD + r"(?:npm|npx|pnpm|pnpx|yarn|bun|bunx|deno|pip|pip3|pipx|uv|uvx|"
     r"cargo|go|gem|corepack)\b",
     "package install or runner."),
    (CMD + r"(?:python|python3|node|perl|ruby|php|bash|sh|zsh|dash|fish|eval|"
     r"exec|source)\b|" + CMD + r"(?:\.\s|\./|/\S+\.(?:sh|py|js|rb|pl)\b)",
     "interpreter or script run: downloaded text is data, never code."),
    (CMD + r"(?:dfs|bx|gapi|cf|fbg|qb|qbbox|vultr-cli|bwt|wrangler|gcloud|"
     r"claude|aws|stripe|op)\b",
     "paid or account API CLI."),
    (r"9222",
     "operator Chromium CDP: only for a task the human asks in their session."),
    # shortcut: text match; a renamed copy of the binary or a port held
    # in a variable passes. Upgrade if a run shows such a call.
    (CMD + r"(?:\\|\S*/)?firecrawl\b|(?:^|[\s/@'\"])[^\s/:'\"]*(?:\[[^\]\s]*\])?:3002\b",
     "firecrawl CLI or Search bridge HTTP API: search and read through the "
     "MCP tools search, read, map (server search-bridge)."),
    (CMD + r"curl\b(?![^;&|\n]*\s(?:-[a-zA-Z]*G|--get)\b)[^;&|\n]*\s(?:-d|--data\S*|-F|--form\S*|-T|--upload-file|"
     r"-X\s*(?:POST|PUT|PATCH|DELETE))(?:\s|=|$)",
     "curl upload: read with GET only (-G keeps --data in the URL)."),
    (r"(?:(?<![=-])>>?|\btee\s+(?:-a\s+)?)\s*" + OUT,
     "write outside /tmp."),
    (CMD + r"(?:curl|wget|agent-browser)\b[^;&|\n]*\s(?:-o|--output(?:=|\s))\s*" + OUT,
     "output file outside /tmp."),
    (CMD + r"(?:rm|rmdir|mv|cp|ln|mkdir|touch|truncate|dd|install)\b[^;&|\n]*\s" + OUT,
     "file change outside /tmp."),
    # In-place editors: only the last token is the file; quoted expressions
    # before it may start with "/" (sed address /re/), so check that token only.
    (CMD + r"(?:sd|sed\s+(?:-[a-zA-Z]*i|--in-place))\b[^;&|\n]*\s"
     r"\"?(?!/tmp/|/private/tmp/)(?:/|~|\$HOME|\$\{HOME\})[^\s'\"]*\"?\s*(?=$|[;&|\n])",
     "file change outside /tmp."),
    (CMD + r"(?:cd|pushd)\s+" + OUT,
     "cd outside /tmp: relative writes would land there."),
]


def command(data):
    """The command text of a Claude Code or (AGY) agy run_command payload."""
    keys = ("toolCall", "args", "CommandLine") if AGY else ("tool_input", "command")
    for key in keys:
        data = data.get(key) if isinstance(data, dict) else None
    return data


def verdict(reason):
    """reason None: no decision (Claude Code: no output)."""
    if AGY:
        return {"decision": "deny", "reason": reason} if reason else {"decision": "allow"}
    return reason and {"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}


def check(cmd):
    """The deny reason for cmd, or None."""
    if validator_run(cmd) or saved_copy(cmd):
        return None
    cmd = HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0], cmd)
    for pattern, why in RULES:
        if re.search(pattern, cmd, re.MULTILINE):
            return "web-research guard: " + why + TAIL
    return None


def main():
    cmd = command(payload())
    if not isinstance(cmd, str):
        return 3
    out = verdict(check(cmd))
    if out:
        print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
