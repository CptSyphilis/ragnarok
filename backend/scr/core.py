#!/usr/bin/env python3
"""
Minimal non-destructive malware scanner scaffold.
Place signatures in signatures.json (list of strings under key "signatures").
"""
# EDITABLE: change values below
SCAN_MAX_SIZE = 5 * 1024 * 1024
SIGNATURES_FILENAME = 'signatures.json'
QUARANTINE_DIRNAME = 'quarantine'
LOG_DIRNAME = 'logs'
import os
import sys
import json
import argparse
import datetime
from pathlib import Path
import re

# ensure local scr package directory is importable when loaded as a script
_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

# Enable runtime debug support; can be toggled via --debug on the scan command
DEBUG = False

DEFAULT_SIG_FILE = Path(__file__).with_name(SIGNATURES_FILENAME)
LOG_DIR = Path(__file__).with_name(LOG_DIRNAME)
from pathmanager import LOGS_DIR, SECURE_DIR

# Prefer the centralized `LOGS_DIR` from pathmanager when available
# (keeps log storage consistent across modules). Override the local
# `LOG_DIR` with the canonical one.
try:
    LOG_DIR = LOGS_DIR
except Exception:
    pass

# load settings if present
try:
    import json as _json
    SETTINGS_FILE = Path(__file__).with_name('settings.json')
    SETTINGS = _json.loads(SETTINGS_FILE.read_text(encoding='utf-8')) if SETTINGS_FILE.exists() else {}
except Exception:
    SETTINGS = {}

# apply settings
if SETTINGS.get('scan_max_size'):
    SCAN_MAX_SIZE = SETTINGS.get('scan_max_size')


def load_signatures(path=None):
    path = Path(path) if path else DEFAULT_SIG_FILE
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
    raw_sigs = data.get('signatures', [])

    def _compile_sig(s):
        # If signature is wrapped in slashes, treat as a raw regex optionally with flags.
        # Examples: "/foo.*bar/" or "/foo.*bar/i" for case-insensitive.
        # Support dict form for binary/hex signatures: {"type":"hex", "pattern":"DE AD BE EF"}
        if isinstance(s, dict):
            if s.get('type') == 'hex' and 'pattern' in s:
                raw = str(s.get('pattern'))
                try:
                    cleaned = raw.replace(' ', '').replace('\n', '').replace('0x', '').replace('0X', '')
                    b = bytes.fromhex(cleaned)
                    return {'kind': 'bytes', 'pattern': b, 'source': raw}
                except Exception:
                    return None
            # unknown dict form -> skip
            return None

        if isinstance(s, str) and len(s) >= 2 and s.startswith('/') and '/' in s[1:]:
            # find last slash
            last = s.rfind('/')
            pattern = s[1:last]
            flags = 0
            suffix = s[last+1:]
            if 'i' in suffix:
                flags |= re.IGNORECASE
            try:
                return {'kind': 'regex', 'pattern': re.compile(pattern, flags | re.MULTILINE | re.DOTALL), 'source': s}
            except re.error:
                # fallback to escaped literal if regex fails
                return {'kind': 'regex', 'pattern': re.compile(re.escape(s), re.MULTILINE | re.DOTALL), 'source': s}

        # hex:... or 0x:... prefix for quick hex literals
        if isinstance(s, str) and (s.startswith('hex:') or s.startswith('0x:')):
            raw = s.split(':', 1)[1]
            try:
                cleaned = raw.replace(' ', '').replace('\n', '').replace('0x', '').replace('0X', '')
                b = bytes.fromhex(cleaned)
                return {'kind': 'bytes', 'pattern': b, 'source': s}
            except Exception:
                pass

        # By default, treat signature as a literal string and escape regex metacharacters.
        return {'kind': 'regex', 'pattern': re.compile(re.escape(str(s)), re.MULTILINE | re.DOTALL), 'source': str(s)}

    compiled = []
    for s in raw_sigs:
        entry = _compile_sig(s)
        if entry:
            compiled.append(entry)
    if DEBUG:
        print(f"[DEBUG] Loaded {len(compiled)} signatures from {path}")
    return compiled


def scan_path(root, signatures, max_size=5 * 1024 * 1024):
    matches = []
    root = Path(root)
    if DEBUG:
        print(f"[DEBUG] Starting scan of {root} with max_size={max_size} and {len(signatures)} signatures")
    # build candidate file list respecting max_size to provide progress total
    candidates = []
    for p in root.rglob('*'):
        if p.is_file():
            try:
                if p.stat().st_size <= max_size:
                    candidates.append(p)
            except Exception:
                continue
    if DEBUG:
        print(f"[DEBUG] TOTAL: {len(candidates)}")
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
            # prepare both byte and text views of the content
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
                        # unknown kind - skip
                        continue
                except Exception as e:
                    if DEBUG:
                        print(f"[DEBUG] Pattern error for {src}: {e}", file=sys.stderr)
                    continue
    if DEBUG:
        print(f"[DEBUG] Scan complete. Found {len(matches)} matches")
    return matches


def write_report(matches, out_dir=None):
    out_dir = Path(out_dir) if out_dir else LOG_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out_path = out_dir / f'scan_{ts}.json'
    report = {
        'timestamp': ts,
        'matches': matches,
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
    quarantine_dir = Path(quarantine_dir) if quarantine_dir else Path(__file__).with_name('quarantine')
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    moved = []
    for m in matches:
        src = Path(m['file'])
        if not src.exists():
            if DEBUG:
                print(f"[DEBUG] Source not found, skipping: {src}")
            continue
        dest = quarantine_dir / src.name
        try:
            src.replace(dest)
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


def schedule_scan(cron_expr, path='.', signatures=None):
    # store a schedule entry to schedules.json; actual scheduling/daemon not implemented
    sched_file = Path(__file__).with_name('schedules.json')
    entry = {
          # from repo root
        $runId = gh run list --repo CptSyphilis/ragnarok -L 1 --json id -q '.[0].id'
        if (-not $runId) { Write-Error 'No workflow runs found'; exit 1 }
        $names = gh run view $runId --repo CptSyphilis/ragnarok --json artifacts -q '.artifacts[].name'
        foreach ($n in $names) {
          $name = $n.Trim()
          $target = Join-Path .\artifacts $name
          if (-not (Test-Path $target)) { New-Item -ItemType Directory -Path $target | Out-Null }
          Write-Host "Downloading artifact '$name' -> $target"
          gh run download $runId --repo CptSyphilis/ragnarok --name $name -D $target
        }
        Write-Host "Done. Artifacts saved under .\artifacts\<artifact-name>"      'when': cron_expr,
        'path': path,
        'signatures': signatures or str(Path(__file__).with_name('signatures.json')),
        'created_at': datetime.datetime.now(datetime.timezone.utc).isoformat()
    }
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
    scan_p.add_argument('--path', '-p', default='.', help='Path to scan')
    scan_p.add_argument('--signatures', '-s', help='Path to signatures.json')
    scan_p.add_argument('--max-size', type=int, default=5 * 1024 * 1024, help='Max file size to scan in bytes')
    scan_p.add_argument('--quarantine', '-q', action='store_true', help='Move matched files to quarantine')
    scan_p.add_argument('--delete', '-d', action='store_true', help='Delete matched files instead of quarantining')
    scan_p.add_argument('--force-delete', action='store_true', help='Force deletion even if safe_delete is enabled in settings')
    scan_p.add_argument('--yes', '-y', action='store_true', help='Assume yes for destructive actions')
    scan_p.add_argument('--debug', action='store_true', help='Enable debug output')

    sched_p = sub.add_parser('schedule')
    sched_p.add_argument('--cron', required=True, help='Cron-like expression for schedule (stored, not executed)')
    sched_p.add_argument('--path', default='.', help='Path to scan on schedule')
    sched_p.add_argument('--signatures', help='Path to signatures.json')

    args = parser.parse_args()

    # set global debug flag when provided
    global DEBUG
    DEBUG = getattr(args, 'debug', False)

    if args.cmd == 'scan':
        sigs = load_signatures(args.signatures)
        # if debugging and no signatures present, create a sample signature so a run can proceed for inspection
        if not sigs and DEBUG:
            try:
                sample = {'signatures': ['TEST_SIGNATURE']}
                DEFAULT_SIG_FILE.write_text(json.dumps(sample, indent=2), encoding='utf-8')
                if DEBUG:
                    print(f"[DEBUG] Created sample signatures file at {DEFAULT_SIG_FILE}")
                sigs = load_signatures(args.signatures)
            except Exception as e:
                if DEBUG:
                    print(f"[DEBUG] Failed to create sample signatures file: {e}", file=sys.stderr)
        if not sigs:
            print('No signatures found; create signatures.json next to core.py or pass --signatures', file=sys.stderr)
            sys.exit(1)
        matches = scan_path(args.path, sigs, max_size=args.max_size)
        out = write_report(matches)
        print(f'Scan complete. Report written to: {out}')
        if args.delete and matches:
            # respect safe_delete setting
            if SETTINGS.get('safe_delete') and not getattr(args, 'force_delete', False):
                print('Safe delete is enabled in settings.json; refuse to delete without --force-delete')
            else:
                # confirm destructive action unless --yes provided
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
