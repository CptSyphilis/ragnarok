def test_save_keeps_consent_and_unknown_keys():
    from backend.scr import gui_settings
    merged = gui_settings.merge_settings(existing={'consent_accepted': True, 'x': 1, 'safe_delete': False},
                                         form={'safe_delete': True})
    assert merged == {'consent_accepted': True, 'x': 1, 'safe_delete': True}


def test_merge_does_not_change_its_inputs():
    from backend.scr import gui_settings
    existing = {'a': 1}
    form = {'b': 2}
    gui_settings.merge_settings(existing=existing, form=form)
    assert existing == {'a': 1} and form == {'b': 2}


def test_gui_modules_import_without_a_display():
    from backend.scr import gui_theme, gui_dialogs, gui_settings
    assert gui_theme.BG_DARK.startswith('#')
