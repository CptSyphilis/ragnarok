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
    from .encrypter_config import load_master_key
    from .encrypter_settings import BACKUP_ROOT, RESTORE_DIR
    from .encrypter_stats import StatsManager
except ImportError:
    from encrypter_config import load_master_key
    from encrypter_settings import BACKUP_ROOT, RESTORE_DIR
    from encrypter_stats import StatsManager

RESTORE_DIR.mkdir(parents=True, exist_ok=True)

def decrypt_file(file_path: Path, master_key: bytes, output_base_dir: Path, logger: Callable | None = None) -> Path | None:
    log_func = logger or print
    if not master_key:
        log_func("Error: Master key is missing. Cannot decrypt.")
        raise ValueError("Master key cannot be empty.")

    try:
        output_base_dir.mkdir(parents=True, exist_ok=True)

        data = file_path.read_bytes()
        if not data:
             log_func(f"Warning: Skipping empty file: {file_path.name}")
             return None

        fernet = Fernet(master_key)
        token = fernet.decrypt(data)

        out_file = output_base_dir / file_path.stem
        out_file.write_bytes(token)

        log_func(f"Decrypted: {file_path.name} -> {out_file.name}")
        
        try:
            file_path.unlink()
            log_func(f"Removed original file: {file_path.name}")
        except OSError as e:
            log_func(f"Error removing file {file_path.name}: {e}")

        return out_file

    except Exception as e:
        log_func(f"An unexpected error occurred decrypting {file_path.name}: {e}")
        return None

def run_decryption(password: str, dry: bool = False, logger: Callable | None = None, stats_manager: StatsManager | None = None, cancel_flag: Callable[[], bool] = lambda: False, files_to_decrypt: list[Path] | None = None) -> bool:
    log_func = logger or print

    # Premium gate: decryption is only available with a valid license key.
    license_token = load_license_from_env()
    if not is_premium_enabled(license_token):
        log_func("Decryption is a premium feature.")
        log_func("No valid premium license key detected (RAGNAROK_LICENSE_KEY).")
        log_func("Visit the Ragnarok site to learn more about premium.")
        return False

    if not password:
        log_func("Error: A password is required for decryption.")
        return False

    master_key = load_master_key(password)
    if not master_key:
        log_func("Error: Failed to unlock Master Key. Incorrect password or corrupted keystore.")
        return False

    log_func(f"Starting decryption process... Output directory: {RESTORE_DIR}")

    if files_to_decrypt:
        base_dir = files_to_decrypt[0].parent
    else:
        base_dir = BACKUP_ROOT

    scanned = 0
    decrypted = 0
    skipped = 0

    if files_to_decrypt:
        files_to_process = files_to_decrypt
    else:
        p = BACKUP_ROOT
        files_to_process = []
        if p.is_dir():
            files_to_process.extend([f for f in p.rglob("*.enc") if f.is_file()])
        else:
            log_func(f"Error: Backup directory not found: {p}")
            return False

    if not files_to_process:
        log_func("No files found to decrypt.")
        return True

    if stats_manager:
        stats_manager.reset(total_files=len(files_to_process))

    log_func(f"Found {len(files_to_process)} file(s) to process...")

    for f in files_to_process:
        if cancel_flag():
            break
        scanned += 1
        if stats_manager:
            stats_manager.update_stats(scanned=scanned)

        relative_path = f.relative_to(base_dir)
        output_dir = RESTORE_DIR / relative_path.parent

        if dry:
            out_path_preview = output_dir / f.stem
            log_func(f"Dry run: Would decrypt '{f.name}' to '{out_path_preview}'")
            skipped += 1
            if stats_manager:
                stats_manager.update_stats(skipped=skipped)
        else:
            decrypted_file_path = decrypt_file(f, master_key, output_dir, logger=log_func)

            if decrypted_file_path:
                decrypted += 1
                if stats_manager:
                    stats_manager.update_stats(fixed=decrypted)
            else:
                skipped += 1
                if stats_manager:
                    stats_manager.update_stats(skipped=skipped)

    log_func("\n--- Decryption Summary ---")
    log_func(f"Files Scanned: {scanned}")
    log_func(f"Files Decrypted: {decrypted}")
    log_func(f"Files Skipped/Errors: {skipped}")
    log_func("------------------------")
    return decrypted > 0


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Decrypt files')
    parser.add_argument('-p', '--password', required=True, help='Password to unlock the master key')
    parser.add_argument('--dry', action='store_true', help='Dry run')
    parser.add_argument('files', nargs='*', help='Specific encrypted files to decrypt (optional)')
    args = parser.parse_args()
    files = [Path(f) for f in args.files] if args.files else None
    ok = run_decryption(args.password, dry=args.dry, logger=print, files_to_decrypt=files)
    import sys
    sys.exit(0 if ok else 1)
