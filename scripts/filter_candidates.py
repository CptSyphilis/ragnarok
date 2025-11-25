#!/usr/bin/env python3
"""
Filter the analyzed GitHub candidates to surface the most relevant
scan/quarantine files into a compact Markdown summary.

Reads: artifacts/candidate_analysis.json
Writes: artifacts/candidate_relevant.md

Run from repo root:
  python scripts/filter_candidates.py
"""

import json
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS_JSON = ROOT / "artifacts" / "candidate_analysis.json"
OUTPUT_MD = ROOT / "artifacts" / "candidate_relevant.md"


def main() -> int:
    if not ANALYSIS_JSON.exists():
        print(f"Analysis JSON not found: {ANALYSIS_JSON}. Run analyze_github_candidates.py first.")
        return 1

    data: Dict[str, Any] = json.loads(ANALYSIS_JSON.read_text(encoding="utf-8"))
    files: List[Dict[str, Any]] = data.get("files", [])

    def is_relevant(item: Dict[str, Any]) -> bool:
        t = item.get("type", "")
        conf = float(item.get("confidence", 0))
        return t in {"scan_report", "quarantine_log"} and conf >= 0.7

    relevant = [f for f in files if is_relevant(f)]

    def repo_weight(repo: str) -> int:
        r = repo.lower()
        score = 0
        if "ragnarok" in r: score += 3
        if "scanner" in r: score += 2
        if "malware" in r or "av" in r: score += 1
        return score

    def sort_key(item: Dict[str, Any]):
        meta = item.get("metadata", {})
        repo = meta.get("repo", "")
        size = int(meta.get("size_bytes", 0))
        t = item.get("type", "")
        t_rank = 1 if t == "scan_report" else (0 if t == "quarantine_log" else -1)
        return (
            repo_weight(repo),   # higher is better
            t_rank,              # scan_report first
            float(item.get("confidence", 0)),
            size,
        )

    relevant.sort(key=sort_key, reverse=True)

    lines: List[str] = [
        "# Most Relevant Scan/Quarantine Candidates",
        f"Total: {len(relevant)}",
        "",
    ]

    for r in relevant:
        meta = r.get("metadata", {})
        file_path = r.get("file", "")
        repo = meta.get("repo", "unknown")
        size = meta.get("size_bytes", 0)
        date = meta.get("date") or meta.get("timestamp")
        lines.append(f"- `{file_path}`")
        lines.append(f"  - Type: {r.get('type')} | Confidence: {float(r.get('confidence', 0)):.2f}")
        lines.append(f"  - Repo: `{repo}` | Size: {size} bytes" )
        if date:
            lines.append(f"  - Time: {date}")
        if "matches_count" in meta:
            lines.append(f"  - Matches: {meta['matches_count']}")
        if "entries" in meta:
            lines.append(f"  - Quarantine entries: {meta['entries']}")
        lines.append("")

    OUTPUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUTPUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
