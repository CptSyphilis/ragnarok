import json
from pathlib import Path

APP_DATA_DIR = Path.home() / ".config" / "ragnarok"
CONFIG_POINTER_FILE = APP_DATA_DIR / "config_path.json"
DEFAULT_CONFIG_DIR = Path.home() / ".config" / "ragnarok"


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
