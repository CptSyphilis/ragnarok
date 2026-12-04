def test_core_still_exposes_old_names():
    from backend.scr import core, signature_loader, report, schedule
    assert core.load_signatures is signature_loader.load_signatures
    assert core.write_report is report.write_report
    assert core.schedule_scan is schedule.schedule_scan


def test_load_settings_reads_fresh_each_call(tmp_path, monkeypatch):
    from backend.scr import pathmanager
    f = tmp_path / 'settings.json'
    monkeypatch.setattr(pathmanager, 'SETTINGS_FILE', f)
    assert pathmanager.load_settings() == {}
    f.write_text('{"safe_delete": true}')
    assert pathmanager.load_settings() == {'safe_delete': True}
    f.write_text('{broken')
    assert pathmanager.load_settings() == {}


def test_schedule_subcommand_still_works(tmp_path):
    import json
    import subprocess
    import sys
    from pathlib import Path
    from backend.scr import pathmanager
    core = Path('backend/scr/core.py').resolve()
    proc = subprocess.run([sys.executable, str(core), 'schedule', '--cron', '*/30 * * * *', '--path', str(tmp_path)],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0
    assert 'Schedule saved to:' in proc.stdout
    entries = json.loads(pathmanager.SCHEDULES_FILE.read_text())
    assert entries[-1]['path'] == str(tmp_path)
