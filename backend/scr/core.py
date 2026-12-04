import argparse
import importlib
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import events
    from .pathmanager import (LOGS_DIR, SECURE_DIR, BACKUPS_DIR, RESTORE_DIR, QUARANTINE_DIR,
                              SETTINGS_FILE, SCHEDULES_FILE, SIGNATURES_FILE, USER_SIGNATURES_FILE)
    from .signature_loader import load_signatures, DEFAULT_SIG_FILE
    from .report import write_report
    from .schedule import schedule_scan
    from .scan import scan_path, SCAN_MAX_SIZE
    from .quarantine import quarantine_files
except ImportError:
    import events
    from pathmanager import (LOGS_DIR, SECURE_DIR, BACKUPS_DIR, RESTORE_DIR, QUARANTINE_DIR,
                             SETTINGS_FILE, SCHEDULES_FILE, SIGNATURES_FILE, USER_SIGNATURES_FILE)
    from signature_loader import load_signatures, DEFAULT_SIG_FILE
    from report import write_report
    from schedule import schedule_scan
    from scan import scan_path, SCAN_MAX_SIZE
    from quarantine import quarantine_files

LOG_DIR = LOGS_DIR

ACTIONS = ['scan', 'quarantine', 'remove', 'encrypt', 'decrypt', 'schedule', 'analyze', 'clean']


def _load_action(name):
    if __package__:
        return importlib.import_module(f'.{name}', __package__)
    return importlib.import_module(name)


def build_parser():
    parser = argparse.ArgumentParser(description='Ragnarok')
    sub = parser.add_subparsers(dest='cmd')
    for name in ACTIONS:
        _load_action(name).register(sub)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, 'func'):
        parser.print_help()
        return 0
    events.set_json(getattr(args, 'json', False))
    events.set_debug(getattr(args, 'debug', False))
    events.install_stop_handler()
    return args.func(args) or 0


if __name__ == '__main__':
    sys.exit(main())
