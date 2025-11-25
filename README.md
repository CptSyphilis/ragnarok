# Ragnarok

A minimal, educational malware-scanner demo written in Python with a small static frontend. Ragnarok is intended for learning and experimentation — do not use it on systems without explicit permission.

Status: prototype / demo

Maintainers should treat any keystore or secrets as sensitive and never commit them to the repository. See SECURITY and LICENSE sections below.

---

## Features

- File scanning by byte-signature matching (configurable signatures)
- Non-destructive reporting (writes JSON reports to backend/scr/logs)
- Optional quarantine or destructive delete (delete requires explicit flags and confirmation)
- Simple encryption/decryption utilities (LettKrypt) for demonstration purposes
- Scheduler stubs and signature updaters (local and remote)
- Minimal Tkinter-based GUI demo and static frontend demo

---

## Quickstart (developer)

Requirements: Python 3.10+ and pip packages listed in `backend/requirements.txt`.

Quickstart (Linux / macOS - Bash):

1. Open a terminal, change to the project directory and run a debug scan:

   cd /path/to/repo
   python3 backend/scr/core.py scan --debug --path .

2. Update signatures from a local file:

   python3 backend/scr/signatures_updater.py /path/to/signatures.txt --merge

3. Run the scheduler worker (demo):

   python3 backend/scr/scheduler_worker.py

Quickstart (Windows - PowerShell):

1. Open PowerShell, change to the project directory and run a debug scan:

   Set-Location 'D:\Coding\website\ragnarok'
   python backend/scr/core.py scan --debug --path .

2. Update signatures from a local file:

   python backend/scr/signatures_updater.py C:\path\to\signatures.txt --merge

3. Run the scheduler worker (demo):

   python backend/scr/scheduler_worker.py

Notes:

- For Windows, use the appropriate python command (python or python3) based on your environment.
- Encryption examples exist under `backend/scr` (encrypter / decrypter). Keystore handling prefers a user-configured path via `backend/scr/config_path.py`.
- Deleting matched files is destructive; use `--delete --yes` only when you understand the consequences.

---

## WARNING: Reckless encryption is dangerous

Improper use of the encryption tools can permanently destroy data. Observe these safeguards:

- Always maintain backups of important data before encrypting.
- Use strong, memorable passwords and store them securely; losing the password or keystore will make data unrecoverable.
- Do not encrypt system or application files unless you fully understand the impact.
- Keystore files and master keys are sensitive; keep them out of the repository and secure storage.

---

## Security

This project is a proof-of-concept and not production-ready. If you handle or distribute the software:

- Never commit real keystore or secret material to the repository. The `installer/` scripts were updated to avoid packaging `keystore.json`.
- Keep keystore files outside the repo (config path or OS-provided protected storage).
- Review and sandbox any use of the deletion features before running on important systems.

---

## Development

- Suggested next steps for maintainers: add automated unit tests for scanning/encryption logic, enable CI, and implement safer deletion workflows or dry-run guards.
- See `backend/scr/` for the core implementation and `frontend/` for a static demo UI.

---

## License

This repository is provided under the MIT License — see the included `LICENSE` file for details.

---

Generated/updated: 2025-11-25T15:08:02.769Z
