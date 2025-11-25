import sys
import json
from pathlib import Path


def test_scan_writes_report(tmp_path):
    # Import from backend.scr package
    from backend.scr import core
    scr_dir = Path('backend/scr').resolve()

    # Load signatures and run a scan against the provided test_input
    sigs = core.load_signatures(scr_dir / 'signatures.json')
    assert isinstance(sigs, list), 'signatures should be a list'

    matches = core.scan_path(str(scr_dir / 'test_input'), sigs, max_size=core.SCAN_MAX_SIZE)
    assert isinstance(matches, list)

    # Write report to temporary logs dir and validate contents
    out_dir = tmp_path / 'logs'
    out = core.write_report(matches, out_dir=out_dir)
    assert out.exists()
    data = json.loads(out.read_text(encoding='utf-8'))
    assert 'timestamp' in data and 'matches' in data
    assert isinstance(data['matches'], list)
