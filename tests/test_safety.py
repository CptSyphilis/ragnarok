import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

CORE = Path('backend/scr/core.py').resolve()


@pytest.mark.parametrize('target, message', [
    ('/', 'Refusing to scan drive root'),
    ('/proc', 'Refusing to scan system directories'),
    ('/dev/shm', 'Refusing to scan system directories'),
])
def test_scan_refuses_root_and_system_dirs(target, message):
    proc = subprocess.run([sys.executable, str(CORE), 'scan', '--path', target],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 2
    assert message in proc.stdout


def test_quarantine_keeps_files_with_the_same_name(tmp_path):
    from backend.scr import core
    for folder in ('a', 'b'):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / 'invoice.pdf').write_text(f'from {folder}', encoding='utf-8')
    matches = [{'file': str(tmp_path / f / 'invoice.pdf')} for f in ('a', 'b')]

    moved = core.quarantine_files(matches, quarantine_dir=tmp_path / 'quarantine')

    assert len(moved) == 2
    contents = sorted(p.read_text(encoding='utf-8') for p in (tmp_path / 'quarantine').iterdir())
    assert contents == ['from a', 'from b']


def test_scan_skips_the_quarantine_folder(tmp_path, monkeypatch):
    from backend.scr import core
    quarantine = tmp_path / 'quarantine'
    quarantine.mkdir()
    (quarantine / 'old.txt').write_text('evil_payload', encoding='utf-8')
    from backend.scr import scan
    monkeypatch.setattr(scan, 'QUARANTINE_DIR', quarantine)

    sigs = core.load_signatures()
    assert core.scan_path(str(tmp_path), sigs) == []


def test_user_signatures_are_added_to_the_built_in_list(tmp_path, monkeypatch):
    from backend.scr import core, signature_loader
    user_file = tmp_path / 'signatures.json'
    user_file.write_text('{"signatures": ["MY_CUSTOM_MARKER"]}', encoding='utf-8')
    monkeypatch.setattr(signature_loader, 'USER_SIGNATURES_FILE', user_file)

    sources = {s['source'] for s in core.load_signatures()}
    assert 'MY_CUSTOM_MARKER' in sources
    assert 'evil_payload' in sources


def test_app_folders_follow_xdg_and_overrides(tmp_path, monkeypatch):
    from backend.scr import pathmanager
    monkeypatch.delenv('RAGNAROK_DATA_DIR')
    monkeypatch.delenv('RAGNAROK_CONFIG_DIR')
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path / 'xdg-data'))
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / 'xdg-config'))
    try:
        importlib.reload(pathmanager)
        assert pathmanager.DATA_DIR == tmp_path / 'xdg-data' / 'ragnarok'
        assert pathmanager.CONFIG_DIR == tmp_path / 'xdg-config' / 'ragnarok'
        assert pathmanager.QUARANTINE_DIR.is_dir()
        assert pathmanager.SCR_DIR not in pathmanager.LOGS_DIR.parents
    finally:
        monkeypatch.undo()
        importlib.reload(pathmanager)
    assert str(pathmanager.DATA_DIR) == os.environ['RAGNAROK_DATA_DIR']
