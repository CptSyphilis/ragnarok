import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import events, cleaner_files, cleaner_rules
except ImportError:
    import events
    import cleaner_files
    import cleaner_rules


def _categories():
    return cleaner_rules.discover(cleaner_rules.load_rules())


def _measure(category):
    if category.kind == 'firefox_history':
        return 0, len(category.roots)
    return cleaner_files.measure(category, should_stop=events.stop_requested)


def parse_ids(text):
    return [i for i in dict.fromkeys(part.strip() for part in (text or '').split(',')) if i]


def add_arguments(parser):
    parser.add_argument('--only', help='Comma-separated category ids to analyze (default: all)')
    parser.add_argument('--debug', action='store_true', help='Enable debug output')
    parser.add_argument('--json', action='store_true', help='Print progress as JSON lines')


def run(args) -> int:
    try:
        cats = _categories()
    except ValueError as e:
        events.error(str(e))
        return 1
    if args.only:
        wanted = set(parse_ids(args.only))
        cats = [c for c in cats if c.id in wanted]
    events.emit('total', count=len(cats))
    total = 0
    stopped = False
    for n, c in enumerate(cats, 1):
        if events.stop_requested():
            stopped = True
            break
        size, files = _measure(c)
        total += size
        events.emit('item', id=c.id, name=c.name, group=c.group, kind=c.kind, size=size, files=files,
                    needs_root=c.needs_root, default=c.default, warning=c.warning, blocked=c.blocked)
        if not events.is_json():
            note = f'  ({c.blocked})' if c.blocked else ''
            print(f'{c.id:<20} {c.name:<36} {cleaner_files.human_size(size):>10}{note}', flush=True)
        events.emit('progress', done=n)
    if not events.is_json():
        print(f'Total: {cleaner_files.human_size(total)}', flush=True)
    events.emit('done', ok=True, stopped=stopped, size=total)
    return 0


def register(subparsers):
    p = subparsers.add_parser('analyze')
    add_arguments(p)
    p.set_defaults(func=run)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Show how much junk each clean category holds')
    add_arguments(parser)
    parsed = parser.parse_args()
    events.set_json(parsed.json)
    events.set_debug(parsed.debug)
    events.install_stop_handler()
    sys.exit(run(parsed))
