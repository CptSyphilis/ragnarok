import os
import stat
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import events
    from .pathmanager import load_settings
    from .match_file import read_matches
except ImportError:
    import events
    from pathmanager import load_settings
    from match_file import read_matches

SAFE_DELETE_MESSAGE = 'Safe delete is on; turn it off in Settings or use --force-delete'


def remove_files(matches, should_stop=None, on_event=None) -> list:
    removed = []
    for m in matches:
        if should_stop and should_stop():
            break
        path = m['file']
        try:
            if not stat.S_ISREG(os.lstat(path).st_mode):
                continue
        except OSError:
            continue
        try:
            os.remove(path)
        except OSError as e:
            if on_event:
                on_event('error', text=f'Could not remove {path}: {e}')
            continue
        removed.append(path)
        events.debug(f'Removed {path}')
        if on_event:
            on_event('item', file=path)
    return removed


def add_arguments(parser):
    parser.add_argument('--from', dest='source', required=True, help='Match list written by scan --matches-out')
    parser.add_argument('--force-delete', action='store_true', help='Remove even if safe_delete is on in settings')
    parser.add_argument('--debug', action='store_true', help='Enable debug output')
    parser.add_argument('--json', action='store_true', help='Print progress as JSON lines')


def run(args) -> int:
    if load_settings().get('safe_delete') and not args.force_delete:
        events.error(SAFE_DELETE_MESSAGE)
        return 2
    try:
        matches = read_matches(args.source)
    except ValueError as e:
        events.error(str(e))
        return 1
    removed = remove_files(matches, should_stop=events.stop_requested, on_event=events.emit)
    stopped = events.stop_requested() and len(removed) < len(matches)
    events.say(f'Removed {len(removed)} files')
    events.emit('done', ok=True, stopped=stopped, count=len(removed))
    return 0


def register(subparsers):
    p = subparsers.add_parser('remove')
    add_arguments(p)
    p.set_defaults(func=run)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Remove the files a scan found')
    add_arguments(parser)
    parsed = parser.parse_args()
    events.set_json(parsed.json)
    events.set_debug(parsed.debug)
    events.install_stop_handler()
    sys.exit(run(parsed))
