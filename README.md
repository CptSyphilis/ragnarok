## Responsible Use and EULA

This tool can modify files and system state. By using it, you agree to:

- Maintain current backups of important data.
- Review and understand actions before proceeding.
- Use the software responsibly, lawfully, and at your own risk.

No warranty is provided. The authors are not liable for data loss, damage, or misuse. See the in-app Settings → “Show EULA” to review this notice at any time.

# Ragnarok

A minimal malware scanner demonstration project designed for educational purposes and security research.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Repository Layout](#repository-layout)
- [Installation and Prerequisites](#installation-and-prerequisites)
- [Usage](#usage)
- [Security and Safety](#security-and-safety)
- [Installer](#installer)
- [Contributing](#contributing)
- [License](#license)

## Overview

Ragnarok is a minimal proof-of-concept malware scanner and supporting tools. It demonstrates signature-based scanning, signature management, basic scheduling, and simple file encryption/decryption utilities. This repository is intended for research, education, and demonstration purposes only and should be run only on controlled test data.

## Features

- Signature-based scanning of files
- Debug-friendly output and JSON reports in `backend/scr/logs`
- Optional quarantine or destructive delete (`--delete --yes` required)
- Encryption/decryption CLI utilities (demo)
- Scheduler worker and signature updaters (local and remote)
- Minimal Tkinter-based GUI demo and static frontend

## Repository Layout

- `backend/` — core Python scanner and supporting scripts
  - `backend/scr/core.py` — main scanner entrypoint
  - `backend/scr/signatures_updater.py` — update signatures from local file
  - `backend/scr/signatures_autoupdater.py` — fetch signatures from remote JSON
  - `backend/scr/scheduler_worker.py` — demo scheduler worker
  - `backend/scr/secure/keystore.json` (optional) — packaged by installer if present
- `frontend/` — static demo frontend
- `installer/` — Inno Setup installer script and instructions
- `assets/` — project assets

## Installation and Prerequisites

- Python 3.8+ recommended
- Install dependencies (if needed): `pip install -r backend/requirements.txt`

## Usage

### Linux / macOS (Bash)

Debug scan:

```bash
python3 backend/scr/core.py scan --debug --path .
```

Update signatures:

```bash
python3 backend/scr/signatures_updater.py /path/to/signatures.txt --merge
```

Scheduler worker:

```bash
python3 backend/scr/scheduler_worker.py
```

Scheduler with polling interval:

```bash
python3 backend/scr/scheduler_worker.py --poll 30
```

### Windows (PowerShell)

Debug scan:

```powershell
python backend/scr/core.py scan --debug --path .
```

Update signatures:

```powershell
python backend/scr/signatures_updater.py C:\path\to\signatures.txt --merge
```

Scheduler worker:

```powershell
python backend/scr/scheduler_worker.py
```

Scheduler with polling interval:

```powershell
python backend/scr/scheduler_worker.py --poll 30
```

### Additional Operations (cross-platform)

Encrypt:

```bash
python3 backend/scr/lettkrypt_cli.py encrypt --path /some/dir -w PASSWORD
```

Decrypt:

```bash
python3 backend/scr/lettkrypt_cli.py decrypt -w PASSWORD
```

Scan and delete (DANGEROUS):

```bash
python3 backend/scr/core.py scan --delete --yes --path /path/to/scan
```

Auto signature fetch:

```bash
python3 backend/scr/signatures_autoupdater.py https://example.com/sigs.json
```

## Security and Safety

- This demo is not a production malware defense solution.
- `--delete` permanently removes files; verify results before enabling.
- Encryption can cause data loss; keep backups and store passwords securely.
- Do not commit real keystores or secrets. Review sensitive files before packaging.

## Quick Start Guide

### For Windows Users (Installer)

1. **Download and Install**
   - Download the installer from the releases page
   - Run `RagnarokInstaller.exe` and follow the installation wizard
   - Launch Ragnarok from the Start Menu or desktop shortcut

2. **First Launch**
   - The GUI launches automatically when you run the shortcut
   - Accept the EULA/responsible use consent on first run
   - Click "Browse" to select a folder to scan

3. **First Scan**
   - Click "Scan" to start malware detection
   - Review the scan report in the Results pane
   - Quarantine or delete suspicious files as needed

4. **Update Signatures**
   - Click "Settings" → "Update Signatures"
   - Signatures are automatically downloaded from the latest database
   - Manual updates are also supported via local files

📘 **Post-Install Guide**: See `QUICK_START.md` in your installation directory for detailed instructions, licensing, troubleshooting, and CLI usage.

### Command-Line Quick Start

```powershell
# Scan current directory
python backend/scr/core.py scan --debug --path .

# Update signatures from local file
python backend/scr/signatures_updater.py path\to\signatures.txt --merge

# Schedule automatic scans
python backend/scr/scheduler_worker.py --poll 30
```

## FAQ

**Q: Is this a replacement for antivirus software?**  
A: No. Ragnarok is an educational demonstration project showing signature-based malware detection. Always use professional antivirus software for production systems.

**Q: Will this delete my files?**  
A: Only if you explicitly use the `--delete --yes` flags. By default, Ragnarok creates reports and can quarantine files, but does not delete anything.

**Q: How do I get premium features?**  
A: Premium features (encryption/decryption) require a license key. Contact the developer for licensing information.

**Q: Can I use this on macOS/Linux?**  
A: Yes! The Python scripts work on all platforms. The Windows installer is only for Windows, but you can run from source on any OS.

**Q: How often should I update signatures?**  
A: Update signatures regularly (weekly recommended) to catch new malware patterns. You can automate this with the scheduler.

## Troubleshooting

**Problem: GUI won't launch**

- Solution: Ensure tkinter is installed. On Linux: `sudo apt-get install python3-tk`
- Alternative: Use the command-line interface

**Problem: Import errors**

- Solution: Install requirements: `pip install -r backend/requirements.txt`
- Make sure you're using Python 3.8 or later

**Problem: "Permission denied" errors**

- Solution: Run as administrator (Windows) or with sudo (Linux/macOS) if scanning system directories
- Or scan user directories only

**Problem: Encryption/decryption fails**

- Solution: Verify you have a valid license key in your `.env` file
- Check that `cryptography` package is installed

**Problem: No signatures loaded**

- Solution: Run `python backend/scr/signatures_updater.py` to download latest signatures
- Check that `backend/scr/signatures.json` exists

## Additional Security Notes- This demo is not a production malware defense solution.
- `--delete` permanently removes files; verify results before enabling.
- Encryption can cause data loss; keep backups and store passwords securely.
- Do not commit real keystores or secrets. Review sensitive files before packaging.

## Installer

See `installer/README.md` for Windows installer instructions. The installer includes `backend/scr/secure/keystore.json` if present.

## Contributing

Contributions are welcome. Please open an issue for larger changes and include tests or demo steps where appropriate.

## License

This project is licensed under the MIT License. See `LICENSE` for details.
