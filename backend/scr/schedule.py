import datetime
import json
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import events
except ImportError:
    import events
try:
    from .pathmanager import SCHEDULES_FILE
except ImportError:
    from pathmanager import SCHEDULES_FILE


def schedule_scan(cron_expr, path, signatures=None):
    sched_file = SCHEDULES_FILE
    entry = {
        'when': cron_expr,
        'path': path,
        'created_at': datetime.datetime.now(datetime.timezone.utc).isoformat()
    }
    if signatures:
        entry['signatures'] = signatures
    data = []
    if sched_file.exists():
        try:
            data = json.loads(sched_file.read_text(encoding='utf-8'))
        except Exception:
            data = []
    data.append(entry)
    sched_file.write_text(json.dumps(data, indent=2), encoding='utf-8')
    events.debug(f"Saved schedule entry to {sched_file}")
    return sched_file


def add_arguments(parser):
    parser.add_argument('--cron', required=True, help='Cron-like expression for schedule (stored, not executed)')
    parser.add_argument('--path', required=True, help='Path to scan on schedule (required)')
    parser.add_argument('--signatures', help='Path to signatures.json')


def run(args) -> int:
    sched = schedule_scan(args.cron, path=args.path, signatures=args.signatures)
    print(f'Schedule saved to: {sched}')
    return 0


def register(subparsers):
    p = subparsers.add_parser('schedule')
    add_arguments(p)
    p.set_defaults(func=run)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Save a scheduled scan')
    add_arguments(parser)
    sys.exit(run(parser.parse_args()))
