# Download GitHub Actions artifacts into per-artifact folders
# Usage: run from repository root (D:\Coding\website\ragnarok)

$ErrorActionPreference = 'Stop'
$repo = 'CptSyphilis/ragnarok'

Write-Host "Discovering latest run for $repo..."
$runId = gh run list --repo $repo -L 1 --json id -q '.[0].id'
if (-not $runId) {
    Write-Error "No workflow runs found for $repo"
    exit 1
}
Write-Host "Latest run id: $runId"

Write-Host "Enumerating artifacts..."
$names = gh run view $runId --repo $repo --json artifacts -q '.artifacts[].name'
if (-not $names) {
    Write-Host "No artifacts found for run $runId"
    exit 0
}

$base = Join-Path (Get-Location) 'artifacts'
if (-not (Test-Path $base)) { New-Item -ItemType Directory -Path $base | Out-Null }

foreach ($n in $names) {
    $name = $n.Trim()
    # sanitize folder name
    $safeName = ($name -replace '[\\/:*?"<>|]', '_')
    $target = Join-Path $base $safeName
    if (-not (Test-Path $target)) { New-Item -ItemType Directory -Path $target | Out-Null }
    Write-Host "Downloading artifact '$name' -> $target"
    try {
        gh run download $runId --repo $repo --name $name -D $target
    } catch {
        Write-Warning "Failed to download artifact '$name': $_"
    }
}

Write-Host "Done. Artifacts saved under: $base"
