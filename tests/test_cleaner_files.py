import os
import socket
import time
from pathlib import Path

from backend.scr import cleaner_files
from backend.scr.cleaner_rules import Category


def cat(*roots, **kw):
    return Category(id='t', name='T', group='Caches', kind='files', default=True, roots=[Path(r) for r in roots], **kw)


def write(path, data=b'x' * 10):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_clean_removes_files_and_keeps_root(tmp_path):
    root = tmp_path / 'cache'
    write(root / 'a.bin')
    write(root / 'sub/deep/b.bin', b'y' * 5)
    result = cleaner_files.clean(cat(root))
    assert result == {'freed': 15, 'removed': 2, 'skipped': 0, 'stopped': False}
    assert root.is_dir() and list(root.iterdir()) == []


def test_symlink_out_of_root_is_unlinked_not_followed(tmp_path):
    root = tmp_path / 'cache'
    root.mkdir()
    keep = write(tmp_path / 'Documents/keep.txt')
    (root / 'link').symlink_to(keep.parent)
    (root / 'filelink').symlink_to(keep)
    cleaner_files.clean(cat(root))
    assert keep.exists()
    assert not os.path.lexists(root / 'link') and not os.path.lexists(root / 'filelink')


def test_other_device_is_skipped(tmp_path, monkeypatch):
    root = tmp_path / 'cache'
    other = write(root / 'mounted/file.bin').parent
    write(root / 'here.bin')
    real = cleaner_files._device_of
    monkeypatch.setattr(cleaner_files, '_device_of', lambda p: 999 if Path(p) == other else real(p))
    cleaner_files.clean(cat(root))
    assert (other / 'file.bin').exists() and not (root / 'here.bin').exists()


def test_age_filter_keeps_recent_files(tmp_path):
    root = tmp_path / 'tmp'
    old = write(root / 'old.bin')
    new = write(root / 'new.bin')
    past = time.time() - 3 * 86400
    os.utime(old, (past, past))
    cleaner_files.clean(cat(root, min_age_days=1))
    assert not old.exists() and new.exists()


def test_owner_only_skips_other_users(tmp_path, monkeypatch):
    root = tmp_path / 'tmp'
    f = write(root / 'a.bin')
    monkeypatch.setattr(cleaner_files.os, 'getuid', lambda: 99999)
    cleaner_files.clean(cat(root, owner_only=True))
    assert f.exists()


def test_sockets_are_left_alone(tmp_path):
    root = tmp_path / 'tmp'
    root.mkdir()
    sock = socket.socket(socket.AF_UNIX)
    try:
        sock.bind(str(root / 's.sock'))
        cleaner_files.clean(cat(root))
        assert os.path.lexists(root / 's.sock')
    finally:
        sock.close()


def test_exclude_keeps_named_entries(tmp_path):
    root = tmp_path / '.cache'
    kept = write(root / 'mozilla/x.bin')
    gone = write(root / 'other/y.bin')
    cleaner_files.clean(cat(root, exclude=['mozilla']))
    assert kept.exists() and not gone.exists()


def test_file_root_is_removed(tmp_path):
    cookies = write(tmp_path / 'Default/Cookies')
    bookmarks = write(tmp_path / 'Default/Bookmarks')
    result = cleaner_files.clean(cat(cookies))
    assert not cookies.exists() and bookmarks.exists() and result['removed'] == 1


def test_include_patterns_match_file_names(tmp_path):
    root = tmp_path / 'log'
    gz = write(root / 'syslog.2.gz')
    live = write(root / 'syslog')
    cleaner_files.clean(cat(root, include=['*.gz', '*.[0-9]']))
    assert not gz.exists() and live.exists()


def test_measure_matches_clean_and_touches_nothing(tmp_path):
    root = tmp_path / 'cache'
    write(root / 'a.bin', b'1' * 7)
    write(root / 'b/c.bin', b'2' * 3)
    assert cleaner_files.measure(cat(root)) == (10, 2)
    assert (root / 'a.bin').exists() and (root / 'b/c.bin').exists()
    assert cleaner_files.clean(cat(root))['freed'] == 10


def test_stop_finishes_current_file(tmp_path):
    root = tmp_path / 'cache'
    for i in range(5):
        write(root / f'{i}.bin')
    calls = []

    def should_stop():
        calls.append(1)
        return len(calls) > 1
    result = cleaner_files.clean(cat(root), should_stop=should_stop)
    assert result['removed'] == 1 and result['stopped'] is True
    assert len(list(root.iterdir())) == 4


def test_unreadable_folder_is_skipped_and_clean_continues(tmp_path):
    root = tmp_path / 'cache'
    locked = write(root / 'locked/x.bin').parent
    gone = write(root / 'free.bin')
    os.chmod(locked, 0)
    try:
        result = cleaner_files.clean(cat(root))
    finally:
        os.chmod(locked, 0o700)
    assert not gone.exists() and (locked / 'x.bin').exists()
    assert result['skipped'] >= 1


def test_non_utf8_name_is_removed(tmp_path):
    root = tmp_path / 'cache'
    root.mkdir()
    name = os.path.join(os.fsencode(root), b'bad\xffname')
    with open(name, 'wb') as fh:
        fh.write(b'abc')
    result = cleaner_files.clean(cat(root))
    assert result['removed'] == 1 and os.listdir(os.fsencode(root)) == []


def test_progress_is_throttled(tmp_path, monkeypatch):
    root = tmp_path / 'cache'
    root.mkdir()
    for i in range(2000):
        (root / f'{i}.bin').write_bytes(b'z')
    ticks = iter(range(10**6))
    monkeypatch.setattr(cleaner_files.time, 'monotonic', lambda: next(ticks) * 0.001)
    calls = []
    result = cleaner_files.clean(cat(root), on_progress=calls.append)
    assert len(calls) < 50 and calls[-1] == result['freed'] == 2000


def test_exclude_patterns_match_top_level_names(tmp_path):
    root = tmp_path / 'tmp'
    keep = write(root / 'claude-1000/scratch.txt')
    gone = write(root / 'other.txt')
    nested = write(root / 'deep/claude-1000/x.txt')
    cleaner_files.clean(cat(root, exclude=['claude-*']))
    assert keep.exists()
    assert not gone.exists() and not nested.exists()
