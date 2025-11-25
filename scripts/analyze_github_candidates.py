#!/usr/bin/env python3
"""
Analyze all downloaded GitHub candidate files in artifacts/github_candidates/.

This script:
- Classifies files by type (scan report, quarantine log, version DB, config, unrelated)
- Extracts metadata (timestamps, versions, signature counts, repo origins)
- Filters relevant files for malware scanner context
- Generates a consolidated analysis report (JSON + Markdown)
- Optionally updates artifact_versions.json with discovered mappings

Run from repository root: python scripts/analyze_github_candidates.py
"""
import json
import re
from pathlib import Path
from typing import Dict, List, Any, Tuple
from datetime import datetime, timezone
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES_DIR = ROOT / "artifacts" / "github_candidates"
DOWNLOAD_INDEX = CANDIDATES_DIR / "download_index.txt"
ARTIFACT_VERSIONS_DB = ROOT / "scripts" / "artifact_versions.json"
OUTPUT_JSON = ROOT / "artifacts" / "candidate_analysis.json"
OUTPUT_MD = ROOT / "artifacts" / "candidate_analysis.md"

# Patterns for classification
SCAN_REPORT_PATTERNS = [
    r'scan[_-](\d{4})[_-]?(\d{2})[_-]?(\d{2})',  # scan_2025-11-25 or scan_20251125
    r'scan[_-]?\d{8}[_-]\d{6}',  # scan_20251125_143520
    r'scan[_-].*\.json$',
]
QUARANTINE_PATTERNS = [
    r'quarantine[_-]encrypt[_-].*\.json$',
    r'quarantine.*\.json$',
]
VERSION_DB_PATTERNS = [
    r'artifact[_-]?versions\.json$',
    r'version[_-]?mappings?\.json$',
]
MALWARE_KEYWORDS = [
    'malware', 'scanner', 'quarantine', 'encrypt', 'signature',
    'virus', 'threat', 'antivirus', 'av', 'scan', 'detection'
]


def load_download_index() -> Dict[str, str]:
    """Load download_index.txt and return repo:path mapping."""
    index = {}
    if not DOWNLOAD_INDEX.exists():
        return index
    for line in DOWNLOAD_INDEX.read_text(encoding='utf-8').splitlines():
        if '\t' in line:
            repo, path = line.strip().split('\t', 1)
            index[f"{repo}:{path}"] = repo
    return index


def classify_file(filepath: Path, repo: str = "") -> Tuple[str, float, Dict[str, Any]]:
    """
    Classify a file and extract metadata.
    
    Returns:
        (file_type, confidence, metadata_dict)
        file_type: 'scan_report' | 'quarantine_log' | 'version_db' | 'config' | 'unrelated'
        confidence: 0.0 to 1.0
        metadata: extracted info (timestamp, version, counts, etc.)
    """
    name = filepath.name
    metadata = {'repo': repo, 'path': str(filepath.relative_to(ROOT)), 'size_bytes': filepath.stat().st_size}
    
    # Check if file is empty
    if metadata['size_bytes'] == 0:
        return 'unrelated', 0.0, metadata
    
    # Try to parse JSON
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        metadata['valid_json'] = True
        metadata['json_keys'] = list(data.keys()) if isinstance(data, dict) else []
    except Exception as e:
        metadata['valid_json'] = False
        metadata['parse_error'] = str(e)
        return 'unrelated', 0.1, metadata
    
    # Classify by patterns
    confidence = 0.5
    file_type = 'unrelated'
    
    # Check for scan reports
    for pattern in SCAN_REPORT_PATTERNS:
        if re.search(pattern, name, re.IGNORECASE):
            file_type = 'scan_report'
            confidence = 0.8
            # Extract timestamp
            match = re.search(r'(\d{4})[_-]?(\d{2})[_-]?(\d{2})', name)
            if match:
                metadata['date'] = f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
            # Extract counts if present
            if isinstance(data, dict):
                if 'matches' in data or 'files' in data or 'signatures' in data:
                    # Robust counting for various shapes
                    matches_val = data.get('matches', [])
                    if isinstance(matches_val, (list, dict)):
                        metadata['matches_count'] = len(matches_val)
                    else:
                        metadata['matches_count'] = 0

                    files_val = data.get('files', [])
                    if isinstance(files_val, (list, dict)):
                        metadata['files_count'] = len(files_val)
                    else:
                        metadata['files_count'] = 0

                    sigs_val = data.get('signatures')
                    if isinstance(sigs_val, (list, dict)):
                        metadata['signatures_count'] = len(sigs_val)
                    confidence = 0.95
            break
    
    # Check for quarantine logs
    if file_type == 'unrelated':
        for pattern in QUARANTINE_PATTERNS:
            if re.search(pattern, name, re.IGNORECASE):
                file_type = 'quarantine_log'
                confidence = 0.85
                # Extract timestamp (ISO format with Z or offset)
                match = re.search(r'(\d{8}T\d{6}Z?)', name)
                if match:
                    metadata['timestamp'] = match.group(1)
                # Extract counts
                if isinstance(data, dict):
                    metadata['entries'] = len(data.get('quarantine_entries', []))
                    metadata['encrypted_count'] = data.get('encrypted_count', 0)
                    confidence = 0.95
                break
    
    # Check for version DBs
    if file_type == 'unrelated':
        for pattern in VERSION_DB_PATTERNS:
            if re.search(pattern, name, re.IGNORECASE):
                file_type = 'version_db'
                confidence = 0.9
                # Extract version mappings
                if isinstance(data, dict):
                    metadata['version_mappings'] = data
                    metadata['mapping_count'] = len(data)
                break
    
    # Check for malware-related content
    if file_type == 'unrelated':
        malware_score = 0
        text = name.lower() + " " + str(data).lower()[:500]  # sample content
        for kw in MALWARE_KEYWORDS:
            if kw in text:
                malware_score += 1
        if malware_score >= 2:
            file_type = 'config'
            confidence = 0.6
            metadata['malware_keywords'] = malware_score
    
    # Check repo name for relevance
    if 'ragnarok' in repo.lower() or 'malware' in repo.lower() or 'scanner' in repo.lower():
        confidence = min(1.0, confidence + 0.1)
    
    return file_type, confidence, metadata


def scan_candidates() -> List[Dict[str, Any]]:
    """Scan all candidate files and classify them."""
    if not CANDIDATES_DIR.exists():
        print(f"Candidates directory not found: {CANDIDATES_DIR}")
        return []
    
    index = load_download_index()
    results = []
    
    for filepath in CANDIDATES_DIR.rglob('*.json'):
        # Find repo from index by matching path
        repo = ""
        rel_path = str(filepath.relative_to(CANDIDATES_DIR))
        for key, r in index.items():
            if rel_path.startswith(r.replace('/', '_')):
                repo = r
                break
        
        file_type, confidence, metadata = classify_file(filepath, repo)
        results.append({
            'file': str(filepath.relative_to(ROOT)),
            'type': file_type,
            'confidence': confidence,
            'metadata': metadata
        })
    
    return results


def filter_relevant(results: List[Dict[str, Any]], min_confidence: float = 0.7) -> List[Dict[str, Any]]:
    """Filter results to keep only relevant files above confidence threshold."""
    return [
        r for r in results
        if r['confidence'] >= min_confidence and r['type'] != 'unrelated'
    ]


def extract_version_mappings(results: List[Dict[str, Any]]) -> Dict[str, str]:
    """Extract artifact version mappings from version_db files."""
    mappings = {}
    for r in results:
        if r['type'] == 'version_db' and 'version_mappings' in r['metadata']:
            mappings.update(r['metadata']['version_mappings'])
    return mappings


def generate_report(results: List[Dict[str, Any]], output_json: Path, output_md: Path):
    """Generate JSON and Markdown analysis reports."""
    # Aggregate stats
    by_type = defaultdict(int)
    by_repo = defaultdict(int)
    total_size = 0
    
    for r in results:
        by_type[r['type']] += 1
        repo = r['metadata'].get('repo', 'unknown')
        by_repo[repo] += 1
        total_size += r['metadata'].get('size_bytes', 0)
    
    relevant = filter_relevant(results)
    version_mappings = extract_version_mappings(results)
    
    summary = {
        'generated_at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        'total_files': len(results),
        'relevant_files': len(relevant),
        'total_size_bytes': total_size,
        'by_type': dict(by_type),
        'by_repo': dict(sorted(by_repo.items(), key=lambda x: x[1], reverse=True)[:10]),
        'version_mappings': version_mappings,
        'files': results
    }
    
    # Write JSON
    output_json.parent.mkdir(parents=True, exist_ok=True)
    with open(output_json, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2)
    print(f"JSON report written to: {output_json}")
    
    # Write Markdown
    md_lines = [
        "# GitHub Candidates Analysis Report",
        f"Generated: {summary['generated_at']}",
        "",
        "## Summary",
        f"- **Total files analyzed:** {summary['total_files']}",
        f"- **Relevant files (confidence ≥ 0.7):** {summary['relevant_files']}",
        f"- **Total size:** {summary['total_size_bytes']:,} bytes",
        "",
        "## Files by Type",
        ""
    ]
    for ftype, count in sorted(by_type.items(), key=lambda x: x[1], reverse=True):
        md_lines.append(f"- **{ftype}**: {count}")
    
    md_lines.extend([
        "",
        "## Top Repositories (by file count)",
        ""
    ])
    for repo, count in list(summary['by_repo'].items())[:10]:
        md_lines.append(f"- `{repo}`: {count} files")
    
    if version_mappings:
        md_lines.extend([
            "",
            "## Discovered Version Mappings",
            "",
            "```json",
            json.dumps(version_mappings, indent=2),
            "```"
        ])
    
    md_lines.extend([
        "",
        "## Relevant Files (confidence ≥ 0.7)",
        ""
    ])
    for r in sorted(relevant, key=lambda x: x['confidence'], reverse=True):
        md_lines.append(f"### {r['file']}")
        md_lines.append(f"- **Type:** {r['type']}")
        md_lines.append(f"- **Confidence:** {r['confidence']:.2f}")
        md_lines.append(f"- **Repo:** {r['metadata'].get('repo', 'unknown')}")
        if 'date' in r['metadata']:
            md_lines.append(f"- **Date:** {r['metadata']['date']}")
        if 'matches_count' in r['metadata']:
            md_lines.append(f"- **Matches:** {r['metadata']['matches_count']}")
        if 'entries' in r['metadata']:
            md_lines.append(f"- **Quarantine entries:** {r['metadata']['entries']}")
        md_lines.append("")
    
    with open(output_md, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md_lines))
    print(f"Markdown report written to: {output_md}")


def update_artifact_versions_db(mappings: Dict[str, str], db_path: Path):
    """Update artifact_versions.json with discovered mappings."""
    if not mappings:
        print("No version mappings discovered.")
        return
    
    existing = {}
    if db_path.exists():
        with open(db_path, 'r', encoding='utf-8') as f:
            existing = json.load(f)
    
    # Merge (keep existing, add new)
    updated = {**existing, **mappings}
    
    if updated == existing:
        print("No new mappings to add to artifact_versions.json")
        return
    
    with open(db_path, 'w', encoding='utf-8') as f:
        json.dump(updated, f, indent=2)
    print(f"Updated {db_path} with {len(mappings)} new mappings")


def main():
    print("Scanning GitHub candidates directory...")
    results = scan_candidates()
    
    if not results:
        print("No candidate files found.")
        return 1
    
    print(f"Analyzed {len(results)} files.")
    
    # Generate reports
    generate_report(results, OUTPUT_JSON, OUTPUT_MD)
    
    # Extract and optionally update version mappings
    version_mappings = extract_version_mappings(results)
    if version_mappings:
        print(f"\nDiscovered {len(version_mappings)} version mappings:")
        for k, v in version_mappings.items():
            print(f"  {k} → {v}")
        
        # Auto-update policy: prompt user or auto-merge
        # For now, just report; user can manually merge or re-run with --update flag
        print(f"\nTo merge these into {ARTIFACT_VERSIONS_DB}, review and manually update or re-run with auto-update enabled.")
    
    print(f"\nReports generated:")
    print(f"  JSON: {OUTPUT_JSON}")
    print(f"  Markdown: {OUTPUT_MD}")
    
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
