import json
import os
import subprocess
import sys
import time
from pathlib import Path

SCR = Path(__file__).resolve().parents[1] / 'backend' / 'scr'
CORE = SCR / 'core.py'


def run_core(*args, stdin=None, timeout=120, env=None):
    full_env = {**os.environ, **env} if env else None
    return subprocess.run([sys.executable, str(CORE), *args], input=stdin, capture_output=True,
                          text=True, timeout=timeout, env=full_env)


def parse(proc):
    return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]


def run_core_json(*args, stdin=None):
    proc = run_core(*args, '--json', stdin=stdin)
    return parse(proc)


def first(events, name):
    for e in events:
        if e.get('event') == name:
            return e
    raise AssertionError(f'no {name!r} event in {events!r}')


def make(folder, name, content='MALWARE_SIGNATURE_EXAMPLE'):
    path = Path(folder) / name
    path.write_text(content, encoding='utf-8')
    return path


def match_file(folder, files):
    path = Path(folder) / 'matches.json'
    path.write_text(json.dumps([{'file': str(f), 'signature': 'MALWARE_SIGNATURE_EXAMPLE'} for f in files]),
                    encoding='utf-8')
    return path


def wait_for(condition, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    raise AssertionError('condition not met in time')


def proc_state(job):
    return Path(f'/proc/{job.pid}/stat').read_text().rsplit(')', 1)[1].split()[0]


def drain_until_exit(job, timeout=30.0):
    collected = []
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        collected.extend(job.poll_events())
        if collected and collected[-1].get('event') == 'exit':
            return collected
        time.sleep(0.02)
    raise AssertionError(f'job did not exit; got {collected[-5:]!r}')
