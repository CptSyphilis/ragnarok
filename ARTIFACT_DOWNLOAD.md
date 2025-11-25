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
