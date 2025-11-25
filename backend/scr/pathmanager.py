from pathlib import Path
import os

# Repo layout
REPO_ROOT = Path(__file__).resolve().parents[2]
SCR_DIR = Path(__file__).parent
BACKEND_DIR = SCR_DIR.parent
FRONTEND_DIR = REPO_ROOT / 'frontend'
ASSETS_DIR = REPO_ROOT / 'assets'

# App-specific directories inside backend/scr
SECURE_DIR = SCR_DIR / 'secure'
LOGS_DIR = SCR_DIR / 'logs'
BACKUPS_DIR = SCR_DIR / 'backups'
RESTORE_DIR = SCR_DIR / 'restored'


def ensure_dirs():
    for d in (SECURE_DIR, LOGS_DIR, BACKUPS_DIR, RESTORE_DIR):
        d.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(d, 0o700)
        except Exception:
            pass

# Ensure directories exist on import
ensure_dirs()
