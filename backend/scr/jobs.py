import json
import os
import queue
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

CORE = Path(__file__).with_name('core.py')


def _parse(line):
    text = line.rstrip('\n')
    try:
        data = json.loads(text)
    except ValueError:
        return {'event': 'log', 'text': text}
    if isinstance(data, dict) and isinstance(data.get('event'), str):
        return data
    return {'event': 'log', 'text': text}


class Job:
    def __init__(self, action, args, stdin_text=None, hard_stop_after=None, argv=None):
        self.action = action
        self.argv = list(argv) if argv else [sys.executable, '-u', str(CORE), action, *args, '--json']
        self._stdin_text = stdin_text
        self.hard_stop_after = hard_stop_after
        self._proc = None
        self._queue = queue.Queue()
        self._reader_done = threading.Event()
        self._exit_sent = False
        self._stop_time = None
        self._killed = False
        self.paused = False

    @property
    def pid(self):
        return self._proc.pid if self._proc else None

    @property
    def running(self):
        return self._proc is not None and self._proc.poll() is None

    def start(self):
        self._proc = subprocess.Popen(self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True, bufsize=1,
                                      start_new_session=True)
        try:
            if self._stdin_text:
                self._proc.stdin.write(self._stdin_text)
            self._proc.stdin.close()
        except (BrokenPipeError, OSError):
            pass
        self._stdin_text = None
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            for line in self._proc.stdout:
                self._queue.put(_parse(line))
        finally:
            self._reader_done.set()

    def poll_events(self):
        finished = self._reader_done.is_set()
        out = []
        while True:
            try:
                out.append(self._queue.get_nowait())
            except queue.Empty:
                break
        if (self._stop_time is not None and self.hard_stop_after is not None and not self._killed
                and self.running and time.monotonic() - self._stop_time >= self.hard_stop_after):
            self._killed = True
            self._signal(signal.SIGKILL)
        if finished and not self._exit_sent:
            code = self._proc.wait()
            self._exit_sent = True
            self.paused = False
            out.append({'event': 'exit', 'code': code})
        return out

    def _signal(self, sig):
        try:
            os.killpg(self._proc.pid, sig)
        except ProcessLookupError:
            pass
        except OSError:
            self._proc.send_signal(sig)

    def pause(self):
        if self.running and not self.paused:
            self._signal(signal.SIGSTOP)
            self.paused = True

    def resume(self):
        if self.running and self.paused:
            self._signal(signal.SIGCONT)
            self.paused = False

    def stop(self):
        if not self.running:
            return
        self._signal(signal.SIGTERM)
        if self.paused:
            self._signal(signal.SIGCONT)
            self.paused = False
        if self._stop_time is None:
            self._stop_time = time.monotonic()
