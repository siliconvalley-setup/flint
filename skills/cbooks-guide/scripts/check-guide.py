"""Check a cbooks Guide .mdx for the countable ledger limits.

Usage: python3 -I check-guide.py <file.mdx>
Reports: sentences over 25 words (V3), paragraphs over 50 words (V4, A4),
BR9/BR10 words, unused or undefined footnotes, title over 60 and
description over 160 characters (S1, S2). Exit 0 with "issues 0", else 1.
"""
import re
import sys

SENTENCE_MAX = 25
PARAGRAPH_MAX = 50
BANNED = re.compile(
    r"\b(easy|easily|simply|just|guarantee\w*|risk-free|100% accurate)\b"
    r"|\bsimple\b(?! start)",
    re.I,
)
LIST_ITEM = re.compile(r"\s*(-|\d+\.)\s")


def clean(text):
    text = re.sub(r"\[\^[A-Za-z0-9-]+\]", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    return text.strip()


def sentences(text):
    return re.split(r"(?<=[.!?])\s+(?=[A-Z\"(¿¡])", text)


def main(path):
    raw = open(path, encoding="utf-8").read()
    parts = raw.split("\n---\n", 1)
    if len(parts) != 2:
        print("no frontmatter end found")
        return 1
    front, body = parts
    issues = []

    for key, limit in (("title", 60), ("description", 160)):
        m = re.search(rf'^{key}: "?(.*?)"?$', front, re.M)
        if m and len(m.group(1)) > limit:
            issues.append(f"{key} {len(m.group(1))} chars > {limit}")

    blocks = re.findall(r"a: >-\n\s+(.*)", front)
    blocks += re.findall(r'text: "(.*)"', front)
    prose = re.split(r"\n## (?:Sources|Fontes|Fuentes)\b", body)[0]
    for block in prose.split("\n\n"):
        if not block.strip() or block.lstrip().startswith(("import", "#", "<", "|", "[^")):
            continue
        blocks.append(block)

    for block in blocks:
        lines = block.split("\n") if LIST_ITEM.match(block) else [block]
        for line in lines:
            text = clean(line)
            words = len(text.split())
            if words > PARAGRAPH_MAX:
                issues.append(f"paragraph {words} words: {text[:70]}")
            for sentence in sentences(text):
                n = len(sentence.split())
                if n > SENTENCE_MAX:
                    issues.append(f"sentence {n} words: {sentence[:90]}")

    for m in BANNED.finditer(raw):
        issues.append(f"word '{m.group(0)}': …{raw[max(0, m.start() - 30):m.end() + 15]}…")

    defined = set(re.findall(r"^\[\^([A-Za-z0-9-]+)\]:", raw, re.M))
    used = set(re.findall(r"\[\^([A-Za-z0-9-]+)\](?!:)", raw))
    for name in sorted(defined - used):
        issues.append(f"footnote [^{name}] defined, never used")
    for name in sorted(used - defined):
        issues.append(f"footnote [^{name}] used, never defined")

    for issue in issues:
        print(issue.replace("\n", " "))
    print(f"issues {len(issues)}  words {len(clean(prose).split())}")
    return 0 if not issues else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
