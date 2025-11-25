Ragnarok

Minimal malware scanner demo project.

Backend: Python script at backend/scr/core.py
Frontend: Static demo at frontend/

Run a debug scan:

  python3 backend/scr/core.py scan --debug --path .

Encrypt files (example):

  python3 backend/scr/lettkrypt_cli.py encrypt --path /some/dir -w PASSWORD

Decrypt files (example):

  python3 backend/scr/lettkrypt_cli.py decrypt -w PASSWORD

Update signatures from a local source:

  python3 backend/scr/signatures_updater.py /path/to/signatures.txt --merge

Scan and delete matched files (dangerous):

  python3 backend/scr/core.py scan --delete --yes --path /path/to/scan

Run scheduler worker (demo):

  python3 backend/scr/scheduler_worker.py

Run automatic signature fetch (requires remote JSON with sha256):

  python3 backend/scr/signatures_autoupdater.py https://example.com/sigs.json

Run scheduler worker (demo):

  python3 backend/scr/scheduler_worker.py --poll 30
