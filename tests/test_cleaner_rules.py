import os
from fnmatch import fnmatch
from pathlib import Path

from backend.scr import cleaner_rules

FORBIDDEN = ['~/.claude/projects', '~/.claude/skills', '~/.claude/plugins', '~/.claude/settings.json',
             '~/.claude/.credentials.json', '~/.claude/history.jsonl', '~/.claude/sessions',
             '~/.codex/sessions', '~/.codex/packages', '~/.codex/memories', '~/.codex/auth.json',
             '~/.codex/config.toml', '~/.codex/history.jsonl', '~/.config/Claude/IndexedDB',
             '~/.config/Claude/claude-code', '~/.config/Claude/local-agent-mode-sessions',
             '~/.config/Claude/Local Storage', '~/.config/Claude/Cookies']


def test_bundled_rules_are_valid_and_unique():
    rules = cleaner_rules.load_rules()
    assert rules and len({r['id'] for r in rules}) == len(rules)
    assert all(cleaner_rules.validate_rule(r) is None for r in rules)


def test_bundled_rules_never_cover_user_data():
    for r in cleaner_rules.load_rules():
        for p in r['paths']:
            for f in FORBIDDEN:
                assert not (f == p or f.startswith(p.rstrip('/') + '/') or fnmatch(f, p)
                            or fnmatch(f, p + '/*')), (r['id'], p, f)


def test_parent_dir_and_outside_paths_rejected():
    base = {'id': 'x', 'name': 'X', 'group': 'Caches', 'kind': 'files', 'default': True}
    assert cleaner_rules.validate_rule({**base, 'paths': ['~/../etc']})
    assert cleaner_rules.validate_rule({**base, 'paths': ['/etc']})
    assert cleaner_rules.validate_rule({**base, 'paths': ['/tmp']})
    assert cleaner_rules.validate_rule({**base, 'paths': ['~/.cache/x']}) is None


def test_discover_expands_globs_and_skips_missing(tmp_path):
    (tmp_path / '.var/app/a/cache').mkdir(parents=True)
    (tmp_path / '.var/app/b/cache').mkdir(parents=True)
    cats = {c.id: c for c in cleaner_rules.discover(cleaner_rules.load_rules(), home=tmp_path, mounts=[])}
    assert sorted(r.parent.name for r in cats['flatpak_caches'].roots) == ['a', 'b']
    assert 'thumbnails' not in cats


def test_symlinked_root_is_dropped(tmp_path):
    docs = tmp_path / 'Documents'
    docs.mkdir()
    (tmp_path / '.cache').mkdir()
    (tmp_path / '.cache/thumbnails').symlink_to(docs)
    cats = {c.id for c in cleaner_rules.discover(cleaner_rules.load_rules(), home=tmp_path, mounts=[])}
    assert 'thumbnails' not in cats


def test_lock_blocks_category(tmp_path):
    (tmp_path / '.config/Claude/Cache').mkdir(parents=True)
    (tmp_path / '.config/Claude/SingletonLock').symlink_to('host-123')
    cats = {c.id: c for c in cleaner_rules.discover(cleaner_rules.load_rules(), home=tmp_path, mounts=[])}
    assert cats['claude_desktop'].blocked == 'Close Claude Desktop to clean this'


def test_tmp_maps_to_host_root_in_flatpak(monkeypatch):
    monkeypatch.setattr(cleaner_rules, 'IN_FLATPAK', True)
    assert cleaner_rules.host_path('/tmp') == Path('/run/host/root/tmp')


def test_spotify_offline_music_is_its_own_unticked_category(tmp_path):
    (tmp_path / '.var/app/com.spotify.Client/cache/spotify/Storage').mkdir(parents=True)
    (tmp_path / '.var/app/org.other.App/cache').mkdir(parents=True)
    cats = {c.id: c for c in cleaner_rules.discover(cleaner_rules.load_rules(), home=tmp_path, mounts=[])}
    assert [r.parent.name for r in cats['flatpak_caches'].roots] == ['org.other.App']
    assert cats['spotify_cache'].default is False and 'offline' in cats['spotify_cache'].warning


def test_claude_code_blocked_while_a_session_runs(tmp_path, monkeypatch):
    (tmp_path / '.claude/paste-cache').mkdir(parents=True)
    sessions = tmp_path / '.claude/sessions'
    sessions.mkdir()
    live = sessions / f'{os.getpid()}.json'
    live.write_text('{}')
    cats = {c.id: c for c in cleaner_rules.discover(cleaner_rules.load_rules(), home=tmp_path, mounts=[])}
    assert cats['claude_code'].blocked == 'Close Claude Code to clean this'
    live.unlink()
    (sessions / '4194305.json').write_text('{}')
    cats = {c.id: c for c in cleaner_rules.discover(cleaner_rules.load_rules(), home=tmp_path, mounts=[])}
    assert cats['claude_code'].blocked is None
    monkeypatch.setattr(cleaner_rules, 'IN_FLATPAK', True)
    cats = {c.id: c for c in cleaner_rules.discover(cleaner_rules.load_rules(), home=tmp_path, mounts=[])}
    assert cats['claude_code'].blocked == 'Close Claude Code to clean this'


def test_temp_files_skip_claude_scratch_folders():
    rule = next(r for r in cleaner_rules.load_rules() if r['id'] == 'temp_files')
    assert any(fnmatch('claude-1000', pat) for pat in rule.get('exclude', []))
