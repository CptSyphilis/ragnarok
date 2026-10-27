import os
import sys
import tempfile
from pathlib import Path

repo_root = Path(__file__).resolve().parents[1]
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

_isolated = Path(tempfile.mkdtemp(prefix='ragnarok-tests-'))
os.environ['RAGNAROK_DATA_DIR'] = str(_isolated / 'data')
os.environ['RAGNAROK_CONFIG_DIR'] = str(_isolated / 'config')
