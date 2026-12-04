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
    parser.add_argument('files', nargs='*', help='Specific encrypted files to decrypt (default: all backups)')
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
        from . import encrypter_config, decrypter
    except ImportError:
        import encrypter_config
        import decrypter
    if args.keystore:
        encrypter_config.KEYSTORE_PATH = Path(args.keystore)
    files = [Path(f) for f in args.files] if args.files else None
    ok = decrypter.run_decryption(password, dry=args.dry, logger=events.say,
                                  cancel_flag=events.stop_requested, files_to_decrypt=files)
    events.emit('done', ok=bool(ok), stopped=events.stop_requested())
    return 0 if ok else 1


def register(subparsers):
    p = subparsers.add_parser('decrypt')
    add_arguments(p)
    p.set_defaults(func=run)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Decrypt backups into the restored folder')
    add_arguments(parser)
    parsed = parser.parse_args()
    events.set_json(parsed.json)
    events.set_debug(parsed.debug)
    events.install_stop_handler()
    sys.exit(run(parsed))
