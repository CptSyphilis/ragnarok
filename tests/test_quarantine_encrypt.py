import sys
from pathlib import Path
import json
import os


def test_quarantine_encrypt_flow(tmp_path):
    scr_dir = Path('backend/scr').resolve()
    sys.path.insert(0, str(scr_dir))
    
    # Load real dev license from .env if available, otherwise mock licensing
    env_file = Path('backend/scr/.env')
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if '=' in line and not line.startswith('#'):
                key, val = line.split('=', 1)
                os.environ[key.strip()] = val.strip()
    
    import quarantine_encrypt
    import encrypter
    import decrypter
    
    # If no valid license, patch is_premium_enabled for test
    try:
        from backend.scr import licensing
        token = licensing.load_license_from_env()
        if not licensing.is_premium_enabled(token):
            # Mock for tests
            licensing.is_premium_enabled = lambda _: True
    except Exception:
        # Licensing not available or failed - decrypter should have fallback
        pass

    # prepare a test file containing a known signature
    test_file = tmp_path / 'bad.txt'
    content = b"This contains MALWARE_SIGNATURE_EXAMPLE and evil_payload"
    tmp_path.mkdir(parents=True, exist_ok=True)
    test_file.write_bytes(content)

    # Ensure any existing keystore won't block test (tests control their own keystore)
    try:
        if encrypter.KEYSTORE_PATH.exists():
            encrypter.KEYSTORE_PATH.unlink()
    except Exception:
        pass

    # run quarantine and encrypt
    password = 'testpassword'
    report = quarantine_encrypt.run_quarantine_encrypt(str(tmp_path), password, dry=False, logger=print)
    assert report.get('matches', 0) >= 1

    # find encrypted file and attempt decryption
    entries = report.get('entries', [])
    enc_paths = [e.get('encrypted') for e in entries if e.get('encrypted')]
    assert enc_paths, 'No encrypted backups found'

    # use decrypter to restore the first encrypted file
    enc_path = Path(enc_paths[0])
    
    # Patch decrypter's licensing check for test
    decrypter.is_premium_enabled = lambda _: True
    
    # decrypt into RESTORE_DIR with visible logging
    ok = decrypter.run_decryption(password, dry=False, logger=print, files_to_decrypt=[enc_path])
    assert ok
