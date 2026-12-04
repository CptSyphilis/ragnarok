import json
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    import tkinter as tk
    from tkinter import ttk
except Exception:
    tk = None
    ttk = None

try:
    from . import gui_theme
    from .pathmanager import SETTINGS_FILE
    from .clamav_scan import clamscan_available
except ImportError:
    import gui_theme
    from pathmanager import SETTINGS_FILE
    from clamav_scan import clamscan_available


def merge_settings(existing: dict, form: dict) -> dict:
    merged = dict(existing)
    merged.update(form)
    return merged


class SettingsWindow:
    def __init__(self, root, dialogs, settings, on_saved):
        self.root = root
        self.dialogs = dialogs
        self.settings = dict(settings)
        self.on_saved = on_saved
        gui_theme.apply_to(self)

    def show(self):
        win = tk.Toplevel(self.root)
        win.title('Settings')
        win.geometry('700x600')
        win.configure(bg=self.bg_dark)
        win.transient(self.root)

        header = tk.Frame(win, bg=self.bg_panel, height=60)
        header.pack(fill='x')
        header.pack_propagate(False)

        tk.Label(header, text='Settings', 
                 font=('Fira Sans', 16, 'bold'),
                 bg=self.bg_panel, fg=self.text_primary).pack(side='left', padx=20, pady=15)

        eula_btn = tk.Button(header, text='Show EULA',
                             command=self.dialogs.show_eula,
                             bg=self.bg_panel, fg=self.accent_blue,
                             relief='flat', bd=0, padx=10, pady=8,
                             font=('Fira Sans', 9, 'underline'),
                             cursor='hand2', activebackground=self.bg_panel)
        eula_btn.pack(side='right', padx=12)

        tk.Frame(win, bg=self.border_color, height=1).pack(fill='x')

        content = tk.Frame(win, bg=self.bg_dark)
        content.pack(fill='both', expand=True, padx=20, pady=20)

        try:
            settings_data = json.loads(SETTINGS_FILE.read_text(encoding='utf-8'))
        except Exception:
            settings_data = {}

        fields = {}

        tk.Label(content, text='Max Scan Size (bytes)', 
                font=('Fira Sans', 10, 'bold'),
                bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))

        fields['scan_max_size'] = tk.Entry(content, 
                                          font=('Fira Mono', 10),
                                          bg=self.bg_panel, fg=self.text_primary,
                                          relief='flat', bd=0)
        fields['scan_max_size'].pack(fill='x', pady=(0, 15), ipady=8, ipadx=10)
        fields['scan_max_size'].insert(0, str(settings_data.get('scan_max_size', 5242880)))

        tk.Label(content, text='Loader Speed (ms per frame)', 
                font=('Fira Sans', 10, 'bold'),
                bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))
        fields['loader_speed_ms'] = tk.Entry(content,
                                            font=('Fira Mono', 10),
                                            bg=self.bg_panel, fg=self.text_primary,
                                            relief='flat', bd=0)
        fields['loader_speed_ms'].pack(fill='x', pady=(0, 15), ipady=8, ipadx=10)
        fields['loader_speed_ms'].insert(0, str(settings_data.get('loader_speed_ms', self.settings.get('loader_speed_ms', 16))))

        tk.Label(content, text='Ask Permissions', 
                font=('Fira Sans', 10, 'bold'),
                bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))

        fields['ask_permissions'] = tk.BooleanVar(value=settings_data.get('ask_permissions', True))
        chk = tk.Checkbutton(content, text='Prompt before quarantine/delete operations',
                           variable=fields['ask_permissions'],
                           bg=self.bg_dark, fg=self.text_secondary,
                           selectcolor=self.bg_panel,
                           activebackground=self.bg_dark,
                           font=('Fira Sans', 9))
        chk.pack(anchor='w', pady=(0, 15))

        tk.Label(content, text='Safe Delete', 
                font=('Fira Sans', 10, 'bold'),
                bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))

        fields['safe_delete'] = tk.BooleanVar(value=settings_data.get('safe_delete', False))
        chk2 = tk.Checkbutton(content, text='Require --force-delete flag for destructive operations',
                            variable=fields['safe_delete'],
                            bg=self.bg_dark, fg=self.text_secondary,
                            selectcolor=self.bg_panel,
                            activebackground=self.bg_dark,
                            font=('Fira Sans', 9))
        chk2.pack(anchor='w', pady=(0, 15))

        tk.Label(content, text='Privacy & Safety', 
                font=('Fira Sans', 10, 'bold'),
                bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))
        fields['anonymize_reports'] = tk.BooleanVar(value=settings_data.get('anonymize_reports', True))
        tk.Checkbutton(content, text='Anonymize file paths in reports',
                       variable=fields['anonymize_reports'],
                       bg=self.bg_dark, fg=self.text_secondary,
                       selectcolor=self.bg_panel,
                       activebackground=self.bg_dark,
                       font=('Fira Sans', 9)).pack(anchor='w')
        fields['follow_symlinks'] = tk.BooleanVar(value=settings_data.get('follow_symlinks', False))
        tk.Checkbutton(content, text='Follow symlinks during scans (may loop)',
                       variable=fields['follow_symlinks'],
                       bg=self.bg_dark, fg=self.text_secondary,
                       selectcolor=self.bg_panel,
                       activebackground=self.bg_dark,
                       font=('Fira Sans', 9)).pack(anchor='w')
        fields['use_clamav'] = tk.BooleanVar(value=settings_data.get('use_clamav', True))
        have_clamav = clamscan_available()
        tk.Checkbutton(content, text='Also scan with ClamAV' if have_clamav else 'Also scan with ClamAV (not installed)',
                       variable=fields['use_clamav'],
                       state='normal' if have_clamav else 'disabled',
                       bg=self.bg_dark, fg=self.text_secondary,
                       selectcolor=self.bg_panel,
                       activebackground=self.bg_dark,
                       font=('Fira Sans', 9)).pack(anchor='w', pady=(0, 15))

        tk.Label(content, text='Advanced Mode', 
                font=('Fira Sans', 10, 'bold'),
                bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))
        fields['advanced_mode'] = tk.BooleanVar(value=settings_data.get('advanced_mode', False))
        adv_chk = tk.Checkbutton(content, text='Enable advanced options (dangerous if misused)',
                                 variable=fields['advanced_mode'],
                                 bg=self.bg_dark, fg=self.text_secondary,
                                 selectcolor=self.bg_panel,
                                 activebackground=self.bg_dark,
                                 font=('Fira Sans', 9))
        adv_chk.pack(anchor='w')

        adv_frame = tk.Frame(content, bg=self.bg_dark)
        adv_frame.pack(fill='x', pady=(0, 15))
        fields['allow_root_scan'] = tk.BooleanVar(value=settings_data.get('allow_root_scan', False))
        fields['allow_system_scan'] = tk.BooleanVar(value=settings_data.get('allow_system_scan', False))
        chk_root = tk.Checkbutton(adv_frame, text='Allow scanning drive root / /',
                                  variable=fields['allow_root_scan'],
                                  bg=self.bg_dark, fg=self.text_secondary,
                                  selectcolor=self.bg_panel,
                                  activebackground=self.bg_dark,
                                  font=('Fira Sans', 9))
        chk_root.pack(anchor='w')
        chk_sys = tk.Checkbutton(adv_frame, text='Allow scanning system directories',
                                 variable=fields['allow_system_scan'],
                                 bg=self.bg_dark, fg=self.text_secondary,
                                 selectcolor=self.bg_panel,
                                 activebackground=self.bg_dark,
                                 font=('Fira Sans', 9))
        chk_sys.pack(anchor='w')

        def _update_adv_state(*_):
            state = 'normal' if fields['advanced_mode'].get() else 'disabled'
            try:
                chk_root.configure(state=state)
                chk_sys.configure(state=state)
            except Exception:
                pass
        fields['advanced_mode'].trace_add('write', _update_adv_state)
        _update_adv_state()

        tk.Label(content, text='Signature Sources', 
                font=('Fira Sans', 10, 'bold'),
                bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))

        sources_frame = tk.Frame(content, bg=self.bg_panel)
        sources_frame.pack(fill='both', expand=True, pady=(0, 15))

        fields['signature_sources'] = tk.Text(sources_frame, 
                                             font=('Fira Mono', 9),
                                             bg=self.bg_darker, fg=self.text_primary,
                                             relief='flat', bd=0,
                                             padx=10, pady=10)
        fields['signature_sources'].pack(fill='both', expand=True)

        sources = settings_data.get('signature_sources', ['signatures.json'])
        fields['signature_sources'].insert('1.0', '\n'.join(sources))

        tk.Label(content, text='Crypto Settings', 
                font=('Fira Sans', 10, 'bold'),
                bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(10, 5))
        fields['crypto_dry_run'] = tk.BooleanVar(value=settings_data.get('crypto_dry_run', False))
        tk.Checkbutton(content, text='Dry run for encrypt/decrypt',
                       variable=fields['crypto_dry_run'],
                       bg=self.bg_dark, fg=self.text_secondary,
                       selectcolor=self.bg_panel,
                       activebackground=self.bg_dark,
                       font=('Fira Sans', 9)).pack(anchor='w', pady=(0, 10))

        btn_frame = tk.Frame(win, bg=self.bg_dark)
        btn_frame.pack(fill='x', padx=20, pady=20)

        def reset_consent():
            try:
                current = json.loads(SETTINGS_FILE.read_text(encoding='utf-8')) if SETTINGS_FILE.exists() else {}
            except Exception:
                current = {}
            current['consent_accepted'] = False
            try:
                SETTINGS_FILE.write_text(json.dumps(current, indent=2), encoding='utf-8')
                self.settings = current
                self.on_saved(dict(current))
                self.dialogs.info('Consent reset', 'You will be asked to accept the terms again on the next action.')
            except Exception as e:
                self.dialogs.error('Could not reset consent', str(e))

        def save():
            try:
                new_settings = {
                    'scan_max_size': int(fields['scan_max_size'].get()),
                    'loader_speed_ms': int(fields['loader_speed_ms'].get()),
                    'ask_permissions': fields['ask_permissions'].get(),
                    'safe_delete': fields['safe_delete'].get(),
                    'anonymize_reports': fields['anonymize_reports'].get(),
                    'follow_symlinks': fields['follow_symlinks'].get(),
                    'use_clamav': fields['use_clamav'].get(),
                    'advanced_mode': fields['advanced_mode'].get(),
                    'allow_root_scan': fields['allow_root_scan'].get(),
                    'allow_system_scan': fields['allow_system_scan'].get(),
                    'signature_sources': [
                        line.strip() 
                        for line in fields['signature_sources'].get('1.0', 'end').strip().split('\n')
                        if line.strip()
                    ],
                    'crypto_dry_run': fields['crypto_dry_run'].get(),
                }

                try:
                    existing = json.loads(SETTINGS_FILE.read_text(encoding='utf-8')) if SETTINGS_FILE.exists() else {}
                    if not isinstance(existing, dict):
                        existing = {}
                except Exception:
                    existing = {}
                merged = merge_settings(existing, new_settings)
                SETTINGS_FILE.write_text(json.dumps(merged, indent=2), encoding='utf-8')
                self.settings = merged
                self.on_saved(dict(merged))
                self.dialogs.info('Settings saved', 'Your settings have been saved.')
                win.destroy()
            except Exception as e:
                self.dialogs.error('Could not save settings', str(e))

        btn_save = tk.Button(btn_frame, text='SAVE SETTINGS',
                           command=save,
                           bg=self.accent_green, fg='white',
                           relief='flat', bd=0, padx=30, pady=12,
                           font=('Fira Sans', 10, 'bold'),
                           cursor='hand2')
        btn_save.pack(side='right')

        btn_cancel = tk.Button(btn_frame, text='CANCEL',
                              command=win.destroy,
                              bg=self.bg_panel, fg=self.text_secondary,
                              relief='flat', bd=0, padx=20, pady=12,
                              font=('Fira Sans', 9),
                              cursor='hand2')
        btn_cancel.pack(side='right', padx=10)

        btn_reset = tk.Button(btn_frame, text='RESET CONSENT',
                              command=reset_consent,
                              bg=self.bg_panel, fg=self.accent_blue,
                              relief='flat', bd=0, padx=20, pady=12,
                              font=('Fira Sans', 9, 'bold'),
                              cursor='hand2', activebackground=self.bg_panel)
        btn_reset.pack(side='left')


def open_settings(root, dialogs, settings, on_saved):
    SettingsWindow(root, dialogs, settings, on_saved).show()
