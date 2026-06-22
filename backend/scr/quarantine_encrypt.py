#!/usr/bin/env python3
"""
Quarantine and encrypt workflow:
- scan a path for signatures
- copy matched files to backups
- move originals to quarantine
- encrypt backups into BACKUPS_DIR/encrypted
- write a JSON log with checksums
"""
from pathlib import Path
import shutil
import json
import datetime
import hashlib
import sys

# ensure local scr package directory is importable when loaded as a script
_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

from pathmanager import BACKUPS_DIR, LOGS_DIR
import core
import encrypter


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    data = path.read_bytes()
    h.update(data)
    return h.hexdigest()


def run_quarantine_encrypt(target: str, password: str, dry: bool = False, logger=print) -> dict:
    logger = logger or print
    p = Path(target)
    if not p.exists():
        logger(f"Error: target not found: {p}")
        return {}

    sigs = core.load_signatures()
    matches = core.scan_path(str(p), sigs, max_size=core.SCAN_MAX_SIZE)

    if not matches:
        logger("No matches found; nothing to quarantine/encrypt.")
        return {'matches': 0}

    quarantine_base = Path(__file__).with_name('quarantine')
    encrypted_base = BACKUPS_DIR / 'encrypted'
    quarantine_base.mkdir(parents=True, exist_ok=True)
    encrypted_base.mkdir(parents=True, exist_ok=True)

    entries = []

    logger(f"Found {len(matches)} match(es):")
    for mm in matches:
        logger(str(mm))

    for m in matches:
        src = Path(m['file'])
        if not src.exists():
            logger(f"Skipping missing file: {src}")
            continue

        # determine relative path to preserve structure
        try:
            rel = src.relative_to(p)
        except Exception:
            rel = src.name

        backup_target = (BACKUPS_DIR / rel).with_suffix('')
        backup_target.parent.mkdir(parents=True, exist_ok=True)
        # copy to backups
        shutil.copy2(src, BACKUPS_DIR / rel)
        checksum = _sha256(BACKUPS_DIR / rel)

        # move original to quarantine
        quarantine_path = quarantine_base / rel
        quarantine_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(quarantine_path))

        entries.append({
            'original': str(src),
            'quarantine': str(quarantine_path),
            'backup': str(BACKUPS_DIR / rel),
            'sha256': checksum,
        })

    # Obtain master key (create keystore if needed) and encrypt backups
    master_key = encrypter.get_or_create_master_key(password, logger=logger)
    if not master_key:
        logger("Failed to obtain master key; aborting encryption step.")
        result = {'matches': len(entries), 'entries': entries, 'encrypted': 0}
        return result

    encrypted_count = 0
    for e in entries:
        backup_path = Path(e['backup'])
        if not backup_path.exists():
            continue
        # determine encrypted output dir keeping relative structure
        try:
            rel = backup_path.relative_to(BACKUPS_DIR)
            out_dir = encrypted_base / rel.parent
        except Exception:
            out_dir = encrypted_base
        out_dir.mkdir(parents=True, exist_ok=True)
        if dry:
            logger(f"Dry run: would encrypt {backup_path} -> {out_dir}")
            continue
        enc = encrypter.encrypt_file(backup_path, master_key, out_dir, logger=logger)
        if enc:
            encrypted_count += 1
            e['encrypted'] = str(enc)

    # write log
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out_path = LOGS_DIR / f'quarantine_encrypt_{ts}.json'
    report = {
        'timestamp': ts,
        'matches': len(entries),
        'encrypted': encrypted_count,
        'entries': entries,
    }
    out_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    logger(f"Report written to {out_path}")
    return report


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Quarantine matched files and encrypt backups')
    parser.add_argument('-p', '--password', required=True, help='Password to unlock/create master key')
    parser.add_argument('--path', required=True, help='Path to scan (required)')
    parser.add_argument('--dry', action='store_true', help='Dry run')
    args = parser.parse_args()
    ok = run_quarantine_encrypt(args.path, args.password, dry=args.dry, logger=print)
    sys.exit(0)
