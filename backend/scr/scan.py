import json
import os
import stat
import sys
import tempfile
import time
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import events
    from .pathmanager import LOGS_DIR, SECURE_DIR, BACKUPS_DIR, RESTORE_DIR, QUARANTINE_DIR, load_settings
    from .signature_loader import load_signatures, DEFAULT_SIG_FILE
    from .report import write_report
    from .clamav_scan import clamav_scan_path, clamscan_available
    from .quarantine import quarantine_files
    from .remove import remove_files
except ImportError:
    import events
    from pathmanager import LOGS_DIR, SECURE_DIR, BACKUPS_DIR, RESTORE_DIR, QUARANTINE_DIR, load_settings
    from signature_loader import load_signatures, DEFAULT_SIG_FILE
    from report import write_report
    from clamav_scan import clamav_scan_path, clamscan_available
    from quarantine import quarantine_files
    from remove import remove_files

SCAN_MAX_SIZE = 5 * 1024 * 1024
_configured_max = load_settings().get('scan_max_size')
if _configured_max:
    SCAN_MAX_SIZE = _configured_max

FULL_SCAN_SKIP = ('/proc', '/sys', '/dev', '/run')
FLATPAK_SKIP = ('/app', '/usr')
PROGRESS_INTERVAL = 0.1
DEMO_CONTENT = 'MALWARE_SIGNATURE_EXAMPLE suspicious_function_call() evil_payload'


def _is_filesystem_root(root):
    try:
        resolved = Path(root).resolve()
    except Exception:
        return False
    return os.name != 'nt' and str(resolved) == resolved.anchor


def _walk_plan(root):
    root = Path(root)
    if not _is_filesystem_root(root):
        return [root], set()
    skip = {Path(d) for d in FULL_SCAN_SKIP}
    if not Path('/.flatpak-info').exists():
        return [root], skip
    host_root = Path('/run/host/root')
    if not host_root.is_dir():
        return [root], skip | {Path(d) for d in FLATPAK_SKIP}
    skip_names = {d.name for d in skip}
    roots = []
    for entry in sorted(host_root.iterdir()):
        try:
            if entry.name in skip_names or entry.is_symlink() or not entry.is_dir():
                continue
        except OSError:
            continue
        local = Path('/') / entry.name
        try:
            same = local.is_dir() and not local.is_symlink() and os.path.samefile(local, entry)
        except OSError:
            same = False
        roots.append(local if same else entry)
    return roots, set()


def _dir_ids(dirs):
    ids = set()
    for d in dirs:
        try:
            st = os.stat(d)
            ids.add((st.st_dev, st.st_ino))
        except OSError:
            continue
    return ids


def _iter_files(root, follow_symlinks, skip_dirs, excluded_ids, should_stop=None):
    if root.is_file():
        yield str(root)
        return
    skip_strs = {str(d) for d in skip_dirs}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=follow_symlinks):
        if should_stop and should_stop():
            return
        try:
            st = os.stat(dirpath)
            if (st.st_dev, st.st_ino) in excluded_ids:
                dirnames[:] = []
                continue
        except OSError:
            pass
        if skip_strs:
            dirnames[:] = [d for d in dirnames if os.path.join(dirpath, d) not in skip_strs]
        for name in filenames:
            yield os.path.join(dirpath, name)


def _regular_size(path, follow_symlinks):
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode):
        if not follow_symlinks:
            return None
        st = os.stat(path)
    if not stat.S_ISREG(st.st_mode):
        return None
    return st.st_size


def scan_path(root, signatures, max_size=5 * 1024 * 1024, follow_symlinks: bool = False, result_meta=None,
              should_stop=None, on_event=None):
    matches = []
    root = Path(root)
    stopped = False
    emit = on_event or (lambda event, **fields: None)
    events.debug(f"Starting scan of {root} with max_size={max_size} and {len(signatures)} signatures")
    candidates = []
    excluded_ids = _dir_ids((SECURE_DIR, LOGS_DIR, BACKUPS_DIR, RESTORE_DIR, QUARANTINE_DIR))
    roots, skip_dirs = _walk_plan(root)
    for walk_root in roots:
        for p in _iter_files(walk_root, follow_symlinks, skip_dirs, excluded_ids, should_stop):
            try:
                size = _regular_size(p, follow_symlinks)
            except OSError:
                continue
            if size is not None and size <= max_size:
                candidates.append(p)
        if should_stop and should_stop():
            stopped = True
            break
    events.debug(f"TOTAL: {len(candidates)}")
    if result_meta is not None:
        result_meta['scanned_count'] = len(candidates)
    if not stopped:
        emit('total', count=len(candidates))
    last_progress = 0.0
    done = 0
    for p in ([] if stopped else candidates):
        if should_stop and should_stop():
            stopped = True
            break
        events.debug(f"SCANNING: {p}")
        try:
            with open(p, 'rb') as fh:
                content_bytes = fh.read(max_size + 1)
        except Exception as e:
            events.debug(f"Error reading {p}: {e}")
            content_bytes = None
        if content_bytes is not None and len(content_bytes) > max_size:
            events.debug(f"Skipping {p} (larger than max_size)")
            content_bytes = None
        if content_bytes is not None:
            content_text = content_bytes.decode('utf-8', errors='ignore')
            for sigobj in signatures:
                kind = sigobj.get('kind')
                pattern = sigobj.get('pattern')
                src = sigobj.get('source', str(pattern))
                try:
                    if kind == 'bytes' and isinstance(pattern, (bytes, bytearray)):
                        hit = pattern in content_bytes
                    elif kind == 'regex' and hasattr(pattern, 'search'):
                        hit = pattern.search(content_text) is not None
                    else:
                        continue
                except Exception as e:
                    events.debug(f"Pattern error for {src}: {e}")
                    continue
                if hit:
                    events.debug(f"Match: file={p} signature={src}")
                    matches.append({'file': p, 'signature': src})
                    emit('item', file=p, signature=src)
        done += 1
        now = time.monotonic()
        if now - last_progress >= PROGRESS_INTERVAL:
            last_progress = now
            emit('progress', done=done)
    if not stopped:
        emit('progress', done=done)
    if result_meta is not None:
        result_meta['stopped'] = stopped
    events.debug(f"Scan complete. Found {len(matches)} matches")
    return matches


def add_arguments(parser):
    parser.add_argument('--path', '-p', nargs='+', help='One or more files or folders to scan')
    parser.add_argument('--demo', action='store_true', help='Scan a generated sample folder with one fake threat')
    parser.add_argument('--signatures', '-s', help='Path to signatures.json')
    parser.add_argument('--max-size', type=int, default=5 * 1024 * 1024, help='Max file size to scan in bytes')
    parser.add_argument('--quarantine', '-q', action='store_true', help='Move matched files to quarantine')
    parser.add_argument('--delete', '-d', action='store_true', help='Delete matched files instead of quarantining')
    parser.add_argument('--force-delete', action='store_true', help='Force deletion even if safe_delete is enabled in settings')
    parser.add_argument('--yes', '-y', action='store_true', help='Assume yes for destructive actions')
    parser.add_argument('--debug', action='store_true', help='Enable debug output')
    parser.add_argument('--follow-symlinks', action='store_true', help='Follow symlinks during scan (off by default)')
    parser.add_argument('--allow-root', action='store_true', help='Allow scanning drive root or / (dangerous)')
    parser.add_argument('--allow-system', action='store_true', help='Allow scanning system directories like Windows/, System32, /proc, /sys, /dev')
    parser.add_argument('--anonymize', action='store_true', help='Anonymize file paths in reports by hashing')
    parser.add_argument('--clamav', action='store_true', help='Also scan with ClamAV for known malware signatures')
    parser.add_argument('--matches-out', help='Also write the raw list of matches as JSON to this file')
    parser.add_argument('--json', action='store_true', help='Print progress as JSON lines')


def _make_demo_folder():
    demo_dir = Path(tempfile.mkdtemp(prefix='ragnarok_demo_'))
    (demo_dir / 'dummy_malicious.txt').write_text(DEMO_CONTENT, encoding='utf-8')
    return str(demo_dir)


def _check_targets(paths, args):
    if os.name == 'nt':
        system_dirs = [Path(os.environ.get('WINDIR', 'C\\Windows')).resolve(), Path('C:/Windows/System32').resolve()]
    else:
        system_dirs = [Path('/proc'), Path('/sys'), Path('/dev')]
    for raw_path in paths:
        target = Path(raw_path).resolve()
        if not target.exists():
            events.error(f'Path does not exist: {target}')
            return 1
        is_root = target.anchor != '' and str(target) == target.anchor
        in_system = any(target == sd or sd in target.parents for sd in system_dirs)
        if is_root and not args.allow_root:
            events.say('Refusing to scan drive root without --allow-root')
            return 2
        if in_system and not args.allow_system:
            events.say('Refusing to scan system directories without --allow-system')
            return 2
    return 0


def _write_matches(path, matches):
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        json.dump(matches, fh)


def read_matches_list(matches):
    seen = set()
    unique = []
    for m in matches:
        if m['file'] not in seen:
            seen.add(m['file'])
            unique.append(m)
    return unique


def _delete_matches(matches, args):
    if load_settings().get('safe_delete') and not args.force_delete:
        events.say('Safe delete is enabled in settings.json; refuse to delete without --force-delete')
        return
    if not args.yes:
        try:
            resp = input(f"Delete {len(matches)} matched files? (y/N): ")
        except Exception:
            resp = 'n'
        if resp.strip().lower() != 'y':
            events.say('Aborting deletion')
            return
    deleted = remove_files(read_matches_list(matches), should_stop=events.stop_requested)
    events.say(f'Deleted {len(deleted)} files')


def run(args) -> int:
    if args.demo:
        paths = [_make_demo_folder()]
    elif args.path:
        paths = args.path
    else:
        events.error('Give --path or --demo')
        return 1
    code = _check_targets(paths, args)
    if code:
        return code
    sigs = load_signatures(args.signatures)
    if not sigs:
        events.error(f'No signatures found in {args.signatures or DEFAULT_SIG_FILE}')
        return 1
    matches = []
    scanned_total = 0
    stopped = False
    for raw_path in paths:
        meta = {}
        matches.extend(scan_path(raw_path, sigs, max_size=args.max_size, follow_symlinks=args.follow_symlinks,
                                 result_meta=meta, should_stop=events.stop_requested, on_event=events.emit))
        scanned_total += meta.get('scanned_count', 0)
        if meta.get('stopped'):
            stopped = True
            break
    if args.clamav and not stopped:
        if not clamscan_available():
            events.error('clamscan not found; install the clamav package to use --clamav')
        else:
            events.debug('Running ClamAV scan...')
            clam_matches = []
            for raw_path in paths:
                clam_matches.extend(clamav_scan_path(raw_path))
            events.debug(f'ClamAV found {len(clam_matches)} matches')
            for m in clam_matches:
                events.emit('item', file=m['file'], signature=m['signature'])
            matches.extend(clam_matches)
        stopped = events.stop_requested()
    if stopped:
        events.say('Scan stopped before it finished; no report written.')
        events.emit('done', ok=True, stopped=True, report=None, scanned=scanned_total, found=len(matches))
        return 0
    out = write_report(matches, anonymize=args.anonymize, scanned_count=scanned_total)
    events.say(f'Scan complete. Report written to: {out}')
    if args.matches_out:
        _write_matches(args.matches_out, matches)
    if args.delete and matches:
        _delete_matches(matches, args)
    elif args.quarantine and matches:
        moved = quarantine_files(matches, should_stop=events.stop_requested)
        events.say(f'Moved {len(moved)} files to quarantine')
    events.emit('done', ok=True, stopped=False, report=str(out), scanned=scanned_total, found=len(matches))
    return 0


def register(subparsers):
    p = subparsers.add_parser('scan')
    add_arguments(p)
    p.set_defaults(func=run)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Ragnarok scan')
    add_arguments(parser)
    parsed = parser.parse_args()
    events.set_json(parsed.json)
    events.set_debug(parsed.debug)
    events.install_stop_handler()
    sys.exit(run(parsed))
