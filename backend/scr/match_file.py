import json
from pathlib import Path

MAX_BYTES = 256 * 1024 * 1024


def read_matches(path) -> list:
    p = Path(path)
    try:
        if not p.is_file() or p.stat().st_size == 0:
            raise ValueError('No scan results found')
        if p.stat().st_size > MAX_BYTES:
            raise ValueError('Scan results are unreadable')
        data = json.loads(p.read_text(encoding='utf-8'))
    except ValueError:
        raise
    except Exception:
        raise ValueError('Scan results are unreadable')
    if not isinstance(data, list):
        raise ValueError('Scan results are unreadable')
    seen = set()
    result = []
    for m in data:
        if isinstance(m, dict) and isinstance(m.get('file'), str) and m['file'] and m['file'] not in seen:
            seen.add(m['file'])
            result.append(m)
    return result
