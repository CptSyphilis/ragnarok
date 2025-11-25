# Go Candidate Downloader

Fast concurrent downloader for public GitHub code search results.

## Build

```powershell
Push-Location "D:\Coding\website\ragnarok\scripts"
go build -o download_candidates.exe download_candidates.go
Pop-Location
```

## Authentication (required)

GitHub code search now requires authentication. Use one of:

- Using GitHub CLI (recommended for your machine/session):

```powershell
gh auth status
# If not logged in:
gh auth login
# Export token for this session
$env:GITHUB_TOKEN = (gh auth token)
```

- Using a Personal Access Token (classic) with public_repo + code read/search:

```powershell
# One-time persistent user env var (replace <PAT>)
[System.Environment]::SetEnvironmentVariable('GITHUB_TOKEN','<PAT>','User')
# Load into current session
$env:GITHUB_TOKEN = [System.Environment]::GetEnvironmentVariable('GITHUB_TOKEN','User')
```

The downloader accepts `-token`, or reads `GITHUB_TOKEN` (or `GH_TOKEN`).

## Run

From the repo root `D:\Coding\website\ragnarok`:

```powershell
./scripts/download_candidates.exe -dest "artifacts/github_candidates" -workers 12
```

Flags:

- `-token`: GitHub token string (optional if `GITHUB_TOKEN`/`GH_TOKEN` set)
- `-dest`: Output directory for downloaded files (default: `artifacts/github_candidates`)
- `-workers`: Concurrent download workers (default: 10)

## Output

- Files saved under `artifacts/github_candidates/<org_repo>/<path>`
- An index written to `artifacts/github_candidates/download_index.txt`

## Troubleshooting

- 401 Requires authentication: Ensure `gh auth status` shows logged in, and `$env:GITHUB_TOKEN` is set.
- Empty or partial files: Re-run after setting a token; the downloader uses the raw contents API.
- Hitting rate limits: Reduce `-workers` or wait; tokens lift unauthenticated limits significantly.
