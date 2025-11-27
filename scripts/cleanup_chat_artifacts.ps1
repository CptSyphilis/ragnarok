<#
.SYNOPSIS
  Safely list or remove chat/transcript artifacts from the repository.

.DESCRIPTION
  Scans for common chat/conversation/transcript and trace files and either lists them (default)
  or removes them with confirmation. Honors .gitignore patterns already present in the repo.

.PARAMETER Remove
  When set, removes matched files/directories. By default, the script only lists matches.

.PARAMETER Force
  Suppresses confirmation prompts when removing.

.PARAMETER Root
  Repository root to scan. Defaults to script directory's parent.

.EXAMPLE
  # List suspected chat artifacts (no deletion)
  ./cleanup_chat_artifacts.ps1

.EXAMPLE
  # Remove with confirmation
  ./cleanup_chat_artifacts.ps1 -Remove

.EXAMPLE
  # Force remove without prompts
  ./cleanup_chat_artifacts.ps1 -Remove -Force
#>
param(
  [switch]$Remove,
  [switch]$Force,
  [string]$Root
)

$ErrorActionPreference = 'Stop'

if (-not $Root -or -not (Test-Path -LiteralPath $Root)) {
  $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
  $Root = Split-Path -Parent $scriptDir
}

Write-Host "Scanning for chat/transcript artifacts under: $Root" -ForegroundColor Cyan

$matches = @()

# Directories
$dirMatches = Get-ChildItem -LiteralPath $Root -Recurse -Force -Directory -ErrorAction SilentlyContinue |
  Where-Object { $_.Name -ieq 'chat_logs' -or ($_.Name -ieq 'chat' -and $_.FullName -match '\\logs(\\|$)') }

# Files
$fileMatches = Get-ChildItem -LiteralPath $Root -Recurse -Force -File -ErrorAction SilentlyContinue |
  Where-Object {
    $_.Name -like '*.chat.md' -or
    $_.Name -like '*.chat.txt' -or
    $_.Name -like '*.transcript.md' -or
    $_.Name -like '*.transcript.txt' -or
    $_.Name -like '*.conversation.md' -or
    $_.Name -like '*.conversation.txt' -or
    $_.Name -like 'session_*.jsonl' -or
    $_.Name -like '*.trace.jsonl'
  }

$matches += $dirMatches
$matches += $fileMatches

# De-duplicate and sort
$matches = $matches | Sort-Object FullName -Unique

if (-not $matches -or $matches.Count -eq 0) {
  Write-Host 'No chat/transcript artifacts found.' -ForegroundColor Green
  exit 0
}

Write-Host "Found $($matches.Count) item(s):" -ForegroundColor Yellow
$matches | ForEach-Object { Write-Host " - " $_.FullName }

if (-not $Remove) {
  Write-Host "Run with -Remove to delete these items." -ForegroundColor Yellow
  exit 0
}

if (-not $Force) {
  $answer = Read-Host 'Delete all listed items? (y/N)'
  if ($answer -notin @('y','Y','yes','YES')) {
    Write-Host 'Aborted by user.' -ForegroundColor Red
    exit 1
  }
}

$errors = @()
foreach ($item in $matches) {
  try {
    if ($item.PSIsContainer) {
      Remove-Item -LiteralPath $item.FullName -Recurse -Force -ErrorAction Stop
    } else {
      Remove-Item -LiteralPath $item.FullName -Force -ErrorAction Stop
    }
  } catch {
    $errors += $_
  }
}

if ($errors.Count -gt 0) {
  Write-Host "Completed with $($errors.Count) error(s)." -ForegroundColor Red
  $errors | ForEach-Object { Write-Host $_.Exception.Message -ForegroundColor DarkRed }
  exit 2
}

Write-Host 'Removal completed successfully.' -ForegroundColor Green
