import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import gui_theme as theme
    from .page_encrypt import CryptoPage
except ImportError:
    import gui_theme as theme
    from page_encrypt import CryptoPage


class DecryptPage(CryptoPage):
    key = 'decrypt'
    title = 'Decrypt'
    accent = theme.ACCENT_GREEN
    primary_text = 'RESTORE FILES'
    intro = ('Decrypts your encrypted backups into the restored folder. '
             'Each encrypted copy is removed once it has been restored.')
    action = 'decrypt'
    running_status = 'Restoring your files...'
    done_status = 'Files restored successfully'
    stopped_status = 'Restore stopped'
    failed_status = 'Restore failed, see the activity log'

    def start(self):
        if self.busy or not self._available():
            return
        if self.app.settings.get('ask_permissions', True):
            if not self.app.dialogs.confirm('Decrypt files?',
                                            'Your encrypted files will be decrypted and restored. '
                                            'Make sure you have the correct password.', yes='Decrypt'):
                return
        keystore = self._ask_keystore()
        pwd = self.app.dialogs.ask_password('Keystore password', 'Enter the password for your keystore.')
        if not pwd:
            return
        self._run(keystore, pwd)
