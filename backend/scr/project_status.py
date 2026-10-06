import argparse
import datetime
import importlib
import json
import subprocess
import sys
from pathlib import Path

SCR_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCR_DIR.parent.parent
SIG_FILE = SCR_DIR / 'signatures.json'

if str(SCR_DIR) not in sys.path:
    sys.path.insert(0, str(SCR_DIR))

MODULES = [
    'core',
    'pathmanager',
    'signatures_updater',
    'signatures_autoupdater',
    'scheduler_worker',
    'quarantine_encrypt',
    'encrypter',
    'decrypter',
    'encrypter_config',
    'config_path',
    'gui',
]


def check_modules():
    lines = ['== MODULES (do they import?) ==']
    ok = 0
    for name in MODULES:
        try:
            importlib.import_module(name)
            lines.append(f'  [OK]   {name}')
            ok += 1
        except Exception as e:
            lines.append(f'  [FAIL] {name}  -> {type(e).__name__}: {e}')
    lines.append(f'  Summary: {ok}/{len(MODULES)} modules import cleanly')
    return lines


def classify_signature(s):
    if isinstance(s, dict):
        return 'hex/dict'
    if isinstance(s, str):
        if s.startswith('hex:') or s.startswith('0x:'):
            return 'hex/dict'
        if len(s) >= 2 and s.startswith('/') and '/' in s[1:]:
            return 'regex'
        return 'literal'
    return 'unknown'


def check_signatures():
    lines = ['== SIGNATURES ==', f'  File: {SIG_FILE}']
    if not SIG_FILE.exists():
        lines.append('  Exists: NO  -> scanner will load 0 signatures')
        return lines
    lines.append('  Exists: yes')
    try:
        raw = json.loads(SIG_FILE.read_text(encoding='utf-8')).get('signatures', [])
    except Exception as e:
        lines.append(f'  Parse error: {e}')
        return lines
    counts = {'literal': 0, 'regex': 0, 'hex/dict': 0, 'unknown': 0}
    for s in raw:
        counts[classify_signature(s)] += 1
    lines.append(f'  Total entries: {len(raw)}')
    lines.append(f'    literal strings : {counts["literal"]}')
    lines.append(f'    regex (/.../)   : {counts["regex"]}')
    lines.append(f'    hex / dict      : {counts["hex/dict"]}')
    if counts['unknown']:
        lines.append(f'    unknown/ignored : {counts["unknown"]}')
    return lines


def check_live_scan(scan_path):
    lines = ['== LIVE SCAN (non-destructive) ==']
    if not scan_path:
        lines.append('  Skipped (pass --scan-path to run a live scan).')
        return lines
    lines.append(f'  Path: {scan_path}')
    p = Path(scan_path)
    if not p.exists():
        lines.append('  Path does not exist; skipped.')
        return lines
    try:
        import core
        sigs = core.load_signatures()
        matches = core.scan_path(p, sigs)
    except Exception as e:
        lines.append(f'  Scan failed: {type(e).__name__}: {e}')
        return lines
    by_file = {}
    for m in matches:
        by_file.setdefault(Path(m['file']).name, []).append(m['signature'])
    lines.append(f'  Signatures loaded: {len(sigs)}')
    lines.append(f'  Matches found    : {len(matches)}')
    for fname, sig_list in by_file.items():
        lines.append(f'    {fname}: {", ".join(sig_list)}')
    if not matches:
        lines.append('    (no matches)')
    return lines


def check_reports():
    lines = ['== SCAN REPORTS ON DISK ==']
    logs_dir = SCR_DIR / 'logs'
    reports = sorted(logs_dir.glob('scan_*.json'), key=lambda p: p.stat().st_mtime) if logs_dir.exists() else []
    lines.append(f'  Reports directory: {logs_dir}')
    lines.append(f'  Report count     : {len(reports)}')
    if reports:
        latest = reports[-1]
        try:
            data = json.loads(latest.read_text(encoding='utf-8'))
            n = len(data.get('matches', []))
            lines.append(f'  Latest           : {latest.name} ({n} matches)')
        except Exception as e:
            lines.append(f'  Latest           : {latest.name} (unreadable: {e})')
    return lines


def check_tests(run):
    lines = ['== TESTS ==']
    if not run:
        lines.append('  Skipped (--no-tests).')
        return lines
    try:
        proc = subprocess.run(
            [sys.executable, '-m', 'pytest', 'tests/', '-q'],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=300,
        )
    except Exception as e:
        lines.append(f'  Could not run pytest: {e}')
        return lines
    summary = [ln for ln in proc.stdout.strip().splitlines() if ln.strip()]
    lines.append(f'  Result: {"PASS" if proc.returncode == 0 else "FAIL"}')
    if summary:
        lines.append(f'  pytest: {summary[-1]}')
    return lines


def main():
    ap = argparse.ArgumentParser(description='Write a readable project status report.')
    ap.add_argument('--scan-path', default=None)
    ap.add_argument('--no-tests', action='store_true')
    ap.add_argument('--out', default=str(REPO_ROOT / 'PROJECT_STATUS.txt'))
    args = ap.parse_args()

    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    sections = [
        'RAGNAROK PROJECT STATUS',
        f'Generated: {now}',
        f'Repo: {REPO_ROOT}',
        '',
    ]
    for block in (
        check_modules(),
        check_signatures(),
        check_live_scan(args.scan_path),
        check_reports(),
        check_tests(not args.no_tests),
    ):
        sections.extend(block)
        sections.append('')

    report = '\n'.join(sections).rstrip() + '\n'
    Path(args.out).write_text(report, encoding='utf-8')
    print(report)
    print(f'(written to {args.out})')


if __name__ == '__main__':
    main()
