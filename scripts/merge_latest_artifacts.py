"""Merge only the most recent scan and quarantine artifacts into a summary.

Usage:
    python scripts/merge_latest_artifacts.py

Outputs:
    - artifacts/merged_scan_summary_latest.json
    - artifacts/merged_scan_summary_latest.md
"""
from pathlib import Path
import json
import re

ART = Path(__file__).parent.parent / 'artifacts'

def load_json(p: Path):
    try:
        txt = p.read_text(encoding='utf-8')
        # strip Markdown fences sometimes present in attached samples
        txt = re.sub(r'^```(?:json|)\n', '', txt)
        txt = re.sub(r'\n```\s*$', '', txt)
        return json.loads(txt)
    except Exception as e:
        print(f'Failed to load {p}: {e}')
        return None


def timestamp_key(d: dict):
    # expects keys like 20251125T191838Z
    t = d.get('timestamp') if isinstance(d, dict) else None
    if not t:
        return ''
    return t


def find_latest(files):
    best = None
    best_t = ''
    for p in files:
        d = load_json(p)
        if not d:
            continue
        t = timestamp_key(d)
        if t > best_t:
            best_t = t
            best = (p, d)
    return best


def gather_scan_info(p, d):
    matches = d.get('matches', [])
    files = sorted({m.get('file') for m in matches if isinstance(m, dict) and m.get('file')})
    sigs = [m.get('signature') for m in matches if isinstance(m, dict) and m.get('signature')]
    return dict(artifact=str(p), timestamp=d.get('timestamp'), matches_count=len(matches), files=files, signatures=sigs)


def main():
    scan_files = sorted(ART.rglob('scan_*.json'))
    q_files = sorted(ART.rglob('quarantine_encrypt_*.json'))

    latest_scan = find_latest(scan_files)
    latest_q = find_latest(q_files)

    result = {
        'generated_at': '',
        'latest_scan': None,
        'latest_quarantine': None,
    }

    if latest_scan:
        p, d = latest_scan
        info = gather_scan_info(p, d)
        result['latest_scan'] = info
        result['generated_at'] = d.get('timestamp')

    if latest_q:
        p, d = latest_q
        result['latest_quarantine'] = {
            'artifact': str(p),
            'timestamp': d.get('timestamp'),
            'matches': d.get('matches'),
            'encrypted': d.get('encrypted'),
            'entries': d.get('entries')
        }
        if not result['generated_at']:
            result['generated_at'] = d.get('timestamp')

    out_json = ART / 'merged_scan_summary_latest.json'
    out_md = ART / 'merged_scan_summary_latest.md'
    out_json.write_text(json.dumps(result, indent=2), encoding='utf-8')

    # write human readable
    md_lines = [f"# Merged Latest Scan Summary\n\nGenerated: {result.get('generated_at') or 'unknown'}\n\n"]
    if result['latest_scan']:
        s = result['latest_scan']
        md_lines.append('## Latest Scan\n')
        md_lines.append(f"- Artifact: `{s['artifact']}`\n")
        md_lines.append(f"- Timestamp: `{s['timestamp']}`\n")
        md_lines.append(f"- Matches: {s['matches_count']}\n")
        md_lines.append(f"- Files: {', '.join(s['files']) or 'none'}\n")
        md_lines.append(f"- Signatures: {', '.join(s['signatures']) or 'none'}\n")

    if result['latest_quarantine']:
        q = result['latest_quarantine']
        md_lines.append('\n## Latest Quarantine\n')
        md_lines.append(f"- Artifact: `{q['artifact']}`\n")
        md_lines.append(f"- Timestamp: `{q['timestamp']}`\n")
        md_lines.append(f"- Matches: {q.get('matches')}\n")
        md_lines.append(f"- Encrypted: {q.get('encrypted')}\n")
        md_lines.append(f"- Entries: {len(q.get('entries') or [])}\n")

    out_md.write_text('\n'.join(md_lines), encoding='utf-8')
    print('Wrote', out_json, out_md)

if __name__ == '__main__':
    main()
