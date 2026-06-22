import sys
import json
from pathlib import Path


def test_scan_writes_report(tmp_path):
    # Import from backend.scr package
    from backend.scr import core
    scr_dir = Path('backend/scr').resolve()

    # Load signatures and run a scan against a dummy fixture generated on the fly
    # (kept out of the repo entirely rather than committing malware-like sample text)
    sigs = core.load_signatures(scr_dir / 'signatures.json')
    assert isinstance(sigs, list), 'signatures should be a list'

    scan_dir = tmp_path / 'scan_input'
    scan_dir.mkdir()
    (scan_dir / 'dummy_malicious.txt').write_text(
        'MALWARE_SIGNATURE_EXAMPLE suspicious_function_call() evil_payload',
        encoding='utf-8',
    )

    matches = core.scan_path(str(scan_dir), sigs, max_size=core.SCAN_MAX_SIZE)
    assert isinstance(matches, list)
    assert len(matches) >= 1

    # Write report to temporary logs dir and validate contents
    out_dir = tmp_path / 'logs'
    out = core.write_report(matches, out_dir=out_dir)
    assert out.exists()
    data = json.loads(out.read_text(encoding='utf-8'))
    assert 'timestamp' in data and 'matches' in data
    assert isinstance(data['matches'], list)
