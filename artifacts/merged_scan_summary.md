# Merged Scan Summary

Generated: 2025-11-25

## Overview

- Total scan runs: 7
- Total scan matches: 21
- Unique files matched: 1
  - `backend/scr/test_input/dummy_malicious.txt`
- Unique signatures (with occurrence counts across all runs):
  - `MALWARE_SIGNATURE_EXAMPLE`: 7
  - `suspicious_function_call()`: 7
  - `evil_payload`: 7

## Per-run details

- artifacts/scan-logs/scan_20251125T190717Z.json — 3 matches (timestamp `20251125T190717Z`)
- artifacts/scan-logs-3.10/scan_20251125T190943Z.json — 3 matches (timestamp `20251125T190943Z`)
- artifacts/scan-logs-3.10/scan_20251125T191841Z.json — 3 matches (timestamp `20251125T191841Z`)
- artifacts/scan-logs-3.11/scan_20251125T190947Z.json — 3 matches (timestamp `20251125T190947Z`)
- artifacts/scan-logs-3.11/scan_20251125T191838Z.json — 3 matches (timestamp `20251125T191838Z`)
- artifacts/scan-logs-3.12/scan_20251125T190949Z.json — 3 matches (timestamp `20251125T190949Z`)
- artifacts/scan-logs-3.12/scan_20251125T191838Z.json — 3 matches (timestamp `20251125T191838Z`)

## Quarantine / encrypt summary

- Total quarantine artifacts: 7
- Total quarantine entries: 7
- Total encrypted entries: 7
- Unique quarantined file examples:
  - `backend/scr/quarantine/bad.txt`

## Notes & next actions

- `blocked.jsonl` in `artifacts/results` is empty — if you expect blocked items there, we can generate it from these scans.
- If you want an aggregated CSV (signature × run) or additional breakdowns (per-signature timeline), tell me which format you prefer and I will generate it.
