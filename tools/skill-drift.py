#!/usr/bin/env python3
"""Drift between vendored skills and their upstream repos (vendored-skills.txt).

    python3 -I tools/skill-drift.py check [skill ...]   exit 1 = some skill behind
    python3 -I tools/skill-drift.py sync <skill>        3-way merge upstream HEAD in

Upstream clones live in .cache/upstream/, fetched once per repo per run. sync
merges each file the copy has (base = manifest commit, so flint's own edits
stay), adds new upstream files (not for a repo-root skill: the root holds repo
files), bumps the manifest base. Exit 1 after sync = conflict markers left in
the named files. Exit 2 = error, nothing written.
"""
import argparse
import os
import pathlib
import re
import subprocess
import sys
import tempfile

FETCHED = {}


def die(msg):
    print('skill-drift: ' + msg, file=sys.stderr)
    sys.exit(2)


def git(cwd, *args):
    r = subprocess.run(['git', *args], cwd=str(cwd), capture_output=True)
    if r.returncode:
        die('git {}: {}'.format(' '.join(args), r.stderr.decode(errors='replace').strip()))
    return r.stdout


def manifest(root):
    """{skill: [repo, dir, base, mode]} from vendored-skills.txt."""
    rows = {}
    for line in (root / 'vendored-skills.txt').read_text(encoding='utf-8').splitlines():
        parts = line.split('#', 1)[0].split()
        if parts:
            if len(parts) != 5 or parts[4] not in ('sync', 'fork') or parts[0] in rows:
                die('vendored-skills.txt: bad or duplicate line: ' + line)
            rows[parts[0]] = parts[1:]
    return rows


def fetch(root, repo):
    """Clone or update one upstream once per run; return (clone dir, HEAD commit)."""
    if repo not in FETCHED:
        # Local path = test seam; everything else is a GitHub owner/repo.
        url = str((root / repo).resolve()) if repo.startswith(('.', '/')) else 'https://github.com/' + repo
        dst = root / '.cache' / 'upstream' / re.sub(r'[^A-Za-z0-9._-]', '_', repo.strip('./'))
        if not (dst / '.git').is_dir():
            dst.parent.mkdir(parents=True, exist_ok=True)
            git(root, 'clone', '-q', '--no-checkout', '--filter=blob:none', url, str(dst))
        git(dst, 'fetch', '-q', 'origin', 'HEAD')
        FETCHED[repo] = dst, git(dst, 'rev-parse', 'FETCH_HEAD').decode().strip()
    return FETCHED[repo]


def tree(clone, rev, pre):
    """Files under pre/ at rev, relative to pre/."""
    out = git(clone, 'ls-tree', '-r', '-z', '--name-only', rev, '--', pre or '.').decode()
    return {p[len(pre):] for p in out.split('\0') if p}


def drift(root, skill, row):
    """(clone, head, pre, local files, head files, commits base..head on them)."""
    repo, sub, base, _ = row
    clone, head = fetch(root, repo)
    pre = '' if sub == '.' else sub.rstrip('/') + '/'
    sdir = root / 'skills' / skill
    local = {p.relative_to(sdir).as_posix() for p in sdir.rglob('*')
             if p.is_file() and not any(x.startswith(('.', '__pycache__')) for x in p.relative_to(sdir).parts)}
    if not local:
        die('{}: no files in skills/{}'.format(skill, skill))
    up = tree(clone, head, pre)
    if not up & local:
        die('{}: none of its files at {}:{} (moved upstream? fix the dir in vendored-skills.txt)'.format(skill, repo, sub))
    git(clone, 'cat-file', '-e', base + '^{commit}')
    watch = [pre + f for f in local] + ([pre] if pre else [])
    log = git(clone, 'log', '--format=%h %ad %s', '--date=short', '{}..{}'.format(base, head), '--', *watch)
    return clone, head, pre, local, up, log.decode().splitlines()


def check(root, rows, names):
    behind = 0
    for skill in names:
        row = rows[skill]
        _, head, pre, local, up, commits = drift(root, skill, row)
        new = sorted(up - local) if pre else []
        state = 'behind {}'.format(len(commits)) if commits else 'current'
        print('{}  {}  {}  {}..{}'.format(skill, row[3], state, row[2][:12], head[:12]))
        for c in commits:
            print('    ' + c)
        for f in new:
            print('    new upstream file: ' + f)
        for f in sorted(local - up):
            print('    not upstream: ' + f)
        behind += bool(commits)
    return 1 if behind else 0


def sync(root, rows, skill):
    row = rows[skill]
    if row[3] != 'sync':
        die('{}: fork, review upstream by hand, then set its base in vendored-skills.txt'.format(skill))
    clone, head, pre, local, up, _ = drift(root, skill, row)
    sdir, base = root / 'skills' / skill, row[2]
    at_base = tree(clone, base, pre)
    writes, conflicts = [], []
    # Merge everything first, write after: an error leaves the copy untouched.
    for f in sorted(local | (up if pre else set())):
        if f not in up:
            print('kept, not upstream: ' + f)
            continue
        theirs = git(clone, 'show', '{}:{}{}'.format(head, pre, f))
        if f not in local:
            writes.append((f, theirs, 'added'))
            continue
        with tempfile.TemporaryDirectory() as t:
            b, o = pathlib.Path(t, 'base'), pathlib.Path(t, 'upstream')
            b.write_bytes(git(clone, 'show', '{}:{}{}'.format(base, pre, f)) if f in at_base else b'')
            o.write_bytes(theirs)
            r = subprocess.run(['git', 'merge-file', '-p', '-L', 'flint', '-L', 'base', '-L', 'upstream',
                                str(sdir / f), str(b), str(o)], capture_output=True)
        if r.returncode < 0 or r.returncode > 127:
            die('git merge-file failed on {}: {}'.format(f, r.stderr.decode(errors='replace').strip()))
        if r.returncode:
            conflicts.append(f)
        if r.stdout != (sdir / f).read_bytes():
            writes.append((f, r.stdout, 'CONFLICT' if r.returncode else 'merged'))
    for f, data, what in writes:
        (sdir / f).parent.mkdir(parents=True, exist_ok=True)
        (sdir / f).write_bytes(data)
        print('{}: {}'.format(what, f))
    text = (root / 'vendored-skills.txt').read_bytes().decode('utf-8')
    text = re.sub(r'(?m)^({}[ \t]+\S+[ \t]+\S+[ \t]+)\S+'.format(re.escape(skill)), lambda m: m.group(1) + head[:12], text)
    (root / 'vendored-skills.txt').write_bytes(text.encode('utf-8'))
    print('{}: base -> {}'.format(skill, head[:12]))
    return 1 if conflicts else 0


def main():
    ap = argparse.ArgumentParser(description='Drift between vendored skills and their upstream repos.')
    ap.add_argument('--root', default=str(pathlib.Path(__file__).resolve().parent.parent))
    ap.add_argument('verb', choices=('check', 'sync'))
    ap.add_argument('skills', nargs='*')
    a = ap.parse_args()
    os.environ['GIT_LITERAL_PATHSPECS'] = '1'  # file names are paths, never globs
    root = pathlib.Path(a.root).resolve()
    rows = manifest(root)
    unknown = [s for s in a.skills if s not in rows]
    if unknown:
        die('not in vendored-skills.txt: ' + ' '.join(unknown))
    if a.verb == 'sync':
        if len(a.skills) != 1:
            die('sync takes one skill')
        return sync(root, rows, a.skills[0])
    return check(root, rows, a.skills or list(rows))


if __name__ == '__main__':
    sys.exit(main())
