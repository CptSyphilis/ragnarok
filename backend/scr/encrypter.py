# LettKrypt/encrypter.py
import os
import sys
from pathlib import Path
import sys

# ensure local scr package directory is importable when loaded as a script
_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))
from cryptography.fernet import Fernet
from typing import Callable

# Optional licensing support (not required for core functionality)
try:
    from .licensing import is_premium_enabled, load_license_from_env
except ImportError:
    try:
        from licensing import is_premium_enabled, load_license_from_env
    except ImportError:
        # Licensing not available - use default behavior
        def is_premium_enabled(license_token=None):
            return True
        def load_license_from_env():
            return None

try:
    from .encrypter_config import load_master_key, generate_new_master_key, save_master_key, KEYSTORE_PATH
    from .encrypter_settings import BACKUP_ROOT
    from .encrypter_stats import StatsManager
except ImportError:
    from encrypter_config import load_master_key, generate_new_master_key, save_master_key, KEYSTORE_PATH
    from encrypter_settings import BACKUP_ROOT
    from encrypter_stats import StatsManager

BACKUP_ROOT.mkdir(parents=True, exist_ok=True)


def encrypt_file(file_path: Path, master_key: bytes, output_base_dir: Path, logger: Callable | None = None) -> Path | None:
    log_func = logger or print
    if not master_key:
        log_func(" Error: Master key is missing. Cannot encrypt.")
        raise ValueError("Master key cannot be empty.")

    try:
        output_base_dir.mkdir(parents=True, exist_ok=True)

        data = file_path.read_bytes()
        if not data:
             log_func(f" Warning: Skipping empty file: {file_path.name}")
             return None

        fernet = Fernet(master_key)
        token = fernet.encrypt(data)

        out_file = output_base_dir / (file_path.name + ".enc")
        out_file.write_bytes(token)

        log_func(f" Encrypted: {file_path.name} -> {out_file.name}")
        return out_file

    except MemoryError:
        log_func(f" Error: Not enough memory to encrypt {file_path.name}. File might be too large.")
        return None
    except Exception as e:
        log_func(f" An unexpected error occurred encrypting {file_path.name}: {e}")
        return None


def get_or_create_master_key(password: str, logger: Callable | None = None) -> bytes | None:
    log_func = logger or print
    
    if KEYSTORE_PATH.exists():
        master_key = load_master_key(password)
        if master_key:
             log_func("Master Key loaded successfully.")
             return master_key
        else:
             log_func(" Error: Failed to unlock Master Key. Incorrect password or corrupted keystore.")
             return None
    else:
        log_func("Creating new Master Key and Keystore...")
        master_key = generate_new_master_key()
        if save_master_key(master_key, password):
             log_func(f" New Master Key saved to {KEYSTORE_PATH.name}")
             return master_key
        else:
             log_func(" Error: Failed to save Master Key. Check file permissions.")
             return None


def encrypt_path(target: str, password: str, dry: bool = False, logger: Callable | None = None, stats_manager: StatsManager | None = None, cancel_flag: Callable[[], bool] = lambda: False) -> bool:
    log_func = logger or print

    # Premium gate: encryption is only available with a valid license key.
    license_token = load_license_from_env()
    if not is_premium_enabled(license_token):
        log_func(" Encryption is a premium feature.")
        log_func(" No valid premium license key detected (RAGNAROK_LICENSE_KEY).")
        log_func(" Visit the Ragnarok site to learn more about premium.")
        return False

    if not password:
        log_func(" Error: A password is required for encryption.")
        return False

    master_key = get_or_create_master_key(password, logger)
    if not master_key:
        return False

    log_func(f" Starting encryption process... Output directory: {BACKUP_ROOT}")

    p = Path(target)
    scanned = 0
    encrypted = 0
    skipped = 0

    files_to_process = []
    if p.is_file():
        files_to_process.append(p)
    elif p.is_dir():
        files_to_process.extend([f for f in p.rglob("*") if f.is_file()])
    else:
        log_func(f" Error: Target not found or is not a file/directory: {p}")
        return False

    if not files_to_process:
        log_func(" No files found to encrypt.")
        return True # No files to process is not an error

    if stats_manager:
        stats_manager.reset(total_files=len(files_to_process))

    log_func(f"Found {len(files_to_process)} file(s) to process...")

    base_dir = p.parent

    for f in files_to_process:
        if cancel_flag():
            break
        scanned += 1
        if stats_manager:
            stats_manager.update_stats(scanned=scanned)

        relative_path = f.relative_to(base_dir)
        output_dir = BACKUP_ROOT / relative_path.parent

        if dry:
            out_path_preview = output_dir / (f.name + ".enc")
            log_func(f"Dry run: Would encrypt '{f.name}' to '{out_path_preview}'")
            skipped += 1
            if stats_manager:
                stats_manager.update_stats(skipped=skipped)
        else:
            encrypted_file_path = encrypt_file(f, master_key, output_dir, logger=log_func)

            if encrypted_file_path:
                encrypted += 1
                if stats_manager:
                    stats_manager.update_stats(fixed=encrypted)
            else:
                skipped += 1
                if stats_manager:
                    stats_manager.update_stats(skipped=skipped)

    log_func("\n--- Encryption Summary ---")
    log_func(f" Files Scanned: {scanned}")
    log_func(f" Files Encrypted: {encrypted}")
    log_func(f" Files Skipped/Errors: {skipped}")
    log_func("------------------------")
    return encrypted > 0


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Encrypt files')
    parser.add_argument('-p', '--path', required=True, help='File or directory to encrypt')
    parser.add_argument('-w', '--password', required=True, help='Password to unlock/create the master key')
    parser.add_argument('--dry', action='store_true', help='Dry run')
    args = parser.parse_args()
    ok = encrypt_path(args.path, args.password, dry=args.dry, logger=print)
    sys.exit(0 if ok else 1)