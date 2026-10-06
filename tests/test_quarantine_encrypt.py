import sys
from pathlib import Path


def test_quarantine_encrypt_flow(tmp_path, monkeypatch):
    scr_dir = Path('backend/scr').resolve()
    sys.path.insert(0, str(scr_dir))

    import quarantine_encrypt
    import encrypter
    import encrypter_config
    import decrypter

    keystore = tmp_path / 'secure' / 'keystore.json'
    monkeypatch.setattr(encrypter_config, 'KEYSTORE_PATH', keystore)
    monkeypatch.setattr(encrypter, 'KEYSTORE_PATH', keystore)
    monkeypatch.setattr(quarantine_encrypt, 'BACKUPS_DIR', tmp_path / 'backups')
    monkeypatch.setattr(quarantine_encrypt, 'LOGS_DIR', tmp_path / 'logs')
    monkeypatch.setattr(quarantine_encrypt, 'QUARANTINE_DIR', tmp_path / 'quarantine')
    monkeypatch.setattr(decrypter, 'RESTORE_DIR', tmp_path / 'restored')

    scan_dir = tmp_path / 'scan_input'
    scan_dir.mkdir()
    (scan_dir / 'bad.txt').write_bytes(b"This contains MALWARE_SIGNATURE_EXAMPLE and evil_payload")

    password = 'testpassword'
    report = quarantine_encrypt.run_quarantine_encrypt(str(scan_dir), password, dry=False, logger=print)
    assert report.get('matches', 0) >= 1
    assert keystore.exists()

    entries = report.get('entries', [])
    enc_paths = [e.get('encrypted') for e in entries if e.get('encrypted')]
    assert enc_paths, 'No encrypted backups found'

    enc_path = Path(enc_paths[0])
    assert tmp_path in enc_path.parents

    ok = decrypter.run_decryption(password, dry=False, logger=print, files_to_decrypt=[enc_path])
    assert ok
    assert (tmp_path / 'restored' / 'bad.txt').read_bytes().startswith(b"This contains")
