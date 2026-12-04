import shutil
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import events
    from .pathmanager import QUARANTINE_DIR
except ImportError:
    import events
    from pathmanager import QUARANTINE_DIR


def quarantine_files(matches, quarantine_dir=None, should_stop=None, on_event=None):
    quarantine_dir = Path(quarantine_dir) if quarantine_dir else QUARANTINE_DIR
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    moved = []
    for m in matches:
        if should_stop and should_stop():
            break
        src = Path(m['file'])
        if not src.exists():
            events.debug(f"Source not found, skipping: {src}")
            continue
        dest = quarantine_dir / src.name
        n = 1
        while dest.exists():
            dest = quarantine_dir / f'{src.stem}_{n}{src.suffix}'
            n += 1
        try:
            shutil.move(str(src), str(dest))
            moved.append({'from': str(src), 'to': str(dest)})
            events.debug(f"Moved {src} -> {dest}")
            if on_event:
                on_event('item', file=str(src), to=str(dest))
        except Exception as e:
            events.debug(f"Failed to move {src} -> {dest}: {e}")
            continue
    events.debug(f"Quarantine complete. Moved {len(moved)} files")
    return moved
