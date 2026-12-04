import importlib.util
import os
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    import tkinter as tk
    from tkinter import filedialog
except Exception:
    tk = None
    filedialog = None

try:
    from . import gui_theme as theme
    from .gui_joblist import JobPanel
    from .jobs import Job
except ImportError:
    import gui_theme as theme
    from gui_joblist import JobPanel
    from jobs import Job


class CryptoPage:
    key = ''
    title = ''
    accent = theme.ACCENT_BLUE
    primary_text = ''
    intro = ''
    action = ''
    running_status = ''
    done_status = ''
    stopped_status = ''
    failed_status = ''

    def __init__(self, app):
        self.app = app
        self.panel = None
        self._ok = False

    @property
    def busy(self):
        return self.panel is not None and self.panel.busy

    def build(self, parent):
        frame = tk.Frame(parent, bg=theme.BG_DARK)
        self.panel = JobPanel(frame, self.app, self.accent, self.primary_text, self.start)
        hub = tk.Frame(frame, bg=theme.BG_PANEL, highlightbackground=theme.BORDER, highlightthickness=1)
        hub.pack(fill='both', expand=True, padx=2, pady=2)
        tk.Label(hub, text=self.intro, font=('Fira Sans', 11), wraplength=560, justify='center',
                 bg=theme.BG_PANEL, fg=theme.TEXT_SECONDARY).pack(expand=True)
        return frame

    def on_show(self):
        pass

    def on_hide(self):
        pass

    def start(self):
        raise NotImplementedError

    def _ask_keystore(self):
        path = filedialog.askopenfilename(parent=self.app, initialdir=os.path.expanduser('~'),
                                          title='Select keystore.json (Cancel uses your default keystore)',
                                          filetypes=[('JSON files', '*.json')])
        return ['--keystore', path] if path else []

    def _available(self):
        if importlib.util.find_spec('cryptography') is None:
            self.app.dialogs.error('Unavailable', 'The cryptography package is not installed.')
            return False
        return True

    def _run(self, args, password):
        self._ok = False
        if self.app.settings.get('crypto_dry_run', False):
            args = args + ['--dry']
        self.panel.clear_log()
        job = Job(self.action, args, stdin_text=password + '\n')
        if self.panel.run(job, self._on_event, self._on_exit):
            self.app.set_status(self.running_status)

    def _on_event(self, ev):
        if ev.get('event') == 'done':
            self._ok = bool(ev.get('ok'))

    def _on_exit(self, code, stopped):
        if stopped:
            self.app.set_status(self.stopped_status, theme.TEXT_SECONDARY)
        elif code == 0 and self._ok:
            self.app.set_status(self.done_status, theme.ACCENT_GREEN)
        else:
            self.app.set_status(self.failed_status, theme.ACCENT_RED)


class EncryptPage(CryptoPage):
    key = 'encrypt'
    title = 'Encrypt'
    accent = theme.ACCENT_BLUE
    primary_text = 'PROTECT FILES'
    intro = ('Encrypted copies of the folder you choose are saved in the backups folder. '
             'You will need your keystore password to decrypt them later.')
    action = 'encrypt'
    running_status = 'Protecting your files...'
    done_status = 'Files protected successfully'
    stopped_status = 'Encryption stopped'
    failed_status = 'Protection failed, see the activity log'

    def start(self):
        if self.busy or not self._available():
            return
        if self.app.settings.get('ask_permissions', True):
            if not self.app.dialogs.confirm('Encrypt files?',
                                            'Encrypted copies of the folder you choose will be saved in the backups '
                                            'folder, and you will need your password to decrypt them later.',
                                            yes='Encrypt'):
                return
        target = filedialog.askdirectory(parent=self.app, initialdir=os.path.expanduser('~'),
                                         title='Choose a folder to encrypt')
        if not target:
            return
        keystore = self._ask_keystore()
        pwd = self.app.dialogs.ask_password('Keystore password', 'Enter the password for your keystore.')
        if not pwd:
            return
        self._run(['--path', target] + keystore, pwd)
