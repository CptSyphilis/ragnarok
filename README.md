# Ragnarok

Ragnarok is a signature-based malware scanner with quarantine and file encryption/decryption built in, usable from a Tkinter GUI or a command line. Linux only. It's an educational/research project: detection relies on a small, user-maintained list of string, regex, and hex signatures, not a real malware database, heuristics, or sandboxing. Don't treat it as a replacement for a commercial antivirus product.

It can modify files and system state, so keep backups before scanning, quarantining, or encrypting anything, and read what an action does before confirming it, especially `--delete`. No warranty — you're responsible for your own data. The GUI's Settings menu has a "Show EULA" option that repeats this notice at any time.

Install with Python 3.10+:

```bash
pip install -r backend/requirements.txt
```

## Usage

Scan a path and write a JSON report (non-destructive by default):

```bash
python3 backend/scr/core.py scan --debug --path /path/to/scan
```

`--quarantine` moves matches instead of just reporting them; `--delete --yes` removes them outright. Scanning the filesystem root or system directories is blocked unless you pass `--allow-root` / `--allow-system`. If `settings.json` sets `"safe_delete": true`, `--delete` also needs `--force-delete`. Other flags: `--anonymize` hashes file paths in the report, `--follow-symlinks` is off by default, `--max-size` caps scanned file size (default 5MB).

Store a recurring scan in `schedules.json` — this just writes the entry, it doesn't run anything:

```bash
python3 backend/scr/core.py schedule --cron "*/30 * * * *" --path /path/to/scan
```

`scheduler_worker.py` is the long-running process that actually polls `schedules.json` and runs scans on a match:

```bash
python3 backend/scr/scheduler_worker.py --poll 30
```

The combined quarantine + encrypt workflow scans a path, copies matches into a backup directory, moves the originals to quarantine, then encrypts the backups:

```bash
python -m backend.scr.quarantine_encrypt --path /path/to/scan --yes
```

Encrypt or decrypt directly (Fernet, key derived with PBKDF2):

```bash
python3 backend/scr/encrypter.py -p /path/to/encrypt -w PASSWORD
python3 backend/scr/decrypter.py -p PASSWORD
```

The first encryption generates a password-protected master key, stored by default at `~/.config/ragnarok/keystore.json`. Point it elsewhere with a `config_dir_path` entry in `~/.config/ragnarok/config_path.json`. There's no recovery if you lose the password.

Update signatures from a local file (JSON list or one signature per line) or a remote URL returning `{"signatures": [...], "sha256": "..."}` (verified before writing):

```bash
python3 backend/scr/signatures_updater.py /path/to/signatures.txt --merge
python3 backend/scr/signatures_autoupdater.py https://example.com/sigs.json
```

The desktop GUI wraps scan, quarantine, encrypt, and decrypt in one window. It needs Tkinter (`python3-tk` on Debian/Ubuntu/Pop!_OS); Pillow is optional and only affects the splash screen.

```bash
python3 backend/scr/gui.py
```

`project_status.py` is a diagnostic: checks every module imports cleanly, summarizes the signature list, optionally runs a live scan, runs the test suite, and writes the result to `PROJECT_STATUS.txt`.

```bash
python3 backend/scr/project_status.py --scan-path /path/to/scan
```

Repository layout:

```text
backend/
  scr/                Core package: scanning, encryption, GUI, scheduler
    core.py             Scan engine, signature loading, report writing, CLI
    encrypter.py        Encryption CLI and logic
    decrypter.py        Decryption CLI and logic
    quarantine_encrypt.py  Combined quarantine + encrypt workflow
    pathmanager.py      Central definitions for logs/backups/quarantine/restore paths
    config_path.py      Resolves the user's keystore/config directory
    signatures_updater.py     Manual signature updates
    signatures_autoupdater.py Remote signature updates (sha256-verified)
    scheduler_worker.py       Polls schedules.json and runs scans
    gui.py               Tkinter desktop GUI
    project_status.py    Diagnostic report: module imports, signature summary, live scan, test run
frontend/         Static demo page (not connected to the backend, just prints the equivalent CLI command)
assets/           Icons and images
tests/            pytest test suite
```

A few things that trip people up: if the GUI won't launch, install Tkinter (`sudo apt-get install python3-tk` on Debian/Ubuntu/Pop!_OS) or stick to the CLI. Import errors usually mean `pip install -r backend/requirements.txt` wasn't run, or you're on an older Python. "Permission denied" while scanning means you hit a directory you don't own or a protected system path. Encryption/decryption failures are almost always the `cryptography` package missing or a wrong password — a wrong password just fails to unlock the keystore rather than producing garbage output. If no signatures load, check that `backend/scr/signatures.json` exists, or run `signatures_updater.py` to populate it.

Licensed under MIT — see `LICENSE`.
