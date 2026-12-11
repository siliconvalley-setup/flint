#!/usr/bin/env python3
"""Apply flint to Claude Code's config dir and to each other target it
detects: Antigravity, OpenCode (ADR 0015). Idempotent.

Run from the clone. Everything points at this clone, so an edit to a skill,
agent, rule or output style takes effect at once; settings.json, its defaults
file, env.sh and external-{skills,plugins}.txt take effect on the next run,
which also pulls each external source. Updating = `git pull` + re-run.
Commands: USAGE below (`install.py --help` prints it).

Config dir: $CLAUDE_CONFIG_DIR, default ~/.claude. What flint wrote is kept in
<config dir>/.flint-state.json, for every target: the next run prunes what
flint no longer ships, and --uninstall removes exactly that. Both strip old
flint style-hook entries from settings.json. Windows is unsupported: there both
only strip those entries.
"""
import sys

# Above the pathlib import (3.4+): Python 3.0-3.3 gets this message, not an
# ImportError. Python 2 fails to parse this file; install.sh gates it.
if sys.version_info < (3, 7):
    sys.exit('flint install: needs Python 3.7+')

import json
import os
import re
import shlex
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Identifies an old flint style-hook entry (removed, ADR 0011) in any clone
# location, a vmCODE-era registration included: install and --uninstall strip it.
MARKER = 'flint-style.sh'


WINDOWS = os.name == 'nt'   # unsupported (ADR 0011): strip old hook entries only

# The one command list: --help and the unknown-argument message print it. Not
# from __doc__, which python3 -OO strips.
USAGE = """usage:
    install.py               install (or re-point after a clone move)
    install.py --uninstall   remove exactly what flint added (installed
                             plugins stay), nothing else
    install.py --help, -h    print this command list, change nothing"""


def config_dir():
    return Path(os.environ.get('CLAUDE_CONFIG_DIR') or str(Path.home() / '.claude'))


def settings_path():
    return config_dir() / 'settings.json'


def state_path():
    return config_dir() / '.flint-state.json'


def warn(msg):
    print('flint: WARN: {}'.format(msg), file=sys.stderr)


# ── Links: ~/.claude/<kind>/<name> -> this clone ──────────────────────────────
def link_sources(root=ROOT, pack=None):
    """(kind, name, source) for every file-shaped item flint ships: each skill
    dir (has SKILL.md), each agent/rule/output-style .md; then each skill of
    the stack pack whose name flint does not use."""
    out = []
    skills = root / 'skills'
    if skills.is_dir():
        out += [('skills', d.name, d) for d in sorted(skills.iterdir())
                if (d / 'SKILL.md').is_file()]
    local = {name for _, name, _ in out}
    for dirs, shadowed in ((external_skills(root / '.cache'), 'external skill {} shadowed by the local one'),
                           (pack_skills(pack), "stack pack skill {} shadowed by flint's")):
        for d in dirs:
            if d.name in local:
                warn(shadowed.format(d.name))
            else:
                out.append(('skills', d.name, d))
                local.add(d.name)
    for kind in ('agents', 'rules', 'output-styles'):
        src = root / kind
        if src.is_dir():
            out += [(kind, f.name, f) for f in sorted(src.glob('*.md'))]
    return out


# ── Stack pack: a consumer's stack facts, named by FLINT_STACK_PACK (ADR 0016) ─
def stack_pack():
    """The pack dir, or None: unset or empty = no pack; anything but an
    absolute dir path warns and is no pack."""
    value = os.environ.get('FLINT_STACK_PACK')
    if not value:
        return None
    if not (os.path.isabs(value) and os.path.isdir(value)):
        warn('FLINT_STACK_PACK={} is not an absolute dir path; no stack pack'.format(value))
        return None
    return Path(value)


def pack_skills(pack):
    """Skill dirs in the pack: skills/<name>/ with a SKILL.md."""
    return [f.parent for f in sorted(pack.glob('skills/*/SKILL.md'))] if pack else []


# Sandbox need kind -> agy permission action (antigravity.google docs/permissions).
SANDBOX = {'read': 'read_file', 'write': 'write_file', 'net': 'read_url'}
_HOST = re.compile(r'[^\s()*/]+\Z')     # one host: no wildcard, no URL path


def _needs_error(data):
    """Why data is no sandbox.json, or None."""
    if not isinstance(data, dict):
        return 'not a JSON object'
    for kind in SANDBOX:
        values = data.get(kind, [])
        if not isinstance(values, list):
            return '{}: not a list'.format(kind)
        for v in values:
            if kind == 'net' and not (isinstance(v, str) and _HOST.match(v)):
                return '{}: {} is not a host'.format(kind, v)
            if kind != 'net' and not (isinstance(v, str) and os.path.isabs(v)):
                return '{}: {} is not an absolute path'.format(kind, v)
    return None


def pack_needs(pack):
    """{kind: [path or host]} from the pack's sandbox.json. No file: none. A
    bad file: one warning, none."""
    f = pack / 'sandbox.json'
    if not f.is_file():
        return {}
    try:
        data = json.loads(f.read_text(encoding='utf-8'))
    except ValueError:
        why = 'not valid JSON'
    else:
        why = _needs_error(data)
    if why:
        warn('stack pack {}: {}; no needs taken from it'.format(f, why))
        return {}
    return data


def agy_allow(pack, servers, root=ROOT):
    """The `permissions.allow` entries for the sandbox needs: the pack's, then
    flint's own (the clone readable: agents run its validator and guard);
    then one `mcp(<server>/<tool>)` per tool of servers (no wildcard).
    No pack: none, so a run without one writes what it wrote before."""
    if not pack:
        return []
    out = []
    for needs in (pack_needs(pack), {'read': [root.as_posix()]}):
        for kind, action in SANDBOX.items():
            out += ['{}({})'.format(action, v) for v in needs.get(kind, [])]
    out += ['mcp({}/{})'.format(name, tool) for name, s in servers.items() for tool in s['tools']]
    return list(dict.fromkeys(out))


_SERVER = re.compile(r'[A-Za-z0-9_-]+\Z')    # Claude Code's rule for a server name; no `/` for agy
_TOOL = re.compile(r'[A-Za-z0-9_.-]+\Z')     # no `/`, `*` or `)`: each agy rule names one tool


def _servers_error(data):
    """Why data is no mcp.json, or None."""
    servers = data.get('servers') if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        return 'not a JSON object with a `servers` object'
    for name, s in servers.items():
        if not _SERVER.match(name):
            return 'server {}: not a name of letters, digits, - and _'.format(name)
        if not isinstance(s, dict) or s.get('type') != 'http':
            return 'server {}: type is not http'.format(name)
        if not (isinstance(s.get('url'), str) and re.match(r'https?://[^\s]+\Z', s['url'])):
            return 'server {}: url is not an http(s) URL'.format(name)
        if not (isinstance(s.get('tools'), list) and
                all(isinstance(t, str) and _TOOL.match(t) for t in s['tools'])):
            return 'server {}: tools is not a list of tool names'.format(name)
    return None


def pack_servers(pack):
    """{name: {"type": "http", "url", "tools"}} from the pack's mcp.json. No
    pack or no file: none. A bad file: one warning, none."""
    f = pack / 'mcp.json' if pack else None
    if not (f and f.is_file()):
        return {}
    try:
        data = json.loads(f.read_text(encoding='utf-8'))
    except ValueError:
        why = 'not valid JSON'
    else:
        why = _servers_error(data)
    if why:
        warn('stack pack {}: {}; no servers taken from it'.format(f, why))
        return {}
    return data['servers']


# ── External skills: fetched into .cache/, linked like local ones ─────────────
CACHE = ROOT / '.cache'


def external_specs(root=ROOT):
    """(kind, ref, cache dir) per line of external-skills.txt."""
    out = []
    try:
        text = (root / 'external-skills.txt').read_text(encoding='utf-8')
    except OSError:
        return out
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] in ('git', 'npm') and not line.startswith('#'):
            out.append((parts[0], parts[1],
                        root / '.cache' / parts[0] / parts[1].rsplit('/', 1)[-1]))
    return out


def fetch_external(specs):
    """git clone/pull or npm pack each source into its cache dir. A failure keeps
    the previous copy and warns. FLINT_OFFLINE=1 skips the network."""
    if os.environ.get('FLINT_OFFLINE'):
        return
    for kind, ref, dst in specs:
        try:
            if kind == 'git':
                url = 'https://github.com/{}.git'.format(ref)
                if (dst / '.git').is_dir():
                    # The list owns the remote: a repo moved to another owner re-points.
                    subprocess.run(['git', '-C', str(dst), 'remote', 'set-url', 'origin', url],
                                   capture_output=True, timeout=30)
                    cmd = ['git', '-C', str(dst), 'pull', '--ff-only', '-q']
                else:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    cmd = ['git', 'clone', '-q', '--depth', '1', url, str(dst)]
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                if r.returncode != 0:
                    raise OSError(r.stderr.strip()[:200])
            else:
                _npm_unpack(ref, dst)
        except (OSError, subprocess.SubprocessError, tarfile.TarError) as e:
            warn('could not fetch {} {} ({}); kept the cached copy'.format(kind, ref, e))


def _npm_unpack(package, dst):
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run(['npm', 'pack', '--silent', '--pack-destination', tmp, package],
                           capture_output=True, text=True, timeout=300)
        tarballs = list(Path(tmp).glob('*.tgz'))
        if r.returncode != 0 or not tarballs:
            raise OSError(r.stderr.strip()[:200] or 'npm pack produced nothing')
        new = Path(tmp) / 'unpacked'
        with tarfile.open(str(tarballs[0])) as tar:
            members = [m for m in tar.getmembers()
                       if m.isfile() or m.isdir()]           # no links/devices
            for m in members:
                if m.name.startswith('/') or '..' in Path(m.name).parts:
                    raise OSError('unsafe path in tarball: {}'.format(m.name))
            tar.extractall(str(new), members=members)
        if dst.exists():
            shutil.rmtree(str(dst))
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(new), str(dst))


def external_skills(cache=CACHE):
    """Skill dirs found in the cache: git/<repo>/ (SKILL.md at the repo root,
    linked as <repo>), git/<repo>/skills/<name>/ and npm/<pkg>/package/skills/<name>/."""
    found = sorted(cache.glob('git/*/SKILL.md')) + \
        sorted(cache.glob('git/*/skills/*/SKILL.md')) + \
        sorted(cache.glob('npm/*/package/skills/*/SKILL.md'))
    return [f.parent for f in found]


# ── External plugins: fetched into .cache/plugins/, loaded in place ───────────
# No plugin cache copy, so the manifest version never pins an old copy.
def plugin_specs(root=ROOT):
    """(ref, clone, plugin dir, target) per line `git <owner/repo>[:<subdir>]
    <target>` of external-plugins.txt; target = `global` or an absolute
    project path."""
    out = []
    try:
        text = (root / 'external-plugins.txt').read_text(encoding='utf-8')
    except OSError:
        return out
    for line in text.splitlines():
        parts = line.strip().split(None, 2)
        if not parts or parts[0].startswith('#'):
            continue
        ref, _, sub = parts[1].partition(':') if len(parts) == 3 else ('', '', '')
        if parts[0] != 'git' or '/' not in ref or \
                not (parts[2] == 'global' or os.path.isabs(parts[2])):
            warn('external-plugins.txt: bad line {!r}; skipped'.format(line))
            continue
        clone = root / '.cache' / 'plugins' / ref.rsplit('/', 1)[-1]
        out.append((ref, clone, clone / sub, parts[2]))
    return out


def place_plugins(specs):
    """Returns (global plugin dirs, [(project link, plugin dir)], warnings).
    A line with no manifest or no project dir is skipped with a warning:
    flint never creates a project."""
    dirs, links, skipped = [], [], []
    for ref, clone, plugin, target in specs:
        if not _is_plugin(plugin):
            skipped.append('{}: no .claude-plugin/plugin.json in {}; skipped'.format(ref, plugin))
        elif target == 'global':
            dirs.append(plugin.as_posix())
        elif not Path(target).is_dir():
            skipped.append('{}: target {} is not a dir; skipped'.format(ref, target))
        else:
            links.append((Path(target) / '.claude' / 'skills' / clone.name, plugin))
    return dirs, links, skipped


def _points_at(link, target):
    return link.is_symlink() and os.readlink(str(link)) == str(target)


def apply_links(pairs, owned):
    """Create/re-point each link. `owned` = {link: target} from the last run:
    a link still pointing there is flint's (a moved clone re-points). A real
    file, or a link the user re-pointed, is theirs: left as is.
    Returns ({link: target} now owned, [links the user holds])."""
    now, held = {}, []
    for dst, src in pairs:
        if not _points_at(dst, src):
            if dst.is_symlink() or dst.exists():
                if not _points_at(dst, owned.get(str(dst))):
                    held.append(dst)
                    continue
                dst.unlink()
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.symlink_to(src)
        now[str(dst)] = str(src)
    return now, held


def held_report(held):
    """One block for every flint link a user path holds, in any target: the
    command that frees each path; a user link also shows where it points."""
    lines = []
    for p in sorted(held, key=str):
        line = '  rm -r {}'.format(shlex.quote(str(p)))
        if p.is_symlink():
            line += '   # -> {}'.format(os.readlink(str(p)))
        lines.append(line)
    return ('your paths hold these flint links (flint\'s version does not load); '
            '`rm -r` each, then re-run:\n' + '\n'.join(lines))


def remove_links(links):
    """Unlink each {link: target} that still points at its target."""
    for link, target in links.items():
        if _points_at(Path(link), target):
            Path(link).unlink()


# ── Antigravity target: agy, App and IDE read ~/.gemini/config/ (ADR 0015) ────
# flint writes links there: its plugin and one per skill in skills/ (CLI, App
# and IDE; ~/.gemini/skills/ and antigravity-cli/skills/ are CLI-only); and the
# stack pack MCP servers in mcp_config.json (below).
# Product-owned, never written: config.json, hooks.json, plugins.json,
# skills.json, import_manifest.json, antigravity-cli/settings.json (except its
# `statusLine` key and flint's `permissions.allow` entries, below). Never run
# `agy plugin <sub> --help`: agy runs <sub> with `--help` as its argument.
AGY_CLI = 'antigravity-cli'
AGY_PRODUCTS = (AGY_CLI, 'antigravity', 'antigravity-ide')   # CLI, App, IDE


def gemini_dir():
    return Path.home() / '.gemini'


def agy_pairs(sources):
    """When any Antigravity product dir exists: (re)write the flint plugin in
    the clone's cache, return [(plugin link, plugin)] plus one (link, source)
    per skill in sources (link_sources() triples). Else [], nothing written."""
    gemini = gemini_dir()
    if not any((gemini / p).is_dir() for p in AGY_PRODUCTS):
        return []
    plugin = CACHE / 'antigravity' / 'flint'
    write_agy_plugin(plugin, skills={name: src for kind, name, src in sources if kind == 'skills'})
    config = gemini / 'config'
    return [(config / 'plugins' / 'flint', plugin)] + \
        [(config / 'skills' / name, src) for kind, name, src in sources if kind == 'skills']


def write_agy_plugin(dst, root=ROOT, skills=None):
    """The flint plugin in dst: plugin.json, one always-on wrapper rule per
    rules/*.md plus one for the ACF style, and one subagent per agents/*.md
    (agy_agent). Each wrapper includes its clone file by absolute path (a
    relative one resolves from the link's folder), so an edit is live. skills:
    {name: dir} the agents may preload. Equal bytes are not rewritten; a file
    flint no longer generates goes."""
    srcs = sorted((root / 'rules').glob('*.md')) + [root / 'output-styles' / 'acf.md']
    files = {Path('rules') / f.name: _wrapper(f.stem, f) for f in srcs if f.is_file()}
    files[Path('plugin.json')] = '{"name": "flint"}\n'
    for f in sorted((root / 'agents').glob('*.md')):
        files.update(agy_agent(f, dst, skills or {}))
    for old in sorted(dst.rglob('*'), reverse=True):     # children before their dir
        if old.is_dir() and not old.is_symlink():
            if not any(old.iterdir()):
                old.rmdir()
        elif old.relative_to(dst) not in files:
            old.unlink()
    for rel, text in files.items():
        p = dst / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if not (p.is_file() and p.read_text(encoding='utf-8') == text):
            p.write_text(text, encoding='utf-8')


def _wrapper(label, src):
    """An always-on rule that includes src. shortcut: a `)` in the clone path
    or `]` in a label breaks the include; escape them if one ever does."""
    return '---\ntrigger: always_on\n---\n@[{}]({})\n'.format(label, src.as_posix())


# Agents (#271). agy expands includes in rules, not in an agent body (probe on
# #271), so the body and each preloaded skill reach the agent as wrapper rules
# named in its `rules:` key; agy loads them outside the plugin's rules/. Tool
# names: agy's bundled skill migrate-agent-settings (no `tools` = this full
# set; an unknown name can hang the subagent). MCP tools come with inheritMcp.
AGY_TOOLS = {'Bash': ['run_command', 'manage_task'], 'Read': ['read_file'], 'Glob': ['read_file'],
             'Grep': ['read_file'], 'Edit': ['edit_file'], 'MultiEdit': ['edit_file'],
             'Write': ['write_file'], 'WebSearch': ['search_web'], 'WebFetch': ['search_web']}
AGY_ALL_TOOLS = ['read_file', 'edit_file', 'write_file', 'run_command', 'manage_task', 'search_web']
AGY_MODELS = {'haiku': 'flash', 'opus': 'pro'}   # sonnet, inherit, unset: the session's model
AGY_HOOK_EVENTS = ('PreToolUse', 'PostToolUse')
AGY_HOOK_KEYS = ('type', 'command', 'timeout')   # agy docs/hooks; Claude's onFailure has no counterpart
AGY_PREFACE = ('Antigravity: your instructions are your rules. They use Claude Code names: tool '
               '`Bash` = `run_command`.\n')


def agy_agent(src, dst, skills):
    """{rel path: text} of agent file src as an agy subagent in plugin dst:
    agents/<name>.md, its wrapper rules and its hooks file."""
    try:
        fm = frontmatter(src.read_text(encoding='utf-8'))
    except (ValueError, AttributeError):
        warn('agent {}: frontmatter not read; no Antigravity subagent'.format(src))
        return {}
    name = fm.get('name') or src.stem
    tools = [] if fm.get('tools') else list(AGY_ALL_TOOLS)
    mcp = False
    for t in _names(fm.get('tools')):
        if t.startswith('mcp__'):
            mcp = True
        elif t in AGY_TOOLS:
            tools += AGY_TOOLS[t]
        else:
            warn('agent {}: tool {} has no Antigravity name; left out'.format(name, t))
    denied = {a for t in _names(fm.get('disallowedTools')) for a in AGY_TOOLS.get(t, [])}
    tools = [t for t in dict.fromkeys(tools) if t not in denied]
    out, rules = {}, Path('agent-rules') / name
    out[rules / 'body.md'] = _wrapper(name, src)
    skill_dirs = []
    for skill in _names(fm.get('skills')):
        if skill in skills:
            skill_dirs.append(skills[skill].as_posix())
            out[rules / ('skill-' + skill + '.md')] = _wrapper(skill, skills[skill] / 'SKILL.md')
        else:
            warn('agent {}: skill {} not found; left out'.format(name, skill))
    hooks = {}
    for event, groups in (fm.get('hooks') or {}).items():
        if event not in AGY_HOOK_EVENTS:
            warn('agent {}: hook event {} has no Antigravity counterpart; left out'.format(name, event))
            continue
        hooks[event] = [{
            # Bash -> run_command only: a guard reads run_command's payload.
            'matcher': '|'.join(dict.fromkeys(AGY_TOOLS.get(m, [m])[0]
                                              for m in g.get('matcher', '').split('|'))),
            # FLINT_TARGET: the hook answers in agy's PreToolUse JSON, not Claude's.
            'hooks': [dict({k: v for k, v in h.items() if k in AGY_HOOK_KEYS},
                           command='FLINT_TARGET=antigravity ' + h['command'])
                      for h in g.get('hooks', []) if h.get('command')]} for g in groups]
    lines = ['---', 'name: ' + json.dumps(name),
             'description: ' + json.dumps((fm.get('description') or '').strip(), ensure_ascii=False),
             'subagent: true', 'mainAgent: false',
             'model: ' + AGY_MODELS.get(fm.get('model'), 'inherit'),
             'tools:' + ('' if tools else ' []')] + ['  - ' + t for t in tools]
    if mcp:
        lines.append('inheritMcp: true')
    if hooks:
        out[Path('agent-hooks') / (name + '.json')] = json.dumps({name: hooks}, indent=2) + '\n'
    for key, paths in (('skills', skill_dirs),
                       ('rules', [(dst / r).as_posix() for r in out if r.suffix == '.md']),
                       ('hooks', [(dst / r).as_posix() for r in out if r.suffix == '.json'])):
        if paths:
            lines += [key + ':'] + ['  - ' + json.dumps(p) for p in paths]
    out[Path('agents') / (name + '.md')] = '\n'.join(lines) + '\n---\n' + AGY_PREFACE
    return out


def _names(value):
    """A Claude tool or skill list: YAML list or comma-separated string."""
    if isinstance(value, list):
        return value
    return [v.strip() for v in (value or '').split(',') if v.strip()]


def frontmatter(text):
    """The YAML frontmatter of text as dicts, lists and strings (no bool or
    int: `true` stays 'true'), {} without one. ValueError: a bad quoted scalar.
    shortcut: the YAML that agents/*.md use (block maps, `- ` lists, plain and
    quoted scalars, flow lists of plain words, `>` and `|` blocks without blank
    lines, `#` comments); swap for a YAML parser if an agent needs more."""
    if not text.startswith('---\n'):
        return {}
    lines, block = [], None
    for l in text[4:].split('\n---', 1)[0].split('\n'):
        if block is not None and l.strip() and _indent(l) > block:
            lines.append(l)                  # inside a `>`/`|` block: `#` is text
            continue
        block = None
        if l.strip() and not l.lstrip().startswith('#'):
            lines.append(l)
            if re.search(r':\s*[>|][-+]?\s*(?:#.*)?$', l):
                block = _indent(l)
    return _yaml(lines, 0, 0)[0] if lines else {}


def _indent(line):
    return len(line) - len(line.lstrip(' '))


def _scalar(s):
    s = s.strip()
    if s[:1] == '"':                         # JSON escapes, the common subset of YAML's
        return json.JSONDecoder().raw_decode(s)[0]
    if s[:1] == "'":
        return re.match(r"'((?:[^']|'')*)'", s).group(1).replace("''", "'")
    s = re.split(r'\s+#', s, 1)[0]
    if s[:1] == '[' and s[-1:] == ']':
        return [_scalar(v) for v in s[1:-1].split(',') if v.strip()]
    return s


def _item(line, ind):
    return _indent(line) == ind and line.lstrip().startswith('- ')


def _yaml(lines, i, ind):
    """(value, next index) of the block that starts at lines[i], indent ind.
    Edits lines: a `- key: v` item becomes `key: v` two columns in."""
    if _item(lines[i], ind):
        out = []
        while i < len(lines) and _item(lines[i], ind):
            item = lines[i].lstrip()[2:]
            if re.match(r'[\w-]+:(?:\s|$)', item):
                lines[i] = ' ' * (ind + 2) + item
                value, i = _yaml(lines, i, ind + 2)
            else:
                value, i = _scalar(item), i + 1
            out.append(value)
        return out, i
    out = {}
    while i < len(lines) and _indent(lines[i]) == ind and not _item(lines[i], ind):
        key, _, rest = lines[i].strip().partition(':')
        rest, i = rest.strip(), i + 1
        if re.match(r'[>|][-+]?\s*(?:#.*)?$', rest):
            block = []
            while i < len(lines) and _indent(lines[i]) > ind:
                block.append(lines[i].strip())
                i += 1
            out[key] = (' ' if rest[0] == '>' else '\n').join(block) + ('' if rest[1:2] == '-' else '\n')
        elif rest:
            out[key] = _scalar(rest)
        elif i < len(lines) and (_indent(lines[i]) > ind or _item(lines[i], ind)):
            out[key], i = _yaml(lines, i, _indent(lines[i]))
        else:
            out[key] = None
    return out, i


# ── OpenCode target: CLI, TUI and desktop share one service (ADR 0015) ────────
# flint writes two `instructions` entries and OPENCODE_KEYS (where absent) in the
# global plain-JSON config, and one link per skill in <root>/skills/, which
# outranks ~/.agents/skills/.
# Never written: opencode.jsonc, cli.json, service.json, AGENTS.md, plugins/.
def opencode_root():
    """OpenCode's global config dir, resolved as OpenCode resolves it."""
    xdg = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(os.environ.get('OPENCODE_CONFIG_DIR') or os.path.join(xdg, 'opencode'))


def opencode_entries(root=ROOT):
    """The rules as one glob (a new rule is live without a reinstall), and the style."""
    return [(root / 'rules').as_posix() + '/*.md', (root / 'output-styles' / 'acf.md').as_posix()]


# Set only where absent. automations = env.sh CLAUDE_CODE_DISABLE_CRON=1 (OpenCode 2.4.4
# runs prompts and commands on timers, cron or MCP push events by default).
OPENCODE_KEYS = {'automations': False}


def opencode_pairs(root, sources):
    """One (link, source) per skill in sources (link_sources() triples) when
    OpenCode's root exists; else []."""
    return [(root / 'skills' / name, src) for kind, name, src in sources
            if kind == 'skills'] if root else []


_WS = re.compile(r'[ \t\n\r]*')


def _items(text, i):
    """(key, start, value start, end) of each member of the JSON object or
    array that opens at text[i]; in an array key is None and start = value
    start. text is valid JSON."""
    dec, close, out = json.JSONDecoder(), '}' if text[i] == '{' else ']', []
    i = _WS.match(text, i + 1).end()
    while text[i] != close:
        key, start = None, i
        if close == '}':
            key, i = dec.raw_decode(text, i)
            i = _WS.match(text, _WS.match(text, i).end() + 1).end()    # past ':'
        end = dec.raw_decode(text, i)[1]
        out.append((key, start, i, end))
        i = _WS.match(text, end).end()
        if text[i] == ',':
            i = _WS.match(text, i + 1).end()
    return out


def _top(text):
    """The members of the JSON object text."""
    return _items(text, _WS.match(text).end())


def _member(text, key):
    """(top-level members, index of key's last member or None, its list items)."""
    top = _top(text)
    found = [n for n, t in enumerate(top) if t[0] == key]     # last wins, as in json.loads
    return (top, found[-1], _items(text, top[found[-1]][2])) if found else (top, None, [])


def _append(text, items, opener, piece):
    """text with piece after the last item, joined by the separator the list
    already uses; after the opening bracket at text[opener] when empty."""
    if not items:
        return text[:opener + 1] + piece + text[opener + 1:]
    sep = text[items[-2][3]:items[-1][1]] if len(items) > 1 else \
        ',' + (text[opener + 1:items[0][1]] or ' ')
    return text[:items[-1][3]] + sep + piece + text[items[-1][3]:]


def _cut(text, items, k):
    """text without item k and the separator before it (after it, when first):
    undoes _append byte for byte."""
    if k:
        return text[:items[k - 1][3]] + text[items[k][3]:]
    stop = items[1][1] if len(items) > 1 else items[0][3]
    return text[:items[0][1]] + text[stop:]


def apply_list_entries(text, key, entries, prev, owns_key=False):
    """Edit the JSON object text ('' = no file): drop the entries flint added
    last run (prev), then append each entry the list does not hold, after the
    user's. A text edit, so the user's bytes stay and a removal undoes its
    append. The key is created only to write; a key flint created (owns_key)
    goes when flint's removal empties it. Returns (text, entries added, flint
    owns the key); a non-list value is the user's: (text, None, False)."""
    held = json.loads(text).get(key, []) if text else []
    if not isinstance(held, list):
        return text, None, False
    for e in prev:
        if e in held:
            k = max(i for i, x in enumerate(held) if x == e)   # flint appended it: the last
            del held[k]
            text = _cut(text, _member(text, key)[2], k)
            top, m, _ = _member(text, key)
            # An earlier duplicate key would take over: then the emptied list stays.
            if not held and owns_key and sum(t[0] == key for t in top) == 1:
                text = _cut(text, top, m)
    owns_key = owns_key and key in json.loads(text or '{}')
    added = [e for e in entries if e not in held]
    if added and not text:
        text = '{}\n'
    for e in added:
        top, m, items = _member(text, key)
        if m is None:
            text = _append(text, top, _WS.match(text).end(),
                           '{}: [{}]'.format(json.dumps(key), json.dumps(e)))
            owns_key = True
        else:
            text = _append(text, items, top[m][2], json.dumps(e))
    return text, added, owns_key


def _holds(cfg, key, value):
    """cfg[key] is value, type included (JSON false is not 0)."""
    return key in cfg and json.dumps(cfg[key]) == json.dumps(value)


def apply_keys(text, keys, prev):
    """Edit the JSON object text ('' = no file): set each of keys where
    absent, after the user's members. A key flint set last run (prev) stays
    flint's while it holds flint's value; one flint stops shipping goes. A
    user value is never touched. Returns (text, {key: value} flint owns)."""
    held, owned = json.loads(text) if text else {}, {}
    for key, value in prev.items():
        if _holds(held, key, value):
            if _holds(keys, key, value):
                owned[key] = value
            else:
                top = _top(text)
                text = _cut(text, top, max(n for n, t in enumerate(top) if t[0] == key))
                held = json.loads(text)
    for key, value in keys.items():
        if key not in held:
            text = text or '{}\n'
            text = _append(text, _top(text), text.index('{'),
                           '{}: {}'.format(json.dumps(key), json.dumps(value)))
            owned[key] = value
    return text, owned


def apply_members(text, path, members, prev, created):
    """apply_keys on the object at path (a key list) in the JSON object text:
    set each of members where absent, cut the ones flint set (prev) and no
    longer ships. Each object on path is created only to write; created = how
    many of the last ones on path flint made, and each goes when flint's
    removal empties it. Returns (text, {name: value} flint owns, created,
    [names of members the user holds]); a non-object on path is the user's:
    (text, None, 0, []). Nothing to add or cut: no edit."""
    if not (members or prev):
        return text, {}, 0, []
    if not path:
        cfg = json.loads(text)
        mine = [n for n in members if n in cfg and not (n in prev and _holds(cfg, n, prev[n]))]
        return apply_keys(text, members, prev) + (0, mine)
    top = _top(text)
    m = max((n for n, t in enumerate(top) if t[0] == path[0]), default=None)    # last wins
    if m is None:
        if not members:
            return text, {}, 0, []
        inner, owned, _, _ = apply_members('{}', path[1:], members, {}, 0)
        text = _append(text, top, _WS.match(text).end(), '{}: {}'.format(json.dumps(path[0]), inner))
        return text, owned, len(path), []
    value, end = top[m][2], top[m][3]
    if text[value] != '{':
        return text, None, 0, []
    inner, owned, deeper, mine = apply_members(text[value:end], path[1:], members, prev, created)
    if owned is None:
        return text, None, 0, []
    if created >= len(path):                     # flint made this object
        # An earlier duplicate key would take over: then the emptied object stays.
        if json.loads(inner) == {} and sum(t[0] == path[0] for t in top) == 1:
            return _cut(text, top, m), owned, 0, mine
        deeper = len(path)
    return text[:value] + inner + text[end:], owned, deeper, mine


def json_texts(prev, path):
    """{JSON file: text, '' when absent} for path (the detected one, or None)
    and each file the last run wrote (OpenCode, agy). Each is checked first: an
    invalid one aborts before any write."""
    out = {}
    for p in sorted(set(prev) | ({str(path)} if path else set())):
        load(Path(p))
        out[p] = Path(p).read_bytes().decode('utf-8') if Path(p).is_file() else ''
    return out


def plan_opencode(texts, entries, prev, servers=None):
    """Hold entries[path], OPENCODE_KEYS and the remote MCP servers
    (servers {name: entry}, in `mcp.servers`) in each config with entries,
    none in the others. Returns ({path: new text, or None = delete}, the
    state record {path: {"created": bool, "instructions": [...],
    "created_key": bool, "keys": {key: value}, "mcp": {name: entry},
    "mcp_created": int}}). A file flint created goes when removal leaves {}."""
    writes, record = {}, {}
    for p, text in texts.items():
        rec = prev.get(p, {})
        created = rec.get('created', False) if text else True
        # Keys first: flint's own `instructions` key is re-appended each run, so it stays last.
        new, keys = apply_keys(text, OPENCODE_KEYS if p in entries else {}, rec.get('keys', {}))
        new, mcp, mcp_created, mine = apply_members(
            new or '{}\n', ['mcp', 'servers'], (servers or {}) if p in entries else {},
            rec.get('mcp', {}), rec.get('mcp_created', 0))
        new = text if new == '{}\n' and not text else new
        if mcp is None:
            warn('{}: `mcp` is not an object with a `servers` object; left as is'.format(p))
            mcp = {}
        for name in mine:
            warn("{}: MCP server {} is yours; flint's not registered".format(p, name))
        new, added, owns_key = apply_list_entries(new, 'instructions', entries.get(p, []),
                                                  rec.get('instructions', []),
                                                  rec.get('created_key', False))
        if added is None:
            warn('{}: `instructions` is not a list; left as is'.format(p))
            added = []
        if new != text:
            writes[p] = None if created and json.loads(new) == {} else new
        if added or keys or mcp:
            record[p] = {'created': created, 'instructions': added, 'created_key': owns_key,
                         'keys': keys}
            if mcp:
                record[p].update(mcp=mcp, mcp_created=mcp_created)
    return writes, record


# ── MCP servers of the stack pack: Claude Code user scope, agy (ADR 0016) ─────
# One `mcpServers` member per server in Claude Code's global config (user
# scope) and in agy's global mcp_config.json (CLI, App and IDE); OpenCode's
# `mcp.servers` is planned with its other keys above. Edited as text, like
# opencode.json; state `mcp_servers` records what flint set.
def claude_json():
    """Claude Code's global config: .claude.json in CLAUDE_CONFIG_DIR when set, else in HOME."""
    d = os.environ.get('CLAUDE_CONFIG_DIR')
    return (Path(d) if d else Path.home()) / '.claude.json'


def agy_mcp_config():
    return gemini_dir() / 'config' / 'mcp_config.json'


def mcp_texts(prev, paths):
    """{file: text, '' when absent} for paths and each file the last run
    wrote. A file with JSON is checked first: an invalid one aborts before any
    write. A file without (agy creates mcp_config.json empty) reads as {}."""
    out = {}
    for p in sorted(set(prev) | {str(f) for f in paths}):
        text = Path(p).read_bytes().decode('utf-8') if Path(p).is_file() else ''
        if text.strip():
            load(Path(p))
        out[p] = text
    return out


def plan_mcp(texts, wanted, prev):
    """Hold wanted[path] ({name: entry}) in `mcpServers` of each file, none in
    the others. A server name the user holds stays theirs: warned, not
    written. A file that held no JSON (absent, or empty) gets that state back
    when flint's removal leaves {}. Returns ({path: new text, None =
    delete}, state record {path: {"servers": {name: entry}, "created": int,
    "empty": text before or None}}, {path: [names the user holds]})."""
    writes, record, held = {}, {}, {}
    for p, text in texts.items():
        rec = prev.get(p, {})
        now = text if Path(p).is_file() else None
        bare = 'empty' in rec or not text.strip()        # flint writes into a file with no JSON
        empty = rec['empty'] if 'empty' in rec else now
        new, owned, created, held[p] = apply_members(
            text if text.strip() else '{}\n', ['mcpServers'], wanted.get(p, {}),
            rec.get('servers', {}), rec.get('created', 0))
        if owned is None:
            warn('{}: `mcpServers` is not an object; left as is'.format(p))
            new, owned = text, {}
        for name in held[p]:
            warn("{}: MCP server {} is yours; flint's not registered".format(p, name))
        if bare and json.loads(new or '{}') == {}:
            new = empty
        if new != now:
            writes[p] = new
        if owned:
            record[p] = {'servers': owned, 'created': created}
            if bare:
                record[p]['empty'] = empty
    return writes, record, held


def write_texts(writes):
    """Write each planned text (None = delete). A linked file (dotfiles) is
    written, or deleted, at its target: the user's link stays."""
    for p, text in writes.items():
        if text is None:
            Path(p).resolve().unlink()
        else:
            write_atomic(Path(p).resolve(), text)


# ── agy settings.json: statusline key, sandbox allow entries (ADR 0015, 0016) ──
# In the file `agy` creates on first run and rewrites at runtime, flint sets
# `statusLine` where absent and appends one `permissions.allow` entry per
# sandbox need; nothing else in it, and never the file itself. Same ownership
# rules as OPENCODE_KEYS and `instructions`: record in state `agy_keys`, own a
# value only while the file holds it. The statusline replaces the built-in
# line; agy reads both on restart.
def agy_settings():
    return gemini_dir() / AGY_CLI / 'settings.json'


def agy_keys(root=ROOT):
    script = (root / 'statusline' / 'statusline-usage.sh').as_posix()
    # agy runs `sh -c`: double-quoted, with the four characters sh still expands inside quotes escaped.
    return {'statusLine': {'type': 'command',
                           'command': '"{}"'.format(re.sub(r'([\\"$`])', r'\\\1', script))}}


def apply_allow(text, entries, prev, owns_key, owns_parent):
    """apply_list_entries on `permissions.allow` of the JSON object text ('' =
    no file: nothing). `permissions` is created only to write and goes when
    flint created it (owns_parent) and flint's removal empties it. Returns
    (text, entries added, owns `allow`, owns `permissions`); a non-object
    `permissions` or a non-list `allow` is the user's: (text, None, ...).
    Nothing to add or cut: no edit, no warning (a run without a pack)."""
    if not (text and (entries or prev)):
        return text, [], False, False
    top = _top(text)
    m = max((n for n, t in enumerate(top) if t[0] == 'permissions'), default=None)  # last wins
    if m is None:
        if not entries:
            return text, [], False, False
        inner, added, _ = apply_list_entries('{}', 'allow', entries, [], False)
        text = _append(text, top, _WS.match(text).end(), '"permissions": ' + inner)
        return text, added, True, True
    value, end = top[m][2], top[m][3]
    if text[value] != '{':
        return text, None, False, False
    inner, added, owns_key = apply_list_entries(text[value:end], 'allow', entries, prev, owns_key)
    if added is None:
        return text, None, False, False
    # An earlier duplicate key would take over: then the emptied object stays.
    if owns_parent and json.loads(inner) == {} and sum(t[0] == 'permissions' for t in top) == 1:
        return _cut(text, top, m), added, False, False
    return text[:value] + inner + text[end:], added, owns_key, owns_parent


def plan_agy(texts, keys, allow, prev):
    """Set keys and the allow entries in each file of texts that exists ('' =
    absent: none), hold what prev says flint set. Returns ({path: new text},
    state record {path: {"keys": {key: value}, "allow": [...],
    "created_key": bool, "created_parent": bool}})."""
    writes, record = {}, {}
    for p, text in texts.items():
        rec = prev.get(p, {})
        new, owned = apply_keys(text, keys if text else {}, rec.get('keys', {}))
        new, added, owns_key, owns_parent = apply_allow(
            new, allow, rec.get('allow', []), rec.get('created_key', False),
            rec.get('created_parent', False))
        if added is None:
            warn('{}: `permissions` is not an object with an `allow` list; left as is'.format(p))
            added = []
        if new != text:
            writes[p] = new
        now = {'keys': owned} if owned else {}
        if added:
            now.update(allow=added, created_key=owns_key, created_parent=owns_parent)
        if now:
            record[p] = now
    return writes, record


# ── Settings: forced policy + defaults ─────────────────────────────────────────
# settings.json          forced: each top-level key is flint's. A dict value
#                        merges per sub-key (flint's sub-keys win, the user's
#                        other sub-keys stay: permissions.allow, a hand-added
#                        enabledPlugins entry); any other value is replaced.
# settings.defaults.json set only where absent, so a /model pick or a custom
#                        statusLine survives; enabledPlugins per entry, so a
#                        plugin the user disabled stays disabled.
# "${FLINT}" in any string = this clone's path.
def _subst(value, root=ROOT):
    if isinstance(value, str):
        return value.replace('${FLINT}', root.as_posix())
    if isinstance(value, list):
        return [_subst(v, root) for v in value]
    if isinstance(value, dict):
        return {k: _subst(v, root) for k, v in value.items()}
    return value


def read_json(path):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except OSError:
        return {}
    except ValueError as e:
        sys.exit('flint install: {} is not valid JSON ({})'.format(path, e))
    return {k: _subst(v) for k, v in data.items()} if isinstance(data, dict) else {}


def _leaves(value):
    """Sub-keys flint owns in a value: a dict's keys, or None (the whole value)."""
    return sorted(value) if isinstance(value, dict) else None


def apply_forced(cfg, forced, prev):
    """Write the forced keys; drop what the previous run forced and flint no
    longer ships. Returns the state record {key: sub-keys | None}."""
    for key, subs in prev.items():
        if key not in forced:
            if subs is None:
                cfg.pop(key, None)
            elif isinstance(cfg.get(key), dict):
                for sub in subs:
                    cfg[key].pop(sub, None)
        elif subs is not None and isinstance(cfg.get(key), dict):
            for sub in subs:
                if not isinstance(forced[key], dict) or sub not in forced[key]:
                    cfg[key].pop(sub, None)
    for key, value in forced.items():
        if isinstance(value, dict) and isinstance(cfg.get(key), dict):
            cfg[key].update(value)
        else:
            cfg[key] = value
    return {key: _leaves(value) for key, value in forced.items()}


PER_ENTRY = ('enabledPlugins',)   # default maps owned entry by entry


def apply_defaults(cfg, defaults, prev):
    """Set each default where absent. Returns {path: value} for the values
    flint set (path = key or key/sub-key), so a later run or --uninstall
    removes a default only while it still holds flint's value."""
    owned = {}
    for path, value in prev.items():     # drop defaults flint no longer ships
        key, _, sub = path.partition('/')
        shipped = defaults.get(key)
        per_entry = key in PER_ENTRY and isinstance(shipped, dict)
        if key in defaults and (sub in shipped if sub and per_entry else not sub and not per_entry):
            continue
        _pop_if(cfg, key, sub, value)
    for key, value in defaults.items():
        if key in PER_ENTRY and isinstance(value, dict) and \
                (key not in cfg or isinstance(cfg[key], dict)):
            cfg.setdefault(key, {})    # a dict default is owned per sub-key, always
            for sub, v in value.items():
                path = '{}/{}'.format(key, sub)
                if sub not in cfg[key] or (path in prev and cfg[key][sub] == prev[path]):
                    cfg[key][sub] = v
                    owned[path] = v
        elif key not in cfg or (key in prev and cfg[key] == prev[key]):
            cfg[key] = value
            owned[key] = value
    return owned


def _pop_if(cfg, key, sub, value):
    if sub:
        if isinstance(cfg.get(key), dict) and cfg[key].get(sub) == value:
            del cfg[key][sub]
            if not cfg[key]:
                del cfg[key]
    elif cfg.get(key) == value:
        del cfg[key]


def remove_settings(cfg, state):
    apply_forced(cfg, {}, state.get('forced', {}))
    for path, value in state.get('defaults', {}).items():
        key, _, sub = path.partition('/')
        _pop_if(cfg, key, sub, value)
    for key in [k for k, v in cfg.items() if v == {} and k in state.get('forced', {})]:
        del cfg[key]


# ── env.sh + mods ─────────────────────────────────────────────────────────────
ENV_LINE = re.compile(r'(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)')


def read_env(path):
    """{KEY: value} from `export KEY=value` lines; quotes around the value are
    dropped. Missing file -> {}."""
    env = {}
    try:
        text = path.read_text(encoding='utf-8')
    except OSError:
        return env
    for raw in text.splitlines():
        line = raw.strip()
        m = ENV_LINE.match(line) if line and not line.startswith('#') else None
        if m:
            env[m.group(1)] = m.group(2).strip().strip('"\'')
    return env


PLUGIN_DIRS = 'CLAUDE_CODE_PLUGIN_DIRS'


def _is_plugin(d):
    return (d / '.claude-plugin' / 'plugin.json').is_file()


def mod_dirs(root=ROOT):
    mods = root / 'mods'
    return [d.as_posix() for d in sorted(mods.iterdir()) if _is_plugin(d)] if mods.is_dir() else []


def apply_plugin_dirs(cfg, dirs, prev):
    """Merge flint's mod and global plugin dirs into the `:` list of CLAUDE_CODE_PLUGIN_DIRS:
    the user's entries stay, a dir flint stopped shipping leaves. `env` is
    created only to write the list, and deleted when removing it empties `env`."""
    env = cfg.get('env', {})
    if not isinstance(env, dict):      # the user's value, not flint's to edit
        return dirs
    keep = [d for d in env.get(PLUGIN_DIRS, '').split(':') if d and d not in prev]
    merged = keep + [d for d in dirs if d not in keep]
    if merged:
        cfg['env'] = env               # new only when `env` was absent
        env[PLUGIN_DIRS] = ':'.join(merged)
    elif PLUGIN_DIRS in env:
        del env[PLUGIN_DIRS]
        if not env:
            del cfg['env']
    return dirs


# ── Plugins ───────────────────────────────────────────────────────────────────
# The machine provides each plugin's binary; flint only warns when it is absent.
PLUGIN_BINARIES = {
    'typescript-lsp@claude-plugins-official': 'typescript-language-server',
    'pyright-lsp@claude-plugins-official': 'pyright',
    'ai-memory@ai-memory': 'ai-memory',
}
AI_MEMORY = 'ai-memory@ai-memory'
TOKENECONOMIZER = 'microsoft/TokenEconomizer'   # its external-plugins.txt ref
CLAUDE_TIMEOUT = 600


def claude_bin():
    return os.environ.get('FLINT_CLAUDE_BIN') or shutil.which('claude')


def _claude(claude, *args):
    try:
        return subprocess.run([claude, *args], capture_output=True, text=True,
                              timeout=CLAUDE_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(args, 1, '', str(e))


def _claude_json(claude, *args):
    try:
        data = json.loads(_claude(claude, *args).stdout)
    except ValueError:
        return []
    return [d for d in data if isinstance(d, dict)] if isinstance(data, list) else []


def _version(text):
    m = re.search(r'\d+(?:\.\d+)+', text or '')
    return tuple(int(x) for x in m.group(0).split('.')) if m else None


def _python3_version():
    py = shutil.which('python3')
    if not py:
        return None
    try:
        r = subprocess.run([py, '--version'], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return _version(r.stdout + r.stderr)


def _github_repo(markets, mkt):
    conf = markets.get(mkt) if isinstance(markets, dict) else None
    src = conf.get('source') if isinstance(conf, dict) else None
    if isinstance(src, dict) and src.get('source') == 'github' and src.get('repo'):
        return src['repo']
    return None


def apply_plugins(cfg, catalog):
    """Install each flint plugin the config leaves enabled and is missing.
    ai-memory is also updated while it is older than the machine's binary
    (the plugin must not run ahead of the server client). Needs `claude`:
    missing -> warn, the next run retries. Returns the plugins installed."""
    wanted = [p for p in catalog if cfg.get('enabledPlugins', {}).get(p) is True]
    for plugin in wanted:
        binary = PLUGIN_BINARIES.get(plugin)
        if binary and not shutil.which(binary):
            warn('{} needs `{}` on PATH; install it on this machine'.format(plugin, binary))
    if not wanted:
        return []
    claude = claude_bin()
    if not claude or not os.access(claude, os.X_OK):
        warn('claude not found on PATH; plugins not installed ({}). '
             'Re-run after installing Claude Code.'.format(', '.join(wanted)))
        return []
    installed = {p.get('id'): p.get('version') for p in
                 _claude_json(claude, 'plugin', 'list', '--json')}
    known = {m.get('name') for m in _claude_json(claude, 'plugin', 'marketplace', 'list', '--json')}
    steps = []
    for plugin in wanted:
        mkt = plugin.split('@', 1)[-1]
        repo = _github_repo(cfg.get('extraKnownMarketplaces'), mkt)
        if plugin in installed:
            if plugin == AI_MEMORY and _ai_memory_behind(installed[plugin]):
                steps.append([['plugin', 'marketplace', 'update', mkt],
                              ['plugin', 'update', plugin]])
            continue
        group = []
        if mkt not in known and repo:
            # HTTPS: owner/repo makes the CLI clone over SSH (needs known_hosts).
            group.append(['plugin', 'marketplace', 'add', 'https://github.com/{}'.format(repo)])
            known.add(mkt)
        group.append(['plugin', 'install', plugin])
        steps.append(group)
    return [group[-1][-1] for group in steps if _run(claude, group)]


def _run(claude, group):
    for step in group:
        r = _claude(claude, *step)
        if r.returncode != 0:
            warn('claude {} failed ({}); the next run retries'
                 .format(' '.join(step), (r.stderr or '').strip()[:200]))
            return False
    return True


def _ai_memory_behind(plugin_version):
    binary = shutil.which('ai-memory')
    if not binary:
        return False
    try:
        out = subprocess.run([binary, '--version'], capture_output=True, text=True,
                             timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    have, want = _version(plugin_version), _version(out)
    return bool(have and want and have < want)


# ── Plugin cache: one version per flint plugin ────────────────────────────────
# Claude Code loads skills and tools from EVERY cached version, and `plugin
# install`/`update` leave the old dir behind. For flint's own plugins only,
# keep the dir installed_plugins.json names and drop the others. No record ->
# nothing is deleted (never guess which version is live).
def _plugin_records():
    """installed_plugins.json `plugins`: id -> list of install records."""
    try:
        data = json.loads((config_dir() / 'plugins' / 'installed_plugins.json')
                          .read_text(encoding='utf-8'))['plugins']
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def dedupe_plugin_cache(catalog):
    root = config_dir() / 'plugins'
    records = _plugin_records()
    for plugin in catalog:
        entries = records.get(plugin)
        live = {Path(e['installPath']).resolve() for e in entries or []
                if isinstance(e, dict) and isinstance(e.get('installPath'), str)}
        name, _, mkt = plugin.partition('@')
        cache = root / 'cache' / mkt / name
        if not live or not cache.is_dir():
            continue
        try:
            versions = [v for v in cache.iterdir() if v.is_dir() and not v.name.startswith('.')]
            if not any(v.resolve() in live for v in versions):
                continue
            for old in versions:
                if old.resolve() not in live:
                    shutil.rmtree(str(old))
        except OSError as e:
            warn('plugin cache {}: {}'.format(cache, e))


def load_state():
    try:
        data = json.loads(state_path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _commands(hook_list):
    for entry in hook_list:
        for h in entry.get('hooks', []):
            yield h.get('command', '')


def _strip_flint(hook_list):
    return [entry for entry in hook_list
            if not any(MARKER in c for c in _commands([entry]))]


def remove(cfg):
    """Remove old flint style-hook entries from every event; foreign hooks
    untouched, an event left empty goes."""
    hooks = cfg.get('hooks')
    if isinstance(hooks, dict):
        for event, entries in list(hooks.items()):
            if isinstance(entries, list):
                kept = _strip_flint(entries)
                if kept:
                    hooks[event] = kept
                elif entries:          # emptied by flint: the event goes too
                    del hooks[event]
        if not hooks:
            del cfg['hooks']
    return cfg


def load(path):
    if not path.exists():
        return {}
    try:
        cfg = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as e:
        # Never clobber a file we can't parse — that's the user's live config.
        sys.exit('flint install: {} is not valid JSON ({}); fix it first, '
                 'nothing was changed'.format(path, e))
    if not isinstance(cfg, dict):
        sys.exit('flint install: {} is not a JSON object; fix it first, '
                 'nothing was changed'.format(path))
    return cfg


def save(path, cfg):
    write_atomic(path, json.dumps(cfg, indent=2) + '\n')


def write_atomic(path, text):
    """Atomic write; skipped when the bytes would not change (a re-run with
    nothing new leaves the file untouched). The temp file is private from
    its first byte (config can hold keys); an existing file keeps its mode."""
    if path.is_file() and path.read_bytes() == text.encode('utf-8'):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + '.', suffix='.flint-tmp')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)
    if path.is_file():
        shutil.copymode(str(path), tmp)
    os.replace(tmp, str(path))


def strip_windows(cfg):
    """Windows: drop old flint hook entries, write nothing else."""
    before = json.dumps(cfg, sort_keys=True)
    remove(cfg)
    if json.dumps(cfg, sort_keys=True) != before:
        save(settings_path(), cfg)
        print('flint: removed old style hooks from {}'.format(settings_path()))
    print('flint: Windows is unsupported; nothing else was installed or removed')


def uninstall(cfg, state):
    prev = state.get('list_entries', {})
    agy_prev = state.get('agy_keys', {})
    mcp_prev = state.get('mcp_servers', {})
    # May abort: before any write.
    writes = plan_opencode(json_texts(prev, None), {}, prev)[0]
    agy_writes = plan_agy(json_texts(agy_prev, None), {}, [], agy_prev)[0]
    mcp_writes = plan_mcp(mcp_texts(mcp_prev, []), {}, mcp_prev)[0]
    remove_settings(cfg, state)
    apply_plugin_dirs(cfg, [], state.get('plugin_dirs', []))
    save(settings_path(), remove(cfg))
    write_texts(writes)
    write_texts(agy_writes)
    write_texts(mcp_writes)
    remove_links(state.get('links', {}))
    if state_path().exists():
        state_path().unlink()
    print('flint: removed from {}'.format(config_dir()))


def install(cfg, state):
    """Settings first (policy lands even if a later step fails), then the
    state that names what flint owns, then the network/CLI steps."""
    if (Path.home() / 'flint').resolve() != ROOT:   # the one path every product's sandbox reads (#286)
        warn('clone is at {}, not ~/flint: agents, rules and skills name skill files under '
             '~/flint/skills/ and assume the clone there'.format(ROOT))
    forced = read_json(ROOT / 'settings.json')
    forced['env'] = dict(forced.get('env', {}), **read_env(ROOT / 'env.sh'))
    defaults = read_json(ROOT / 'settings.defaults.json')
    plugins = plugin_specs()
    pack = stack_pack()
    root = opencode_root()
    opencode = root if root.is_dir() else None
    oc_json = opencode / 'opencode.json' if opencode else None
    lists = state.get('list_entries', {})
    servers = pack_servers(pack)
    # Checked and planned before any write: an invalid file aborts with nothing changed.
    oc_writes, oc_record = plan_opencode(json_texts(lists, oc_json),
                                         {str(oc_json): opencode_entries()} if oc_json else {},
                                         lists, {n: {'type': 'remote', 'url': v['url']}
                                                 for n, v in servers.items()})
    mcp_prev, wanted = state.get('mcp_servers', {}), {}
    if servers:
        cc_json, agy_mcp = claude_json(), agy_mcp_config()
        # shortcut: a running Claude Code may write its in-memory copy over this edit
        # (lost update); move to `claude mcp add-json --scope user` if that bites.
        if cc_json.is_file():         # Claude Code writes it on first start
            wanted[str(cc_json)] = {n: {'type': 'http', 'url': v['url']} for n, v in servers.items()}
        else:
            warn('no {} yet: start Claude Code once, then re-run ./install.sh to register '
                 'the stack pack MCP servers'.format(cc_json))
        if any((gemini_dir() / d).is_dir() for d in AGY_PRODUCTS):
            wanted[str(agy_mcp)] = {n: {'serverUrl': v['url']} for n, v in servers.items()}
    mcp_writes, mcp_record, mcp_held = plan_mcp(mcp_texts(mcp_prev, wanted), wanted, mcp_prev)
    agy_held = mcp_held.get(str(agy_mcp_config()), [])     # a user's server gets no allow rule
    agy_json = agy_settings()
    agy_prev = state.get('agy_keys', {})
    agy_writes, agy_record = plan_agy(
        json_texts(agy_prev, agy_json if agy_json.is_file() else None), agy_keys(),
        agy_allow(pack, {n: v for n, v in servers.items() if n not in agy_held}), agy_prev)
    new_state = {
        'forced': apply_forced(cfg, forced, state.get('forced', {})),
        'plugin_dirs': apply_plugin_dirs(cfg, mod_dirs() + place_plugins(plugins)[0],
                                         state.get('plugin_dirs', [])),
        'defaults': apply_defaults(cfg, defaults, state.get('defaults', {})),
        'links': state.get('links', {}),
    }
    if oc_record:
        new_state['list_entries'] = oc_record
    if agy_record:
        new_state['agy_keys'] = agy_record
    if mcp_record:
        new_state['mcp_servers'] = mcp_record
    save(settings_path(), remove(cfg))
    save(state_path(), new_state)
    write_texts(oc_writes)   # after the state that names its entries
    write_texts(agy_writes)
    write_texts(mcp_writes)

    fetch_external(external_specs() + list(dict.fromkeys(
        ('git', ref, clone) for ref, clone, _, _ in plugins)))
    dirs, plugin_links, skipped = place_plugins(plugins)   # the fetch may add or drop some
    for msg in skipped:
        warn(msg)
    # Its hook runs the PATH python3 and silently does nothing below 3.10.
    if any(ref == TOKENECONOMIZER for ref, _, _, _ in plugins) and \
            (_python3_version() or ()) < (3, 10):
        warn('{} needs python3 >= 3.10 on PATH; below that it does nothing'
             .format(TOKENECONOMIZER))
    old_links = state.get('links', {})
    sources = link_sources(pack=pack)
    new_state['links'], held = apply_links(
        [(config_dir() / kind / name, src) for kind, name, src in sources]
        + plugin_links + agy_pairs(sources) + opencode_pairs(opencode, sources), old_links)
    remove_links({l: t for l, t in old_links.items() if l not in new_state['links']})
    if mod_dirs() + dirs != new_state['plugin_dirs']:
        new_state['plugin_dirs'] = apply_plugin_dirs(cfg, mod_dirs() + dirs,
                                                     new_state['plugin_dirs'])
        save(settings_path(), cfg)
    save(state_path(), new_state)

    catalog = list(defaults.get('enabledPlugins', {}))
    apply_plugins(cfg, catalog)
    dedupe_plugin_cache(catalog)
    print('flint: installed into {} -> {}'.format(config_dir(), ROOT))
    if held:   # a held path silently loads the user's version: say so last, where it is read
        warn(held_report(held))


def usage():
    return USAGE


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    for arg in args:
        if arg in ('--help', '-h'):
            print(usage())
            return 0
        if arg != '--uninstall':
            print('flint install: unknown argument {}\n{}'.format(arg, usage()), file=sys.stderr)
            return 2
    removing = '--uninstall' in args
    if not removing and not (ROOT / 'settings.json').is_file():
        sys.exit('flint install: settings.json not found in {} — run from the clone'
                 .format(ROOT))
    cfg = load(settings_path())
    if WINDOWS:
        strip_windows(cfg)
    else:
        (uninstall if removing else install)(cfg, load_state())
    return 0


if __name__ == '__main__':
    sys.exit(main())
