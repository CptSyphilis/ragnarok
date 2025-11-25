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

1. Run a debug scan (creates a JSON report in backend/scr/logs):

   python3 backend/scr/core.py scan --debug --path .

2. Update signatures from a local file:

   python3 backend/scr/signatures_updater.py /path/to/signatures.txt --merge

3. Run scheduler worker (demo; reads schedules.json and launches scans):

   python3 backend/scr/scheduler_worker.py

Notes:
- Encryption examples exist under `backend/scr` (encrypter / decrypter). Keystore handling prefers a user-configured path via `backend/scr/config_path.py`.
- Deleting matched files is destructive; use `--delete --yes` only when you understand the consequences.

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
