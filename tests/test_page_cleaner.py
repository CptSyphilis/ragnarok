from backend.scr import page_cleaner


def item(cid, group='Caches', size=1000, default=True, blocked=None, warning='', needs_root=False, name=None):
    return {'id': cid, 'name': name or cid.title(), 'group': group, 'size': size, 'default': default,
            'blocked': blocked, 'warning': warning, 'needs_root': needs_root}


def test_human_size():
    assert page_cleaner.human_size(0) == '-'
    assert page_cleaner.human_size(512) == '512 B'
    assert page_cleaner.human_size(84_000_000) == '80.1 MB'
    assert page_cleaner.human_size(1_200_000_000) == '1.1 GB'


def test_initial_selection_uses_saved_choice_and_never_blocked():
    items = [item('a'), item('b', default=False), item('c', blocked='Close C to clean this')]
    assert page_cleaner.initial_selection(items, None) == {'a'}
    assert page_cleaner.initial_selection(items, {'a': False, 'b': True, 'c': True, 'gone': True}) == {'b'}
    items.append(item('new_app'))
    assert page_cleaner.initial_selection(items, {'a': False}) == {'new_app'}


def test_confirm_text_lists_sizes_warnings_and_password():
    items = [item('thumbs', size=2048, name='Thumbnails'),
             item('cookies', group='Privacy', size=0, warning='Signs you out of websites', name='Brave cookies'),
             item('apt', group='System', size=1024 * 1024, needs_root=True, name='Package cache (apt)'),
             item('skip', size=5, name='Not chosen')]
    text = page_cleaner.confirm_text(items, {'thumbs', 'cookies', 'apt'})
    assert 'Thumbnails' in text and '2.0 KB' in text and 'Package cache (apt)' in text
    assert 'Not chosen' not in text
    assert 'Brave cookies: Signs you out of websites' in text
    assert 'You will be asked for your admin password.' in text
    assert 'Total: 1.0 MB' in text
    assert 'admin password' not in page_cleaner.confirm_text(items, {'thumbs'})


def test_job_log_describes_cleaner_events():
    from backend.scr.gui_joblist import describe
    assert describe({'event': 'item', 'id': 'thumbs', 'name': 'Thumbnails', 'size': 2048, 'group': 'Caches'}) == \
        'Thumbnails: 2.0 KB'
    assert describe({'event': 'item', 'id': 'thumbs', 'name': 'Thumbnails', 'status': 'cleaned', 'freed': 2048}) == \
        'Thumbnails: cleaned, freed 2.0 KB'
    assert describe({'event': 'item', 'id': 'nope', 'status': 'missing', 'freed': 0}) == 'nope: missing'
