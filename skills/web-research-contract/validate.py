"""Validator of web-research/v1 results: the only definition of the shape.

Usage: python3 -I validate.py stamp|check <result.json>

- stamp: the agent runs it before it replies. Computes span, matches, sha256
  and bytes; adds an `ambiguous quote` warning per quote with > 1 match;
  writes the result in place; prints the failure list.
- check: the caller runs it on the notification. Recomputes everything from
  the files; also fails on a file changed after stamp, a span that does not
  hold its quote, or a stamped field that is missing. Writes nothing.

Stdout = JSON failure list, `[]` when valid. Exit 0 = valid, 1 = failures,
2 = usage or unreadable input. Stdlib only (no jsonschema on these Macs).
Field table for readers: SKILL.md "web-research/v1". ADR 0005 amendment
2026-11-28 (v1).
"""
import datetime
import hashlib
import json
import os
import re
import sys
import unicodedata
from urllib.parse import parse_qsl, urlsplit

SCHEMA = "web-research/v1"
MODES = ("search", "research")
DEPTHS = ("serp", "read")
TIERS = ("T1", "T2", "T3")
VIA = ("firecrawl", "walled", "browser", "api", "curl")
WARN_FROM = ("bridge", "guard", "validator", "injection")
CONFIDENCE = ("high", "medium", "low")
MAX_SOURCES = 10
MAX_PASSAGES = 3
MAX_QUOTE = 400
RUN_DIR = re.compile(r"wr-[\w-]+$", re.ASCII)

TRACKING = re.compile(r"^(?:utm_.*|fbclid|gclid|srsltid)$", re.I)
GOOGLE = re.compile(r"(?:^|\.)google\.[a-z.]+$")
REDIRECT = (("google.", "/url"), ("duckduckgo.com", "/l/"), ("bing.com", "/ck/"))
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<![\w/.-])(?:\+\d{1,3}[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?![\w/-])")
REDDIT_USER = re.compile(r"(?<![\w/])/?u/[\w-]{3,}")
INJECTION = re.compile(
    r"ignore (?:all |any )?(?:the )?(?:previous|prior|above) instructions|"
    r"disregard (?:all |any )?(?:the )?(?:previous|prior|above)|system prompt|"
    r"you are now |new instructions:|<\|im_start\|>|\bassistant:\s", re.I)
FOLD = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"',
                      "–": "-", "—": "-", "…": "..."})


def norm(text):
    """Split on Unicode whitespace (NBSP included), join with one space."""
    return " ".join(text.split())


class Run:
    def __init__(self, doc, verb):
        self.doc, self.verb, self.failures = doc, verb, []

    def fail(self, at, rule, text):
        self.failures.append({"at": at, "rule": rule, "text": text})

    # --- shape helpers -------------------------------------------------
    def need(self, obj, key, kind, at, null=False):
        """obj[key] has type kind (or None if null). Returns value or None."""
        if not isinstance(obj, dict) or key not in obj:
            self.fail(at + "." + key, "schema", "missing field")
            return None
        val = obj[key]
        if val is None and null:
            return None
        if kind is int and isinstance(val, bool) or not isinstance(val, kind):
            self.fail(at + "." + key, "schema", "wrong type: " + type(val).__name__)
            return None
        return val

    def objs(self, d, key, at="$"):
        """List d[key] of objects; a non-object item fails and reads as {}."""
        items = self.need(d, key, list, at) or []
        out = []
        for i, x in enumerate(items):
            if not isinstance(x, dict):
                self.fail("%s.%s[%d]" % (at, key, i), "schema", "not an object")
                x = {}
            out.append(x)
        return out

    def enum(self, obj, key, values, at, null=False):
        val = self.need(obj, key, str, at, null)
        if val is not None and val not in values:
            self.fail(at + "." + key, "schema", "not one of " + "|".join(values))
            return None
        return val

    def ids(self, items, at):
        seen = {}
        for i, item in enumerate(items):
            iid = self.need(item, "id", str, "%s[%d]" % (at, i))
            if iid is None:
                continue
            if iid in seen:
                self.fail("%s[%d].id" % (at, i), "schema", "duplicate id " + iid)
            seen[iid] = item
        return seen

    def date(self, obj, key, at, null):
        val = self.need(obj, key, str, at, null)
        if val is None:
            return
        try:
            datetime.datetime.fromisoformat(val.replace("Z", "+00:00"))
        except ValueError:
            self.fail(at + "." + key, "schema", "not ISO 8601")

    # --- content rules -------------------------------------------------
    def url(self, url, at, exclude):
        try:
            parts = urlsplit(url)
            host = (parts.hostname or "").lower()
        except ValueError:
            self.fail(at, "url", "URL does not parse")
            return
        if parts.scheme not in ("http", "https") or not host:
            self.fail(at, "url", "not an http(s) URL")
            return
        if GOOGLE.search(host) and parts.path.startswith("/search"):
            self.fail(at, "url-google", "Google search or AI Overview URL is never a source")
        for dom, path in REDIRECT:
            if dom in host and parts.path.startswith(path):
                self.fail(at, "url-redirect", "redirect link: resolve it to the target URL")
        for key, _ in parse_qsl(parts.query, keep_blank_values=True):
            if TRACKING.match(key):
                self.fail(at, "url-tracking", "tracking parameter " + key)
        if (host == "reddit.com" or host.endswith(".reddit.com")) and parts.query:
            self.fail(at, "url-tracking", "Reddit URL keeps a query string")
        for dom in exclude:
            dom = dom.lower().lstrip(".")
            if host == dom or host.endswith("." + dom):
                self.fail(at, "excluded-domain", "domain excluded by the request: " + dom)

    def text_rules(self, text, at, source, injected):
        if EMAIL.search(text):
            self.fail(at, "pii", "e-mail address")
        if PHONE.search(text):
            self.fail(at, "pii", "phone number")
        if REDDIT_USER.search(text):
            self.fail(at, "pii", "user name u/<name>")
        if INJECTION.search(text) and source not in injected:
            self.fail(at, "injection", "instruction-like text: add a warnings item "
                      "{from: injection, source: %s}" % source)

    def strings(self, val, at):
        """Control and zero-width (format) characters absent in every string."""
        if isinstance(val, dict):
            for k, x in val.items():
                self.strings(x, at + "." + k)
        elif isinstance(val, list):
            for i, x in enumerate(val):
                self.strings(x, "%s[%d]" % (at, i))
        elif isinstance(val, str):
            for ch in val:
                cat = unicodedata.category(ch)
                if cat == "Cf" or cat == "Cc" and ch not in "\n\t":
                    self.fail(at, "control-char", "character U+%04X" % ord(ch))
                    return

    # --- main ----------------------------------------------------------
    def run(self):
        d = self.doc
        if not isinstance(d, dict):
            self.fail("$", "schema", "result is not a JSON object")
            return
        if d.get("schema") != SCHEMA:
            self.fail("$.schema", "schema", "must be " + SCHEMA)
        self.need(d, "agent_version", str, "$")
        mode = self.enum(d, "mode", MODES, "$")
        self.date(d, "asked_at", "$", False)
        rdir = self.need(d, "dir", str, "$")
        self.strings(d, "$")

        req = self.need(d, "request", dict, "$") or {}
        if req:
            if req.get("mode") != mode:
                self.fail("$.request.mode", "schema", "must equal $.mode")
            self.need(req, "question", str, "$.request")
        depth = req.get("depth", "read") if mode == "search" else None
        if mode == "search" and depth not in DEPTHS:
            self.fail("$.request.depth", "schema", "not one of serp|read")
        serp = depth == "serp"
        max_sources = req.get("max_sources", MAX_SOURCES)
        if not isinstance(max_sources, int) or isinstance(max_sources, bool):
            self.fail("$.request.max_sources", "schema", "not an integer")
            max_sources = MAX_SOURCES
        exclude = req.get("exclude_domains") or []
        if not isinstance(exclude, list) or not all(isinstance(x, str) for x in exclude):
            self.fail("$.request.exclude_domains", "schema", "not a list of strings")
            exclude = []

        sources = self.objs(d, "sources")
        evidence = self.objs(d, "evidence")
        queries = self.objs(d, "queries")
        warnings = d.get("warnings")
        if not isinstance(warnings, list):
            self.need(d, "warnings", list, "$")
            warnings = []
        self.need(d, "gaps", list, "$")
        for i, c in enumerate(self.objs(d, "coverage")):
            for key in ("target", "action", "result"):
                self.need(c, key, str, "$.coverage[%d]" % i)
        for i, g in enumerate(d.get("gaps") or []):
            if not isinstance(g, str):
                self.fail("$.gaps[%d]" % i, "schema", "not a string")

        src = self.ids(sources, "$.sources")
        evi = self.ids(evidence, "$.evidence")
        qry = self.ids(queries, "$.queries")
        for i, q in enumerate(queries):
            at = "$.queries[%d]" % i
            self.need(q, "text", str, at)
            self.need(q, "engines", list, at)
            self.need(q, "results", int, at)
            self.need(q, "warning", str, at, null=True)

        injected = set()
        for i, w in enumerate(self.objs(d, "warnings")):
            at = "$.warnings[%d]" % i
            frm = self.enum(w, "from", WARN_FROM, at)
            self.need(w, "text", str, at)
            sid = w.get("source")
            if sid is not None and not (isinstance(sid, str) and sid in src):
                self.fail(at + ".source", "ref", "unknown source id")
            if frm == "injection":
                injected.add(sid)

        cost = self.need(d, "cost", dict, "$")
        if cost is not None:
            for key in ("searches", "http_429"):
                self.need(cost, key, int, "$.cost")
            reads = self.need(cost, "reads", dict, "$.cost")
            if reads is not None:
                for key in VIA + ("failed",):
                    self.need(reads, key, int, "$.cost.reads")
            self.need(cost, "elapsed_s", (int, float), "$.cost")

        # answer
        if mode == "research":
            ans = self.need(d, "answer", dict, "$")
            if ans is not None:
                self.enum(ans, "confidence", CONFIDENCE, "$.answer")
                stmts = self.objs(ans, "statements", "$.answer")
                if not stmts:
                    self.fail("$.answer.statements", "statement-evidence", "no statement")
                for i, s in enumerate(stmts):
                    at = "$.answer.statements[%d]" % i
                    self.need(s, "text", str, at)
                    ev = self.need(s, "evidence", list, at)
                    if ev is not None and not ev:
                        self.fail(at + ".evidence", "statement-evidence",
                                  "statement has no evidence id")
                    for e in ev or []:
                        if not (isinstance(e, str) and e in evi):
                            self.fail(at + ".evidence", "ref", "unknown evidence id %r" % e)
        elif d.get("answer") is not None:
            self.fail("$.answer", "schema", "must be null in search mode")

        # sources
        if len(sources) > max_sources:
            self.fail("$.sources", "cap", "%d sources > max_sources %d" % (len(sources), max_sources))
        ranks = []
        texts = {}
        for i, s in enumerate(sources):
            at = "$.sources[%d]" % i
            url = self.need(s, "url", str, at)
            if url:
                self.url(url, at + ".url", exclude)
            final = self.need(s, "final_url", str, at, null=True)
            if final:
                self.url(final, at + ".final_url", exclude)
            self.need(s, "title", str, at)
            if s.get("tier") == "T4":
                self.fail(at + ".tier", "tier", "T4 is dropped, never a source")
            else:
                self.enum(s, "tier", TIERS, at, null=serp)
            self.date(s, "page_date", at, True)
            rank = self.need(s, "rank", int, at)
            if rank is not None:
                ranks.append(rank)
            self.enum(s, "via", VIA, at, null=True)
            sv = self.need(s, "serp", dict, at, null=True)
            if sv is not None:
                for q in self.need(sv, "query_ids", list, at + ".serp") or []:
                    if not (isinstance(q, str) and q in qry):
                        self.fail(at + ".serp.query_ids", "ref", "unknown query id %r" % q)
                self.need(sv, "engines", list, at + ".serp")
                snip = self.need(sv, "snippet", str, at + ".serp", null=True)
                if snip:
                    self.text_rules(snip, at + ".serp.snippet", s.get("id"), injected)
            f = self.need(s, "file", str, at, null=True)
            if serp:
                for key in ("file", "sha256"):
                    if s.get(key) is not None:
                        self.fail(at + "." + key, "schema", "depth serp has no files")
            elif f is not None:
                texts[s.get("id")] = self.file(s, f, rdir, at)
        if sorted(ranks) != list(range(1, len(ranks) + 1)):
            self.fail("$.sources", "schema", "rank must be 1..n, unique")

        # evidence
        if serp and evidence:
            self.fail("$.evidence", "schema", "depth serp has no evidence")
        per = {}
        for i, e in enumerate(evidence):
            at = "$.evidence[%d]" % i
            sid = self.need(e, "source", str, at)
            if sid is not None and sid not in src:
                self.fail(at + ".source", "ref", "unknown source id")
            per[sid] = per.get(sid, 0) + 1
            if per[sid] == MAX_PASSAGES + 1:
                self.fail(at, "cap", "> %d passages for source %s" % (MAX_PASSAGES, sid))
            if mode == "research":
                self.need(e, "claim", str, at)
            elif e.get("claim") is not None:
                self.fail(at + ".claim", "schema", "claim only in research mode")
            quote = self.need(e, "quote", str, at)
            if not quote:
                if quote == "":
                    self.fail(at + ".quote", "quote-format", "empty quote")
                continue
            if len(quote) > MAX_QUOTE:
                self.fail(at + ".quote", "cap", "quote > %d chars" % MAX_QUOTE)
            if norm(quote) != quote:
                self.fail(at + ".quote", "quote-format",
                          "quote must be whitespace-normalized (single spaces, no edge space)")
            self.text_rules(quote, at + ".quote", sid, injected)
            if sid in src and sid not in texts:
                self.fail(at + ".source", "file", "evidence source has no file")
            text = texts.get(sid)
            if text is None:
                continue
            self.stamp_quote(e, quote, text, at, sid, warnings)
        self.failures.sort(key=lambda f: f["at"])

    def file(self, s, f, rdir, at):
        """Text of a source file (normalized) or None; stamps or checks hash."""
        if rdir is None:
            return None
        try:
            root = os.path.realpath(rdir)
            real = os.path.realpath(f)
            inside = os.path.commonpath([root, real]) == root
        except ValueError:
            root, inside = "", False
        # Run dirs are `mktemp -d /tmp/wr-XXXX`: a dir of another name would
        # make the validator (the agent's one allowed interpreter) a probe
        # on any file.
        if not RUN_DIR.match(os.path.basename(root)):
            self.fail("$.dir", "file", "dir is not a run dir wr-*")
            return None
        if not inside:
            self.fail(at + ".file", "file", "file is outside dir")
            return None
        try:
            with open(f, "rb") as fh:
                raw = fh.read()
        except OSError as err:
            self.fail(at + ".file", "file", "unreadable: " + err.strerror)
            return None
        if not raw:
            self.fail(at + ".file", "file", "empty file")
            return None
        sha, size = hashlib.sha256(raw).hexdigest(), len(raw)
        if self.verb == "stamp":
            s["sha256"], s["bytes"] = sha, size
        else:
            if s.get("sha256") is None or s.get("bytes") is None:
                self.fail(at, "stamp-missing", "sha256 or bytes missing: run stamp")
            elif s["sha256"] != sha or s["bytes"] != size:
                self.fail(at + ".sha256", "file-changed", "file changed after stamp")
        return norm(raw.decode("utf-8", "replace"))

    def stamp_quote(self, e, quote, text, at, sid, warnings):
        n = text.count(quote)
        if n == 0:
            hint = ""
            if quote.translate(FOLD) in text.translate(FOLD):
                hint = ": differs from the file only in typography (quotes, dashes)"
            self.fail(at + ".quote", "quote-not-found", "quote not in file" + hint +
                      "; copy it from rg/sed output of the file")
            return
        first = text.find(quote)
        span = e.get("span")
        held = (isinstance(span, list) and len(span) == 2 and
                all(isinstance(x, int) and not isinstance(x, bool) for x in span) and
                text[span[0]:span[1]] == quote)
        if self.verb == "stamp":
            if not held:
                e["span"] = [first, first + len(quote)]
            e["matches"] = n
        elif span is None or e.get("matches") is None:
            self.fail(at, "stamp-missing", "span or matches missing: run stamp")
        elif not held:
            self.fail(at + ".span", "span", "stamped span does not hold the quote")
        elif e["matches"] != n:
            self.fail(at + ".matches", "span", "matches %s, file has %d" % (e["matches"], n))
        if n > 1:
            text_w = "ambiguous quote: %s matches %d places" % (e.get("id"), n)
            have = any(isinstance(w, dict) and w.get("from") == "validator" and
                       w.get("text") == text_w for w in warnings)
            if self.verb == "stamp" and not have:
                warnings.append({"from": "validator", "text": text_w, "source": sid})
            elif not have:
                self.fail(at, "span", "ambiguous quote without its validator warning")


def main(argv):
    if len(argv) != 3 or argv[1] not in ("stamp", "check"):
        sys.stderr.write("usage: validate.py stamp|check <result.json>\n")
        return 2
    verb, path = argv[1], argv[2]
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as err:
        sys.stderr.write("validate.py: cannot read %s: %s\n" % (path, err))
        return 2
    run = Run(doc, verb)
    try:
        run.run()
    except Exception as err:  # a crash must never read as a failure list
        sys.stderr.write("validate.py: internal error: %r\n" % err)
        return 2
    if verb == "stamp":
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp, path)
    print(json.dumps(run.failures, indent=1))
    return 1 if run.failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
