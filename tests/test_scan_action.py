import json
import subprocess
import sys

from backend.scr import scan
from tests.helpers import SCR, first, make, run_core, run_core_json


def test_scan_json_events(tmp_path):
    bad = make(tmp_path, 'bad.txt')
    make(tmp_path, 'ok.txt', 'fine')
    ev = run_core_json('scan', '--path', str(tmp_path))
    assert first(ev, 'total')['count'] == 2
    assert [e['file'] for e in ev if e['event'] == 'item'] == [str(bad)]
    done = first(ev, 'done')
    assert done['ok'] and not done['stopped'] and done['found'] == 1 and done['scanned'] == 2
    assert done['report']


def test_scan_json_output_is_only_json(tmp_path):
    make(tmp_path, 'bad.txt')
    proc = run_core('scan', '--path', str(tmp_path), '--debug', '--json')
    assert proc.returncode == 0
    for line in proc.stdout.splitlines():
        json.loads(line)


def test_scan_demo_flags_one_file():
    ev = run_core_json('scan', '--demo')
    files = {e['file'] for e in ev if e['event'] == 'item'}
    assert len(files) == 1 and next(iter(files)).endswith('dummy_malicious.txt')
    assert first(ev, 'done')['found'] >= 1


def test_scan_without_path_or_demo_fails():
    proc = run_core('scan')
    assert proc.returncode != 0


def test_scan_path_stops_when_asked(tmp_path):
    for i in range(5):
        make(tmp_path, f'f{i}.txt')
    seen, meta = [], {}
    matches = scan.scan_path(tmp_path, scan.load_signatures(), result_meta=meta,
                             should_stop=lambda: len(seen) >= 2,
                             on_event=lambda e, **f: seen.append(f) if e == 'item' else None)
    assert meta['stopped'] is True
    assert len(matches) == 2


def test_scan_matches_out_written(tmp_path):
    bad = make(tmp_path, 'bad.txt')
    out = tmp_path / 'm.json'
    run_core_json('scan', '--path', str(bad), '--matches-out', str(out))
    assert json.loads(out.read_text())[0]['file'] == str(bad)


def test_scan_py_runs_standalone(tmp_path):
    make(tmp_path, 'ok.txt', 'fine')
    proc = subprocess.run([sys.executable, str(SCR / 'scan.py'), '--path', str(tmp_path)],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0
    assert 'Scan complete. Report written to:' in proc.stdout


def test_progress_events_are_throttled(tmp_path):
    for i in range(400):
        make(tmp_path, f'{i}.txt', 'fine')
    ev = run_core_json('scan', '--path', str(tmp_path))
    progress = [e for e in ev if e['event'] == 'progress']
    assert 1 <= len(progress) < 100
    assert progress[-1]['done'] == 400
