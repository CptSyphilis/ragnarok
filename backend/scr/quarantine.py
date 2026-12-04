import os
import shutil
import stat
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import events
    from .pathmanager import QUARANTINE_DIR
    from .match_file import read_matches
except ImportError:
    import events
    from pathmanager import QUARANTINE_DIR
    from match_file import read_matches


def quarantine_files(matches, quarantine_dir=None, should_stop=None, on_event=None):
    quarantine_dir = Path(quarantine_dir) if quarantine_dir else QUARANTINE_DIR
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    moved = []
    for m in matches:
        if should_stop and should_stop():
            break
        src = Path(m['file'])
        try:
            mode = os.lstat(src).st_mode
        except OSError:
            events.debug(f"Source not found, skipping: {src}")
            continue
        if not (stat.S_ISREG(mode) or stat.S_ISLNK(mode)):
            events.debug(f"Not a file, skipping: {src}")
            continue
        dest = quarantine_dir / src.name
        n = 1
        while dest.exists():
            dest = quarantine_dir / f'{src.stem}_{n}{src.suffix}'
            n += 1
        try:
            shutil.move(str(src), str(dest))
            moved.append({'from': str(src), 'to': str(dest)})
            events.debug(f"Moved {src} -> {dest}")
            if on_event:
                on_event('item', file=str(src), to=str(dest))
        except Exception as e:
            events.debug(f"Failed to move {src} -> {dest}: {e}")
            continue
    events.debug(f"Quarantine complete. Moved {len(moved)} files")
    return moved


def add_arguments(parser):
    parser.add_argument('--from', dest='source', required=True, help='Match list written by scan --matches-out')
    parser.add_argument('--debug', action='store_true', help='Enable debug output')
    parser.add_argument('--json', action='store_true', help='Print progress as JSON lines')


def run(args) -> int:
    try:
        matches = read_matches(args.source)
    except ValueError as e:
        events.error(str(e))
        return 1
    moved = quarantine_files(matches, should_stop=events.stop_requested, on_event=events.emit)
    stopped = events.stop_requested() and len(moved) < len(matches)
    events.say(f'Moved {len(moved)} files to quarantine')
    events.emit('done', ok=True, stopped=stopped, count=len(moved))
    return 0


def register(subparsers):
    p = subparsers.add_parser('quarantine')
    add_arguments(p)
    p.set_defaults(func=run)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Move the files a scan found to quarantine')
    add_arguments(parser)
    parsed = parser.parse_args()
    events.set_json(parsed.json)
    events.set_debug(parsed.debug)
    events.install_stop_handler()
    sys.exit(run(parsed))
