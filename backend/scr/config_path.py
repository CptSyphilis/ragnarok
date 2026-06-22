import json
from pathlib import Path

APP_DATA_DIR = Path.home() / ".lettkrypt"
CONFIG_POINTER_FILE = APP_DATA_DIR / "config_path.json"
DEFAULT_CONFIG_DIR = Path.home() / "Documents" / "LettKrypt_Config"

def get_config_path() -> Path:
    """
    Gets the user-defined config path from the pointer file.
    If it doesn't exist, returns the default path.
    """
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
