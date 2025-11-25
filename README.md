# Ragnarok

A minimal malware scanner demonstration project designed for educational purposes and security research.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Repository Layout](#repository-layout)
- [Installation and Prerequisites](#installation-and-prerequisites)
- [Usage](#usage)
- [Security and Safety](#security-and-safety)
- [Contributing](#contributing)
- [License](#license)
- [Maintainers](#maintainers)

## Overview

Ragnarok is a minimal malware scanner demo intended to illustrate core concepts of file scanning, signature matching, and file encryption workflows. It is not intended for production use and should be used only in controlled test environments.

The project consists of:
- A Python-based backend for scanning, encryption, and signature management
- A static frontend for demonstration purposes
- An optional Windows installer built with Inno Setup

## Features

- File scanning with configurable paths and debug output
- Signature-based malware detection
- File encryption and decryption utilities
- Signature database updates from local or remote sources
- Scheduled scanning via a worker process
- Automatic signature fetching from remote JSON endpoints

## Repository Layout

| Directory   | Description                                      |
|-------------|--------------------------------------------------|
| `backend/`  | Python scripts including core scanning functionality at `backend/scr/` |
| `frontend/` | Static demo files (HTML, CSS, JavaScript)        |
| `installer/`| Inno Setup installer scripts (see [installer/README.md](installer/README.md)) |
| `assets/`   | Project assets                                   |

## Installation and Prerequisites

### Python Version

Python 3.8 or higher is recommended.

### Dependencies

Install the required dependencies from the backend directory:

```bash
pip install -r backend/requirements.txt
```

### Windows Installer (Optional)

To build the Windows installer, you need:
- A Windows machine with [Inno Setup](https://jrsoftware.org/) installed
- The repository files accessible to the Inno Setup compiler

Refer to [installer/README.md](installer/README.md) for detailed build instructions.

## Usage

### Debug Scan

Run a debug scan on the current directory:

```bash
python3 backend/scr/core.py scan --debug --path .
```

### Encrypt

Encrypt files in a specified directory:

```bash
python3 backend/scr/lettkrypt_cli.py encrypt --path /some/dir -w PASSWORD
```

### Decrypt

Decrypt previously encrypted files:

```bash
python3 backend/scr/lettkrypt_cli.py decrypt -w PASSWORD
```

### Update Signatures

Update signatures from a local source file:

```bash
python3 backend/scr/signatures_updater.py /path/to/signatures.txt --merge
```

### Scan and Delete

Scan and delete matched files:

```bash
python3 backend/scr/core.py scan --delete --yes --path /path/to/scan
```

### Scheduler Worker

Run the scheduler worker for automated scanning:

```bash
python3 backend/scr/scheduler_worker.py
```

Optionally, specify a custom polling interval (in seconds):

```bash
python3 backend/scr/scheduler_worker.py --poll 30
```

### Auto Signature Fetch

Fetch signatures automatically from a remote JSON endpoint:

```bash
python3 backend/scr/signatures_autoupdater.py https://example.com/sigs.json
```

## Security and Safety

This project includes operations that can cause data loss. Exercise extreme caution when using the following features:

- **The `--delete` flag**: This permanently removes files matched by the scanner. Always verify scan results before enabling deletion.
- **Encryption operations**: Ensure you have backups before encrypting files, and securely store your password.

Always test these operations on non-production data in a controlled environment. The authors are not responsible for any data loss resulting from the use of this software.

## Contributing

Contributions are welcome. To get started:

1. Fork the repository and create a feature branch.
2. Review the [installer/README.md](installer/README.md) for information on building the Windows installer.
3. Run basic development tasks by executing the Python scripts in the `backend/scr/` directory.
4. Submit a pull request with a clear description of your changes.

## License

Please check the LICENSE file in this repository for licensing information. If no LICENSE file is present, contact the repository maintainers for clarification.

## Maintainers

This project is maintained by the repository owner. For questions or issues, please open an issue in the GitHub repository.
