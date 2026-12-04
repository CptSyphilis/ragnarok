import sys

from backend.scr.jobs import Job
from tests.helpers import drain_until_exit, first, make, proc_state, wait_for


def test_job_runs_scan_and_reports_exit(tmp_path):
    make(tmp_path, 'bad.txt')
    job = Job('scan', ['--path', str(tmp_path)])
    job.start()
    ev = drain_until_exit(job)
    assert first(ev, 'done')['found'] == 1
    assert ev[-1] == {'event': 'exit', 'code': 0}
    assert not job.running


def test_pause_resume_stop_on_real_scan(tmp_path):
    for i in range(5000):
        make(tmp_path, f'{i}.txt', 'x' * 500)
    job = Job('scan', ['--path', str(tmp_path)], hard_stop_after=10.0)
    job.start()
    seen = []
    wait_for(lambda: seen.extend(job.poll_events()) or any(e['event'] == 'total' for e in seen))
    job.pause()
    wait_for(lambda: proc_state(job) == 'T')
    assert job.paused
    job.resume()
    wait_for(lambda: proc_state(job) != 'T')
    job.pause()
    job.stop()
    ev = seen + drain_until_exit(job, timeout=15)
    assert first(ev, 'done')['stopped'] is True
    assert ev[-1]['code'] == 0


def test_password_never_in_argv(tmp_path):
    job = Job('encrypt', ['--path', str(tmp_path)], stdin_text='hunter2\n')
    assert 'hunter2' not in ' '.join(job.argv)


def test_non_json_lines_become_log_events():
    code = 'print("plain text"); print("[1, 2]"); print("{\\"event\\": \\"done\\", \\"ok\\": true}")'
    job = Job('scan', [], argv=[sys.executable, '-c', code])
    job.start()
    ev = drain_until_exit(job)
    assert ev[0] == {'event': 'log', 'text': 'plain text'}
    assert ev[1] == {'event': 'log', 'text': '[1, 2]'}
    assert ev[2] == {'event': 'done', 'ok': True}


def test_hard_stop_kills_a_job_that_ignores_stop():
    code = 'import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print("{\\"event\\": \\"log\\", \\"text\\": \\"up\\"}", flush=True); time.sleep(60)'
    job = Job('scan', [], hard_stop_after=0.5, argv=[sys.executable, '-c', code])
    job.start()
    seen = []
    wait_for(lambda: seen.extend(job.poll_events()) or bool(seen))
    job.stop()
    ev = drain_until_exit(job, timeout=10)
    assert ev[-1]['event'] == 'exit' and ev[-1]['code'] != 0


def test_no_hard_stop_without_timeout():
    code = 'import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print("{\\"event\\": \\"log\\", \\"text\\": \\"up\\"}", flush=True); time.sleep(1.5)'
    job = Job('encrypt', [], argv=[sys.executable, '-c', code])
    job.start()
    seen = []
    wait_for(lambda: seen.extend(job.poll_events()) or bool(seen))
    job.stop()
    ev = drain_until_exit(job, timeout=10)
    assert ev[-1] == {'event': 'exit', 'code': 0}
