import datetime
import hashlib
import json
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import events
except ImportError:
    import events
try:
    from .pathmanager import LOGS_DIR
except ImportError:
    from pathmanager import LOGS_DIR


def write_report(matches, out_dir=None, anonymize: bool = False, scanned_count: int = 0):
    out_dir = Path(out_dir) if out_dir else LOGS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime('%d-%m-%Y_%H-%M-%S')
    out_path = out_dir / f'scan_report_{ts}.json'
    def _anon(path: str) -> str:
        try:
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
    events.debug(f"Report written to {out_path}")
    events.debug(f"Summary: {report['summary']}")
    return out_path
