#!/usr/bin/env python3
"""Installer seam tests: end state of settings.json only, no internals.
Run: python3 test/install_test.py  (expect: PASS)"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import install  # noqa: E402


# This machine's would aim a run at its OpenCode root or its stack pack.
MACHINE_VARS = ('OPENCODE_CONFIG_DIR', 'XDG_CONFIG_HOME', 'FLINT_STACK_PACK')


def run_cli(config_dir, *args, root=ROOT, home=None, claude_bin=None, path=None,
            extra_env=None, py_flags=()):
    """install.py with a fake config dir AND a fake HOME, so no write can
    reach this machine's. Offline: no fetch of the external skills. No `claude`
    unless the test passes a stub."""
    home = str(home or Path(config_dir) / 'home')
    env = dict(os.environ, CLAUDE_CONFIG_DIR=str(config_dir), HOME=home,
               FLINT_OFFLINE='1',
               FLINT_CLAUDE_BIN=claude_bin or str(Path(config_dir) / 'no-claude'))
    for var in MACHINE_VARS:
        env.pop(var, None)
    env.update(extra_env or {})
    if path is not None:
        env['PATH'] = str(path)
    return subprocess.run([sys.executable, *py_flags, str(Path(root) / 'install.py'), *args],
                          env=env, capture_output=True, text=True)


def make_clone(parent):
    """A throwaway copy of this repo, for tests that edit flint's own files."""
    dst = Path(parent) / 'clone'
    shutil.copytree(ROOT, dst, symlinks=True,
                    ignore=shutil.ignore_patterns('.git', '.cache', '__pycache__'))
    return dst


def snapshot(config_dir):
    """Every path under the config dir -> file bytes or link target."""
    out = {}
    for p in sorted(Path(config_dir).rglob('*')):
        rel = str(p.relative_to(config_dir))
        if p.is_symlink():
            out[rel] = 'link:' + os.readlink(p)
        elif p.is_file():
            out[rel] = p.read_bytes()
    return out


def test_install_forces_policy_and_keeps_user_choices():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'settings.json').write_text(json.dumps({
            'model': 'sonnet',                                   # a user /model pick
            'permissions': {'allow': ['Bash(make *)'], 'defaultMode': 'default',
                            'deny': ['WebFetch', 'WebSearch']},  # left by an install before ADR 0012
            'enabledPlugins': {'typescript-lsp@claude-plugins-official': False},
        }))
        assert run_cli(d).returncode == 0
        cfg = read_settings(d)
        perms = cfg['permissions']
        assert perms['defaultMode'] == 'auto'                    # forced (ADR 0013)
        assert not {'WebFetch', 'WebSearch'} & set(perms['deny'])  # ADR 0012: native web tools back
        assert not {'ListAgents', 'ExitPlanMode'} & set(perms['deny'])  # epic #208 item 19
        assert 'EnterPlanMode' in perms['deny']
        # ADR 0006 Decision 2 (no longer required, kept as a record; ADR 0006 deprecated by ADR 0014).
        assert not [r for r in perms['deny'] + perms.get('ask', []) if r.split('(', 1)[0] in ('Bash', 'Edit', 'Read')]
        assert perms.get('blockReadsOutsideWorkingDirectories') is not True
        assert 'PermissionRequest' not in cfg.get('hooks', {})
        mod_files = [p for p in (ROOT / 'mods').rglob('*') if p.is_file() and 'types' not in p.parts]
        assert not [p for p in mod_files if 'PermissionRequest' in p.read_text(encoding='utf-8')]
        assert perms['allow'] == ['Bash(make *)']               # user key in a forced dict
        assert cfg['autoUpdatesChannel'] == 'stable'
        for gone in ('enableAllProjectMcpServers', 'disableRemoteControl'):
            assert gone not in cfg, gone
        assert cfg['disableBundledSkills'] is True
        assert cfg['syncClaudeAiSkills'] is False
        assert not {'agents-md@builtin', 'cc-plugin-agents-md@builtin'} & set(cfg['enabledPlugins'])
        assert cfg['enabledPlugins']['cc-plugin-plugin-authoring@builtin'] is False
        # Plugin skills ignore skillOverrides: humanizer is an external skill for this.
        assert cfg['skillOverrides'] == {'chrome-extensions': 'off', 'humanizer': 'name-only'}
        assert cfg['model'] == 'sonnet'                          # default, user wins
        assert cfg['fallbackModel'] == ['sonnet']                # default, absent before
        assert cfg['outputStyle'] == 'ACF'
        assert cfg['enabledPlugins']['typescript-lsp@claude-plugins-official'] is False
        assert cfg['enabledPlugins']['ai-memory@ai-memory'] is True
        assert cfg['extraKnownMarketplaces']['ai-memory']['source']['repo'] == 'akitaonrails/ai-memory'
        sl = cfg['statusLine']['command']
        assert sl == '"{}/statusline/statusline-usage.sh"'.format(ROOT.as_posix()), sl


def test_forced_auto_mode_adds_flint_rules_to_the_classifier_defaults():
    # Epic #208 item 18, ADR 0013: auto is the default mode, after the #217 trial.
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'settings.json').write_text(json.dumps({
            'autoMode': {'soft_deny': ['$defaults', 'a rule the user wrote']},
        }))
        assert run_cli(d).returncode == 0
        cfg = read_settings(d)
        assert cfg['permissions']['defaultMode'] == 'auto'
        auto = cfg['autoMode']
        labels = {k: [rule.split(':', 1)[0] for rule in auto[k][1:]] for k in ('environment', 'allow')}
        assert auto['environment'][0] == '$defaults'
        assert labels['environment'] == [
            'Organization', 'Source control', 'Repository visibility', 'Host containment',
            'Key internal services', 'Org-specific CLIs', 'CI/CD deploy targets',
            'Sensitive data locations & audiences']
        assert auto['allow'][0] == '$defaults'
        assert labels['allow'] == [
            'Merge Without Review exception', 'External System Writes exception',
            'Git Destructive exception']
        # The user's own rules stay; flint never sets a deny list (one without
        # "$defaults" would drop the built-in blocks).
        assert auto['soft_deny'] == ['$defaults', 'a rule the user wrote']
        assert 'hard_deny' not in auto


HERDR_HOOK = {'matcher': '', 'hooks': [{'type': 'command',
              'command': 'herdr integration hook claude SessionStart'}]}
USER_SETTINGS = {
    'model': 'sonnet',
    'hooks': {'SessionStart': [HERDR_HOOK]},
    'permissions': {'allow': ['Bash(make *)']},
    'env': {'MY_VAR': '1'},
}


def test_second_install_changes_no_byte():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'settings.json').write_text(json.dumps(USER_SETTINGS))
        assert run_cli(d).returncode == 0
        first = snapshot(d)
        assert run_cli(d).returncode == 0
        assert snapshot(d) == first


CLONE_WARN = 'not ~/flint: agents, rules and skills name skill files under ~/flint/skills/'


def test_a_clone_outside_home_flint_warns_and_one_at_home_flint_does_not():
    with tempfile.TemporaryDirectory() as d:
        clone, home, cfg = make_clone(d).resolve(), agy_home(d), Path(d) / 'cfg'
        r = run_cli(cfg, root=clone, home=home)
        assert r.returncode == 0 and r.stderr.count(CLONE_WARN) == 1, r.stderr
        assert 'clone is at {}, '.format(clone) in r.stderr
        (home / 'flint').symlink_to(clone)                  # resolved paths compared
        r = run_cli(cfg, root=clone, home=home)
        assert r.returncode == 0 and CLONE_WARN not in r.stderr, r.stderr
        plugin = clone / '.cache' / 'antigravity' / 'flint'
        first = (snapshot(cfg), snapshot(home), snapshot(plugin))
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        assert (snapshot(cfg), snapshot(home), snapshot(plugin)) == first
        (home / 'flint').unlink()
        clone.rename(home / 'flint')                        # the clone itself at ~/flint
        r = run_cli(cfg, root=home / 'flint', home=home)
        assert r.returncode == 0 and CLONE_WARN not in r.stderr, r.stderr


def test_uninstall_leaves_only_what_was_there_before():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'settings.json').write_text(json.dumps(USER_SETTINGS))
        run_cli(d)
        r = run_cli(d, '--uninstall')
        assert r.returncode == 0, r.stderr
        assert read_settings(d) == USER_SETTINGS
        assert sorted(snapshot(d)) == ['settings.json']


def test_help_prints_usage_and_touches_nothing():
    for flag in ('--help', '-h'):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'settings.json').write_text('{"model": "sonnet"}')
            before = snapshot(d)
            r = run_cli(d, flag)
            assert r.returncode == 0, flag
            assert 'install.py --uninstall' in r.stdout, flag
            assert r.stderr == '', flag
            assert snapshot(d) == before, flag


def test_an_unknown_argument_exits_2_and_touches_nothing():
    for args in (('--bogus',), ('--uninstall', 'x')):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'settings.json').write_text('{"model": "sonnet"}')
            before = snapshot(d)
            r = run_cli(d, *args)
            assert r.returncode == 2, args
            assert r.stderr.startswith('flint install: unknown argument {}\n'.format(args[-1])), args
            assert 'install.py --uninstall' in r.stderr, args
            assert r.stdout == '', args
            assert snapshot(d) == before, args


def test_help_and_an_unknown_argument_do_not_need_docstrings():
    # python3 -OO strips __doc__: usage must not come from it.
    for args in (('--help',), ('--bogus',)):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'settings.json').write_text('{"model": "sonnet"}')
            before = snapshot(d)
            plain = run_cli(d, *args)
            stripped = run_cli(d, *args, py_flags=('-OO',))
            assert stripped.returncode == plain.returncode, (args, stripped.stderr)
            assert (stripped.stdout, stripped.stderr) == (plain.stdout, plain.stderr), args
            assert snapshot(d) == before, args


def test_what_flint_stops_shipping_leaves_the_config_dir():
    with tempfile.TemporaryDirectory() as d:
        clone = make_clone(d)
        cfg_dir = Path(d) / 'cfg'
        assert run_cli(cfg_dir, root=clone).returncode == 0
        assert (cfg_dir / 'skills' / 'tdd').is_symlink()
        cfg = read_settings(cfg_dir)
        cfg['fallbackModel'] = ['opus']               # user edits a default
        (cfg_dir / 'settings.json').write_text(json.dumps(cfg))

        shutil.rmtree(str(clone / 'skills' / 'tdd'))
        forced = json.loads((clone / 'settings.json').read_text())
        del forced['autoUpdatesChannel']
        del forced['enabledPlugins']['cc-plugin-plugin-authoring@builtin']
        (clone / 'settings.json').write_text(json.dumps(forced))
        defaults = json.loads((clone / 'settings.defaults.json').read_text())
        del defaults['outputStyle'], defaults['fallbackModel']
        (clone / 'settings.defaults.json').write_text(json.dumps(defaults))

        assert run_cli(cfg_dir, root=clone).returncode == 0
        cfg = read_settings(cfg_dir)
        assert not (cfg_dir / 'skills' / 'tdd').exists()
        assert (cfg_dir / 'skills' / 'tdd').is_symlink() is False
        assert 'autoUpdatesChannel' not in cfg
        assert 'cc-plugin-plugin-authoring@builtin' not in cfg['enabledPlugins']
        assert cfg['enabledPlugins']['ai-memory@ai-memory'] is True  # default entry stays
        assert 'outputStyle' not in cfg
        assert cfg['fallbackModel'] == ['opus']        # the user's value stays


def test_an_upgrade_prunes_the_keys_flint_stopped_forcing():
    """An install from the settings before epic #208 (the live machine), then
    one from this repo: what flint forced and no longer ships leaves."""
    with tempfile.TemporaryDirectory() as d:
        clone = make_clone(d)
        cfg_dir = Path(d) / 'cfg'
        forced = json.loads((clone / 'settings.json').read_text())
        forced['permissions']['deny'] += ['ListAgents', 'ExitPlanMode']
        forced.update(enableAllProjectMcpServers=False, disableRemoteControl=True,
                      autoUpdatesChannel='latest')
        forced['enabledPlugins'].update({'agents-md@builtin': False,
                                         'cc-plugin-agents-md@builtin': False})
        (clone / 'settings.json').write_text(json.dumps(forced))
        defaults = json.loads((clone / 'settings.defaults.json').read_text())
        defaults['fallbackModel'] = ['opus', 'sonnet']
        (clone / 'settings.defaults.json').write_text(json.dumps(defaults))
        assert run_cli(cfg_dir, root=clone).returncode == 0

        assert run_cli(cfg_dir).returncode == 0         # this repo's settings
        cfg = read_settings(cfg_dir)
        assert not {'ListAgents', 'ExitPlanMode'} & set(cfg['permissions']['deny'])
        assert 'enableAllProjectMcpServers' not in cfg
        assert 'disableRemoteControl' not in cfg
        assert not {'agents-md@builtin', 'cc-plugin-agents-md@builtin'} & set(cfg['enabledPlugins'])
        assert cfg['autoUpdatesChannel'] == 'stable'
        assert cfg['fallbackModel'] == ['sonnet']      # flint's old default, so flint's to change


def test_a_users_own_file_is_never_replaced_by_a_link():
    with tempfile.TemporaryDirectory() as d:
        mine = Path(d) / 'rules' / 'rules.md'
        mine.parent.mkdir(parents=True)
        mine.write_text('my rules')
        r = run_cli(d)
        assert r.returncode == 0
        assert not mine.is_symlink() and mine.read_text() == 'my rules'
        assert 'rules.md' in r.stderr
        run_cli(d, '--uninstall')
        assert mine.read_text() == 'my rules'


def test_env_sh_reaches_settings_env_and_a_plain_shell():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'settings.json').write_text(json.dumps(
            {'env': {'MY_VAR': '1', 'CLAUDE_CODE_PLUGIN_DIRS': '/mine/mod'}}))
        assert run_cli(d).returncode == 0
        env = read_settings(d)['env']
        # Agent Firecrawl and ai-memory URLs = silicon-valley ~/.bashrc, not flint.
        assert 'FIRECRAWL_API_URL' not in env
        assert 'AI_MEMORY_SERVER_URL' not in env
        assert env['CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC'] == '1'
        assert env['BASH_MAX_TIMEOUT_MS'] == '240000'
        assert env['ENABLE_TOOL_SEARCH'] == 'true'
        assert env['CLAUDE_CODE_ENABLE_PROMPT_SUGGESTION'] == 'false'
        assert env['DISABLE_TELEMETRY'] == '1'
        assert env['CLAUDE_CODE_FORK_SUBAGENT'] == '0'
        assert env['ANTIGRAVITY_DISABLE_EMBEDDED_RIPGREP'] == 'true'   # agy: system rg (#249)
        # Claude Code defaults: auto-compact, subagent auto-background, MCP description
        # limits, the dangerous-rm prompt (epic #208); updates (DISABLE_UPDATES, dropped earlier).
        for gone in ('DISABLE_AUTO_COMPACT', 'CLAUDE_AUTO_BACKGROUND_TASKS',
                     'CLAUDE_CODE_MAX_MCP_DESCRIPTION_LENGTH',
                     'CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS', 'DISABLE_UPDATES'):
            assert gone not in env, gone
        assert env['MY_VAR'] == '1'
        dirs = env['CLAUDE_CODE_PLUGIN_DIRS'].split(':')
        shipped = sorted(p.parent.parent.as_posix() for p in (ROOT / 'mods').glob('*/.claude-plugin/plugin.json'))
        assert shipped and dirs[:len(shipped) + 1] == ['/mine/mod', *shipped]
        # external plugins this clone already fetched follow the mods
        assert all(x.startswith((ROOT / '.cache' / 'plugins').as_posix()) for x in dirs[len(shipped) + 1:])
        out = subprocess.run(['sh', '-c', '. "$1" && printf %s "$CLAUDE_CODE_FORK_SUBAGENT"',
                              'sh', str(ROOT / 'env.sh')],
                             capture_output=True, text=True).stdout
        assert out == env['CLAUDE_CODE_FORK_SUBAGENT']
        run_cli(d, '--uninstall')
        assert read_settings(d)['env'] == {'MY_VAR': '1',
                                           'CLAUDE_CODE_PLUGIN_DIRS': '/mine/mod'}


def test_a_key_dropped_from_env_sh_leaves_settings_env():
    with tempfile.TemporaryDirectory() as d:
        clone = make_clone(d)
        cfg_dir = Path(d) / 'cfg'
        run_cli(cfg_dir, root=clone)
        env_sh = clone / 'env.sh'
        env_sh.write_text(''.join(l for l in env_sh.read_text().splitlines(True)
                                  if 'CLAUDE_CODE_FORK_SUBAGENT' not in l))
        run_cli(cfg_dir, root=clone)
        env = read_settings(cfg_dir)['env']
        assert 'CLAUDE_CODE_FORK_SUBAGENT' not in env and 'BASH_MAX_TIMEOUT_MS' in env


def test_tokeneconomizer_setup_reaches_the_claude_env():
    with tempfile.TemporaryDirectory() as d:
        run_cli(d)
        env = read_settings(d)['env']
        assert env['TE_TOOLPRUNE'] == 'off'                     # loop guard only
        assert not {'TE_TOOLPRUNE_PROTECT', 'TE_MICROSKILLS', 'TE_HISTORY_IMPORT'} & set(env)


def fake_claude(parent, installed=(), version='1.0.0'):
    """A `claude` stub: logs each call, answers the two list calls with JSON."""
    log = Path(parent) / 'claude.log'
    plugins = json.dumps([{'id': i, 'version': version} for i in installed])
    mkts = json.dumps([{'name': i.split('@')[1]} for i in installed])
    stub = Path(parent) / 'claude'
    stub.write_text('#!/bin/sh\n'
                    'echo "$*" >> "{log}"\n'
                    'case "$*" in\n'
                    "  'plugin list --json') echo '{p}' ;;\n"
                    "  'plugin marketplace list --json') echo '{m}' ;;\n"
                    'esac\n'.format(log=log, p=plugins, m=mkts))
    stub.chmod(0o755)
    return str(stub), log


CATALOG = ['typescript-lsp@claude-plugins-official', 'pyright-lsp@claude-plugins-official',
           'ai-memory@ai-memory']


def test_install_adds_the_marketplace_and_installs_the_catalog():
    with tempfile.TemporaryDirectory() as d:
        stub, log = fake_claude(d)
        assert run_cli(d, claude_bin=stub).returncode == 0
        calls = log.read_text().splitlines()
        assert 'plugin marketplace add https://github.com/akitaonrails/ai-memory' in calls
        assert not any('okeneconomizer' in c for c in calls)   # external plugin now
        for plugin in CATALOG:
            assert 'plugin install {}'.format(plugin) in calls
        assert not any('builtin' in c for c in calls)


def fake_bin(parent, name, output):
    d = Path(parent) / 'bin'
    d.mkdir(exist_ok=True)
    b = d / name
    b.write_text('#!/bin/sh\necho "{}"\n'.format(output))
    b.chmod(0o755)
    return d


def test_installed_plugins_are_left_alone():
    with tempfile.TemporaryDirectory() as d:
        stub, log = fake_claude(d, installed=CATALOG, version='3.2.4')
        r = run_cli(d, claude_bin=stub, path=fake_bin(d, 'ai-memory', 'ai-memory 3.2.4'))
        assert r.returncode == 0, r.stderr
        calls = log.read_text().splitlines()
        assert [c for c in calls if 'list' not in c] == []


def test_ai_memory_plugin_follows_a_newer_binary():
    with tempfile.TemporaryDirectory() as d:
        stub, log = fake_claude(d, installed=CATALOG, version='3.2.4')
        run_cli(d, claude_bin=stub, path=fake_bin(d, 'ai-memory', 'ai-memory 3.3.0'))
        calls = [c for c in log.read_text().splitlines() if 'list' not in c]
        assert calls == ['plugin marketplace update ai-memory',
                         'plugin update ai-memory@ai-memory']


def test_a_missing_plugin_binary_is_named():
    with tempfile.TemporaryDirectory() as d:
        r = run_cli(d, path=fake_bin(d, 'pyright', ''))
        assert 'typescript-language-server' in r.stderr
        assert '`ai-memory`' in r.stderr
        assert '`pyright`' not in r.stderr


def test_tokeneconomizer_warns_when_python3_is_older_than_3_10():
    with tempfile.TemporaryDirectory() as d:
        r = run_cli(d, path=fake_bin(d, 'python3', 'Python 3.9.6'))
        assert 'microsoft/TokenEconomizer needs python3 >= 3.10' in r.stderr
    with tempfile.TemporaryDirectory() as d:
        r = run_cli(d, path=fake_bin(d, 'python3', 'Python 3.15.0'))
        assert 'python3 >= 3.10' not in r.stderr
    with tempfile.TemporaryDirectory() as d:          # no entry, no warning
        clone = plugin_clone(d, [], plugins=())
        r = run_cli(Path(d) / 'cfg', root=clone, path=fake_bin(d, 'python3', 'Python 3.9.6'))
        assert 'python3 >= 3.10' not in r.stderr


def test_tokeneconomizer_marketplace_entries_flint_set_leave_the_config():
    with tempfile.TemporaryDirectory() as d:
        clone = make_clone(d)
        cfg_dir = Path(d) / 'cfg'
        forced = json.loads((clone / 'settings.json').read_text())
        forced['extraKnownMarketplaces']['tokeneconomizer'] = {
            'source': {'source': 'github', 'repo': 'microsoft/TokenEconomizer'}}
        (clone / 'settings.json').write_text(json.dumps(forced))
        defaults = json.loads((clone / 'settings.defaults.json').read_text())
        defaults['enabledPlugins']['tokeneconomizer@tokeneconomizer'] = True
        (clone / 'settings.defaults.json').write_text(json.dumps(defaults))
        run_cli(cfg_dir, root=clone)                    # the pre-#111 install
        assert read_settings(cfg_dir)['enabledPlugins']['tokeneconomizer@tokeneconomizer']
        for f in ('settings.json', 'settings.defaults.json'):
            shutil.copy(str(ROOT / f), str(clone / f))
        assert run_cli(cfg_dir, root=clone).returncode == 0
        cfg = read_settings(cfg_dir)
        assert 'tokeneconomizer' not in cfg['extraKnownMarketplaces']
        assert 'tokeneconomizer@tokeneconomizer' not in cfg['enabledPlugins']
        assert cfg['env']['TE_TOOLPRUNE'] == 'off'


def test_a_plugin_the_user_disabled_is_not_installed():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'settings.json').write_text(json.dumps(
            {'enabledPlugins': {'pyright-lsp@claude-plugins-official': False}}))
        stub, log = fake_claude(d)
        run_cli(d, claude_bin=stub)
        assert 'plugin install pyright-lsp@claude-plugins-official' not in log.read_text()


def test_missing_claude_warns_and_still_succeeds():
    with tempfile.TemporaryDirectory() as d:
        r = run_cli(d)
        assert r.returncode == 0
        assert 'claude not found' in r.stderr


def test_fetched_external_skills_are_linked_and_pruned_with_the_cache():
    with tempfile.TemporaryDirectory() as d:
        clone = make_clone(d)
        gapi = clone / '.cache' / 'git' / 'google-apis-cli' / 'skills' / 'gapi'
        qb = clone / '.cache' / 'npm' / 'qb' / 'package' / 'skills' / 'quickbooks-epic'
        for s in (gapi, qb):
            s.mkdir(parents=True)
            (s / 'SKILL.md').write_text('---\nname: x\n---\n')
        cfg_dir = Path(d) / 'cfg'
        assert run_cli(cfg_dir, root=clone).returncode == 0
        assert (cfg_dir / 'skills' / 'gapi').resolve() == gapi.resolve()
        assert (cfg_dir / 'skills' / 'quickbooks-epic').resolve() == qb.resolve()
        shutil.rmtree(str(gapi))
        run_cli(cfg_dir, root=clone)
        assert not (cfg_dir / 'skills' / 'gapi').is_symlink()


def test_a_git_source_with_a_root_skill_is_linked_by_its_repo_name():
    with tempfile.TemporaryDirectory() as d:
        clone = make_clone(d)
        cache = clone / '.cache' / 'git'
        root_skill = cache / 'humanizer'
        nested = cache / 'google-apis-cli' / 'skills' / 'gapi'
        local_twin = cache / 'tdd'                      # a flint skill has that name
        for s in (root_skill, nested, local_twin):
            s.mkdir(parents=True)
            (s / 'SKILL.md').write_text('---\nname: x\n---\n')
        cfg_dir = Path(d) / 'cfg'
        r = run_cli(cfg_dir, root=clone)
        assert r.returncode == 0, r.stderr
        assert (cfg_dir / 'skills' / 'humanizer').resolve() == root_skill.resolve()
        assert (cfg_dir / 'skills' / 'gapi').resolve() == nested.resolve()
        assert (cfg_dir / 'skills' / 'tdd').resolve() == (clone / 'skills' / 'tdd').resolve()
        assert 'external skill tdd shadowed by the local one' in r.stderr


def test_a_cached_clone_follows_a_repo_moved_to_another_owner():
    with tempfile.TemporaryDirectory() as d:
        dst = Path(d) / 'cli'
        (dst / '.git').mkdir(parents=True)
        log = Path(d) / 'git.log'
        b = fake_bin(d, 'git', '')
        (b / 'git').write_text('#!/bin/sh\necho "$@" >> "{}"\n'.format(log))
        old = os.environ['PATH']
        os.environ['PATH'] = '{}{}{}'.format(b, os.pathsep, old)
        try:
            install.fetch_external([('git', 'new-owner/cli', dst)])
        finally:
            os.environ['PATH'] = old
        calls = log.read_text().splitlines()
        assert calls[0] == '-C {} remote set-url origin https://github.com/new-owner/cli.git'.format(dst)
        assert calls[1] == '-C {} pull --ff-only -q'.format(dst)


def test_external_skills_list_names_the_six_sources():
    lines = [l.split() for l in (ROOT / 'external-skills.txt').read_text().splitlines()
             if l.strip() and not l.startswith('#')]
    assert lines == [['git', 'siliconvalley-setup/bing-webmaster-cli'],
                     ['git', 'siliconvalley-setup/google-apis-cli'],
                     ['git', 'siliconvalley-setup/dataforseo-cli'],
                     ['npm', '@reallroboto/qb'],
                     ['git', 'GoogleChrome/modern-web-guidance'],
                     ['git', 'blader/humanizer']]


def plugin_clone(d, lines, plugins=('o/repo',)):
    """A clone whose external-plugins.txt holds `lines`; each repo in `plugins`
    already fetched into .cache/plugins/<repo>/ with a manifest and a skill."""
    clone = make_clone(d)
    (clone / 'external-plugins.txt').write_text('# comment\n\n' + '\n'.join(lines) + '\n')
    for ref in plugins:
        repo, _, sub = ref.partition(':')
        p = clone / '.cache' / 'plugins' / repo.rsplit('/', 1)[-1] / sub
        (p / '.claude-plugin').mkdir(parents=True)
        (p / '.claude-plugin' / 'plugin.json').write_text('{"name": "x"}')
        (p / 'skills' / 'plugskill').mkdir(parents=True)
        (p / 'skills' / 'plugskill' / 'SKILL.md').write_text('---\nname: plugskill\n---\n')
    return clone


def test_a_global_external_plugin_loads_in_place_from_the_cache():
    with tempfile.TemporaryDirectory() as d:
        clone = plugin_clone(d, ['git o/repo:sub/dir global'], plugins=('o/repo:sub/dir',))
        cfg_dir = Path(d) / 'cfg'
        assert run_cli(cfg_dir, root=clone).returncode == 0
        dirs = read_settings(cfg_dir)['env']['CLAUDE_CODE_PLUGIN_DIRS'].split(':')
        assert (clone.resolve() / '.cache/plugins/repo/sub/dir').as_posix() in dirs
        assert not (cfg_dir / 'skills' / 'plugskill').exists()
        (clone / 'external-plugins.txt').write_text('')
        run_cli(cfg_dir, root=clone)
        assert 'repo/sub/dir' not in read_settings(cfg_dir)['env']['CLAUDE_CODE_PLUGIN_DIRS']


def test_a_project_external_plugin_is_linked_into_that_project_only():
    with tempfile.TemporaryDirectory() as d:
        project = Path(d) / 'proj'
        project.mkdir()
        clone = plugin_clone(d, ['git o/repo {}'.format(project)])
        cfg_dir = Path(d) / 'cfg'
        assert run_cli(cfg_dir, root=clone).returncode == 0
        link = project / '.claude' / 'skills' / 'repo'
        assert link.is_symlink() and link.resolve() == (clone / '.cache/plugins/repo').resolve()
        assert str(link) in json.loads((cfg_dir / '.flint-state.json').read_text())['links']
        assert 'repo' not in read_settings(cfg_dir)['env']['CLAUDE_CODE_PLUGIN_DIRS']
        assert not (cfg_dir / 'skills' / 'plugskill').exists()
        (clone / 'external-plugins.txt').write_text('')
        run_cli(cfg_dir, root=clone)
        assert not link.is_symlink() and (project / '.claude' / 'skills').is_dir()


def test_uninstall_drops_external_plugin_links_and_dirs():
    with tempfile.TemporaryDirectory() as d:
        project = Path(d) / 'proj'
        project.mkdir()
        clone = plugin_clone(d, ['git o/repo {}'.format(project), 'git o/glob global'],
                             plugins=('o/repo', 'o/glob'))
        cfg_dir = Path(d) / 'cfg'
        run_cli(cfg_dir, root=clone)
        assert run_cli(cfg_dir, '--uninstall', root=clone).returncode == 0
        assert not (project / '.claude' / 'skills' / 'repo').is_symlink()
        assert 'CLAUDE_CODE_PLUGIN_DIRS' not in read_settings(cfg_dir).get('env', {})


def test_a_user_file_at_a_project_plugin_link_survives():
    with tempfile.TemporaryDirectory() as d:
        project = Path(d) / 'proj'
        mine = project / '.claude' / 'skills' / 'repo'
        mine.mkdir(parents=True)
        clone = plugin_clone(d, ['git o/repo {}'.format(project)])
        r = run_cli(Path(d) / 'cfg', root=clone)
        assert r.returncode == 0 and not mine.is_symlink() and mine.is_dir()
        assert str(mine) in r.stderr


def test_an_external_plugin_without_manifest_or_target_is_skipped():
    with tempfile.TemporaryDirectory() as d:
        missing = Path(d) / 'no-such-project'
        clone = plugin_clone(d, ['git o/bare global', 'git o/repo {}'.format(missing),
                                 'git o/repo relative/path', 'npm o/repo global'])
        (clone / '.cache/plugins/bare').mkdir(parents=True)
        cfg_dir = Path(d) / 'cfg'
        r = run_cli(cfg_dir, root=clone)
        assert r.returncode == 0, r.stderr
        assert 'o/bare: no .claude-plugin/plugin.json' in r.stderr
        assert 'target {} is not a dir'.format(missing) in r.stderr
        assert r.stderr.count('bad line') == 2
        assert not missing.exists()
        assert 'bare' not in read_settings(cfg_dir)['env']['CLAUDE_CODE_PLUGIN_DIRS']


def test_a_plugin_fetched_on_the_first_run_loads_on_that_run():
    with tempfile.TemporaryDirectory() as d:
        clone = make_clone(d)
        (clone / 'external-plugins.txt').write_text('git o/fresh:plugin global\n')
        (clone / 'external-skills.txt').write_text('')
        bin_dir = Path(d) / 'bin'
        bin_dir.mkdir()
        (bin_dir / 'git').write_text(          # `git clone ... <dst>`: dst = last arg
            '#!/bin/sh\nfor a; do dst=$a; done\n'
            '/bin/mkdir -p "$dst/plugin/.claude-plugin" && echo {} > "$dst/plugin/.claude-plugin/plugin.json"\n')
        (bin_dir / 'git').chmod(0o755)
        cfg_dir = Path(d) / 'cfg'
        r = run_cli(cfg_dir, root=clone, path=bin_dir, extra_env={'FLINT_OFFLINE': ''})
        assert r.returncode == 0, r.stderr
        dirs = read_settings(cfg_dir)['env']['CLAUDE_CODE_PLUGIN_DIRS'].split(':')
        assert (clone.resolve() / '.cache/plugins/fresh/plugin').as_posix() in dirs
        state = json.loads((cfg_dir / '.flint-state.json').read_text())
        assert state['plugin_dirs'] == dirs


def test_an_upgrade_moves_humanizer_to_a_skill_and_drops_marketingskills():
    """The live machine: humanizer was a global plugin, marketingskills a
    project plugin in aviato (stand-in project here). One run of this repo's
    lists unloads both and links humanizer as a skill."""
    with tempfile.TemporaryDirectory() as d:
        aviato = Path(d) / 'aviato'
        aviato.mkdir()
        clone = plugin_clone(d, ['git coreyhaines31/marketingskills {}'.format(aviato),
                                 'git blader/humanizer global'],
                             plugins=('coreyhaines31/marketingskills', 'blader/humanizer'))
        cfg_dir = Path(d) / 'cfg'
        assert run_cli(cfg_dir, root=clone).returncode == 0
        link = aviato / '.claude' / 'skills' / 'marketingskills'
        assert link.is_symlink()
        assert 'plugins/humanizer' in read_settings(cfg_dir)['env']['CLAUDE_CODE_PLUGIN_DIRS']

        for f in ('external-plugins.txt', 'external-skills.txt'):
            shutil.copy(str(ROOT / f), str(clone / f))
        skill = clone / '.cache' / 'git' / 'humanizer'   # what the fetch of the new line brings
        skill.mkdir(parents=True)
        (skill / 'SKILL.md').write_text('---\nname: humanizer\n---\n')
        assert run_cli(cfg_dir, root=clone).returncode == 0
        assert not link.is_symlink() and (aviato / '.claude' / 'skills').is_dir()
        assert 'humanizer' not in read_settings(cfg_dir)['env']['CLAUDE_CODE_PLUGIN_DIRS']
        assert (cfg_dir / 'skills' / 'humanizer').resolve() == skill.resolve()
        assert str(link) not in json.loads((cfg_dir / '.flint-state.json').read_text())['links']


def test_external_plugins_list_shipped_lines():
    lines = [l.split() for l in (ROOT / 'external-plugins.txt').read_text().splitlines()
             if l.strip() and not l.startswith('#')]
    assert lines == [['git', 'microsoft/TokenEconomizer:plugin', 'global']]


def test_an_old_token_link_state_is_ignored():
    """ai-memory 3.7.x manages its own auth-token; flint stopped linking it
    (epic #208 item 44). An old state value neither fails nor touches the link."""
    for shape in ('path', True, False):           # the values older runs wrote
        with tempfile.TemporaryDirectory() as d:
            home = Path(d) / 'home'
            secret = home / '.config' / 'ai-memory-auth-token'
            secret.parent.mkdir(parents=True)
            secret.write_text('tok')
            link = home / '.local' / 'share' / 'ai-memory' / 'auth-token'  # where True put it
            link.parent.mkdir(parents=True)
            link.symlink_to(secret)
            old = str(link) if shape == 'path' else shape
            (Path(d) / '.flint-state.json').write_text(json.dumps({'ai_memory_link': old}))
            r = run_cli(d, home=home)
            assert r.returncode == 0, (old, r.stderr)
            assert 'ai_memory_link' not in json.loads((Path(d) / '.flint-state.json').read_text())
            assert run_cli(d, '--uninstall', home=home).returncode == 0, old
            assert link.is_symlink() and secret.read_text() == 'tok', old


def _cache(d, mkt, name, versions):
    plug = Path(d) / 'plugins' / 'cache' / mkt / name
    for v in versions:
        (plug / v).mkdir(parents=True)
    return plug


def test_only_the_loaded_version_of_a_flint_plugin_is_kept():
    with tempfile.TemporaryDirectory() as d:
        plug = _cache(d, 'ai-memory', 'ai-memory', ('1.0.0', '1.2.0', '0397d7d88fa6'))
        (Path(d) / 'plugins' / 'installed_plugins.json').write_text(json.dumps(
            {'plugins': {'ai-memory@ai-memory': [{'installPath': str(plug / '1.0.0') + '/'}]}}))
        run_cli(d)
        assert sorted(x.name for x in plug.iterdir()) == ['1.0.0']


def test_cache_of_other_plugins_or_without_a_record_is_untouched():
    with tempfile.TemporaryDirectory() as d:
        other = _cache(d, 'mkt', 'p', ('1.0.0', '1.2.0'))
        flint = _cache(d, 'ai-memory', 'ai-memory', ('1.0.0', '1.2.0'))
        (Path(d) / 'plugins' / 'installed_plugins.json').write_text(json.dumps(
            {'plugins': {'p@mkt': [{'installPath': str(other / '1.2.0')}]}}))
        run_cli(d)
        assert sorted(x.name for x in other.iterdir()) == ['1.0.0', '1.2.0']
        assert sorted(x.name for x in flint.iterdir()) == ['1.0.0', '1.2.0']


def test_a_link_the_user_repointed_survives_uninstall():
    with tempfile.TemporaryDirectory() as d:
        run_cli(d)
        link = Path(d) / 'rules' / 'rules.md'
        mine = Path(d) / 'mine.md'
        mine.write_text('x')
        link.unlink()
        link.symlink_to(mine)
        run_cli(d)
        assert os.readlink(str(link)) == str(mine)
        run_cli(d, '--uninstall')
        assert os.readlink(str(link)) == str(mine)


HELD = 'flint: WARN: your paths hold these flint links'


def test_paths_the_user_holds_end_the_run_in_one_block():
    with tempfile.TemporaryDirectory() as d:
        agents = Path(d) / 'home' / '.agents' / 'skills'
        for name in ('tdd', 'handoff'):
            (agents / name).mkdir(parents=True)
            (Path(d) / 'skills').mkdir(exist_ok=True)
            (Path(d) / 'skills' / name).symlink_to(agents / name)
        rule = Path(d) / 'rules' / 'rules.md'           # not a skill: same block
        rule.parent.mkdir()
        rule.write_text('mine')
        r = run_cli(d)
        assert r.returncode == 0, r.stderr
        tail = r.stderr.splitlines()[-4:]
        assert tail == [HELD + ' (flint\'s version does not load); `rm -r` each, then re-run:',
                        '  rm -r {}'.format(rule),
                        '  rm -r {}   # -> {}'.format(Path(d) / 'skills' / 'handoff', agents / 'handoff'),
                        '  rm -r {}   # -> {}'.format(Path(d) / 'skills' / 'tdd', agents / 'tdd')], r.stderr
        assert r.stderr.count(HELD) == 1 and r.stderr.count(str(rule)) == 1   # no other warning
        assert os.readlink(str(Path(d) / 'skills' / 'tdd')) == str(agents / 'tdd')
        assert rule.read_text() == 'mine'
    with tempfile.TemporaryDirectory() as d:                  # nothing held, no block
        assert HELD not in run_cli(d).stderr


def test_the_held_block_quotes_a_path_for_the_shell():
    with tempfile.TemporaryDirectory() as d:
        cfg = Path(d) / 'my config'
        (cfg / 'rules' / 'rules.md').parent.mkdir(parents=True)
        (cfg / 'rules' / 'rules.md').write_text('mine')
        r = run_cli(cfg)
        assert r.returncode == 0, r.stderr
        assert "  rm -r '{}'".format(cfg / 'rules' / 'rules.md') in r.stderr.splitlines()


def test_a_marketplace_with_a_string_source_does_not_crash():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'settings.json').write_text(json.dumps(
            {'extraKnownMarketplaces': {'claude-plugins-official': {'source': 'x'}}}))
        stub, _ = fake_claude(d)
        r = run_cli(d, claude_bin=stub)
        assert r.returncode == 0, r.stderr


def test_env_sh_sources_in_zsh():
    zsh = shutil.which('zsh')
    if not zsh:
        print('     (skipped: no zsh)')
        return
    r = subprocess.run([zsh, '-c', '. "$1" && printf %s "$CLAUDE_CODE_FORK_SUBAGENT"',
                        'zsh', str(ROOT / 'env.sh')], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout == '0', r


# Old flint style-hook entries (ADR 0011): any clone path, any event.
OLD_HOOKS = {
    'SessionStart': [
        {'matcher': '', 'hooks': [{'type': 'command',
         'command': '/old/vmCODE/scripts/flint-style.sh SessionStart'}]},
        HERDR_HOOK],
    'SubagentStart': [
        {'matcher': '', 'hooks': [{'type': 'command',
         'command': '"C:/Users/me/flint/hooks/flint-style.sh" SubagentStart'}]}],
    'UserPromptSubmit': [
        {'matcher': '', 'hooks': [{'type': 'command', 'timeout': 10,
         'command': '"/home/me/flint/hooks/flint-style.sh" UserPromptSubmit'}]}],
}


def test_install_strips_old_style_hooks_and_keeps_foreign_ones():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'settings.json').write_text(json.dumps({'hooks': OLD_HOOKS}))
        assert run_cli(d).returncode == 0
        # Emptied events leave; herdr stays as it was.
        assert read_settings(d)['hooks'] == {'SessionStart': [HERDR_HOOK]}


def test_uninstall_strips_old_style_hooks_and_keeps_foreign_ones():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'settings.json').write_text(json.dumps({'hooks': OLD_HOOKS}))
        r = run_cli(d, '--uninstall')
        assert r.returncode == 0, r.stderr
        assert read_settings(d)['hooks'] == {'SessionStart': [HERDR_HOOK]}


def test_a_custom_statusline_is_left_whole():
    with tempfile.TemporaryDirectory() as d:
        mine = {'type': 'command', 'command': '~/my-status.sh'}
        (Path(d) / 'settings.json').write_text(json.dumps({'statusLine': mine}))
        run_cli(d)
        assert read_settings(d)['statusLine'] == mine


def test_install_links_every_skill_agent_rule_and_output_style():
    with tempfile.TemporaryDirectory() as d:
        r = run_cli(d)
        assert r.returncode == 0, r.stderr
        for kind, pattern in (('skills', '*/SKILL.md'), ('agents', '*.md'),
                              ('rules', '*.md'), ('output-styles', '*.md')):
            names = [Path(p).parent.name if kind == 'skills' else Path(p).name
                     for p in (ROOT / kind).glob(pattern)]
            assert names, kind
            for name in names:
                link = Path(d) / kind / name
                assert link.is_symlink(), link
                assert link.resolve() == (ROOT / kind / name).resolve()


# Antigravity target (ADR 0015): a generated flint plugin linked into the
# shared config dir that agy, the App and the IDE read.
AGY_PRODUCTS = ('antigravity-cli', 'antigravity', 'antigravity-ide')
# Product-owned files flint never writes (#97 Implementation Decisions 2).
AGY_OWNED = ('config/config.json', 'config/hooks.json', 'config/plugins.json',
             'config/skills.json', 'config/import_manifest.json')
AGY_SETTINGS = 'antigravity-cli/settings.json'    # product-owned too, but flint sets `statusLine` (#254)


def agy_home(d, product='antigravity-cli', owned=False):
    """A fake HOME with one Antigravity product dir (and its owned files)."""
    home = Path(d) / 'home'
    (home / '.gemini' / product).mkdir(parents=True)
    if owned:
        for rel in AGY_OWNED + (AGY_SETTINGS,):
            p = home / '.gemini' / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('{"user": "%s"}\n' % rel)
    return home


def expand(wrapper):
    """A wrapper as agy sees it: the include replaced by the target's body,
    frontmatter stripped (antigravity.google/docs/rules)."""
    head, _, tail = wrapper.partition('@[')
    path = tail.split('](', 1)[1].split(')', 1)[0]
    body = Path(path).read_text(encoding='utf-8')
    if body.startswith('---\n'):
        body = body.split('\n---\n', 1)[1]
    return head + body


def test_antigravity_gets_the_flint_plugin_for_each_product_dir():
    for product in AGY_PRODUCTS:
        with tempfile.TemporaryDirectory() as d:
            clone, home = make_clone(d).resolve(), agy_home(d, product)
            r = run_cli(Path(d) / 'cfg', root=clone, home=home)
            assert r.returncode == 0, (product, r.stderr)
            link = home / '.gemini' / 'config' / 'plugins' / 'flint'
            plugin = clone / '.cache' / 'antigravity' / 'flint'
            assert link.is_symlink() and os.readlink(str(link)) == str(plugin), product
            assert json.loads((plugin / 'plugin.json').read_text()) == {'name': 'flint'}
            state = json.loads((Path(d) / 'cfg' / '.flint-state.json').read_text())
            assert state['links'][str(link)] == str(plugin), product
            assert sorted(state) == ['defaults', 'forced', 'links', 'plugin_dirs'], product


def test_antigravity_wrappers_include_each_rule_and_the_style():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), agy_home(d)
        assert run_cli(Path(d) / 'cfg', root=clone, home=home).returncode == 0
        rules = clone / '.cache' / 'antigravity' / 'flint' / 'rules'
        want = sorted(p.name for p in (clone / 'rules').glob('*.md')) + ['acf.md']
        assert sorted(p.name for p in rules.iterdir()) == sorted(want)
        for w in rules.iterdir():
            text = w.read_text(encoding='utf-8')
            assert text.startswith('---\ntrigger: always_on\n---\n'), w.name
            assert text.count('@[') == 1, w.name
            target = Path(text.split('](', 1)[1].split(')', 1)[0])
            assert target.is_absolute() and target.is_file(), (w.name, target)
            src = clone / ('output-styles' if w.name == 'acf.md' else 'rules') / w.name
            assert target == src, w.name
            assert len(expand(text).encode('utf-8')) < 24000, w.name   # agy cuts at 24,000 B


def agy_subagent(plugin, name):
    """(frontmatter, body) of a generated subagent file."""
    text = (plugin / 'agents' / (name + '.md')).read_text(encoding='utf-8')
    return install.frontmatter(text), text.split('\n---\n', 1)[1]


def test_antigravity_ships_one_subagent_per_flint_agent():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), agy_home(d)
        pack, cfg = make_pack(d, skills=('web-search',)), Path(d) / 'cfg'
        r = run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack))
        assert r.returncode == 0, r.stderr
        plugin = clone / '.cache' / 'antigravity' / 'flint'
        names = sorted(install.frontmatter(f.read_text(encoding='utf-8'))['name']
                       for f in (clone / 'agents').glob('*.md'))
        assert sorted(p.stem for p in (plugin / 'agents').iterdir()) == names
        fm, body = agy_subagent(plugin, 'web-research')
        assert fm['subagent'] == 'true' and fm['mainAgent'] == 'false'
        assert fm['model'] == 'inherit'                          # sonnet: the session's model
        assert fm['tools'] == ['run_command', 'manage_task']     # Bash; MCP tools: inheritMcp
        assert fm['inheritMcp'] == 'true'
        assert fm['skills'] == [str(pack / 'skills' / 'web-search'),
                                str(clone / 'skills' / 'web-research-contract')]
        assert body == install.AGY_PREFACE and '@[' not in body   # agy: no include in a body
        # Body and preloaded skills arrive as wrapper rules: agy expands includes there.
        wanted = [('web-research', clone / 'agents' / 'web-research.md'),
                  ('web-search', pack / 'skills' / 'web-search' / 'SKILL.md'),
                  ('web-research-contract', clone / 'skills' / 'web-research-contract' / 'SKILL.md')]
        assert len(fm['rules']) == len(wanted)
        for rule, (label, src) in zip(fm['rules'], wanted):
            text = Path(rule).read_text(encoding='utf-8')
            assert Path(rule).parent.parent.parent == plugin and Path(rule).parts[-3] == 'agent-rules'
            assert text == '---\ntrigger: always_on\n---\n@[{}]({})\n'.format(label, src), rule
            assert len(expand(text).encode('utf-8')) < 24000, rule
        hooks = json.loads(Path(fm['hooks'][0]).read_text())
        [group] = hooks['web-research']['PreToolUse']
        assert group['matcher'] == 'run_command'
        assert group['hooks'] == [{'type': 'command', 'command':
                                   'FLINT_TARGET=antigravity sh "$HOME/flint/skills/'
                                   'web-research-contract/guard.sh"'}]
        for f in [*(plugin / 'agents').iterdir(), *(plugin / 'agent-hooks').iterdir()]:
            assert '.claude' not in f.read_text(encoding='utf-8'), f   # the agy sandbox cannot read it (#286)
        fm, _ = agy_subagent(plugin, 'epic-ticket')                 # no tools: agy's full set
        assert fm['model'] == 'pro' and 'rules' in fm and 'hooks' not in fm
        assert fm['tools'] == ['read_file', 'edit_file', 'write_file', 'run_command',
                               'manage_task', 'search_web']
        assert agy_subagent(plugin, 'Explore')[0]['model'] == 'flash'
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert not (home / '.gemini' / 'config' / 'plugins' / 'flint').exists()


def test_an_agent_skill_flint_does_not_ship_is_left_out_with_a_warning():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), agy_home(d)
        r = run_cli(Path(d) / 'cfg', root=clone, home=home)     # no pack: no web-search
        assert r.returncode == 0, r.stderr
        assert 'agent web-research: skill web-search not found; left out' in r.stderr
        fm, _ = agy_subagent(clone / '.cache' / 'antigravity' / 'flint', 'web-research')
        assert fm['skills'] == [str(clone / 'skills' / 'web-research-contract')]


def test_frontmatter_reads_every_agent_as_yaml_does():
    try:
        import yaml
    except ImportError:
        print('     (skipped: no PyYAML)')
        return
    for f in sorted((ROOT / 'agents').glob('*.md')):
        text = f.read_text(encoding='utf-8')
        assert install.frontmatter(text) == as_strings(yaml.safe_load(text.split('\n---', 2)[0][4:])), f


def as_strings(v):
    """PyYAML's value with every scalar as frontmatter() gives it: a string."""
    if isinstance(v, dict):
        return {k: as_strings(x) for k, x in v.items()}
    if isinstance(v, list):
        return [as_strings(x) for x in v]
    return str(v).lower() if isinstance(v, bool) else str(v)


def test_frontmatter_reads_comments_flow_lists_and_quotes():
    text = ('---\nname: x\nmodel: opus # tail\ndescription: "a: b" # c\nnote: |\n'
            '  # not a comment\n  line2\nskills: [a, b]\nother: \'it\'\'s\' # c\n# a comment\n'
            'hooks:\n  PreToolUse:\n    - matcher: Bash\n      hooks:\n'
            '        - type: command\n          command: sh g.sh\n---\nbody')
    assert install.frontmatter(text) == {
        'name': 'x', 'model': 'opus', 'description': 'a: b', 'note': '# not a comment\nline2\n',
        'skills': ['a', 'b'], 'other': "it's",
        'hooks': {'PreToolUse': [{'matcher': 'Bash', 'hooks': [{'type': 'command', 'command': 'sh g.sh'}]}]}}
    assert install.frontmatter('no frontmatter') == {}


def test_an_agent_with_unreadable_frontmatter_gets_no_subagent_and_a_warning():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), agy_home(d)
        (clone / 'agents' / 'broken.md').write_text('---\nname: broken\ndescription: "open\n---\nbody\n')
        r = run_cli(Path(d) / 'cfg', root=clone, home=home)
        assert r.returncode == 0, r.stderr
        assert 'broken.md: frontmatter not read; no Antigravity subagent' in r.stderr
        assert (clone / '.cache' / 'antigravity' / 'flint' / 'agents' / 'web-research.md').is_file()
        assert not (clone / '.cache' / 'antigravity' / 'flint' / 'agents' / 'broken.md').exists()


def test_write_agy_plugin_drops_a_removed_rule_and_rewrites_nothing_equal():
    with tempfile.TemporaryDirectory() as d:
        clone = make_clone(d)
        out = Path(d) / 'plugin'
        install.write_agy_plugin(out, clone)
        wrappers = {p.name: p.stat().st_mtime_ns for p in (out / 'rules').iterdir()}
        assert 'coding.md' in wrappers and 'acf.md' in wrappers
        (clone / 'rules' / 'coding.md').unlink()
        os.utime(str(out / 'rules' / 'acf.md'), ns=(1, 1))          # marker: not rewritten
        install.write_agy_plugin(out, clone)
        assert not (out / 'rules' / 'coding.md').exists()
        assert (out / 'rules' / 'acf.md').stat().st_mtime_ns == 1


def test_antigravity_second_run_writes_nothing_and_uninstall_restores_it():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), agy_home(d, owned=True)
        cfg = Path(d) / 'cfg'
        before = snapshot(home / '.gemini')
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        plugin = clone / '.cache' / 'antigravity' / 'flint'
        first = (snapshot(home / '.gemini'), snapshot(plugin),
                 {p: p.stat().st_mtime_ns for p in plugin.rglob('*')})
        for rel in AGY_OWNED:                                      # product files untouched
            assert snapshot(home / '.gemini')[rel] == before[rel], rel
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        assert (snapshot(home / '.gemini'), snapshot(plugin),
                {p: p.stat().st_mtime_ns for p in plugin.rglob('*')}) == first
        r = run_cli(cfg, '--uninstall', root=clone, home=home)
        assert r.returncode == 0, r.stderr
        assert snapshot(home / '.gemini') == before


def test_a_rule_removed_from_the_repo_loses_its_antigravity_wrapper():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), agy_home(d)
        rules = clone / '.cache' / 'antigravity' / 'flint' / 'rules'
        assert run_cli(Path(d) / 'cfg', root=clone, home=home).returncode == 0
        assert (rules / 'coding.md').is_file()
        (clone / 'rules' / 'coding.md').unlink()
        assert run_cli(Path(d) / 'cfg', root=clone, home=home).returncode == 0
        assert not (rules / 'coding.md').exists()


def test_the_plugin_link_goes_when_antigravity_is_removed():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), agy_home(d)
        link = home / '.gemini' / 'config' / 'plugins' / 'flint'
        assert run_cli(Path(d) / 'cfg', root=clone, home=home).returncode == 0
        assert link.is_symlink()
        (home / '.gemini' / 'antigravity-cli').rmdir()
        assert run_cli(Path(d) / 'cfg', root=clone, home=home).returncode == 0
        assert not link.is_symlink() and not link.exists()


def test_no_antigravity_product_no_antigravity_file():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), Path(d) / 'home'
        assert run_cli(Path(d) / 'cfg', root=clone, home=home).returncode == 0
        assert not (home / '.gemini').exists()
        assert not (clone / '.cache' / 'antigravity').exists()


def test_windows_writes_nothing_for_antigravity():
    with tempfile.TemporaryDirectory() as d:
        home = agy_home(d)
        assert run_windows(Path(d) / 'cfg', home=home).returncode == 0
        assert sorted(snapshot(home)) == []
        assert not (home / '.gemini' / 'config').exists()


def flint_skills(clone):
    """{name: source} for every skill flint ships from this clone, local and external."""
    return {name: src for kind, name, src in install.link_sources(clone) if kind == 'skills'}


def add_external_skill(clone, name='ext-skill'):
    skill = clone / '.cache' / 'git' / 'repo' / 'skills' / name
    skill.mkdir(parents=True)
    (skill / 'SKILL.md').write_text('---\nname: {}\n---\n'.format(name))
    return skill


def test_antigravity_gets_one_link_per_flint_skill():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), agy_home(d)
        external = add_external_skill(clone)
        cfg = Path(d) / 'cfg'
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        skills = home / '.gemini' / 'config' / 'skills'
        want = flint_skills(clone)
        assert want['ext-skill'] == external and 'tdd' in want
        assert sorted(p.name for p in skills.iterdir()) == sorted(want)
        state = json.loads((cfg / '.flint-state.json').read_text())
        for name, src in want.items():
            assert os.readlink(str(skills / name)) == str(src), name
            assert state['links'][str(skills / name)] == str(src), name
        # CLI-only roots and the skills manifest are never written.
        for rel in ('skills', 'antigravity-cli/skills', 'config/skills.json'):
            assert not (home / '.gemini' / rel).exists(), rel
        shutil.rmtree(str(clone / 'skills' / 'tdd'))           # flint stops shipping it
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        assert not (skills / 'tdd').is_symlink() and not (skills / 'tdd').exists()
        state = json.loads((cfg / '.flint-state.json').read_text())
        assert str(skills / 'tdd') not in state['links']


def test_user_paths_at_antigravity_skill_paths_are_kept_and_listed():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), agy_home(d)
        cfg = Path(d) / 'cfg'
        skills = home / '.gemini' / 'config' / 'skills'
        agents = home / '.agents' / 'skills' / 'grilling'
        agents.mkdir(parents=True)
        (skills / 'tdd').mkdir(parents=True)                    # a stale copy
        (skills / 'tdd' / 'SKILL.md').write_text('old copy')
        (skills / 'handoff').write_text('a file')
        (skills / 'grilling').symlink_to(agents)                # a foreign link
        mine = snapshot(skills)
        r = run_cli(cfg, root=clone, home=home)
        assert r.returncode == 0, r.stderr
        assert {k: v for k, v in snapshot(skills).items() if k in mine} == mine
        state = json.loads((cfg / '.flint-state.json').read_text())
        for name in ('tdd', 'handoff', 'grilling'):
            assert str(skills / name) not in state['links'], name
        lines = r.stderr.splitlines()
        block = lines[lines.index(next(l for l in lines if l.startswith(HELD))):]
        assert block[1:] == ['  rm -r {}   # -> {}'.format(skills / 'grilling', agents),
                             '  rm -r {}'.format(skills / 'handoff'),
                             '  rm -r {}'.format(skills / 'tdd')], r.stderr
        assert all(r.stderr.count(str(skills / n)) == 1 for n in ('tdd', 'handoff', 'grilling'))
        assert (skills / 'brainstorming').is_symlink()           # the rest is linked
        r = run_cli(cfg, '--uninstall', root=clone, home=home)   # user copies stay
        assert r.returncode == 0, r.stderr
        assert snapshot(skills) == mine
        run_cli(cfg, root=clone, home=home)
        shutil.rmtree(str(skills / 'tdd'))                        # the operator frees them
        (skills / 'handoff').unlink()
        (skills / 'grilling').unlink()
        r = run_cli(cfg, root=clone, home=home)
        assert r.returncode == 0 and HELD not in r.stderr, r.stderr
        for name in ('tdd', 'handoff', 'grilling'):
            assert os.readlink(str(skills / name)) == str(clone / 'skills' / name), name


def test_agy_validates_the_generated_plugin():
    agy = shutil.which('agy')
    if not agy:
        print('     (skipped: agy not on PATH)')
        return
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), agy_home(d)
        assert run_cli(Path(d) / 'cfg', root=clone, home=home).returncode == 0
        # Never `agy plugin <sub> --help`: agy runs <sub> with --help as its argument.
        r = subprocess.run([agy, 'plugin', 'validate', '--json',
                            str(clone / '.cache' / 'antigravity' / 'flint')],
                           env=dict(os.environ, HOME=str(home)), capture_output=True, text=True)
        report = json.loads(r.stdout)
        assert report['components']['rules'] == len(list((clone / 'rules').glob('*.md'))) + 1
        assert report['components']['agents'] == len(list((clone / 'agents').glob('*.md')))
        errors = [f for f in report['findings'] if f['severity'] == 'error']
        assert r.returncode == 0 and not errors, (r.stderr, errors)


# agy statusline (#254): flint sets `statusLine` in the CLI's settings.json, where absent.
USER_AGY = ('{\n  "model": "x",\n  "theme": "dark"\n}\n', '{"model":"x","theme":"dark"}',
            '{\r\n\t"model": "x"\r\n}\r\n')


def agy_settings_home(d, text):
    """A fake HOME whose antigravity-cli dir holds settings.json = text (None: no file)."""
    home = agy_home(d)
    f = home / '.gemini' / 'antigravity-cli' / 'settings.json'
    if text is not None:
        f.write_text(text, newline='')
    return home, f


def agy_case(d, text):
    """(clone, home, settings file, config dir) for one agy statusline case."""
    home, f = agy_settings_home(d, text)
    return make_clone(d).resolve(), home, f, Path(d) / 'cfg'


def test_agy_keys_quote_the_script_with_the_absolute_clone_path():
    assert install.agy_keys(Path('/my clone')) == {'statusLine': {
        'type': 'command', 'command': '"/my clone/statusline/statusline-usage.sh"'}}


def test_agy_keys_escape_what_sh_expands_inside_double_quotes():
    command = install.agy_keys(Path('/a"b$c`d\\e'))['statusLine']['command']
    assert command == '"/a\\"b\\$c\\`d\\\\e/statusline/statusline-usage.sh"', command
    out = subprocess.run(['sh', '-c', 'printf %s ' + command], capture_output=True, text=True).stdout
    assert out == '/a"b$c`d\\e/statusline/statusline-usage.sh'


def test_agy_statusline_follows_the_users_keys_and_uninstall_restores_the_file():
    for text in USER_AGY:
        with tempfile.TemporaryDirectory() as d:
            clone, home, f, cfg = agy_case(d, text)
            assert run_cli(cfg, root=clone, home=home).returncode == 0
            got = json.loads(f.read_text())
            line = {'type': 'command', 'command': '"{}/statusline/statusline-usage.sh"'.format(clone)}
            assert got == dict(json.loads(text), statusLine=line) and list(got)[-1] == 'statusLine'
            state = json.loads((cfg / '.flint-state.json').read_text())
            assert state['agy_keys'] == {str(f): {'keys': {'statusLine': line}}}
            once = (f.read_bytes(), f.stat().st_mtime_ns)
            assert run_cli(cfg, root=clone, home=home).returncode == 0
            assert (f.read_bytes(), f.stat().st_mtime_ns) == once     # second run writes no byte
            assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
            assert f.read_bytes() == text.encode(), text


def test_a_users_own_agy_statusline_is_untouched_and_not_in_state():
    for text in ('{"statusLine": {"type": "command", "command": "~/mine.sh"}}',
                 '{"statusLine": {"enabled": false}}', '{"statusLine": true}'):
        with tempfile.TemporaryDirectory() as d:
            clone, home, f, cfg = agy_case(d, text)
            assert run_cli(cfg, root=clone, home=home).returncode == 0
            assert f.read_text() == text
            assert 'agy_keys' not in json.loads((cfg / '.flint-state.json').read_text())
            assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
            assert f.read_text() == text


def test_a_statusline_the_user_changed_after_install_stays_and_leaves_state():
    with tempfile.TemporaryDirectory() as d:
        clone, home, f, cfg = agy_case(d, '{"model": "x"}')
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        mine = dict(json.loads(f.read_text()), statusLine={'type': 'command', 'command': 'mine.sh'})
        f.write_text(json.dumps(mine))
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        assert json.loads(f.read_text()) == mine
        assert 'agy_keys' not in json.loads((cfg / '.flint-state.json').read_text())
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert json.loads(f.read_text()) == mine


def test_a_moved_clone_repoints_the_agy_statusline():
    text = '{"model": "x"}'
    old, owned = install.apply_keys(text, install.agy_keys(Path('/old')), {})
    new, now = install.apply_keys(old, install.agy_keys(Path('/new')), owned)
    assert json.loads(new)['statusLine'] == install.agy_keys(Path('/new'))['statusLine'] == now['statusLine']
    assert install.apply_keys(new, {}, now)[0] == text


def test_no_agy_settings_file_none_is_created_or_recorded():
    for product in ('antigravity-cli', 'antigravity'):
        with tempfile.TemporaryDirectory() as d:
            clone, home = make_clone(d).resolve(), agy_home(d, product)
            cfg = Path(d) / 'cfg'
            assert run_cli(cfg, root=clone, home=home).returncode == 0
            assert not (home / '.gemini' / 'antigravity-cli' / 'settings.json').exists()
            assert 'agy_keys' not in json.loads((cfg / '.flint-state.json').read_text())


def test_an_agy_settings_file_without_the_cli_dir_is_not_written():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), agy_home(d, 'antigravity')
        assert run_cli(Path(d) / 'cfg', root=clone, home=home).returncode == 0
        assert not (home / '.gemini' / 'antigravity-cli').exists()


def test_invalid_agy_settings_abort_and_change_no_target():
    for text, why in (('{broken', 'is not valid JSON'), ('[]', 'is not a JSON object')):
        for args in ((), ('--uninstall',)):
            with tempfile.TemporaryDirectory() as d:
                clone, home, f, cfg = agy_case(d, '{"model": "x"}')
                assert run_cli(cfg, root=clone, home=home).returncode == 0
                f.write_text(text)
                (cfg / 'settings.json').write_text('{"model": "mine"}')
                before = (snapshot(Path(d)), snapshot(home))
                r = run_cli(cfg, *args, root=clone, home=home)
                assert r.returncode != 0, (text, args)
                assert why in r.stderr and 'nothing was changed' in r.stderr, r.stderr
                assert (snapshot(Path(d)), snapshot(home)) == before, (text, args)
    with tempfile.TemporaryDirectory() as d:      # never installed: install aborts before any write
        clone, home, f, cfg = agy_case(d, '{broken')
        before = (snapshot(Path(d)), snapshot(home))
        assert run_cli(cfg, root=clone, home=home).returncode != 0
        assert (snapshot(Path(d)), snapshot(home)) == before


def test_windows_leaves_agy_settings_alone():
    with tempfile.TemporaryDirectory() as d:
        home, f = agy_settings_home(d, '{"model": "x"}')
        assert run_windows(Path(d) / 'cfg', home=home).returncode == 0
        assert f.read_text() == '{"model": "x"}' and sorted(snapshot(home)) == [str(f.relative_to(home))]


# Stack pack (ADR 0016): FLINT_STACK_PACK names a dir; its skills reach every
# target, its sandbox needs (and flint's) reach agy `permissions.allow`.
def make_pack(d, skills=('pack-skill',), sandbox=None, mcp=None):
    """A stack pack dir with one skill dir per name, sandbox.json = sandbox and
    mcp.json = mcp (a dict is dumped, a str written as is, None: no file)."""
    pack = Path(d) / 'pack'
    for name in skills:
        (pack / 'skills' / name).mkdir(parents=True)
        (pack / 'skills' / name / 'SKILL.md').write_text('---\nname: {}\n---\n'.format(name))
    pack.mkdir(exist_ok=True)
    for name, data in (('sandbox.json', sandbox), ('mcp.json', mcp)):
        if data is not None:
            (pack / name).write_text(data if isinstance(data, str) else json.dumps(data))
    return pack


def pack_env(pack):
    return {'FLINT_STACK_PACK': str(pack)}


def pack_warnings(r):
    """The run's warnings about the stack pack, prefix cut."""
    return [line.split('WARN: ', 1)[1] for line in r.stderr.splitlines()
            if 'WARN: ' in line and ('stack pack' in line or 'FLINT_STACK_PACK' in line)]


def test_a_pack_skill_is_linked_into_every_target_and_leaves_with_the_pack():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), agy_home(d)
        (home / '.config' / 'opencode').mkdir(parents=True)
        pack, cfg = make_pack(d), Path(d) / 'cfg'
        src = pack / 'skills' / 'pack-skill'
        links = [cfg / 'skills' / 'pack-skill', home / '.gemini' / 'config' / 'skills' / 'pack-skill',
                 home / '.config' / 'opencode' / 'skills' / 'pack-skill']
        r = run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack))
        assert r.returncode == 0 and 'stack pack' not in r.stderr, r.stderr
        state = json.loads((cfg / '.flint-state.json').read_text())
        for link in links:
            assert os.readlink(str(link)) == str(src), link
            assert state['links'][str(link)] == str(src), link
        shutil.rmtree(str(src))                                  # the pack drops it
        assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
        for link in links:
            assert not link.is_symlink(), link
        shutil.rmtree(str(pack))
        pack = make_pack(d)
        assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        for link in links:
            assert not link.is_symlink(), link


def test_a_pack_skill_with_a_flint_skills_name_is_not_linked_and_warned():
    for name in ('tdd', 'ext-skill'):                           # local, external
        with tempfile.TemporaryDirectory() as d:
            clone, cfg = make_clone(d).resolve(), Path(d) / 'cfg'
            add_external_skill(clone)
            pack = make_pack(d, skills=(name,))
            r = run_cli(cfg, root=clone, extra_env=pack_env(pack))
            assert r.returncode == 0, r.stderr
            assert os.readlink(str(cfg / 'skills' / name)) == str(flint_skills(clone)[name]), name
            assert pack_warnings(r) == ["stack pack skill {} shadowed by flint's".format(name)], r.stderr


NIX_PACK = {'read': ['/nix/store'], 'net': ['127.0.0.1']}
USER_ALLOW = ('{\n  "model": "x",\n  "permissions": {\n    "allow": [\n      "command(git status)"\n    ]\n  }\n}\n',
              '{"permissions":{"allow":["command(git status)"],"deny":["command(sudo)"]},"model":"x"}',
              '{\r\n\t"permissions": {"allow": ["command(git status)"]}\r\n}\r\n')


def allow(f):
    return json.loads(f.read_text())['permissions']['allow']


def test_pack_and_flint_needs_follow_the_users_allow_entries_and_uninstall_restores_the_file():
    for text in USER_ALLOW:
        with tempfile.TemporaryDirectory() as d:
            clone, home, f, cfg = agy_case(d, text)
            pack = make_pack(d, sandbox=NIX_PACK)
            assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
            assert allow(f) == ['command(git status)', 'read_file(/nix/store)', 'read_url(127.0.0.1)',
                                'read_file({})'.format(clone)], f.read_text()
            assert os.readlink(str(home / '.gemini' / 'config' / 'skills' / 'pack-skill')) == \
                str(pack / 'skills' / 'pack-skill')
            once = (f.read_bytes(), f.stat().st_mtime_ns)
            assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
            assert (f.read_bytes(), f.stat().st_mtime_ns) == once      # second run writes no byte
            assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
            assert f.read_bytes() == text.encode(), text
            assert not (home / '.gemini' / 'config' / 'skills' / 'pack-skill').is_symlink()


def test_flint_creates_permissions_only_to_write_and_takes_it_away_again():
    with tempfile.TemporaryDirectory() as d:
        clone, home, f, cfg = agy_case(d, '{"model": "x"}')
        pack = make_pack(d, sandbox={'write': ['/Users/agent/out']})
        assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
        assert allow(f) == ['write_file(/Users/agent/out)', 'read_file({})'.format(clone)]
        state = json.loads((cfg / '.flint-state.json').read_text())
        assert state['agy_keys'][str(f)]['allow'] == allow(f)
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert f.read_text() == '{"model": "x"}'


def test_a_need_the_pack_drops_leaves_and_the_users_same_entry_stays():
    with tempfile.TemporaryDirectory() as d:
        text = '{"permissions": {"allow": ["read_file(/nix/store)"]}}'
        clone, home, f, cfg = agy_case(d, text)
        pack = make_pack(d, sandbox={'read': ['/nix/store', '/opt/tools']})
        assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
        mine = 'read_file({})'.format(clone)
        assert allow(f) == ['read_file(/nix/store)', 'read_file(/opt/tools)', mine]
        state = json.loads((cfg / '.flint-state.json').read_text())
        assert state['agy_keys'][str(f)]['allow'] == ['read_file(/opt/tools)', mine]   # the user's not claimed
        (pack / 'sandbox.json').write_text('{}')
        assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
        assert allow(f) == ['read_file(/nix/store)', mine]
        assert run_cli(cfg, root=clone, home=home).returncode == 0             # no pack: no needs
        assert allow(f) == ['read_file(/nix/store)']
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert allow(f) == ['read_file(/nix/store)']


def test_a_bad_sandbox_json_is_warned_and_gives_no_pack_needs():
    for bad, why in (('{"read": [', 'not valid JSON'), ('["/nix/store"]', 'not a JSON object'),
                     ('{"read": ["nix/store"]}', 'read: nix/store is not an absolute path'),
                     ('{"write": "/tmp"}', 'write: not a list'),
                     ('{"net": ["a b"]}', 'net: a b is not a host')):
        with tempfile.TemporaryDirectory() as d:
            clone, home, f, cfg = agy_case(d, '{}')
            pack = make_pack(d, sandbox=bad)
            r = run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack))
            assert r.returncode == 0, r.stderr
            assert pack_warnings(r) == ['stack pack {}: {}; no needs taken from it'.format(
                pack / 'sandbox.json', why)], (bad, r.stderr)
            assert allow(f) == ['read_file({})'.format(clone)], bad
            assert (home / '.gemini' / 'config' / 'skills' / 'pack-skill').is_symlink(), bad


def test_a_pack_without_sandbox_json_needs_only_flints_entry():
    with tempfile.TemporaryDirectory() as d:
        clone, home, f, cfg = agy_case(d, '{}')
        r = run_cli(cfg, root=clone, home=home, extra_env=pack_env(make_pack(d)))
        assert r.returncode == 0 and pack_warnings(r) == [], r.stderr
        assert allow(f) == ['read_file({})'.format(clone)]


def test_no_agy_settings_file_no_allow_entries_are_created():
    with tempfile.TemporaryDirectory() as d:
        clone, home, f, cfg = agy_case(d, None)
        pack = make_pack(d, sandbox=NIX_PACK)
        assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
        assert not f.exists()
        assert 'agy_keys' not in json.loads((cfg / '.flint-state.json').read_text())


def test_without_a_pack_the_allow_list_is_untouched():
    for value in (None, ''):
        with tempfile.TemporaryDirectory() as d:
            clone, home, f, cfg = agy_case(d, USER_ALLOW[1])
            r = run_cli(cfg, root=clone, home=home,
                        extra_env=None if value is None else {'FLINT_STACK_PACK': value})
            assert r.returncode == 0 and pack_warnings(r) == [], r.stderr
            assert json.loads(f.read_text())['permissions'] == json.loads(USER_ALLOW[1])['permissions']
            assert sorted(json.loads((cfg / '.flint-state.json').read_text())['agy_keys'][str(f)]) == ['keys']


def test_a_non_object_permissions_or_non_list_allow_is_the_users_and_stays():
    for text in ('{"permissions": "ask"}', '{"permissions": {"allow": "*"}}'):
        with tempfile.TemporaryDirectory() as d:
            clone, home, f, cfg = agy_case(d, text)
            pack = make_pack(d, sandbox=NIX_PACK)
            r = run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack))
            assert r.returncode == 0, r.stderr
            assert json.loads(f.read_text())['permissions'] == json.loads(text)['permissions']
            warning = '{}: `permissions` is not an object with an `allow` list; left as is'.format(f)
            assert warning in r.stderr, r.stderr
            for args in ((), ('--uninstall',)):                    # no pack: not read, no warning
                r = run_cli(cfg, *args, root=clone, home=home)
                assert r.returncode == 0 and '`permissions`' not in r.stderr, (args, r.stderr)
                assert json.loads(f.read_text())['permissions'] == json.loads(text)['permissions']


def test_a_pack_path_that_is_no_dir_is_warned_and_ignored():
    for value in ('relative/pack', '/no/such/pack'):
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / 'cfg'
            r = run_cli(cfg, extra_env={'FLINT_STACK_PACK': value})
            assert r.returncode == 0, r.stderr
            assert pack_warnings(r) == ['FLINT_STACK_PACK={} is not an absolute dir path; '
                                        'no stack pack'.format(value)], r.stderr


# Stack pack MCP servers (ADR 0016, #276): mcp.json reaches Claude Code user
# scope, agy mcp_config.json + one allow rule per tool, OpenCode remote servers.
BRIDGE = 'http://127.0.0.1:3002/mcp'
PACK_MCP = {'servers': {'search-bridge': {'type': 'http', 'url': BRIDGE,
                                          'tools': ['search', 'read', 'map']}}}
USER_CLAUDE_JSON = ('{\n  "numStartups": 3,\n  "mcpServers": {\n    "figcraft": {\n      "type": "stdio",\n'
                    '      "command": "figcraft"\n    }\n  },\n  "userID": "u"\n}\n',
                    '{"numStartups":3,"userID":"u"}', '{\r\n\t"numStartups": 3\r\n}\r\n')


def claude_json(cfg):
    """Claude Code's global config: <CLAUDE_CONFIG_DIR>/.claude.json."""
    return Path(cfg) / '.claude.json'


def mcp_case(d, claude_text='{}', opencode=True):
    """(clone, home, config dir, pack) with mcp.json, agy CLI settings.json,
    .claude.json = claude_text (None: no file) and an OpenCode root."""
    clone, home, _, cfg = agy_case(d, '{"model": "x"}')
    if opencode:
        (home / '.config' / 'opencode').mkdir(parents=True)
    if claude_text is not None:
        cfg.mkdir(parents=True, exist_ok=True)
        claude_json(cfg).write_text(claude_text, newline='')
    return clone, home, cfg, make_pack(d, mcp=PACK_MCP)


def servers(home, cfg):
    """{target: its search-bridge entry, or None} after a run."""
    def get(f, *path):
        data = json.loads(f.read_text()) if f.is_file() and f.read_text().strip() else {}
        for key in path:
            data = data.get(key, {}) if isinstance(data, dict) else {}
        return data or None
    return {'claude': get(claude_json(cfg), 'mcpServers', 'search-bridge'),
            'antigravity': get(home / '.gemini' / 'config' / 'mcp_config.json', 'mcpServers',
                               'search-bridge'),
            'opencode': get(home / '.config' / 'opencode' / 'opencode.json', 'mcp', 'servers',
                            'search-bridge')}


def mcp_rules(home):
    """The `mcp(...)` entries of agy's `permissions.allow`."""
    cfg = json.loads((home / '.gemini' / AGY_SETTINGS).read_text())
    return [e for e in cfg.get('permissions', {}).get('allow', []) if e.startswith('mcp(')]


FLINT_SERVERS = {'claude': {'type': 'http', 'url': BRIDGE},
                 'antigravity': {'serverUrl': BRIDGE},
                 'opencode': {'type': 'remote', 'url': BRIDGE}}
MCP_RULES = ['mcp(search-bridge/search)', 'mcp(search-bridge/read)', 'mcp(search-bridge/map)']


def test_a_pack_mcp_server_reaches_every_target_and_uninstall_restores_them():
    for text in USER_CLAUDE_JSON:
        with tempfile.TemporaryDirectory() as d:
            clone, home, cfg, pack = mcp_case(d, text)
            r = run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack))
            assert r.returncode == 0 and pack_warnings(r) == [] and 'MCP' not in r.stderr, r.stderr
            assert servers(home, cfg) == FLINT_SERVERS, text
            user = json.loads(text)
            assert {k: v for k, v in json.loads(claude_json(cfg).read_text()).items()
                    if k != 'mcpServers'} == {k: v for k, v in user.items() if k != 'mcpServers'}
            assert json.loads(claude_json(cfg).read_text())['mcpServers'].get('figcraft') == \
                user.get('mcpServers', {}).get('figcraft')
            f = home / '.gemini' / AGY_SETTINGS
            assert mcp_rules(home) == MCP_RULES and allow(f)[-3:] == MCP_RULES
            files = [claude_json(cfg), home / '.gemini' / 'config' / 'mcp_config.json',
                     home / '.config' / 'opencode' / 'opencode.json', f]
            once = [(p.read_bytes(), p.stat().st_mtime_ns) for p in files]
            assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
            assert [(p.read_bytes(), p.stat().st_mtime_ns) for p in files] == once   # no byte
            r = run_cli(cfg, '--uninstall', root=clone, home=home)
            assert r.returncode == 0, r.stderr
            assert claude_json(cfg).read_bytes() == text.encode(), text
            assert not files[1].exists() and not files[2].exists()      # flint created them
            assert f.read_text() == '{"model": "x"}'


def test_a_server_the_pack_drops_or_changes_leaves_exactly_what_flint_wrote():
    with tempfile.TemporaryDirectory() as d:
        clone, home, cfg, pack = mcp_case(d, USER_CLAUDE_JSON[0])
        oc = home / '.config' / 'opencode' / 'opencode.json'
        oc.write_text('{"mcp": {"servers": {"mine": {"type": "remote", "url": "http://x"}}}}')
        assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
        moved = dict(PACK_MCP['servers']['search-bridge'], url='http://127.0.0.1:3003/mcp')
        (pack / 'mcp.json').write_text(json.dumps({'servers': {'search-bridge': moved}}))
        assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
        assert {t: e and (e.get('url') or e.get('serverUrl')) for t, e in servers(home, cfg).items()} == \
            dict.fromkeys(FLINT_SERVERS, moved['url'])
        (pack / 'mcp.json').write_text('{"servers": {}}')
        r = run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack))
        assert r.returncode == 0, r.stderr
        assert servers(home, cfg) == dict.fromkeys(FLINT_SERVERS)
        assert claude_json(cfg).read_text() == USER_CLAUDE_JSON[0]
        assert json.loads(oc.read_text())['mcp'] == {'servers': {'mine': {'type': 'remote', 'url': 'http://x'}}}
        assert not (home / '.gemini' / 'config' / 'mcp_config.json').exists()
        assert mcp_rules(home) == []
        assert 'mcp_servers' not in json.loads((cfg / '.flint-state.json').read_text())


def test_a_users_server_of_the_same_name_is_never_touched_and_warned_once():
    mine = {'claude': {'type': 'http', 'url': 'http://mine/mcp'}, 'antigravity': {'serverUrl': 'http://mine/mcp'},
            'opencode': {'type': 'remote', 'url': 'http://mine/mcp'}}
    with tempfile.TemporaryDirectory() as d:
        clone, home, cfg, pack = mcp_case(d, json.dumps({'mcpServers': {'search-bridge': mine['claude']}}))
        (home / '.gemini' / 'config').mkdir(parents=True)
        files = {'claude': claude_json(cfg), 'antigravity': home / '.gemini' / 'config' / 'mcp_config.json',
                 'opencode': home / '.config' / 'opencode' / 'opencode.json'}
        files['antigravity'].write_text(json.dumps({'mcpServers': {'search-bridge': mine['antigravity']}}))
        files['opencode'].write_text(json.dumps({'mcp': {'servers': {'search-bridge': mine['opencode']}}}))
        before = {t: f.read_bytes() for t, f in files.items()}
        for args in ((), (), ('--uninstall',)):
            r = run_cli(cfg, *args, root=clone, home=home, extra_env=pack_env(pack))
            assert r.returncode == 0, r.stderr
            assert servers(home, cfg) == mine, args
            warned = [line for line in r.stderr.splitlines() if 'MCP server search-bridge' in line]
            assert sorted(warned) == ([] if args else sorted(
                "flint: WARN: {}: MCP server search-bridge is yours; flint's not registered".format(f)
                for f in files.values())), r.stderr
            assert files['claude'].read_bytes() == before['claude']
            assert files['antigravity'].read_bytes() == before['antigravity']
            assert mcp_rules(home) == []
        assert json.loads(files['opencode'].read_text()) == json.loads(before['opencode'])


def test_without_a_pack_or_its_mcp_json_no_mcp_file_changes():
    for env in ('no pack', 'no mcp.json'):
        with tempfile.TemporaryDirectory() as d:
            clone, home, cfg, pack = mcp_case(d, '{"broken": ')       # never read
            (home / '.gemini' / 'config').mkdir(parents=True)
            agy_mcp = home / '.gemini' / 'config' / 'mcp_config.json'
            agy_mcp.write_text('')                                     # as agy creates it
            if env == 'no mcp.json':
                (pack / 'mcp.json').unlink()
            r = run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack) if env != 'no pack' else None)
            assert r.returncode == 0 and 'MCP' not in r.stderr, r.stderr
            assert claude_json(cfg).read_text() == '{"broken": ' and agy_mcp.read_bytes() == b''
            oc = json.loads((home / '.config' / 'opencode' / 'opencode.json').read_text())
            assert 'mcp' not in oc and 'mcp_servers' not in json.loads((cfg / '.flint-state.json').read_text())
            assert mcp_rules(home) == []


def test_agys_empty_mcp_config_is_written_and_given_back_empty():
    with tempfile.TemporaryDirectory() as d:
        clone, home, cfg, pack = mcp_case(d)
        agy_mcp = home / '.gemini' / 'config' / 'mcp_config.json'
        agy_mcp.parent.mkdir(parents=True)
        agy_mcp.write_text('')
        assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
        assert servers(home, cfg)['antigravity'] == FLINT_SERVERS['antigravity']
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert agy_mcp.read_bytes() == b''


def test_no_claude_json_none_is_created_and_the_run_says_so():
    with tempfile.TemporaryDirectory() as d:
        clone, home, cfg, pack = mcp_case(d, None)
        r = run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack))
        assert r.returncode == 0, r.stderr
        assert not claude_json(cfg).exists()
        assert 'WARN: no {} yet: start Claude Code once'.format(claude_json(cfg)) in r.stderr, r.stderr
        assert servers(home, cfg)['opencode'] == FLINT_SERVERS['opencode']


def test_a_bad_mcp_json_is_warned_and_gives_no_servers():
    ok = PACK_MCP['servers']['search-bridge']
    for bad, why in (('{"servers": ', 'not valid JSON'),
                     ('[]', 'not a JSON object with a `servers` object'),
                     ({'servers': {'a b': ok}}, 'server a b: not a name of letters, digits, - and _'),
                     ({'servers': {'s': dict(ok, type='stdio')}}, 'server s: type is not http'),
                     ({'servers': {'s': dict(ok, url='127.0.0.1:3002')}}, 'server s: url is not an http(s) URL'),
                     ({'servers': {'s': dict(ok, tools=['*'])}}, 'server s: tools is not a list of tool names')):
        with tempfile.TemporaryDirectory() as d:
            clone, home, cfg, _ = mcp_case(d)
            pack = Path(d) / 'pack'
            (pack / 'mcp.json').write_text(bad if isinstance(bad, str) else json.dumps(bad))
            r = run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack))
            assert r.returncode == 0, r.stderr
            assert pack_warnings(r) == ['stack pack {}: {}; no servers taken from it'.format(
                pack / 'mcp.json', why)], (bad, r.stderr)
            assert servers(home, cfg) == dict.fromkeys(FLINT_SERVERS), bad
            assert claude_json(cfg).read_text() == '{}'


def test_an_entry_the_user_edits_after_install_becomes_theirs():
    with tempfile.TemporaryDirectory() as d:
        clone, home, cfg, pack = mcp_case(d, '{}', opencode=False)
        assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
        edited = '{"mcpServers": {"search-bridge": {"type": "http", "url": "http://mine/mcp"}}}'
        claude_json(cfg).write_text(edited)
        assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert claude_json(cfg).read_text() == edited


def test_an_invalid_mcp_file_aborts_and_changes_no_target():
    for name in ('claude', 'antigravity'):
        for args in ((), ('--uninstall',)):
            with tempfile.TemporaryDirectory() as d:
                clone, home, cfg, pack = mcp_case(d)
                assert run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack)).returncode == 0
                f = claude_json(cfg) if name == 'claude' else home / '.gemini' / 'config' / 'mcp_config.json'
                f.write_text('{broken')
                before = (snapshot(Path(d)), snapshot(home))
                r = run_cli(cfg, *args, root=clone, home=home, extra_env=pack_env(pack))
                assert r.returncode != 0 and 'nothing was changed' in r.stderr, (name, args, r.stderr)
                assert (snapshot(Path(d)), snapshot(home)) == before, (name, args)


def test_a_non_object_mcp_servers_is_the_users_and_stays():
    with tempfile.TemporaryDirectory() as d:
        clone, home, cfg, pack = mcp_case(d, '{"mcpServers": []}')
        oc = home / '.config' / 'opencode' / 'opencode.json'
        oc.write_text('{"mcp": {"servers": "off"}}')
        r = run_cli(cfg, root=clone, home=home, extra_env=pack_env(pack))
        assert r.returncode == 0, r.stderr
        assert claude_json(cfg).read_text() == '{"mcpServers": []}'
        assert json.loads(oc.read_text())['mcp'] == {'servers': 'off'}
        assert '{}: `mcpServers` is not an object; left as is'.format(claude_json(cfg)) in r.stderr
        assert '{}: `mcp` is not an object with a `servers` object; left as is'.format(oc) in r.stderr
        assert servers(home, cfg)['antigravity'] == FLINT_SERVERS['antigravity']


# OpenCode target (ADR 0015): two `instructions` entries in the plain-JSON
# global config, one link per flint skill in its skills dir.
def opencode_home(d):
    """A fake HOME with OpenCode's default config root."""
    root = Path(d) / 'home' / '.config' / 'opencode'
    root.mkdir(parents=True)
    return root.parent.parent, root


def flint_instructions(clone):
    return [str(clone / 'rules') + '/*.md', str(clone / 'output-styles' / 'acf.md')]


def test_opencode_gets_the_rules_glob_and_the_style_after_the_users_entries():
    with tempfile.TemporaryDirectory() as d:
        clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
        mine = {'$schema': 'https://opencode.ai/config.json',
                'instructions': ['CONTRIBUTING.md', '~/rules/x.md'], 'model': 'a/b'}
        (root / 'opencode.json').write_text(json.dumps(mine, indent=2) + '\n')
        r = run_cli(Path(d) / 'cfg', root=clone, home=home)
        assert r.returncode == 0, r.stderr
        cfg = json.loads((root / 'opencode.json').read_text())
        assert cfg == dict(mine, instructions=mine['instructions'] + flint_instructions(clone),
                           automations=False)
        assert list(cfg) == list(mine) + ['automations']        # key order kept


def test_an_entry_the_user_lists_already_stays_theirs():
    with tempfile.TemporaryDirectory() as d:
        clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
        cfg = Path(d) / 'cfg'
        glob, style = flint_instructions(clone)
        (root / 'opencode.json').write_text(json.dumps({'instructions': [glob, 'a.md']}))
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        assert json.loads((root / 'opencode.json').read_text())['instructions'] == [glob, 'a.md', style]
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert json.loads((root / 'opencode.json').read_text())['instructions'] == [glob, 'a.md']


def test_opencode_second_run_writes_nothing_and_uninstall_restores_the_users_file():
    with tempfile.TemporaryDirectory() as d:
        clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
        cfg = Path(d) / 'cfg'
        (root / 'opencode.json').write_text(json.dumps({'instructions': ['a.md']}, indent=2) + '\n')
        (root / 'opencode.jsonc').write_text('// mine\n{"instructions": ["b.md"],}\n')
        before = snapshot(root)
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        state = json.loads((cfg / '.flint-state.json').read_text())
        assert state['list_entries'] == {str(root / 'opencode.json'): {
            'created': False, 'instructions': flint_instructions(clone), 'created_key': False,
            'keys': {'automations': False}}}
        assert json.loads((root / 'opencode.json').read_text())['automations'] is False
        first = (snapshot(root), snapshot(cfg), {p: p.stat().st_mtime_ns for p in root.rglob('*')})
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        assert (snapshot(root), snapshot(cfg),
                {p: p.stat().st_mtime_ns for p in root.rglob('*')}) == first
        r = run_cli(cfg, '--uninstall', root=clone, home=home)
        assert r.returncode == 0, r.stderr
        assert snapshot(root) == before                         # jsonc never touched either


# The user's own formatting: CRLF, 4 spaces, no final newline, non-ASCII;
# compact; tabs; empty object; a duplicate key (the last wins).
USER_OPENCODE = [
    ('{\r\n    "$schema": "https://opencode.ai/config.json",\r\n    "instructions": [\r\n'
     '        "a.md"\r\n    ],\r\n    "model": "\u00e9/b"\r\n}', ['a.md']),
    ('{"model":"a/b"}', []),
    ('{\n\t"instructions": ["a.md", "b.md"]\n}\n', ['a.md', 'b.md']),
    ('{}', []),
    ('{"instructions": ["x.md"], "instructions": [ "a.md" ] }', ['a.md']),
    ('{\n  "instructions": [],\n  "a": 1\n}\n', []),
]


def test_opencode_keeps_the_users_bytes_and_uninstall_restores_them():
    for text, theirs in USER_OPENCODE:
        with tempfile.TemporaryDirectory() as d:
            clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
            cfg, f = Path(d) / 'cfg', root / 'opencode.json'
            f.write_bytes(text.encode('utf-8'))
            assert run_cli(cfg, root=clone, home=home).returncode == 0, text
            first = f.read_bytes()
            assert json.loads(first)['instructions'] == theirs + flint_instructions(clone), text
            if '\r' in text:        # their lines, indent and escapes stay; flint's use their separator
                assert first.endswith(text[text.index('\r\n    ],'):-3].encode('utf-8')
                                      + b',\r\n    "automations": false\r\n}'), first
                assert b'"a.md",\r\n        "' + str(clone).encode() in first, first
            assert run_cli(cfg, root=clone, home=home).returncode == 0, text
            assert f.read_bytes() == first, text
            r = run_cli(cfg, '--uninstall', root=clone, home=home)
            assert r.returncode == 0, r.stderr
            assert f.read_bytes() == text.encode('utf-8'), (text, f.read_bytes())


def test_a_linked_private_opencode_json_stays_a_link_and_private():
    with tempfile.TemporaryDirectory() as d:
        clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
        cfg, real = Path(d) / 'cfg', Path(d) / 'dotfiles' / 'opencode.json'
        real.parent.mkdir()
        real.write_text('{"provider": {"x": {"options": {"apiKey": "k"}}}}')
        real.chmod(0o600)
        (root / 'opencode.json').symlink_to(real)               # a dotfiles link
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        assert os.readlink(str(root / 'opencode.json')) == str(real)
        assert json.loads(real.read_text())['instructions'] == flint_instructions(clone)
        assert real.stat().st_mode & 0o777 == 0o600
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert os.readlink(str(root / 'opencode.json')) == str(real)
        assert real.read_text() == '{"provider": {"x": {"options": {"apiKey": "k"}}}}'
        real.unlink()                                            # a dangling link: flint
        assert run_cli(cfg, root=clone, home=home).returncode == 0   # creates its target
        assert json.loads(real.read_text()) == {'automations': False,
                                                'instructions': flint_instructions(clone)}
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert os.readlink(str(root / 'opencode.json')) == str(real) and not real.exists()


def test_a_duplicate_instructions_key_survives_flints_removal():
    clone = Path('/c')
    flint = flint_instructions(clone)
    for before in ('{"instructions": "x", "instructions": %s}', '{"instructions": ["%s"], "instructions": %s}'):
        text = before % ((json.dumps(flint),) if before.count('%s') == 1 else (flint[0], json.dumps(flint)))
        again, added, _ = install.apply_list_entries(text, 'instructions', flint, flint, True)  # re-run
        assert json.loads(again)['instructions'] == flint and added == flint, again
        gone, _, _ = install.apply_list_entries(again, 'instructions', [], flint, True)  # --uninstall
        assert json.loads(gone)['instructions'] == [], gone


def test_an_entry_the_user_adds_after_flints_keeps_its_order():
    with tempfile.TemporaryDirectory() as d:
        clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
        cfg, f = Path(d) / 'cfg', root / 'opencode.json'
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        f.write_text(json.dumps({'instructions': ['u.md'] + flint_instructions(clone) + ['v.md']}))
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        assert json.loads(f.read_text())['instructions'] == ['u.md', 'v.md'] + flint_instructions(clone)
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert json.loads(f.read_text()) == {'instructions': ['u.md', 'v.md']}


def test_a_users_automations_value_is_kept_and_never_flints():
    for text in ('{"automations": true}', '{"automations": false}'):
        with tempfile.TemporaryDirectory() as d:
            clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
            cfg, f = Path(d) / 'cfg', root / 'opencode.json'
            f.write_text(text)
            assert run_cli(cfg, root=clone, home=home).returncode == 0
            assert json.loads(f.read_text())['automations'] is json.loads(text)['automations']
            state = json.loads((cfg / '.flint-state.json').read_text())
            assert state['list_entries'][str(f)]['keys'] == {}, text
            assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
            assert f.read_text() == text
    with tempfile.TemporaryDirectory() as d:     # flint's value, turned on by the user: theirs
        clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
        cfg, f = Path(d) / 'cfg', root / 'opencode.json'
        f.write_text('{"model": "a/b"}')
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        f.write_text(f.read_text().replace('"automations": false', '"automations": true'))
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        assert json.loads(f.read_text())['automations'] is True
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert f.read_text() == '{"model": "a/b", "automations": true}'


def test_a_key_flint_stops_setting_leaves_opencode_json():
    text = '{\n  "model": "a/b"\n}\n'
    mine, owned = install.apply_keys(text, {'automations': False}, {})
    assert mine == '{\n  "model": "a/b",\n  "automations": false\n}\n' and owned == {'automations': False}
    assert install.apply_keys(mine, {}, owned) == (text, {})


def test_an_install_from_before_automations_settles_in_one_run():
    flint = flint_instructions(Path('/c'))
    old = '{"model": "a/b", "instructions": %s}' % json.dumps(flint)    # flint's own key, last
    prev = {'f': {'created': False, 'instructions': flint, 'created_key': True}}
    writes, record = install.plan_opencode({'f': old}, {'f': flint}, prev)
    assert writes['f'] == '{"model": "a/b", "automations": false, "instructions": %s}' % json.dumps(flint)
    assert install.plan_opencode({'f': writes['f']}, {'f': flint}, record) == ({}, record)


def test_opencode_json_flint_created_goes_with_uninstall():
    with tempfile.TemporaryDirectory() as d:
        clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
        cfg = Path(d) / 'cfg'
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        assert json.loads((root / 'opencode.json').read_text()) == \
            {'automations': False, 'instructions': flint_instructions(clone)}
        state = json.loads((cfg / '.flint-state.json').read_text())
        assert state['list_entries'][str(root / 'opencode.json')]['created'] is True
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert snapshot(root) == {}
        # The user added a key meanwhile: the file is theirs too, and stays.
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        mine = dict(json.loads((root / 'opencode.json').read_text()), model='a/b')
        (root / 'opencode.json').write_text(json.dumps(mine))
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert json.loads((root / 'opencode.json').read_text()) == {'model': 'a/b'}


def test_opencode_gets_one_link_per_flint_skill_and_held_paths_are_listed():
    with tempfile.TemporaryDirectory() as d:
        clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
        cfg = Path(d) / 'cfg'
        external = add_external_skill(clone)
        (root / 'skills' / 'tdd').mkdir(parents=True)          # the user's own
        r = run_cli(cfg, root=clone, home=home)
        assert r.returncode == 0, r.stderr
        want = flint_skills(clone)
        assert want['ext-skill'] == external
        state = json.loads((cfg / '.flint-state.json').read_text())
        for name, src in want.items():
            if name != 'tdd':
                assert os.readlink(str(root / 'skills' / name)) == str(src), name
                assert state['links'][str(root / 'skills' / name)] == str(src), name
        assert not (root / 'skills' / 'tdd').is_symlink() and str(root / 'skills' / 'tdd') not in state['links']
        assert '  rm -r {}'.format(root / 'skills' / 'tdd') in r.stderr.splitlines()
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert sorted(p.name for p in (root / 'skills').iterdir()) == ['tdd']


def test_opencode_config_dir_wins_and_only_it_is_written():
    with tempfile.TemporaryDirectory() as d:
        clone, (home, default) = make_clone(d).resolve(), opencode_home(d)
        xdg = Path(d) / 'xdg'
        (xdg / 'opencode').mkdir(parents=True)
        mine = Path(d) / 'mine'
        mine.mkdir()
        r = run_cli(Path(d) / 'cfg', root=clone, home=home,
                    extra_env={'OPENCODE_CONFIG_DIR': str(mine), 'XDG_CONFIG_HOME': str(xdg)})
        assert r.returncode == 0, r.stderr
        assert (mine / 'opencode.json').is_file() and (mine / 'skills' / 'tdd').is_symlink()
        assert snapshot(default) == {} and snapshot(xdg) == {}
        r = run_cli(Path(d) / 'cfg', root=clone, home=home,      # set, but no such dir
                    extra_env={'OPENCODE_CONFIG_DIR': str(Path(d) / 'none')})
        assert r.returncode == 0, r.stderr
        assert not (Path(d) / 'none').exists() and snapshot(default) == {}
        assert snapshot(mine) == {}                               # the old root lost flint's
    with tempfile.TemporaryDirectory() as d:                     # XDG_CONFIG_HOME next
        clone, (home, default) = make_clone(d).resolve(), opencode_home(d)
        xdg = Path(d) / 'xdg'
        (xdg / 'opencode').mkdir(parents=True)
        r = run_cli(Path(d) / 'cfg', root=clone, home=home, extra_env={'XDG_CONFIG_HOME': str(xdg)})
        assert r.returncode == 0, r.stderr
        assert (xdg / 'opencode' / 'opencode.json').is_file() and snapshot(default) == {}


def test_no_opencode_root_no_opencode_file():
    with tempfile.TemporaryDirectory() as d:
        clone, home = make_clone(d).resolve(), Path(d) / 'home'
        r = run_cli(Path(d) / 'cfg', root=clone, home=home,
                    extra_env={'XDG_CONFIG_HOME': str(Path(d) / 'xdg')})
        assert r.returncode == 0, r.stderr
        assert not (home / '.config').exists() and not (Path(d) / 'xdg').exists()
        assert 'list_entries' not in json.loads((Path(d) / 'cfg' / '.flint-state.json').read_text())


def test_opencode_entries_leave_when_opencode_is_removed():
    with tempfile.TemporaryDirectory() as d:
        clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
        cfg, other = Path(d) / 'cfg', Path(d) / 'other'
        (root / 'opencode.json').write_text(json.dumps({'instructions': ['a.md']}, indent=2) + '\n')
        before = snapshot(root)
        assert run_cli(cfg, root=clone, home=home).returncode == 0
        other.mkdir()                                            # the root moves
        r = run_cli(cfg, root=clone, home=home, extra_env={'OPENCODE_CONFIG_DIR': str(other)})
        assert r.returncode == 0, r.stderr
        assert {k: v for k, v in snapshot(root).items() if not k.startswith('skills')} == before
        assert not any(p.is_symlink() for p in (root / 'skills').iterdir())
        state = json.loads((cfg / '.flint-state.json').read_text())
        assert list(state['list_entries']) == [str(other / 'opencode.json')]


def test_invalid_opencode_json_aborts_and_changes_no_target():
    for text, why in (('{broken', 'is not valid JSON'), ('[]', 'is not a JSON object')):
        for args in ((), ('--uninstall',)):
            with tempfile.TemporaryDirectory() as d:
                clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
                cfg = Path(d) / 'cfg'
                (home / '.gemini' / 'antigravity-cli').mkdir(parents=True)
                assert run_cli(cfg, root=clone, home=home).returncode == 0
                (root / 'opencode.json').write_text(text)
                (cfg / 'settings.json').write_text('{"model": "mine"}')
                before = (snapshot(Path(d)), snapshot(home))
                r = run_cli(cfg, *args, root=clone, home=home)
                assert r.returncode != 0, (text, args)
                assert why in r.stderr and 'nothing was changed' in r.stderr, r.stderr
                assert (snapshot(Path(d)), snapshot(home)) == before, (text, args)


def test_a_non_list_instructions_is_the_users_and_stays():
    with tempfile.TemporaryDirectory() as d:
        clone, (home, root) = make_clone(d).resolve(), opencode_home(d)
        (root / 'opencode.json').write_text('{"instructions": "x.md"}')
        cfg = Path(d) / 'cfg'
        r = run_cli(cfg, root=clone, home=home)
        assert r.returncode == 0, r.stderr
        assert (root / 'opencode.json').read_text() == '{"instructions": "x.md", "automations": false}'
        assert '`instructions` is not a list' in r.stderr
        assert run_cli(cfg, '--uninstall', root=clone, home=home).returncode == 0
        assert (root / 'opencode.json').read_text() == '{"instructions": "x.md"}'


def test_windows_writes_nothing_for_opencode():
    with tempfile.TemporaryDirectory() as d:
        home, root = opencode_home(d)
        assert run_windows(Path(d) / 'cfg', home=home).returncode == 0
        assert snapshot(root) == {}


def read_settings(config_dir):
    return json.loads((Path(config_dir) / 'settings.json').read_text())


def flint_commands(cfg):
    out = []
    for entries in cfg.get('hooks', {}).values():
        for entry in entries:
            for h in entry.get('hooks', []):
                if 'flint-style.sh' in h.get('command', ''):
                    out.append(h['command'])
    return out


def test_install_registers_no_hook():
    with tempfile.TemporaryDirectory() as d:
        assert run_cli(d).returncode == 0
        assert 'hooks' not in read_settings(d)


def test_foreign_hooks_survive_install_and_uninstall():
    foreign = {'matcher': '', 'hooks': [{'type': 'command',
               'command': '/usr/local/bin/other-hook.sh'}]}
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / 'settings.json'
        p.write_text(json.dumps({'hooks': {'SessionStart': [foreign]},
                                 'model': 'opus'}))
        run_cli(d)
        run_cli(d, '--uninstall')
        cfg = read_settings(d)
        assert cfg['hooks']['SessionStart'] == [foreign]
        assert cfg['model'] == 'opus'
        assert flint_commands(cfg) == []


def run_windows(config_dir, *args, home=None):
    """install.main() as on Windows (`install.WINDOWS`, os.name == 'nt')."""
    code = ('import sys; sys.path.insert(0, sys.argv[1]); import install; '
            'install.WINDOWS = True; sys.exit(install.main(sys.argv[2:]))')
    home = str(home or Path(config_dir) / 'home')
    env = dict(os.environ, CLAUDE_CONFIG_DIR=str(config_dir), HOME=home,
               FLINT_OFFLINE='1', FLINT_CLAUDE_BIN=str(Path(config_dir) / 'no-claude'))
    for var in MACHINE_VARS:
        env.pop(var, None)
    return subprocess.run([sys.executable, '-c', code, str(ROOT), *args],
                          env=env, capture_output=True, text=True)


def test_windows_only_strips_old_style_hooks_and_says_unsupported():
    for args in ((), ('--uninstall',)):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'settings.json').write_text(json.dumps(
                {'hooks': OLD_HOOKS, 'model': 'sonnet'}))
            r = run_windows(d, *args)
            assert r.returncode == 0, (args, r.stderr)
            assert 'Windows is unsupported' in r.stdout + r.stderr, args
            assert read_settings(d) == {'hooks': {'SessionStart': [HERDR_HOOK]},
                                        'model': 'sonnet'}, args
            assert sorted(snapshot(d)) == ['settings.json'], args


def test_windows_writes_nothing_when_no_old_hook_is_there():
    with tempfile.TemporaryDirectory() as d:
        mine = '{"model":"sonnet"}'
        (Path(d) / 'settings.json').write_text(mine)
        assert run_windows(d).returncode == 0
        assert (Path(d) / 'settings.json').read_text() == mine
    with tempfile.TemporaryDirectory() as d:
        assert run_windows(d).returncode == 0
        assert snapshot(d) == {}


def test_uninstall_py_wrapper_removes_entries():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'settings.json').write_text(json.dumps({'hooks': OLD_HOOKS}))
        env = dict(os.environ, CLAUDE_CONFIG_DIR=str(d), HOME=d)
        r = subprocess.run([sys.executable, str(ROOT / 'uninstall.py')],
                           env=env, capture_output=True, text=True)
        assert r.returncode == 0
        assert flint_commands(read_settings(d)) == []


def test_default_home_branch_without_claude_config_dir():
    # The branch real installs hit: no CLAUDE_CONFIG_DIR, settings under
    # ~/.claude. HOME points at the tmp.
    with tempfile.TemporaryDirectory() as d:
        env = {k: v for k, v in os.environ.items()
               if k not in ('CLAUDE_CONFIG_DIR',) + MACHINE_VARS}
        env['HOME'] = d
        env['FLINT_OFFLINE'] = '1'
        env['FLINT_CLAUDE_BIN'] = str(Path(d) / 'no-claude')
        r = subprocess.run([sys.executable, str(ROOT / 'install.py')],
                           env=env, capture_output=True, text=True)
        assert r.returncode == 0
        cfg = json.loads((Path(d) / '.claude' / 'settings.json').read_text())
        assert cfg['outputStyle'] == 'ACF'
        assert (Path(d) / '.claude' / '.flint-state.json').is_file()


def test_invalid_settings_json_aborts_without_clobber():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / 'settings.json'
        p.write_text('{broken')
        r = run_cli(d)
        assert r.returncode != 0
        assert 'nothing was changed' in r.stderr
        assert p.read_text() == '{broken'


def test_a_settings_json_that_is_not_an_object_aborts_without_clobber():
    for text in ('[]', '"x"', '1', 'null'):
        for args in ((), ('--uninstall',)):
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / 'settings.json'
                p.write_text(text)
                r = run_cli(d, *args)
                assert r.returncode != 0, (text, args)
                assert r.stderr.strip() == 'flint install: {} is not a JSON object; fix it ' \
                    'first, nothing was changed'.format(p), (text, args, r.stderr)
                assert snapshot(d) == {'settings.json': text.encode()}, (text, args)


def test_uninstall_without_state_adds_no_env():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'settings.json').write_text(json.dumps({'hooks': {'PreToolUse': 'x'}}))
        assert run_cli(d, '--uninstall').returncode == 0
        assert read_settings(d) == {'hooks': {'PreToolUse': 'x'}}


def test_uninstall_leaves_a_non_object_env_as_it_was():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'settings.json').write_text(json.dumps({'env': 'x'}))
        r = run_cli(d, '--uninstall')
        assert r.returncode == 0, r.stderr
        assert read_settings(d) == {'env': 'x'}


if __name__ == '__main__':
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            try:
                fn()
                print('ok  {}'.format(name))
            except Exception:
                failed += 1
                import traceback
                traceback.print_exc()
                print('FAIL {}'.format(name))
    print('PASS' if not failed else 'FAIL ({})'.format(failed))
    sys.exit(1 if failed else 0)
