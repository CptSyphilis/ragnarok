import sqlite3
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import events, cleaner_files, cleaner_rules, browser_history, privileged
    from .analyze import parse_ids
except ImportError:
    import events
    import cleaner_files
    import cleaner_rules
    import browser_history
    import privileged
    from analyze import parse_ids


def _categories():
    return cleaner_rules.discover(cleaner_rules.load_rules())


def add_arguments(parser):
    parser.add_argument('--only', required=True, help='Comma-separated category ids to clean')
    parser.add_argument('--yes', '-y', action='store_true', help='Clean without asking')
    parser.add_argument('--debug', action='store_true', help='Enable debug output')
    parser.add_argument('--json', action='store_true', help='Print progress as JSON lines')


def _ask(ids, cats):
    if not sys.stdin.isatty():
        events.error('Add --yes to clean without asking')
        return False
    for i in ids:
        print(f'  {cats[i].name}' if i in cats else f'  {i} (not found)')
    try:
        answer = input('Clean these? (y/N): ')
    except EOFError:
        answer = ''
    return answer.strip().lower() == 'y'


def _item(cid, status, freed=0, removed=0, skipped=0, name=None):
    events.emit('item', id=cid, name=name or cid, status=status, freed=freed, removed=removed, skipped=skipped)
    if not events.is_json():
        print(f'{name or cid}: {status}, freed {cleaner_files.human_size(freed)}', flush=True)


def _clear_history(category):
    removed = skipped = 0
    for root in category.roots:
        try:
            removed += browser_history.clear_firefox_history(root)
        except (ValueError, sqlite3.Error) as e:
            events.debug(f'Could not clear {root}: {e}')
            skipped += 1
    return removed, skipped


def _run_system(ids, cats, freed, done):
    commands = [cats[i].command for i in ids]
    before = {i: cleaner_files.measure(cats[i])[0] for i in ids}
    try:
        results = privileged.run(commands)
    except OSError as e:
        events.error(f'Could not ask for the admin password: {e}')
        results = {c: False for c in commands}
    failed = False
    for i in ids:
        if results is None:
            status, gained = 'cancelled', 0
        elif results.get(cats[i].command):
            status, gained = 'cleaned', max(0, before[i] - cleaner_files.measure(cats[i])[0])
        else:
            status, gained = 'failed', 0
            failed = True
        freed += gained
        done += 1
        _item(i, status, freed=gained, name=cats[i].name)
        events.emit('progress', done=done, freed=freed)
    return freed, done, failed


def run(args) -> int:
    ids = parse_ids(args.only)
    try:
        cats = {c.id: c for c in _categories()}
    except ValueError as e:
        events.error(str(e))
        return 1
    if not args.yes and not _ask(ids, cats):
        if sys.stdin.isatty():
            events.say('Nothing cleaned')
            return 0
        return 2
    system = [i for i in ids if i in cats and cats[i].needs_root and not cats[i].blocked]
    events.emit('total', count=len(ids))
    freed = done = 0
    stopped = failed = False
    for i in ids:
        if i in system:
            continue
        if events.stop_requested():
            stopped = True
            break
        c = cats.get(i)
        if c is None:
            _item(i, 'missing')
        elif c.blocked:
            _item(i, 'blocked', name=c.name)
        elif c.kind == 'firefox_history':
            removed, skipped = _clear_history(c)
            _item(i, 'cleaned', removed=removed, skipped=skipped, name=c.name)
        else:
            base = freed
            result = cleaner_files.clean(c, should_stop=events.stop_requested,
                                         on_progress=lambda f: events.emit('progress', done=done, freed=base + f))
            freed += result['freed']
            stopped = result['stopped']
            _item(i, 'stopped' if stopped else 'cleaned', result['freed'], result['removed'], result['skipped'],
                  name=c.name)
        done += 1
        events.emit('progress', done=done, freed=freed)
        if stopped:
            break
    if system and not stopped and not events.stop_requested():
        freed, done, failed = _run_system(system, cats, freed, done)
    stopped = stopped or events.stop_requested()
    events.say(f'Freed {cleaner_files.human_size(freed)}')
    events.emit('done', ok=not failed, stopped=stopped, freed=freed)
    return 0 if not failed else 1


def register(subparsers):
    p = subparsers.add_parser('clean')
    add_arguments(p)
    p.set_defaults(func=run)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Remove the junk in the chosen clean categories')
    add_arguments(parser)
    parsed = parser.parse_args()
    events.set_json(parsed.json)
    events.set_debug(parsed.debug)
    events.install_stop_handler()
    sys.exit(run(parsed))
