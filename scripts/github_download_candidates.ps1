# scripts\github_download_candidates.ps1
# Usage:
#   $env:GITHUB_TOKEN = 'ghp_...'; pwsh scripts\github_download_candidates.ps1
# Or login with gh: gh auth login, then run without setting token.

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Destination directory for downloaded candidate files
$destDir = Join-Path -Path (Resolve-Path .).Path -ChildPath 'artifacts\github_candidates'
New-Item -Path $destDir -ItemType Directory -Force | Out-Null

# Use token if present, else try gh CLI
$token = $env:GITHUB_TOKEN
$useGh = $false
if (-not $token) {
    try {
        gh --version > $null 2>&1
        $useGh = $true
    } catch {
        Write-Error "No GITHUB_TOKEN set and 'gh' CLI not available. Set $env:GITHUB_TOKEN or install/auth 'gh' first."
        exit 1
    }
}

# List of search queries (customize as needed)
$queries = @(
    'artifact_versions.json in:path',
    'quarantine_encrypt extension:json',
    'quarantine_encrypt in:filename extension:json',
    'scan_ in:filename extension:json',
    'scan_2025 extension:json'
)

# Helper to sanitize filenames
function Sanitize-PathComponent($s) {
    return ($s -replace '[\\/:*?"<>| ]','_')
}

# Use GitHub REST search (authenticated) to find candidate files
$results = @()
foreach ($q in $queries) {
    Write-Host "Searching GitHub for: $q"
    try {
        if ($useGh) {
            $raw = gh api -H "Accept: application/vnd.github.v3+json" "/search/code?q=$([uri]::EscapeDataString($q))&per_page=100" 2>&1
            if ($LASTEXITCODE -ne 0) {
                Write-Warning "gh api call failed for query: $q"
                Write-Host "Response: $raw"
                continue
            }
            $j = $raw | ConvertFrom-Json
        } else {
            $hdr = @{ Authorization = "token $token"; Accept = "application/vnd.github.v3+json"; 'User-Agent' = 'ragnarok-script' }
            $url = "https://api.github.com/search/code?q=$([uri]::EscapeDataString($q))&per_page=100"
            $j = Invoke-RestMethod -Uri $url -Headers $hdr -Method Get
        }
        if ($j.PSObject.Properties.Name -contains 'total_count' -and $j.total_count -gt 0) {
            foreach ($item in $j.items) {
                $results += $item
            }
        } elseif ($j.PSObject.Properties.Name -notcontains 'total_count') {
            Write-Warning "Response missing 'total_count' for query: $q"
            Write-Host "Response keys: $($j.PSObject.Properties.Name -join ', ')"
        }
    } catch {
        Write-Warning "Error searching for query '$q': $_"
    }
    Start-Sleep -Milliseconds 300
}

if (-not $results) {
    Write-Host "No candidates found for queries. Adjust queries and try again."
    exit 0
}

# Deduplicate by repository+path
$candidates = @{}
foreach ($it in $results) {
    $repo = $it.repository.full_name
    $path = $it.path
    $key = "$($repo):$path"
    if (-not $candidates.ContainsKey($key)) {
        $candidates[$key] = @{ repo = $repo; path = $path; url = $it.html_url }
    }
}

# Download raw file contents
Write-Host "Found $($candidates.Count) unique candidates. Downloading..."
$index = 0
foreach ($k in $candidates.Keys) {
    $index++
    $repo = $candidates[$k].repo
    $path = $candidates[$k].path
    $urlPath = "/repos/$repo/contents/$path"
    Write-Host "[$index/$($candidates.Count)] $repo : $path"

    $outSub = Join-Path $destDir (Sanitize-PathComponent $repo)
    New-Item -Path $outSub -ItemType Directory -Force | Out-Null
    $localFile = Join-Path $outSub (Sanitize-PathComponent $path)

    try {
        if ($useGh) {
            # use gh api to fetch raw content and save with Out-File
            $content = gh api -H "Accept: application/vnd.github.v3.raw" $urlPath 2>&1
            if ($LASTEXITCODE -eq 0) {
                $content | Out-File -FilePath $localFile -Encoding utf8 -NoNewline
            } else {
                Write-Warning "  gh api returned exit code $LASTEXITCODE"
            }
        } else {
            $rawHdr = @{ Authorization = "token $token"; Accept = "application/vnd.github.v3.raw"; 'User-Agent' = 'ragnarok-script' }
            $rawUrl = "https://api.github.com/repos/$repo/contents/$path"
            Invoke-RestMethod -Uri $rawUrl -Method Get -Headers $rawHdr -OutFile $localFile
        }
        if ((Get-Item $localFile).Length -gt 0) {
            Write-Host "  saved -> $localFile"
        } else {
            Write-Warning "  file downloaded but is empty: $localFile"
        }
    } catch {
        Write-Warning "  failed to download $repo/$path : $_"
    }
    Start-Sleep -Milliseconds 250
}

# Write an index of downloaded files
$report = Join-Path $destDir 'download_index.txt'
$candidates.GetEnumerator() | ForEach-Object {
    $repo = $_.Value.repo
    $path = $_.Value.path
    "$repo`t$path" | Out-File -FilePath $report -Append -Encoding utf8
}

Write-Host "Download complete. Candidates saved to: $destDir"
Write-Host "Index written to: $report"
Write-Host "Next: inspect JSON files in that folder and paste desired files here, or upload them into the workspace for me to analyze and merge."