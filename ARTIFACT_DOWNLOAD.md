# Artifact download instructions

Purpose: quick manual commands to list and download GitHub Actions artifacts for this repository. Use these in PowerShell from the repository root (`D:\Coding\website\ragnarok`).

---

## 1) Get the latest run id

```powershell
$runId = gh run list --repo CptSyphilis/ragnarok -L 1 --json id -q '.[0].id'
Write-Host "Run ID: $runId"
```

## 2) List artifact names for that run

```powershell
gh run view $runId --repo CptSyphilis/ragnarok --json artifacts -q '.artifacts[].name'
```

## 3) Download a single named artifact into a dedicated folder

Example: download `scan-logs-3.12` into `.\
















































If you want, I can also add a small `download_artifacts.ps1` script file to the repo that wraps the above logic. Just say the word.- If you prefer, you can also download specific artifacts by name using the single `gh run download` command.- The per-artifact folders avoid "file exists" extraction errors caused by duplicate file names across artifacts.- If you have PowerShell 7 (`pwsh`) installed, replace `powershell` with `pwsh` in the `Start-Process` line.- Run these from the repository root: `D:\Coding\website\ragnarok`.Notes```Start-Process powershell -ArgumentList '-NoExit','-Command','$runId = gh run list --repo CptSyphilis/ragnarok -L 1 --json id -q ''.[0].id''; if(-not $runId){ Write-Error ''No workflow runs found''; exit 1 }; $names = gh run view $runId --repo CptSyphilis/ragnarok --json artifacts -q ''.artifacts[].name''; foreach($n in $names){ $name = $n.Trim(); $target = Join-Path .\\artifacts $name; if(-not (Test-Path $target)){ New-Item -ItemType Directory -Path $target | Out-Null }; Write-Host "Downloading artifact ''$name'' -> $target"; gh run download $runId --repo CptSyphilis/ragnarok --name $name -D $target }; Write-Host ''Done. Artifacts saved under .\\artifacts\\<artifact-name>'' '```powershellThis launches a new shell window that stays open so you can watch progress (useful if VS Code integrated terminal may get closed).## 6) One-line: start an external PowerShell that runs the per-artifact downloader```gh run download $runId --repo CptSyphilis/ragnarok --name scan-logs -D .\artifacts\scan-logs# then re-download that artifactRemove-Item .\artifacts\scan-logs\quarantine_encrypt_20251125T190718Z.json -Force```powershellRemove the conflicting file(s) first, e.g.:## 5) If you need to overwrite into a single folder```Write-Host "Done. Artifacts saved under .\artifacts\<artifact-name>"}  gh run download $runId --repo CptSyphilis/ragnarok --name $name -D $target  Write-Host "Downloading artifact '$name' -> $target"  if (-not (Test-Path $target)) { New-Item -ItemType Directory -Path $target | Out-Null }  $target = Join-Path .\artifacts $name  $name = $n.Trim()foreach ($n in $names) {$names = gh run view $runId --repo CptSyphilis/ragnarok --json artifacts -q '.artifacts[].name'if (-not $runId) { Write-Error 'No workflow runs found'; exit 1 }$runId = gh run list --repo CptSyphilis/ragnarok -L 1 --json id -q '.[0].id'```powershellThis discovers artifact names and downloads each into its own folder under `.\artifacts\<artifact-name>` to avoid extraction collisions.## 4) Batch: download all artifacts into per-artifact folders (recommended)```gh run download $runId --repo CptSyphilis/ragnarok --name scan-logs-3.12 -D .\artifacts\scan-logs-3.12```powershellesources\artifacts\scan-logs-3.12`