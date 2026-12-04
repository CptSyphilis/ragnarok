from pathlib import Path
import os

REPO_ROOT = Path(__file__).resolve().parents[2]
SCR_DIR = Path(__file__).parent
BACKEND_DIR = SCR_DIR.parent
ASSETS_DIR = REPO_ROOT / 'assets'


def _app_dir(override_var, xdg_var, fallback):
    override = os.environ.get(override_var)
    if override:
        return Path(override).expanduser()
    base = os.environ.get(xdg_var)
    if base and os.path.isabs(base):
        return Path(base) / 'ragnarok'
    return Path.home() / fallback / 'ragnarok'


CONFIG_DIR = _app_dir('RAGNAROK_CONFIG_DIR', 'XDG_CONFIG_HOME', '.config')
DATA_DIR = _app_dir('RAGNAROK_DATA_DIR', 'XDG_DATA_HOME', '.local/share')

SETTINGS_FILE = CONFIG_DIR / 'settings.json'
SCHEDULES_FILE = CONFIG_DIR / 'schedules.json'
SIGNATURES_FILE = SCR_DIR / 'signatures.json'
USER_SIGNATURES_FILE = DATA_DIR / 'signatures.json'
SCHEDULES_STATE_FILE = DATA_DIR / 'schedules_state.json'

SECURE_DIR = DATA_DIR / 'secure'
LOGS_DIR = DATA_DIR / 'logs'
BACKUPS_DIR = DATA_DIR / 'backups'
RESTORE_DIR = DATA_DIR / 'restored'
QUARANTINE_DIR = DATA_DIR / 'quarantine'


def ensure_dirs():
    for d in (CONFIG_DIR, DATA_DIR, SECURE_DIR, LOGS_DIR, BACKUPS_DIR, RESTORE_DIR, QUARANTINE_DIR):
        d.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(d, 0o700)
        except Exception:
            pass

ensure_dirs()


def load_settings() -> dict:
    import json
    try:
        if SETTINGS_FILE.exists() and SETTINGS_FILE.stat().st_size <= 1024 * 1024:
            data = json.loads(SETTINGS_FILE.read_text(encoding='utf-8'))
            return data if isinstance(data, dict) else {}
    except Exception:
        pass
    return {}
