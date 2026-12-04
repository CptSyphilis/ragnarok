import os
import sqlite3

import pytest

from backend.scr import browser_history, cleaner_files, cleaner_rules, trash


def make_trash(base):
    (base / 'files').mkdir(parents=True)
    (base / 'info').mkdir()
    (base / 'files/old.txt').write_text('x')
    (base / 'info/old.txt.trashinfo').write_text('[Trash Info]')
    return base


def test_trash_dirs_finds_home_and_drive_trash(tmp_path):
    home = tmp_path / 'home'
    make_trash(home / '.local/share/Trash')
    drive = tmp_path / 'drive'
    make_trash(drive / f'.Trash-{os.getuid()}')
    (tmp_path / 'empty_drive').mkdir()
    found = trash.trash_dirs(home, [drive, tmp_path / 'empty_drive'])
    assert found == [home / '.local/share/Trash', drive / f'.Trash-{os.getuid()}']


def test_trash_category_empties_files_and_info_keeps_folders(tmp_path):
    home = tmp_path / 'home'
    t = make_trash(home / '.local/share/Trash')
    (t / 'files/folder').mkdir()
    (t / 'files/folder/inner.txt').write_text('y')
    cats = {c.id: c for c in cleaner_rules.discover(cleaner_rules.load_rules(), home=home, mounts=[])}
    result = cleaner_files.clean(cats['trash'])
    assert result['removed'] == 3
    assert (t / 'files').is_dir() and (t / 'info').is_dir()
    assert list((t / 'files').iterdir()) == [] and list((t / 'info').iterdir()) == []


def make_places(path):
    db = sqlite3.connect(path)
    db.executescript('''
        CREATE TABLE moz_origins (id INTEGER PRIMARY KEY, host TEXT);
        CREATE TABLE moz_places (id INTEGER PRIMARY KEY, url TEXT, foreign_count INTEGER DEFAULT 0,
                                 visit_count INTEGER DEFAULT 0, last_visit_date INTEGER, origin_id INTEGER);
        CREATE TABLE moz_historyvisits (id INTEGER PRIMARY KEY, place_id INTEGER);
        CREATE TABLE moz_bookmarks (id INTEGER PRIMARY KEY, fk INTEGER);
        CREATE TABLE moz_inputhistory (place_id INTEGER, input TEXT);
        INSERT INTO moz_origins VALUES (1, 'kept.example'), (2, 'gone.example');
        INSERT INTO moz_places VALUES (1, 'https://kept.example/', 1, 5, 123, 1),
                                      (2, 'https://gone.example/', 0, 3, 456, 2);
        INSERT INTO moz_historyvisits VALUES (1, 1), (2, 2), (3, 2);
        INSERT INTO moz_bookmarks VALUES (1, 1);
        INSERT INTO moz_inputhistory VALUES (2, 'gone');
    ''')
    db.commit()
    db.close()


def test_firefox_history_keeps_bookmarks(tmp_path):
    places = tmp_path / 'places.sqlite'
    make_places(places)
    assert browser_history.clear_firefox_history(places) >= 1
    db = sqlite3.connect(places)
    try:
        assert db.execute('SELECT id, visit_count, last_visit_date FROM moz_places').fetchall() == [(1, 0, None)]
        assert db.execute('SELECT COUNT(*) FROM moz_historyvisits').fetchone() == (0,)
        assert db.execute('SELECT COUNT(*) FROM moz_inputhistory').fetchone() == (0,)
        assert db.execute('SELECT id FROM moz_origins').fetchall() == [(1,)]
        assert db.execute('SELECT fk FROM moz_bookmarks').fetchall() == [(1,)]
    finally:
        db.close()


def test_non_firefox_file_raises(tmp_path):
    other = tmp_path / 'places.sqlite'
    sqlite3.connect(other).close()
    with pytest.raises(ValueError, match='Not a Firefox history file'):
        browser_history.clear_firefox_history(other)
