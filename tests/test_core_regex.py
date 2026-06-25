import sys
from pathlib import Path


def test_regex_signature_detection(tmp_path):
    from backend.scr import core
    scr_dir = Path('backend/scr').resolve()

    test_file = tmp_path / 'dummy_malicious.txt'
    content = """
    MALWARE_SIGNATURE_EXAMPLE

    void some_function() {
        suspicious_function_call();
    }

    evil_payload
    """
    test_file.write_text(content, encoding='utf-8')

    sigs = core.load_signatures(scr_dir / 'signatures.json')
    assert isinstance(sigs, list) and len(sigs) > 0

    matches = core.scan_path(str(tmp_path), sigs, max_size=core.SCAN_MAX_SIZE)
    assert isinstance(matches, list)
    found = [m for m in matches if 'dummy_malicious.txt' in Path(m.get('file', '')).name]
    assert len(found) >= 3, f"expected >=3 matches in dummy_malicious.txt, got {len(found)}"
