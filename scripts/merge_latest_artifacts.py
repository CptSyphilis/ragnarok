"""Merge artifacts with selectable strategies.

Strategies:
  - latest: pick the single most recent scan and quarantine artifact (default)
  - prefer-version: pick the most recent artifact from a preferred Python version (e.g. 3.12)
  - per-version: pick the most recent artifact per-version and combine into a short summary

Usage examples:
  python scripts/merge_latest_artifacts.py --strategy latest
  python scripts/merge_latest_artifacts.py --strategy prefer-version --version 3.12
  python scripts/merge_latest_artifacts.py --strategy per-version --dedupe
"""
from pathlib import Path
import json
import re
import argparse
from collections import defaultdict

ART = Path(__file__).parent.parent / 'artifacts'
VERSION_DB = Path(__file__).parent / 'artifact_versions.json'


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
    files = sorted([f for m in matches if isinstance(m, dict) and (f := m.get('file')) is not None])
    sigs = [m.get('signature') for m in matches if isinstance(m, dict) and m.get('signature')]
    return dict(artifact=str(p), timestamp=d.get('timestamp'), matches_count=len(matches), files=files, signatures=sigs)


def pick_by_strategy(strategy, prefer_version=None):
    scan_files = sorted(ART.rglob('scan_*.json'))
    q_files = sorted(ART.rglob('quarantine_encrypt_*.json'))

    # load or initialize version DB (default path from VERSION_DB variable)
    try:
        version_db = json.loads(VERSION_DB.read_text(encoding='utf-8'))
    except Exception:
        version_db = {}

    def detect_version(p: Path):
        # first check known mappings by parent folder name
        group = p.parent.name
        if group in version_db:
            return version_db[group]
        # try to find a semantic version-like substring in path
        m = re.search(r"(\d+\.\d+)", str(p))
        if m:
            ver = m.group(1)
            # record mapping for this group to the discovered version (written later by caller)
            version_db[group] = ver
            return ver
        return 'unknown'

    if strategy == 'latest':
        latest_scan = find_latest(scan_files)
        latest_q = find_latest(q_files)
        return {'scans': [latest_scan] if latest_scan else [], 'quarantines': [latest_q] if latest_q else []}

    if strategy == 'prefer-version' and prefer_version:
        # prefer artifacts under directories that contain the version string
        s_candidates = [p for p in scan_files if prefer_version in str(p.parent)]
        q_candidates = [p for p in q_files if prefer_version in str(p.parent)]
        latest_scan = find_latest(s_candidates) if s_candidates else find_latest(scan_files)
        latest_q = find_latest(q_candidates) if q_candidates else find_latest(q_files)
        return {'scans': [latest_scan] if latest_scan else [], 'quarantines': [latest_q] if latest_q else []}

    if strategy == 'per-version':
        # group by detected version and pick latest per-version
        scans_by_version = defaultdict(list)
        for p in scan_files:
            ver = detect_version(p)
            scans_by_version[ver].append(p)
        q_by_version = defaultdict(list)
        for p in q_files:
            ver = detect_version(p)
            q_by_version[ver].append(p)

        scans = []
        for ver, plist in scans_by_version.items():
            latest = find_latest(sorted(plist))
            if latest:
                scans.append((ver, latest))

        quars = []
        for ver, plist in q_by_version.items():
            latest = find_latest(sorted(plist))
            if latest:
                quars.append((ver, latest))

        # return structure uses tuples (version, (path, data)) for clarity
        return {'scans': scans, 'quarantines': quars, 'version_db': version_db}

    # fallback
    latest_scan = find_latest(scan_files)
    latest_q = find_latest(q_files)
    return {'scans': [latest_scan] if latest_scan else [], 'quarantines': [latest_q] if latest_q else []}


def merge_selected(selected, dedupe=False, out_json=None, out_md=None):
    result = {'generated_at': '', 'scans': [], 'quarantine_summary': {}}
    sig_counts = defaultdict(int)
    files_set = set()

    scans = selected.get('scans', [])
    quarantines = selected.get('quarantines', [])

    for item in scans:
        if not item:
            continue
        # support multiple item formats:
        # - (p, d) tuple
        # - (version, (p, d)) tuple when using per-version strategy
        p = None
        d = None
        ver = None
        if isinstance(item, tuple) and len(item) == 2:
            first, second = item
            if isinstance(second, tuple) and len(second) == 2:
                ver = first
                p, d = second
            else:
                p, d = item
        else:
            # unexpected format; skip
            continue
        info = gather_scan_info(p, d)
        result['scans'].append(info)
        signatures = info.get('signatures', [])
        if not isinstance(signatures, list):
            signatures = []
        for s in signatures:
            sig_counts[s] += 1
        files = info.get('files', [])
        if isinstance(files, list):
            for f in files:
                files_set.add(f)
        if not result['generated_at']:
            result['generated_at'] = info.get('timestamp')

    q_summary = {'total_quarantine_artifacts': 0, 'total_quarantined_entries': 0, 'total_encrypted': 0, 'quarantines': []}
    for item in quarantines:
        if not item:
            continue
        # support (p,d) or (version, (p,d)) tuple
        p = None
        d = None
        if isinstance(item, tuple) and len(item) == 2:
            first, second = item
            if isinstance(second, tuple) and len(second) == 2:
                p, d = second
            else:
                p, d = item
        else:
            continue
        q_summary['total_quarantine_artifacts'] += 1
        q_summary['total_quarantined_entries'] += d.get('matches', 0) or 0
        q_summary['total_encrypted'] += d.get('encrypted', 0) or 0
        q_summary['quarantines'].append({'artifact': str(p), 'timestamp': d.get('timestamp'), 'matches': d.get('matches'), 'encrypted': d.get('encrypted')})
        if not result['generated_at']:
            result['generated_at'] = d.get('timestamp')

    result['quarantine_summary'] = q_summary
    result['unique_files'] = sorted(files_set)
    result['signatures'] = dict(sorted(sig_counts.items(), key=lambda x: -x[1]))

    # write outputs
    out_json = out_json or (ART / 'merged_scan_summary_latest.json')
    out_md = out_md or (ART / 'merged_scan_summary_latest.md')
    out_json.write_text(json.dumps(result, indent=2), encoding='utf-8')

    md_lines = [f"# Merged Scan Summary\n\nGenerated: {result.get('generated_at') or 'unknown'}\n\n"]
    md_lines.append(f"- Total selected scan artifacts: {len(result['scans'])}\n")
    md_lines.append(f"- Total quarantine artifacts: {q_summary['total_quarantine_artifacts']}\n")
    md_lines.append(f"- Unique matched files: {', '.join(result.get('unique_files') or []) or 'none'}\n\n")
    if result.get('signatures'):
        md_lines.append('## Signatures (count)\n')
        for sig, cnt in result['signatures'].items():
            md_lines.append(f"- `{sig}`: {cnt}\n")

    md_lines.append('\n## Selected Scans\n')
    for s in result['scans']:
        md_lines.append(f"- `{s['artifact']}` — {s['matches_count']} matches (timestamp `{s['timestamp']}`)\n")

    md_lines.append('\n## Selected Quarantines\n')
    for q in q_summary['quarantines']:
        md_lines.append(f"- `{q['artifact']}` — matches: {q.get('matches')} encrypted: {q.get('encrypted')}\n")

    out_md.write_text('\n'.join(md_lines), encoding='utf-8')
    return out_json, out_md


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument('--strategy', choices=['latest', 'prefer-version', 'per-version'], default='latest')
    p.add_argument('--version', help='Preferred version string to match in artifact paths (e.g. 3.12)')
    p.add_argument('--dedupe', action='store_true', help='Deduplicate signatures/files across selected runs')
    p.add_argument('--out-prefix', help='Output filename prefix under artifacts/', default='merged_scan_summary_latest')
    p.add_argument('--db-path', help='Path to artifact_versions.json (local DB). If not provided, uses scripts/artifact_versions.json or Windows Documents path.', default=None)
    p.add_argument('--db-remote-url', help='Optional remote JSON URL to fetch version mappings from.', default=None)
    p.add_argument('--db-update-policy', choices=['auto', 'suggest', 'disabled'], default='auto', help="Policy for updating the local DB: 'auto' writes new mappings, 'suggest' prints suggestions, 'disabled' never writes.")
    return p.parse_args()


def main():
    args = parse_args()
    # determine DB path
    db_path = None
    if args.db_path:
        db_path = Path(args.db_path)
    else:
        # prefer a Windows Documents location if it exists
        try:
            docs = Path('C:/Users/andre/Documents')
            if docs.exists():
                db_path = docs / 'artifact_versions.json'
        except Exception:
            db_path = None
    if not db_path:
        db_path = Path(__file__).parent / 'artifact_versions.json'

    # if remote provided, try to fetch it
    if args.db_remote_url:
        try:
            from urllib.request import urlopen
            with urlopen(args.db_remote_url) as r:
                txt = r.read().decode('utf-8')
                remote_db = json.loads(txt)
        except Exception as e:
            print('Failed to fetch remote DB:', e)
            remote_db = {}
    else:
        remote_db = {}

    # ensure local DB exists (read or initialize)
    local_db = {}
    try:
        if db_path.exists():
            local_db = json.loads(db_path.read_text(encoding='utf-8'))
    except Exception:
        local_db = {}

    # merge remote into local (but don't write until policy decision)
    merged_db = dict(local_db)
    for k, v in (remote_db or {}).items():
        merged_db.setdefault(k, v)

    # pass chosen DB into pick_by_strategy by temporarily overriding VERSION_DB variable
    global VERSION_DB
    old_version_db = VERSION_DB
    VERSION_DB = db_path

    selected = pick_by_strategy(args.strategy, prefer_version=args.version)

    # after discovery, detect any new mappings in-memory (pick_by_strategy fills version_db in returned structure for per-version)
    found_version_db = None
    if isinstance(selected, dict) and 'version_db' in selected:
        found_version_db = selected.pop('version_db')

    # apply update policy: auto writes merged mapping, suggest prints suggestions, disabled does nothing
    if found_version_db:
        new_mappings = {k: v for k, v in found_version_db.items() if k not in local_db}
        if new_mappings:
            if args.db_update_policy == 'auto':
                try:
                    final = dict(local_db)
                    final.update(new_mappings)
                    db_path.parent.mkdir(parents=True, exist_ok=True)
                    db_path.write_text(json.dumps(final, indent=2), encoding='utf-8')
                    print('Wrote updated DB to', db_path)
                except Exception as e:
                    print('Failed to write DB:', e)
            elif args.db_update_policy == 'suggest':
                print('New version mappings discovered (not written). Run with --db-update-policy auto to persist:')
                for k, v in new_mappings.items():
                    print('  ', k, '->', v)
            else:
                print('New mappings discovered but DB update is disabled')

    # restore VERSION_DB
    VERSION_DB = old_version_db

    out_json, out_md = merge_selected(selected, dedupe=args.dedupe,
                                      out_json=ART / (args.out_prefix + '.json'),
                                      out_md=ART / (args.out_prefix + '.md'))
    print('Wrote', out_json, out_md)


if __name__ == '__main__':
    main()
