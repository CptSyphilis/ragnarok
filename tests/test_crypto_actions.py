from backend.scr import encrypter, pathmanager
from tests.helpers import first, parse, run_core


def test_encrypt_then_decrypt_through_core(tmp_path):
    src = tmp_path / 'docs'
    src.mkdir()
    (src / 'note.txt').write_text('secret note')
    ks = tmp_path / 'keystore.json'
    enc = run_core('encrypt', '--path', str(src), '--keystore', str(ks), '--json', stdin='pw123\n')
    assert enc.returncode == 0, enc.stdout + enc.stderr
    assert first(parse(enc), 'done') == {'event': 'done', 'ok': True, 'stopped': False}
    assert (src / 'note.txt').read_text() == 'secret note'
    dec = run_core('decrypt', '--keystore', str(ks), '--json', stdin='pw123\n')
    assert dec.returncode == 0, dec.stdout + dec.stderr
    assert first(parse(dec), 'done')['ok'] is True
    restored = list(pathmanager.RESTORE_DIR.rglob('note.txt'))
    assert restored and restored[0].read_text() == 'secret note'
    assert 'pw123' not in enc.stdout + enc.stderr + dec.stdout + dec.stderr


def test_wrong_password_fails_without_output_of_it(tmp_path):
    src = tmp_path / 'docs'
    src.mkdir()
    (src / 'a.txt').write_text('x')
    ks = tmp_path / 'keystore.json'
    run_core('encrypt', '--path', str(src), '--keystore', str(ks), '--json', stdin='right\n')
    dec = run_core('decrypt', '--keystore', str(ks), '--json', stdin='wrong-pass\n')
    assert dec.returncode == 1
    assert first(parse(dec), 'done')['ok'] is False
    assert 'wrong-pass' not in dec.stdout + dec.stderr


def test_encrypt_without_password_fails(tmp_path):
    proc = run_core('encrypt', '--path', str(tmp_path), '--keystore', str(tmp_path / 'k.json'), '--json', stdin='')
    assert proc.returncode == 1
    assert first(parse(proc), 'error')['text'] == 'No password given'
    assert not (tmp_path / 'k.json').exists()


def test_scan_does_not_load_cryptography():
    import subprocess
    import sys
    code = ('import sys; sys.argv=["core.py","scan","--demo","--json"]; '
            'sys.path.insert(0, "backend/scr"); import core; '
            'core.build_parser(); print("cryptography" in sys.modules)')
    out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == 'False'


def test_encrypt_stops_between_files(tmp_path, monkeypatch):
    src = tmp_path / 'd'
    src.mkdir()
    for i in range(3):
        (src / f'{i}.txt').write_text('x')
    done = []
    monkeypatch.setattr(encrypter, 'get_or_create_master_key', lambda pw, logger=None: b'k' * 44)
    monkeypatch.setattr(encrypter, 'encrypt_file', lambda f, *a, **k: done.append(f) or f)
    encrypter.encrypt_path(str(src), 'pw', logger=lambda *a: None, cancel_flag=lambda: len(done) >= 1)
    assert len(done) == 1
