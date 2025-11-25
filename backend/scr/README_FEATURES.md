### Feature implementation notes

Implemented:
- scan settings via settings.json (scan_max_size)
- delete flag (--delete) with --yes
- signatures_updater (manual)
- signatures_autoupdater (remote fetch + sha256 check)
- scheduler_worker (simple demo worker)
- centralized pathmanager and user config pointer
- secure keystore handling

## To do / next:
- integrate settings safe_delete into core deletion flow
- make scheduler respect cron expressions
- add unit tests and CI
