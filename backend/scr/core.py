import os
import sys
import json
import argparse
import datetime
from pathlib import Path
import re

import shutil

SCAN_MAX_SIZE = 5 * 1024 * 1024

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

DEBUG = False

try:
    from .pathmanager import (LOGS_DIR, SECURE_DIR, BACKUPS_DIR, RESTORE_DIR, QUARANTINE_DIR,
                              SETTINGS_FILE, SCHEDULES_FILE, SIGNATURES_FILE, USER_SIGNATURES_FILE)
except ImportError:
    from pathmanager import (LOGS_DIR, SECURE_DIR, BACKUPS_DIR, RESTORE_DIR, QUARANTINE_DIR,
                             SETTINGS_FILE, SCHEDULES_FILE, SIGNATURES_FILE, USER_SIGNATURES_FILE)

try:
    from .clamav_scan import clamav_scan_path, clamscan_available
except ImportError:
    from clamav_scan import clamav_scan_path, clamscan_available

DEFAULT_SIG_FILE = SIGNATURES_FILE
LOG_DIR = LOGS_DIR

try:
    SETTINGS = json.loads(SETTINGS_FILE.read_text(encoding='utf-8')) if SETTINGS_FILE.exists() else {}
except Exception:
    SETTINGS = {}

if SETTINGS.get('scan_max_size'):
    SCAN_MAX_SIZE = SETTINGS.get('scan_max_size')


def _read_signature_file(path):
    if not path.exists():
        if DEBUG:
            print(f"[DEBUG] Signatures file not found at {path}", file=sys.stderr)
        return []
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except Exception as e:
        if DEBUG:
            print(f"[DEBUG] Failed to read/parse signatures file {path}: {e}", file=sys.stderr)
        return []
    return data.get('signatures', [])


def load_signatures(path=None):
    if path:
        paths = [Path(path)]
    else:
        paths = [DEFAULT_SIG_FILE]
        if USER_SIGNATURES_FILE.exists():
            paths.append(USER_SIGNATURES_FILE)
    raw_sigs = []
    seen = set()
    for p in paths:
        for s in _read_signature_file(p):
            key = json.dumps(s, sort_keys=True)
            if key not in seen:
                seen.add(key)
                raw_sigs.append(s)

    def _compile_sig(s):
        if isinstance(s, dict):
            if s.get('type') == 'hex' and 'pattern' in s:
                raw = str(s.get('pattern'))
                try:
                    cleaned = raw.replace(' ', '').replace('\n', '').replace('0x', '').replace('0X', '')
                    b = bytes.fromhex(cleaned)
                    return {'kind': 'bytes', 'pattern': b, 'source': raw}
                except Exception:
                    return None
            return None

        if isinstance(s, str) and len(s) >= 2 and s.startswith('/') and '/' in s[1:]:
            last = s.rfind('/')
            pattern = s[1:last]
            flags = 0
            suffix = s[last+1:]
            if 'i' in suffix:
                flags |= re.IGNORECASE
            try:
                return {'kind': 'regex', 'pattern': re.compile(pattern, flags | re.MULTILINE | re.DOTALL), 'source': s}
            except re.error:
                return {'kind': 'regex', 'pattern': re.compile(re.escape(s), re.MULTILINE | re.DOTALL), 'source': s}

        if isinstance(s, str) and (s.startswith('hex:') or s.startswith('0x:')):
            raw = s.split(':', 1)[1]
            try:
                cleaned = raw.replace(' ', '').replace('\n', '').replace('0x', '').replace('0X', '')
                b = bytes.fromhex(cleaned)
                return {'kind': 'bytes', 'pattern': b, 'source': s}
            except Exception:
                pass

        return {'kind': 'regex', 'pattern': re.compile(re.escape(str(s)), re.MULTILINE | re.DOTALL), 'source': str(s)}

    compiled = []
    for s in raw_sigs:
        entry = _compile_sig(s)
        if entry:
            compiled.append(entry)
    if DEBUG:
        print(f"[DEBUG] Loaded {len(compiled)} signatures from {', '.join(str(p) for p in paths)}")
    return compiled


FULL_SCAN_SKIP = ('/proc', '/sys', '/dev', '/run')
FLATPAK_SKIP = ('/app', '/usr')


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


def _iter_files(root, follow_symlinks, skip_dirs, excluded_dirs):
    if root.is_file():
        yield root
        return
    for dirpath, dirnames, filenames in os.walk(root, followlinks=follow_symlinks):
        current = Path(dirpath)
        try:
            current_res = current.resolve()
        except Exception:
            current_res = current
        if any(current_res == ed or ed in current_res.parents for ed in excluded_dirs):
            dirnames[:] = []
            continue
        dirnames[:] = [d for d in dirnames if current / d not in skip_dirs]
        for name in filenames:
            yield current / name


def scan_path(root, signatures, max_size=5 * 1024 * 1024, follow_symlinks: bool = False, result_meta=None):
    matches = []
    root = Path(root)
    if DEBUG:
        print(f"[DEBUG] Starting scan of {root} with max_size={max_size} and {len(signatures)} signatures", flush=True)
    candidates = []
    excluded_dirs = {d.resolve() for d in (SECURE_DIR, LOGS_DIR, BACKUPS_DIR, RESTORE_DIR, QUARANTINE_DIR)}
    roots, skip_dirs = _walk_plan(root)
    for walk_root in roots:
        for p in _iter_files(walk_root, follow_symlinks, skip_dirs, excluded_dirs):
            try:
                if p.is_symlink() and not follow_symlinks:
                    continue
                if not p.is_file():
                    continue
                if p.stat().st_size <= max_size:
                    candidates.append(p)
            except Exception:
                continue
    if DEBUG:
        print(f"[DEBUG] TOTAL: {len(candidates)}", flush=True)
    if result_meta is not None:
        result_meta['scanned_count'] = len(candidates)
    for p in candidates:
        if p.is_file():
            if DEBUG:
                print(f"[DEBUG] SCANNING: {p}")
            try:
                size = p.stat().st_size
                if size > max_size:
                    if DEBUG:
                        print(f"[DEBUG] Skipping {p} (size {size} > max_size)")
                    continue
                content = p.read_bytes()
            except Exception as e:
                if DEBUG:
                    print(f"[DEBUG] Error reading {p}: {e}", file=sys.stderr)
                continue
            content_bytes = content
            try:
                content_text = content.decode('utf-8', errors='ignore')
            except Exception:
                content_text = ''

            for sigobj in signatures:
                kind = sigobj.get('kind')
                pattern = sigobj.get('pattern')
                src = sigobj.get('source', str(pattern))
                try:
                    if kind == 'bytes' and isinstance(pattern, (bytes, bytearray)):
                        if pattern in content_bytes:
                            if DEBUG:
                                print(f"[DEBUG] Match: file={p} signature={src}")
                            matches.append({'file': str(p), 'signature': src})
                    elif kind == 'regex' and hasattr(pattern, 'search'):
                        if pattern.search(content_text):
                            if DEBUG:
                                print(f"[DEBUG] Match: file={p} signature={src}")
                            matches.append({'file': str(p), 'signature': src})
                    else:
                        continue
                except Exception as e:
                    if DEBUG:
                        print(f"[DEBUG] Pattern error for {src}: {e}", file=sys.stderr)
                    continue
    if DEBUG:
        print(f"[DEBUG] Scan complete. Found {len(matches)} matches")
    return matches


def write_report(matches, out_dir=None, anonymize: bool = False, scanned_count: int = 0):
    out_dir = Path(out_dir) if out_dir else LOG_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime('%d-%m-%Y_%H-%M-%S')
    out_path = out_dir / f'scan_report_{ts}.json'
    def _anon(path: str) -> str:
        try:
            import hashlib
            return 'sha256:' + hashlib.sha256(path.encode('utf-8', errors='ignore')).hexdigest()
        except Exception:
            return 'sha256:'
    sanitized = [
        {
            **m,
            'file': _anon(m['file']) if anonymize else m['file']
        }
        for m in matches
    ]
    report = {
        'timestamp': ts,
        'scanned_count': scanned_count,
        'matches': sanitized,
        'summary': {
            'files_found': len(matches)
        }
    }
    out_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    if DEBUG:
        print(f"[DEBUG] Report written to {out_path}")
        print(f"[DEBUG] Summary: {report['summary']}")
    return out_path


def quarantine_files(matches, quarantine_dir=None):
    quarantine_dir = Path(quarantine_dir) if quarantine_dir else QUARANTINE_DIR
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    moved = []
    for m in matches:
        src = Path(m['file'])
        if not src.exists():
            if DEBUG:
                print(f"[DEBUG] Source not found, skipping: {src}")
            continue
        dest = quarantine_dir / src.name
        n = 1
        while dest.exists():
            dest = quarantine_dir / f'{src.stem}_{n}{src.suffix}'
            n += 1
        try:
            shutil.move(str(src), str(dest))
            moved.append({'from': str(src), 'to': str(dest)})
            if DEBUG:
                print(f"[DEBUG] Moved {src} -> {dest}")
        except Exception as e:
            if DEBUG:
                print(f"[DEBUG] Failed to move {src} -> {dest}: {e}", file=sys.stderr)
            continue
    if DEBUG:
        print(f"[DEBUG] Quarantine complete. Moved {len(moved)} files")
    return moved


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
    if DEBUG:
        print(f"[DEBUG] Saved schedule entry to {sched_file}")
    return sched_file


def main():
    parser = argparse.ArgumentParser(description='Ragnarok scanner')
    sub = parser.add_subparsers(dest='cmd')

    scan_p = sub.add_parser('scan')
    scan_p.add_argument('--path', '-p', required=True, nargs='+', help='One or more files or folders to scan (required)')
    scan_p.add_argument('--signatures', '-s', help='Path to signatures.json')
    scan_p.add_argument('--max-size', type=int, default=5 * 1024 * 1024, help='Max file size to scan in bytes')
    scan_p.add_argument('--quarantine', '-q', action='store_true', help='Move matched files to quarantine')
    scan_p.add_argument('--delete', '-d', action='store_true', help='Delete matched files instead of quarantining')
    scan_p.add_argument('--force-delete', action='store_true', help='Force deletion even if safe_delete is enabled in settings')
    scan_p.add_argument('--yes', '-y', action='store_true', help='Assume yes for destructive actions')
    scan_p.add_argument('--debug', action='store_true', help='Enable debug output')
    scan_p.add_argument('--follow-symlinks', action='store_true', help='Follow symlinks during scan (off by default)')
    scan_p.add_argument('--allow-root', action='store_true', help='Allow scanning drive root or / (dangerous)')
    scan_p.add_argument('--allow-system', action='store_true', help='Allow scanning system directories like Windows/, System32, /proc, /sys, /dev')
    scan_p.add_argument('--anonymize', action='store_true', help='Anonymize file paths in reports by hashing')
    scan_p.add_argument('--clamav', action='store_true', help='Also scan with ClamAV for known malware signatures')
    scan_p.add_argument('--matches-out', help='Also write the raw list of matches as JSON to this file')

    sched_p = sub.add_parser('schedule')
    sched_p.add_argument('--cron', required=True, help='Cron-like expression for schedule (stored, not executed)')
    sched_p.add_argument('--path', required=True, help='Path to scan on schedule (required)')
    sched_p.add_argument('--signatures', help='Path to signatures.json')

    args = parser.parse_args()

    global DEBUG
    DEBUG = getattr(args, 'debug', False)

    if args.cmd == 'scan':
        if os.name == 'nt':
            system_dirs = [Path(os.environ.get('WINDIR', 'C\\Windows')).resolve(), Path('C:/Windows/System32').resolve()]
        else:
            system_dirs = [Path('/proc'), Path('/sys'), Path('/dev')]
        for raw_path in args.path:
            target = Path(raw_path).resolve()
            if not target.exists():
                print(f'Path does not exist: {target}', file=sys.stderr)
                sys.exit(1)
            is_root = target.anchor != '' and str(target) == target.anchor
            in_system = any(target == sd or sd in target.parents for sd in system_dirs)
            if is_root and not getattr(args, 'allow_root', False):
                print('Refusing to scan drive root without --allow-root')
                sys.exit(2)
            if in_system and not getattr(args, 'allow_system', False):
                print('Refusing to scan system directories without --allow-system')
                sys.exit(2)

        sigs = load_signatures(args.signatures)
        if not sigs:
            print(f'No signatures found in {args.signatures or DEFAULT_SIG_FILE}', file=sys.stderr)
            sys.exit(1)
        matches = []
        scanned_total = 0
        for raw_path in args.path:
            scan_meta = {}
            matches.extend(scan_path(raw_path, sigs, max_size=args.max_size,
                                     follow_symlinks=getattr(args, 'follow_symlinks', False), result_meta=scan_meta))
            scanned_total += scan_meta.get('scanned_count', 0)
        if getattr(args, 'clamav', False):
            if not clamscan_available():
                print('clamscan not found; install the clamav package to use --clamav', file=sys.stderr)
            else:
                if DEBUG:
                    print('[DEBUG] Running ClamAV scan...')
                clam_matches = []
                for raw_path in args.path:
                    clam_matches.extend(clamav_scan_path(raw_path))
                if DEBUG:
                    print(f'[DEBUG] ClamAV found {len(clam_matches)} matches')
                matches.extend(clam_matches)
        out = write_report(matches, anonymize=getattr(args, 'anonymize', False), scanned_count=scanned_total)
        print(f'Scan complete. Report written to: {out}')
        if getattr(args, 'matches_out', None):
            matches_out = Path(args.matches_out)
            matches_out.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(matches_out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as fh:
                json.dump(matches, fh)
        if args.delete and matches:
            if SETTINGS.get('safe_delete') and not getattr(args, 'force_delete', False):
                print('Safe delete is enabled in settings.json; refuse to delete without --force-delete')
            else:
                if not getattr(args, 'yes', False):
                    try:
                        resp = input(f"Delete {len(matches)} matched files? (y/N): ")
                    except Exception:
                        resp = 'n'
                    if resp.strip().lower() != 'y':
                        print('Aborting deletion')
                    else:
                        deleted = 0
                        for m in matches:
                            try:
                                os.remove(m['file'])
                                deleted += 1
                            except Exception:
                                continue
                        print(f'Deleted {deleted} files')
                else:
                    deleted = 0
                    for m in matches:
                        try:
                            os.remove(m['file'])
                            deleted += 1
                        except Exception:
                            continue
                    print(f'Deleted {deleted} files')
        elif args.quarantine and matches:
            moved = quarantine_files(matches)
            print(f'Moved {len(moved)} files to quarantine')
    elif args.cmd == 'schedule':
        sched = schedule_scan(args.cron, path=args.path, signatures=args.signatures)
        print(f'Schedule saved to: {sched}')
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
