import json

import pytest

from backend.scr import pathmanager, remove
from tests.helpers import first, make, match_file, parse, run_core, run_core_json


@pytest.fixture
def settings():
    original = pathmanager.SETTINGS_FILE.read_text() if pathmanager.SETTINGS_FILE.exists() else None
    pathmanager.SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)

    def write(data):
        pathmanager.SETTINGS_FILE.write_text(json.dumps(data))
    yield write
    if original is None:
        pathmanager.SETTINGS_FILE.unlink(missing_ok=True)
    else:
        pathmanager.SETTINGS_FILE.write_text(original)


def test_quarantine_from_match_file(tmp_path):
    victim = make(tmp_path, 'a b ø.txt')
    ev = run_core_json('quarantine', '--from', str(match_file(tmp_path, [victim])))
    assert not victim.exists()
    assert first(ev, 'done')['count'] == 1
    moved_to = first(ev, 'item')['to']
    assert moved_to.startswith(str(pathmanager.QUARANTINE_DIR))


def test_remove_from_match_file(tmp_path, settings):
    settings({})
    victim = make(tmp_path, 'x.txt')
    keep = make(tmp_path, 'keep.txt', 'fine')
    ev = run_core_json('remove', '--from', str(match_file(tmp_path, [victim])))
    assert not victim.exists() and keep.exists()
    assert first(ev, 'done') == {'event': 'done', 'ok': True, 'stopped': False, 'count': 1}


def test_remove_refused_under_safe_delete(tmp_path, settings):
    settings({'safe_delete': True})
    victim = make(tmp_path, 'x.txt')
    proc = run_core('remove', '--from', str(match_file(tmp_path, [victim])), '--json')
    assert proc.returncode == 2 and victim.exists()
    assert 'Safe delete is on' in first(parse(proc), 'error')['text']


def test_remove_force_delete_overrides_safe_delete(tmp_path, settings):
    settings({'safe_delete': True})
    victim = make(tmp_path, 'x.txt')
    proc = run_core('remove', '--from', str(match_file(tmp_path, [victim])), '--force-delete', '--json')
    assert proc.returncode == 0 and not victim.exists()


@pytest.mark.parametrize('action', ['quarantine', 'remove'])
def test_missing_or_corrupt_match_file_touches_nothing(tmp_path, settings, action):
    settings({})
    victim = make(tmp_path, 'x.txt')
    bad = tmp_path / 'bad.json'
    bad.write_text('{not json')
    empty = tmp_path / 'empty.json'
    empty.write_text('')
    for path in (tmp_path / 'nope.json', bad, empty):
        proc = run_core(action, '--from', str(path), '--json')
        assert proc.returncode == 1 and victim.exists()
        assert json.loads(proc.stdout.splitlines()[-1])['event'] == 'error'


def test_remove_stops_between_files(tmp_path):
    files = [make(tmp_path, f'f{i}.txt') for i in range(4)]
    calls = []
    removed = remove.remove_files([{'file': str(f)} for f in files],
                                  should_stop=lambda: len(calls) >= 1,
                                  on_event=lambda e, **k: calls.append(k))
    assert removed == [str(files[0])]
    assert all(f.exists() for f in files[1:])


def test_remove_skips_entries_that_are_not_regular_files(tmp_path):
    folder = tmp_path / 'dir'
    folder.mkdir()
    removed = remove.remove_files([{'file': str(folder)}, {'file': str(tmp_path / 'gone.txt')}])
    assert removed == [] and folder.exists()


def test_newline_in_file_name_round_trips(tmp_path):
    victim = make(tmp_path, 'odd\nname.txt')
    ev = run_core_json('quarantine', '--from', str(match_file(tmp_path, [victim])))
    assert [e['file'] for e in ev if e['event'] == 'item'] == [str(victim)]


def test_duplicate_matches_count_once(tmp_path, settings):
    settings({})
    victim = make(tmp_path, 'x.txt')
    mf = tmp_path / 'm.json'
    mf.write_text(json.dumps([{'file': str(victim), 'signature': 'a'}, {'file': str(victim), 'signature': 'b'}]))
    ev = run_core_json('remove', '--from', str(mf))
    assert first(ev, 'done')['count'] == 1


def test_quarantine_skips_entries_that_are_not_regular_files(tmp_path):
    from backend.scr import quarantine
    folder = tmp_path / 'dir'
    folder.mkdir()
    (folder / 'inside.txt').write_text('keep')
    moved = quarantine.quarantine_files([{'file': str(folder)}], quarantine_dir=tmp_path / 'q')
    assert moved == [] and (folder / 'inside.txt').exists()
