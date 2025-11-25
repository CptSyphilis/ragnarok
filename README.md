# Ragnarok

Minimal malware scanner demonstration project implemented in Python with a static frontend demo.

## Overview

Ragnarok is a minimal proof-of-concept malware scanner and supporting tools. It demonstrates signature-based scanning, signature management, basic scheduling, and a simple file encryption/decryption CLI utility. This repository is intended for research, education, and demonstration purposes only.

## Features

- Signature-based scanning of files by SHA-256
- Local and remote signature update utilities
- Example scheduler worker for periodic scanning
- Example CLI utilities for file encryption and decryption (demo only)
- Inno Setup installer script (Windows) under installer/

## Repository layout

- backend/ - core Python scanner and supporting scripts
  - backend/scr/core.py - main scanner entrypoint
  - backend/scr/lettkrypt_cli.py - example encrypt/decrypt CLI
  - backend/scr/signatures_updater.py - update signatures from local file
  - backend/scr/signatures_autoupdater.py - fetch signatures from remote JSON
  - backend/scr/scheduler_worker.py - demo scheduler worker
  - backend/scr/secure/keystore.json (optional) - packaged by installer if present
- frontend/ - static demo frontend
- installer/ - Inno Setup installer script and instructions

## Requirements

- Python 3.8+ (or a recent Python 3 runtime)
- On Windows, Inno Setup (for building the installer)

## Installation

Clone the repository and ensure Python dependencies (if any) are available in your environment. This project is primarily a collection of standalone scripts; no packaging is required to run the examples.

## Usage examples

Run a debug scan:

    python3 backend/scr/core.py scan --debug --path .

Encrypt files (example):

    python3 backend/scr/lettkrypt_cli.py encrypt --path /some/dir -w PASSWORD

Decrypt files (example):

    python3 backend/scr/lettkrypt_cli.py decrypt -w PASSWORD

Update signatures from a local source:

    python3 backend/scr/signatures_updater.py /path/to/signatures.txt --merge

Scan and delete matched files (DANGEROUS):

    python3 backend/scr/core.py scan --delete --yes --path /path/to/scan

Run scheduler worker (demo):

    python3 backend/scr/scheduler_worker.py

Run automatic signature fetch (requires remote JSON with sha256):

    python3 backend/scr/signatures_autoupdater.py https://example.com/sigs.json

Run scheduler worker (demo) with polling interval:

    python3 backend/scr/scheduler_worker.py --poll 30

## Security and warnings

- This project is a demonstration and should not be used as a production malware defense solution.
- Some operations are destructive (for example, the --delete option). Use them with extreme caution and only on test data or isolated environments.
- Review any provided keystore.json and sensitive files before packaging or distributing.

## Installer

For instructions on building the Windows installer, see installer/README.md. The installer script expects the repository layout to be preserved and will package backend/scr/secure/keystore.json if present.

## Contributing

Contributions are welcome. Please open an issue to discuss larger changes before submitting a pull request. Keep changes focused and include tests or demonstration steps where appropriate.

## License

This project is licensed under the MIT License. See the LICENSE file for details.
