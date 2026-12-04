import json
import os
import stat
from pathlib import Path

import pytest

from backend.scr import page_scanner


class FakePanel:
    busy = False

    def __init__(self):
        self.jobs = []

    def clear_log(self):
        pass

    def run(self, job, on_event=None, on_exit=None):
        self.jobs.append(job)
        return True


class FakeApp:
    def __init__(self):
        self.settings = {}
        self.status = []

    def set_status(self, text, color=None):
        self.status.append(text)


def test_threat_job_acts_only_on_confirmed_files():
    page_scanner.MATCHES_FILE.parent.mkdir(parents=True, exist_ok=True)
    page_scanner.MATCHES_FILE.write_text(json.dumps([{'file': '/a/confirmed.txt'}, {'file': '/a/not_shown.txt'}]))
    page = page_scanner.ScannerPage(FakeApp())
    page.panel = FakePanel()
    page._run_threat_job('remove', ['/a/confirmed.txt'], 'Removing threats...')
    job = page.panel.jobs[0]
    source = Path(job.argv[job.argv.index('--from') + 1])
    assert [m['file'] for m in json.loads(source.read_text())] == ['/a/confirmed.txt']
    assert stat.S_IMODE(os.stat(source).st_mode) == 0o600


class FakeJob:
    action = 'scan'
    paused = False
    running = True

    def __init__(self, batches):
        self.batches = list(batches)

    def start(self):
        pass

    def poll_events(self):
        return self.batches.pop(0) if self.batches else []

    def stop(self):
        pass


def test_job_panel_keeps_polling_when_a_page_handler_fails():
    tk = pytest.importorskip('tkinter')
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip('no display')
    from backend.scr.gui_joblist import JobPanel
    app = FakeApp()
    app.status_var = tk.StringVar(master=root)
    panel = JobPanel(root, app, '#ffffff', 'START', lambda: None)
    exits = []

    def bad_handler(ev):
        raise RuntimeError('page bug')
    job = FakeJob([[{'event': 'item', 'file': 'x'}], [{'event': 'exit', 'code': 0}]])
    try:
        panel.run(job, bad_handler, lambda code, stopped: exits.append((code, stopped)))
        for _ in range(100):
            root.update()
            if exits:
                break
            root.after(20)
        assert exits == [(0, False)]
        assert not panel.busy
    finally:
        root.destroy()
