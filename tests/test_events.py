import json
import os
import signal

import pytest

from backend.scr import events


@pytest.fixture(autouse=True)
def reset_modes():
    events.set_json(False)
    events.set_debug(False)
    events.reset_stop()
    yield
    events.set_json(False)
    events.set_debug(False)
    events.reset_stop()


def test_emit_prints_one_json_line_in_json_mode(capsys):
    events.set_json(True)
    events.emit('item', file='/tmp/a b.txt', signature='X')
    assert json.loads(capsys.readouterr().out) == {'event': 'item', 'file': '/tmp/a b.txt', 'signature': 'X'}


def test_emit_is_silent_in_human_mode(capsys):
    events.emit('progress', done=1)
    assert capsys.readouterr().out == ''


def test_say_becomes_log_event_in_json_mode(capsys):
    events.set_json(True)
    events.say('hello')
    assert json.loads(capsys.readouterr().out) == {'event': 'log', 'text': 'hello'}


def test_say_prints_plain_text_in_human_mode(capsys):
    events.say('hello')
    assert capsys.readouterr().out == 'hello\n'


def test_debug_only_in_human_debug_mode(capsys):
    events.set_debug(True)
    events.debug('x')
    events.set_json(True)
    events.debug('y')
    assert capsys.readouterr().out == '[DEBUG] x\n'


def test_error_goes_to_stderr_in_human_mode_and_event_in_json_mode(capsys):
    events.error('bad')
    events.set_json(True)
    events.error('worse')
    out = capsys.readouterr()
    assert out.err == 'bad\n'
    assert json.loads(out.out) == {'event': 'error', 'text': 'worse'}


def test_sigterm_sets_stop_flag_instead_of_exiting():
    previous = signal.getsignal(signal.SIGTERM)
    try:
        events.install_stop_handler()
        os.kill(os.getpid(), signal.SIGTERM)
        assert events.stop_requested()
    finally:
        signal.signal(signal.SIGTERM, previous)


def test_request_stop_and_reset():
    events.request_stop()
    assert events.stop_requested()
    events.reset_stop()
    assert not events.stop_requested()
