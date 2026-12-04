import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import events
    from .secret_input import read_password
except ImportError:
    import events
    from secret_input import read_password


def add_arguments(parser):
    parser.add_argument('--path', '-p', required=True, help='File or folder to encrypt (copies go to the backups folder)')
    parser.add_argument('--keystore', help='Keystore file to use instead of the configured one')
    parser.add_argument('--dry', action='store_true', help='Dry run')
    parser.add_argument('--debug', action='store_true', help='Enable debug output')
    parser.add_argument('--json', action='store_true', help='Print progress as JSON lines')


def run(args) -> int:
    password = read_password()
    if not password:
        events.error('No password given')
        return 1
    try:
        from . import encrypter_config, encrypter
    except ImportError:
        import encrypter_config
        import encrypter
    if args.keystore:
        encrypter_config.KEYSTORE_PATH = Path(args.keystore)
    ok = encrypter.encrypt_path(args.path, password, dry=args.dry, logger=events.say,
                                cancel_flag=events.stop_requested)
    events.emit('done', ok=bool(ok), stopped=events.stop_requested())
    return 0 if ok else 1


def register(subparsers):
    p = subparsers.add_parser('encrypt')
    add_arguments(p)
    p.set_defaults(func=run)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Encrypt copies of files into the backups folder')
    add_arguments(parser)
    parsed = parser.parse_args()
    events.set_json(parsed.json)
    events.set_debug(parsed.debug)
    events.install_stop_handler()
    sys.exit(run(parsed))
