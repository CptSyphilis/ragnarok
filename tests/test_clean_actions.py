import argparse
import json
from pathlib import Path

import pytest

from backend.scr import clean, events, privileged
from backend.scr.cleaner_rules import Category
from tests.helpers import first, parse, run_core


def fake_home(tmp_path):
    home = tmp_path / 'home'
    (home / '.cache/thumbnails/normal').mkdir(parents=True)
    (home / '.cache/thumbnails/normal/a.png').write_bytes(b't' * 100)
    (home / '.var/app/org.example.App/cache').mkdir(parents=True)
    (home / '.var/app/org.example.App/cache/blob').write_bytes(b'f' * 50)
    return home


def test_analyze_lists_categories_and_touches_nothing(tmp_path):
    home = fake_home(tmp_path)
    proc = run_core('analyze', '--only', 'thumbnails,flatpak_caches', '--json', env={'HOME': str(home)})
    assert proc.returncode == 0, proc.stdout + proc.stderr
    ev = parse(proc)
    items = {e['id']: e for e in ev if e['event'] == 'item'}
    assert items['thumbnails']['size'] == 100 and items['flatpak_caches']['size'] == 50
    assert items['thumbnails']['default'] is True and items['thumbnails']['group'] == 'Caches'
    assert first(ev, 'done')['size'] == 150
    assert (home / '.cache/thumbnails/normal/a.png').exists()
    assert (home / '.var/app/org.example.App/cache/blob').exists()


def test_clean_only_named_categories(tmp_path):
    home = fake_home(tmp_path)
    proc = run_core('clean', '--only', 'thumbnails', '--yes', '--json', env={'HOME': str(home)})
    assert proc.returncode == 0, proc.stdout + proc.stderr
    ev = parse(proc)
    assert not (home / '.cache/thumbnails/normal/a.png').exists()
    assert (home / '.cache/thumbnails').is_dir()
    assert (home / '.var/app/org.example.App/cache/blob').exists()
    assert first(ev, 'item')['status'] == 'cleaned'
    assert first(ev, 'done') == {'event': 'done', 'ok': True, 'stopped': False, 'freed': 100}


def test_clean_without_yes_is_refused_off_a_terminal(tmp_path):
    home = fake_home(tmp_path)
    proc = run_core('clean', '--only', 'thumbnails', '--json', env={'HOME': str(home)})
    assert proc.returncode == 2
    assert first(parse(proc), 'error')['text'] == 'Add --yes to clean without asking'
    assert (home / '.cache/thumbnails/normal/a.png').exists()


def test_blocked_and_missing_ids_are_skipped(tmp_path):
    home = fake_home(tmp_path)
    (home / '.config/Claude/Cache').mkdir(parents=True)
    (home / '.config/Claude/Cache/x').write_bytes(b'c')
    (home / '.config/Claude/SingletonLock').symlink_to('host-1')
    proc = run_core('clean', '--only', 'claude_desktop,nope', '--yes', '--json', env={'HOME': str(home)})
    statuses = {e['id']: e['status'] for e in parse(proc) if e['event'] == 'item'}
    assert statuses == {'claude_desktop': 'blocked', 'nope': 'missing'}
    assert (home / '.config/Claude/Cache/x').exists()


def system_category(cid, command, root):
    return Category(id=cid, name=cid, group='System', kind='system', default=True, needs_root=True,
                    roots=[root], command=command)


@pytest.fixture
def json_events(capsys):
    events.set_json(True)
    events.reset_stop()
    yield lambda: [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]
    events.set_json(False)


def clean_args(only):
    parser = argparse.ArgumentParser()
    clean.add_arguments(parser)
    return parser.parse_args(['--only', only, '--yes'])


def test_system_ids_go_to_privileged_in_one_call(tmp_path, monkeypatch, json_events):
    cats = [system_category('apt_cache', 'apt_cache', tmp_path), system_category('old_logs', 'old_logs', tmp_path)]
    monkeypatch.setattr(clean, '_categories', lambda: cats)
    calls = []
    monkeypatch.setattr(privileged, 'run', lambda ids, **kw: calls.append(ids) or {i: True for i in ids})
    assert clean.run(clean_args('apt_cache,old_logs')) == 0
    assert calls == [['apt_cache', 'old_logs']]
    assert [e['status'] for e in json_events() if e['event'] == 'item'] == ['cleaned', 'cleaned']


def test_cancelled_password_marks_system_items_cancelled(tmp_path, monkeypatch, json_events):
    monkeypatch.setattr(clean, '_categories', lambda: [system_category('apt_cache', 'apt_cache', tmp_path)])
    monkeypatch.setattr(privileged, 'run', lambda ids, **kw: None)
    clean.run(clean_args('apt_cache'))
    assert [e['status'] for e in json_events() if e['event'] == 'item'] == ['cancelled']
