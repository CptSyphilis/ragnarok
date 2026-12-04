import json
import signal
import sys

_json = False
_debug = False
_stop = False


def set_json(enabled: bool) -> None:
    global _json
    _json = bool(enabled)


def is_json() -> bool:
    return _json


def set_debug(enabled: bool) -> None:
    global _debug
    _debug = bool(enabled)


def is_debug() -> bool:
    return _debug


def emit(event: str, **fields) -> None:
    if _json:
        print(json.dumps({'event': event, **fields}), flush=True)


def say(text: str) -> None:
    if _json:
        emit('log', text=text)
    else:
        print(text, flush=True)


def debug(text: str) -> None:
    if _debug and not _json:
        print(f'[DEBUG] {text}', flush=True)


def error(text: str) -> None:
    if _json:
        emit('error', text=text)
    else:
        print(text, file=sys.stderr, flush=True)


def _on_sigterm(signum, frame):
    request_stop()


def install_stop_handler() -> None:
    signal.signal(signal.SIGTERM, _on_sigterm)


def stop_requested() -> bool:
    return _stop


def request_stop() -> None:
    global _stop
    _stop = True


def reset_stop() -> None:
    global _stop
    _stop = False
