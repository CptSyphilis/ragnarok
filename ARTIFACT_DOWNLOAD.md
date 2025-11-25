# Artifact download instructions

Purpose: quick manual commands to list and download GitHub Actions artifacts for this repository. Use these in PowerShell from the repository root (`D:\Coding\website\ragnarok`).

---

## 1 Get the latest run id

```powershell
$runId = gh run list --repo CptSyphilis/ragnarok -L 1 --json id -q '.[0].id'
Write-Host "Run ID: $runId"
```

## 2 List artifact names for that run

```powershell
gh run view $runId --repo CptSyphilis/ragnarok --json artifacts -q '.artifacts[].name'
```

## 3 Download public candidates via Go (optional)

For fast GitHub code search candidate downloads, see `scripts/GO_DOWNLOADER_README.md`.

Quick start (PowerShell, from repo root):

```powershell
# Ensure you're authenticated with GitHub CLI and export token
gh auth status
$env:GITHUB_TOKEN = (gh auth token)

# Run the downloader with 12 workers
./scripts/download_candidates.exe -dest "artifacts/github_candidates" -workers 12

# Analyze and produce reports
python scripts/analyze_github_candidates.py

# Optional: write a focused summary of scan/quarantine files
python scripts/filter_candidates.py
```
