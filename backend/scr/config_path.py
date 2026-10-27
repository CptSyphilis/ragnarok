import json
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from .pathmanager import CONFIG_DIR
except ImportError:
    from pathmanager import CONFIG_DIR

APP_DATA_DIR = CONFIG_DIR
CONFIG_POINTER_FILE = APP_DATA_DIR / "config_path.json"
DEFAULT_CONFIG_DIR = CONFIG_DIR


def get_config_path() -> Path:
    if not CONFIG_POINTER_FILE.exists():
        return DEFAULT_CONFIG_DIR
    try:
        data = json.loads(CONFIG_POINTER_FILE.read_text())
        path_str = data.get("config_dir_path")
        if path_str:
            return Path(path_str)
        return DEFAULT_CONFIG_DIR
    except (json.JSONDecodeError, KeyError):
        return DEFAULT_CONFIG_DIR
