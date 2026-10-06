import re
import shutil
import subprocess
import sys
from pathlib import Path

CLAMSCAN_BIN = 'clamscan'
_MATCH_RE = re.compile(r'^(.*): (.+) FOUND$')


def clamscan_available():
    return shutil.which(CLAMSCAN_BIN) is not None


def clamav_scan_path(root):
    if not clamscan_available():
        raise RuntimeError('clamscan not found; install the clamav package')
    if not Path(root).exists():
        raise RuntimeError(f'Path does not exist: {root}')
    proc = subprocess.run(
        [CLAMSCAN_BIN, '-r', '--no-summary', '-i', str(root)],
        capture_output=True, text=True,
    )
    # clamscan exits 2 for per-file access errors during a real recursive scan
    # (permission denied, broken symlinks, etc.) even when other files were
    # scanned fine, so only treat it as a warning, not a hard failure.
    if proc.returncode == 2 and proc.stderr.strip():
        print(f'[clamav] warnings:\n{proc.stderr.strip()}', file=sys.stderr)
    matches = []
    for line in proc.stdout.splitlines():
        m = _MATCH_RE.match(line)
        if m:
            matches.append({'file': m.group(1), 'signature': f'clamav:{m.group(2)}'})
    return matches
