import sys
from pathlib import Path


def test_regex_signature_detection(tmp_path):
    # Ensure backend/scr is importable
    scr_dir = Path('backend/scr').resolve()
    sys.path.insert(0, str(scr_dir))
    import core

    # Load signatures (compiled regexes) and run a scan against the provided test_input
    sigs = core.load_signatures(scr_dir / 'signatures.json')
    assert isinstance(sigs, list) and len(sigs) > 0

    matches = core.scan_path(str(scr_dir / 'test_input'), sigs, max_size=core.SCAN_MAX_SIZE)
    # We created a dummy test file containing each signature; expect >=3 matches
    assert isinstance(matches, list)
    found = [m for m in matches if 'dummy_malicious.txt' in m.get('file', '')]
    assert len(found) >= 3, f"expected >=3 matches in dummy_malicious.txt, got {len(found)}"
