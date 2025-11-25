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

## Installer

See `installer/README.md` for Windows installer instructions. The installer includes `backend/scr/secure/keystore.json` if present.

## Contributing

Contributions are welcome. Please open an issue for larger changes and include tests or demo steps where appropriate.

## License

This project is licensed under the MIT License. See `LICENSE` for details.
