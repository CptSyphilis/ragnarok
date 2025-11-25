import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from .pathmanager import BACKUPS_DIR as BACKUP_ROOT, RESTORE_DIR
except ImportError:
    from pathmanager import BACKUPS_DIR as BACKUP_ROOT, RESTORE_DIR
