import sqlite3
from pathlib import Path
from urllib.request import pathname2url

NOT_FIREFOX = 'Not a Firefox history file'
ORPHAN_TABLES = ('moz_places_metadata', 'moz_annos')


def clear_firefox_history(places):
    path = Path(places)
    if not path.is_file():
        raise ValueError(NOT_FIREFOX)
    try:
        db = sqlite3.connect(f'file:{pathname2url(str(path))}?mode=rw', uri=True, timeout=5, isolation_level=None)
    except sqlite3.Error:
        raise ValueError(NOT_FIREFOX)
    try:
        try:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        except sqlite3.DatabaseError:
            raise ValueError(NOT_FIREFOX)
        if not {'moz_places', 'moz_historyvisits', 'moz_bookmarks'} <= tables:
            raise ValueError(NOT_FIREFOX)
        cols = {r[1] for r in db.execute('PRAGMA table_info(moz_places)')}
        db.execute('BEGIN IMMEDIATE')
        try:
            removed = db.execute('DELETE FROM moz_historyvisits').rowcount
            if 'moz_inputhistory' in tables:
                db.execute('DELETE FROM moz_inputhistory')
            if 'foreign_count' in cols:
                removed += db.execute('DELETE FROM moz_places WHERE foreign_count = 0').rowcount
            else:
                removed += db.execute('DELETE FROM moz_places WHERE id NOT IN '
                                      '(SELECT fk FROM moz_bookmarks WHERE fk IS NOT NULL)').rowcount
            for table in ORPHAN_TABLES:
                if table in tables:
                    db.execute(f'DELETE FROM {table} WHERE place_id NOT IN (SELECT id FROM moz_places)')
            if 'moz_origins' in tables and 'origin_id' in cols:
                db.execute('DELETE FROM moz_origins WHERE id NOT IN '
                           '(SELECT origin_id FROM moz_places WHERE origin_id IS NOT NULL)')
            resets = [c for c in ('visit_count', 'last_visit_date') if c in cols]
            if resets:
                db.execute('UPDATE moz_places SET ' + ', '.join(
                    f'{c} = 0' if c == 'visit_count' else f'{c} = NULL' for c in resets))
            db.execute('COMMIT')
        except sqlite3.Error:
            db.execute('ROLLBACK')
            raise
        db.execute('VACUUM')
        return removed
    finally:
        db.close()
