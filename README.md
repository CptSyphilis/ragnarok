# Ragnarok

Ragnarok is a signature-based malware scanner with built-in quarantine and file encryption/decryption utilities, available via both a desktop GUI and a command-line interface.

**Status:** Educational / research project. Detection is based on a small, user-maintained signature list (string, regex, and hex patterns) — it is not a replacement for a commercial antivirus product.

## Responsible use

This tool can modify files and system state. By using it, you agree to maintain current backups before scanning, quarantining, or encrypting anything; to review and understand an action before confirming it, especially `--delete`; and to use the software responsibly, lawfully, and at your own risk. No warranty is provided — the authors are not liable for data loss, damage, or misuse. The in-app Settings → "Show EULA" option reviews this notice at any time.

## Features

- Signature-based file scanning (literal strings, `/regex/flags`, and hex byte patterns)
- JSON scan reports written to `backend/scr/logs/`, with optional path anonymization
- Quarantine (move) or destructive delete (`--delete --yes`) of matched files
- Combined quarantine + encrypted-backup workflow (`quarantine_encrypt.py`)
- Password-based file encryption/decryption (Fernet, PBKDF2-derived key)
- Manual and remote (sha256-verified) signature list updates
- A simple polling scheduler for recurring scans
- Tkinter desktop GUI with an optional OpenGL "HAL eye" visual, falling back to a plain canvas if OpenGL isn't available
- Static demo frontend (not wired up to the backend — it just prints the equivalent CLI command)

## Repository layout

```
backend/
  scr/            Core Python package: scanning, encryption, GUI, scheduler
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
frontend/         Static demo page (not connected to the backend)
assets/           Icons and images
tests/            pytest test suite
```

## Installation

Requires Python 3.10+.

```bash
pip install -r backend/requirements.txt
```

## Usage

Scan a path and report matches:

```bash
python3 backend/scr/core.py scan --debug --path /path/to/scan
```

Add `--quarantine` to move matched files instead of just reporting them, or `--delete --yes` to delete them outright (destructive — confirm you mean it). By default, scanning the filesystem root or known system directories is blocked; override with `--allow-root` / `--allow-system` if you really need to.

Run the combined quarantine-and-encrypt workflow, which scans a path, copies matches to a backup directory, moves the originals to quarantine, and encrypts the backups:

```bash
python -m backend.scr.quarantine_encrypt --path /path/to/scan --yes
```

Encrypt a file or folder, and decrypt everything in the backup directory:

```bash
python3 backend/scr/encrypter.py -p /path/to/encrypt -w PASSWORD
python3 backend/scr/decrypter.py -p PASSWORD
```

The first time you encrypt, a master key is generated and stored (password-protected) in your user config directory — by default `~/Documents/LettKrypt_Config/keystore.json` on Linux/macOS, `Documents\LettKrypt_Config\keystore.json` on Windows. Keep your password safe: there is no recovery if it's lost.

Update the signature list from a local file (JSON list or plain text, one signature per line), or from a remote URL that returns `{"signatures": [...], "sha256": "..."}` (verified before being applied):

```bash
python3 backend/scr/signatures_updater.py /path/to/signatures.txt --merge
python3 backend/scr/signatures_autoupdater.py https://example.com/sigs.json
```

Run the scheduler, which polls `schedules.json` and matches simple 5-field cron expressions against the current time:

```bash
python3 backend/scr/scheduler_worker.py --poll 30
```

Launch the desktop GUI, which provides scan, quarantine, encrypt, and decrypt controls in one window. It requires Tkinter (`python3-tk` on Debian/Ubuntu/Pop!_OS); Pillow and an OpenGL stack (`PyOpenGL`/`moderngl`/`pyglet`) are optional and the GUI still runs without them, just with a simpler visual.

```bash
python3 backend/scr/gui.py
```

## FAQ

**Is this a replacement for antivirus software?** No. Detection relies on a small, hand-maintained signature list, not a real malware-signature database, heuristics, or sandboxing. Use a dedicated antivirus product for real protection.

**Will this delete my files?** Only if you explicitly pass `--delete --yes` to the scan command. By default, Ragnarok only reports matches; quarantining (moving files) requires `--quarantine`.

**Can I use this on macOS/Linux?** Yes — all the Python tooling is cross-platform.

**How often should I update signatures?** As often as you maintain your own signature list — there's no built-in threat-intelligence feed. Use the scheduler to automate repeat scans.

## Troubleshooting

**GUI won't launch** — install Tkinter (`sudo apt-get install python3-tk` on Debian/Ubuntu/Pop!_OS), or use the command-line tools instead.

**Import errors** — run `pip install -r backend/requirements.txt` and confirm you're on Python 3.10+.

**"Permission denied" while scanning** — you're likely scanning a directory you don't own, or a protected system path. Scan your own user directories, or re-run with elevated privileges if you understand the risk.

**Encryption/decryption fails** — confirm the `cryptography` package is installed, and double-check the password; a wrong password fails to unlock the keystore rather than producing garbled output.

**No signatures loaded** — confirm `backend/scr/signatures.json` exists, or run `signatures_updater.py` to populate it.

## Contributing

Contributions are welcome. Please open an issue for larger changes, and include tests or reproduction steps where applicable.

## License

This project is licensed under the MIT License. See `LICENSE` for details.
