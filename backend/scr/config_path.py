import json
import sys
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

def save_config_path(path: Path):
    """Writes the given path to the pointer file."""
    try:
        APP_DATA_DIR.mkdir(exist_ok=True)
        data = {"config_dir_path": str(path)}
        CONFIG_POINTER_FILE.write_text(json.dumps(data, indent=2))
    except Exception as e:
        print(f"FATAL: Could not write config pointer file to {CONFIG_POINTER_FILE}: {e}", file=sys.stderr)
        sys.exit(1)
