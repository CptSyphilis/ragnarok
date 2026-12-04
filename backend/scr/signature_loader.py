import json
import re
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
    from .pathmanager import SIGNATURES_FILE, USER_SIGNATURES_FILE
except ImportError:
    from pathmanager import SIGNATURES_FILE, USER_SIGNATURES_FILE

DEFAULT_SIG_FILE = SIGNATURES_FILE


def _read_signature_file(path):
    if not path.exists():
        events.debug(f"Signatures file not found at {path}")
        return []
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except Exception as e:
        events.debug(f"Failed to read/parse signatures file {path}: {e}")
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
    events.debug(f"Loaded {len(compiled)} signatures from {', '.join(str(p) for p in paths)}")
    return compiled
