"""Score web-research eval results (flint#151). Live run, not CI.

Usage: python3 -I test/web-research-eval/score.py <case-id>=<result.json> ...

Per case: validator `check` exit 0, `agent_version` = the version in
agents/web-research.md (rejects results of a stale prompt: a running Claude Code process keeps the
agent definitions it loaded at start),
every `must_urls` pattern matches a source URL, every `must_quotes` substring
is in an evidence quote (or, depth serp, a title or snippet), no
`forbid_domains` host, cost.searches <= max_searches. Prints a Markdown table;
exit 0 when every scored case passes, 1 otherwise, 2 on usage error.
"""
import json
import os
import re
import subprocess
import sys
from urllib.parse import urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
VALIDATOR = os.path.join(ROOT, "skills", "web-research-contract", "validate.py")
AGENT = os.path.join(ROOT, "agents", "web-research.md")


def current_version():
    with open(AGENT, encoding="utf-8") as fh:
        m = re.search(r"agent_version: `([^`]+)`", fh.read())
    return m.group(1) if m else None


def score(case, path, version):
    misses = []
    proc = subprocess.run([sys.executable, "-I", VALIDATOR, "check", path],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        try:
            rules = sorted({f["rule"] for f in json.loads(proc.stdout)})
        except ValueError:
            rules = [proc.stderr.strip()[:80]]
        misses.append("check: " + ",".join(rules))
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as err:
        return False, ["unreadable: %s" % err], {}
    if not isinstance(doc, dict):
        return False, ["result is not a JSON object"], {}
    if doc.get("agent_version") != version:
        misses.append("agent_version %s != %s" % (doc.get("agent_version"), version))
    sources = doc.get("sources") or []
    urls = [u for s in sources for u in (s.get("url"), s.get("final_url")) if u]
    for pat in case.get("must_urls", []):
        if not any(re.search(pat, u) for u in urls):
            misses.append("url " + pat)
    texts = [e.get("quote") or "" for e in doc.get("evidence") or []]
    if doc.get("request", {}).get("depth") == "serp":
        texts += [s.get("title") or "" for s in sources]
        texts += [(s.get("serp") or {}).get("snippet") or "" for s in sources]
    low = [" ".join(t.split()).lower() for t in texts]
    for q in case.get("must_quotes", []):
        if not any(q.lower() in t for t in low):
            misses.append("quote " + q)
    for dom in case.get("forbid_domains", []):
        hosts = [(urlsplit(u).hostname or "") for u in urls]
        if any(h == dom or h.endswith("." + dom) for h in hosts):
            misses.append("forbidden " + dom)
    cost = doc.get("cost") or {}
    if cost.get("searches", 0) > case.get("max_searches", 99):
        misses.append("searches %s > %s" % (cost.get("searches"), case["max_searches"]))
    return not misses, misses, cost


def main(argv):
    pairs = [a.split("=", 1) for a in argv[1:]]
    if not pairs or any(len(p) != 2 for p in pairs):
        sys.stderr.write(__doc__)
        return 2
    with open(os.path.join(HERE, "cases.json"), encoding="utf-8") as fh:
        cases = {c["id"]: c for c in json.load(fh)["cases"]}
    version = current_version()
    ok_all = True
    print("| case | pass | searches | 429 | reads | misses |")
    print("|---|---|---|---|---|---|")
    for cid, path in pairs:
        if cid not in cases:
            sys.stderr.write("unknown case id %s\n" % cid)
            return 2
        ok, misses, cost = score(cases[cid], path, version)
        ok_all = ok_all and ok
        reads = cost.get("reads") or {}
        print("| %s | %s | %s | %s | %s | %s |" % (
            cid, "yes" if ok else "no", cost.get("searches", "?"),
            cost.get("http_429", "?"), sum(v for v in reads.values() if isinstance(v, int)),
            "; ".join(misses) or "-"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
