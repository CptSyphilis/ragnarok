# Quarantine & Encrypt CLI

This document describes the `quarantine_encrypt` workflow implemented in `backend/scr/quarantine_encrypt.py`.

## Usage

-----

- Scan a path, copy matched files into a backups directory, move originals into a quarantine directory, and encrypt the backups using Fernet.

Example:

```powershell
python -m backend.scr.quarantine_encrypt --path ./test_input --yes
```

## Flags

-----

- `--path` / `-p`: path to scan (default: `.`)
- `--signatures` / `-s`: path to `signatures.json` to use
- `--yes` / `-y`: assume yes for destructive actions (quarantine/delete)
- `--debug`: enable debug output

## Output and side-effects

- Backups are stored under `BACKUPS_DIR` as defined by `pathmanager` (see `backend/scr/pathmanager.py`).
- Quarantined files are moved into a `quarantine/` folder adjacent to `core.py` unless overridden.
- Encrypted backups are placed in `BACKUPS_DIR/encrypted/` and a JSON log is written to `LOGS_DIR`.
