from pathlib import Path
import os
import json
import base64
from typing import Optional

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend

import sys
import os

# ensure local scr package directory is importable when loaded as a module
_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from .pathmanager import SECURE_DIR
    from .config_path import get_config_path
except ImportError:
    from pathmanager import SECURE_DIR
    from config_path import get_config_path

# Prefer user-configured keystore location (outside repo) when available
_config_dir = get_config_path()
try:
    _config_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(_config_dir, 0o700)
    except Exception:
        pass
except Exception:
    _config_dir = SECURE_DIR

KEYSTORE_PATH = (_config_dir / 'keystore.json') if _config_dir else (SECURE_DIR / 'keystore.json')


def generate_new_master_key() -> bytes:
    return Fernet.generate_key()


def _derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=390000,
        backend=default_backend()
    )
    return base64.urlsafe_b64encode(kdf.derive(password.encode()))


def save_master_key(master_key: bytes, password: str) -> bool:
    try:
        salt = os.urandom(16)
        fkey = _derive_key(password, salt)
        token = Fernet(fkey).encrypt(master_key)
        payload = {
            'salt': base64.b64encode(salt).decode('ascii'),
            'data': base64.b64encode(token).decode('ascii')
        }
        KEYSTORE_PATH.write_text(json.dumps(payload), encoding='utf-8')
        return True
    except Exception:
        return False


def load_master_key(password: str) -> Optional[bytes]:
    if not KEYSTORE_PATH.exists():
        return None
    try:
        payload = json.loads(KEYSTORE_PATH.read_text(encoding='utf-8'))
        salt = base64.b64decode(payload['salt'])
        token = base64.b64decode(payload['data'])
        fkey = _derive_key(password, salt)
        return Fernet(fkey).decrypt(token)
    except Exception:
        return None
