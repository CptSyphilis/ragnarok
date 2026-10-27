import argparse
import json
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from .pathmanager import USER_SIGNATURES_FILE as SIG_FILE
except ImportError:
    from pathmanager import USER_SIGNATURES_FILE as SIG_FILE


def load_source(path: Path):
    if not path.exists():
        raise FileNotFoundError(path)
    text = path.read_text(encoding='utf-8')
    try:
        data = json.loads(text)
        if isinstance(data, dict) and 'signatures' in data:
            return data['signatures']
        if isinstance(data, list):
            return data
        return []
    except Exception:
        return [line.strip() for line in text.splitlines() if line.strip()]


def save_signatures(sigs):
    clean = []
    seen = set()
    for s in sigs:
        if not isinstance(s, (str, dict)):
            continue
        key = json.dumps(s, sort_keys=True) if isinstance(s, dict) else s
        if key in seen:
            continue
        seen.add(key)
        clean.append(s)
    if len(clean) > 100000:
        raise ValueError('Refusing to write >100000 signatures')
    payload = {'signatures': clean}
    SIG_FILE.write_text(json.dumps(payload, indent=2), encoding='utf-8')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('source', help='Path to signatures source (JSON or TXT)')
    p.add_argument('--merge', action='store_true', help='Merge with existing signatures')
    args = p.parse_args()

    src = Path(args.source)
    new = load_source(src)
    if new is None:
        new = []
    if args.merge and SIG_FILE.exists():
        try:
            old = json.loads(SIG_FILE.read_text(encoding='utf-8')).get('signatures', [])
        except Exception:
            old = []
        seen = set()
        combined = []
        for sig in old + new:
            key = json.dumps(sig, sort_keys=True) if isinstance(sig, dict) else sig
            if key not in seen:
                seen.add(key)
                combined.append(sig)
        save_signatures(combined)
        added = len(combined) - len(old)
        print(f"Merged {added} new signatures, total now {len(combined)}")
    else:
        save_signatures(new)
        print(f"Wrote {len(new)} signatures to {SIG_FILE}")


if __name__ == '__main__':
    main()
