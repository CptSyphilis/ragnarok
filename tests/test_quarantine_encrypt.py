import sys
from pathlib import Path


def test_quarantine_encrypt_flow(tmp_path):
    scr_dir = Path('backend/scr').resolve()
    sys.path.insert(0, str(scr_dir))

    import quarantine_encrypt
    import encrypter
    import decrypter

    test_file = tmp_path / 'bad.txt'
    content = b"This contains MALWARE_SIGNATURE_EXAMPLE and evil_payload"
    tmp_path.mkdir(parents=True, exist_ok=True)
    test_file.write_bytes(content)

    try:
        if encrypter.KEYSTORE_PATH.exists():
            encrypter.KEYSTORE_PATH.unlink()
    except Exception:
        pass

    password = 'testpassword'
    report = quarantine_encrypt.run_quarantine_encrypt(str(tmp_path), password, dry=False, logger=print)
    assert report.get('matches', 0) >= 1

    entries = report.get('entries', [])
    enc_paths = [e.get('encrypted') for e in entries if e.get('encrypted')]
    assert enc_paths, 'No encrypted backups found'

    enc_path = Path(enc_paths[0])

    ok = decrypter.run_decryption(password, dry=False, logger=print, files_to_decrypt=[enc_path])
    assert ok
