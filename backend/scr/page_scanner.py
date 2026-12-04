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
    from . import page_reports
    from .clamav_scan import clamscan_available
    from .gui_joblist import JobPanel
    from .jobs import Job
    from .match_file import read_matches, write_matches
    from .pathmanager import LOGS_DIR
except ImportError:
    import gui_theme as theme
    import page_reports
    from clamav_scan import clamscan_available
    from gui_joblist import JobPanel
    from jobs import Job
    from match_file import read_matches, write_matches
    from pathmanager import LOGS_DIR

MATCHES_FILE = LOGS_DIR / 'last_scan_matches.json'
ACTION_FILE = LOGS_DIR / 'confirmed_threats.json'
SCAN_HARD_STOP = 10.0


class ScannerPage:
    key = 'scan'
    title = 'Scanner'
    accent = theme.ACCENT_RED

    def __init__(self, app):
        self.app = app
        self.panel = None
        self.matches = None
        self.found = 0
        self._handled = []
        self._pending = []

    @property
    def busy(self):
        return self.panel is not None and self.panel.busy

    def build(self, parent):
        frame = tk.Frame(parent, bg=theme.BG_DARK)
        self.panel = JobPanel(frame, self.app, self.accent, 'START SCAN', self.run_scan)
        self.pick_btn = self.panel.add_button('SCAN SELECTED FOLDER/FILES', self._open_pick_menu, theme.TEXT_PRIMARY)
        self.panel.add_button('RUN DEMO SCAN', self.run_demo_scan, theme.ACCENT_GREEN)
        self.panel.add_button('MOVE TO QUARANTINE', self.run_quarantine, theme.ACCENT_BLUE)
        self.panel.add_button('REMOVE THREATS', self.run_remove, theme.TEXT_SECONDARY)
        self.pick_menu = tk.Menu(frame, tearoff=0, bg=theme.BG_PANEL, fg=theme.TEXT_PRIMARY,
                                 activebackground=theme.BG_PANEL_HOVER, activeforeground=theme.TEXT_PRIMARY,
                                 relief='flat', bd=1, font=('Fira Sans', 10))
        self.pick_menu.add_command(label='Choose folder...', command=self.run_folder_scan)
        self.pick_menu.add_command(label='Choose files...', command=self.run_files_scan)

        hub = tk.Frame(frame, bg=theme.BG_PANEL, highlightbackground=theme.BORDER, highlightthickness=1)
        hub.pack(fill='both', expand=True, padx=2, pady=2)
        metrics = tk.Frame(hub, bg=theme.BG_PANEL)
        metrics.pack(expand=True)
        self.scanned_var = tk.StringVar(value='0')
        self.match_var = tk.StringVar(value='0')
        for label, var, color, pad in (('FILES CHECKED', self.scanned_var, theme.ACCENT_BLUE, 26),
                                       ('THREATS FOUND', self.match_var, theme.ACCENT_RED, 0)):
            tk.Label(metrics, text=label, font=('Fira Mono', 9),
                     bg=theme.BG_PANEL, fg=theme.TEXT_SECONDARY).pack(side='left', padx=(0, 6))
            tk.Label(metrics, textvariable=var, font=('Fira Mono', 11, 'bold'),
                     bg=theme.BG_PANEL, fg=color).pack(side='left', padx=(0, pad))
        return frame

    def on_show(self):
        pass

    def on_hide(self):
        pass

    def _flags(self, clamav=True):
        s = self.app.settings
        flags = []
        if s.get('anonymize_reports', True):
            flags.append('--anonymize')
        if s.get('follow_symlinks', False):
            flags.append('--follow-symlinks')
        if clamav and s.get('use_clamav', True) and clamscan_available():
            flags.append('--clamav')
        if s.get('advanced_mode', False) and s.get('allow_root_scan', False):
            flags.append('--allow-root')
        if s.get('advanced_mode', False) and s.get('allow_system_scan', False):
            flags.append('--allow-system')
        return flags

    def _start_scan(self, args, label):
        if self.busy:
            return
        self.matches = None
        try:
            MATCHES_FILE.unlink()
        except FileNotFoundError:
            pass
        except OSError as e:
            self.app.dialogs.error('Could not clear old scan results', str(e))
            return
        args = args + ['--matches-out', str(MATCHES_FILE)]
        self.found = 0
        self.scanned_var.set('0')
        self.match_var.set('0')
        self.panel.clear_log()
        self.panel.log_line(label)
        job = Job('scan', args, hard_stop_after=SCAN_HARD_STOP)
        if self.panel.run(job, self._on_scan_event, self._on_scan_exit):
            self.app.set_status('Finding files...')

    def _scan_paths(self, paths):
        args = ['--path', *paths] + self._flags()
        if list(paths) == ['/'] and '--allow-root' not in args:
            args.append('--allow-root')
        label = 'Scanning the whole computer' if list(paths) == ['/'] else 'Scanning: ' + ', '.join(paths)
        self._start_scan(args, label)

    def run_scan(self):
        if not self.busy and self.app.ensure_consent():
            self._scan_paths(['/'])

    def _open_pick_menu(self):
        if self.busy:
            return
        btn = self.pick_btn
        self.pick_menu.tk_popup(btn.winfo_rootx(), btn.winfo_rooty() + btn.winfo_height())

    def run_folder_scan(self):
        if self.busy or not self.app.ensure_consent():
            return
        folder = filedialog.askdirectory(parent=self.app, initialdir=os.path.expanduser('~'),
                                         title='Choose a folder to scan')
        if folder:
            self._scan_paths([folder])

    def run_files_scan(self):
        if self.busy or not self.app.ensure_consent():
            return
        files = filedialog.askopenfilenames(parent=self.app, initialdir=os.path.expanduser('~'),
                                            title='Choose files to scan')
        if files:
            self._scan_paths(list(files))

    def run_demo_scan(self):
        if self.busy or not self.app.ensure_consent():
            return
        self._start_scan(['--demo'] + self._flags(clamav=False), 'Scanning a sample folder with one fake threat')

    def _on_scan_event(self, ev):
        kind = ev.get('event')
        if kind == 'total':
            self.app.set_status(f'Checking {self.panel.total:,} files...')
        elif kind == 'progress':
            self.scanned_var.set(f'{self.panel.done:,}')
        elif kind == 'item':
            self.found += 1
            self.match_var.set(f'{self.found:,}')

    def _on_scan_exit(self, code, stopped):
        if stopped:
            self.app.set_status('Scan stopped', theme.TEXT_SECONDARY)
            self.panel.log_line('Scan stopped before it finished.')
            return
        if code != 0:
            self.app.set_status('Scan did not run, see the activity log', theme.ACCENT_RED)
            return
        try:
            self.matches = read_matches(MATCHES_FILE)
        except ValueError as e:
            self.matches = None
            self.panel.log_line(f'Could not read scan results: {e}')
        self.app.set_status('Scan completed successfully', theme.ACCENT_GREEN)
        self.app.after(1000, lambda: page_reports.open_reports_window(self.app))

    def _pending_threats(self):
        if self.matches is None:
            self.app.dialogs.error('No scan results',
                                   'Run a scan first. Quarantine and Remove Threats act on what the last finished scan found.')
            return None
        files = [m['file'] for m in self.matches if Path(m['file']).is_file()]
        if not files:
            self.app.dialogs.info('Nothing to do', 'The last scan found no threats, or they have already been handled.')
            return None
        return files

    @staticmethod
    def _summary(files):
        shown = '\n'.join(files[:5])
        more = f'\n...and {len(files) - 5} more' if len(files) > 5 else ''
        noun = 'file' if len(files) == 1 else 'files'
        return f'{len(files)} {noun} found by the last scan:\n\n{shown}{more}'

    def run_quarantine(self):
        if self.busy or not self.app.ensure_consent():
            return
        files = self._pending_threats()
        if not files:
            return
        if not self.app.dialogs.confirm('Move to quarantine?',
                                        self._summary(files) + '\n\nThey will be moved, not deleted.', yes='Move'):
            return
        self._run_threat_job('quarantine', files, 'Moving files to quarantine...')

    def run_remove(self):
        if self.busy or not self.app.ensure_consent():
            return
        files = self._pending_threats()
        if not files:
            return
        if self.app.settings.get('safe_delete'):
            self.app.dialogs.error('Safe delete is on',
                                   'Turn off Safe delete in Settings to permanently remove files, '
                                   'or use Move to Quarantine instead.')
            return
        if not self.app.dialogs.confirm('Remove threats?', self._summary(files) +
                                        '\n\nThey will be permanently deleted. This cannot be undone.',
                                        yes='Remove', danger=True):
            return
        self._run_threat_job('remove', files, 'Removing threats...')

    def _run_threat_job(self, action, files, status):
        self._handled = []
        self._pending = files
        try:
            write_matches(ACTION_FILE, [{'file': f} for f in files])
        except OSError as e:
            self.app.dialogs.error('Could not prepare the file list', str(e))
            return
        self.panel.clear_log()
        job = Job(action, ['--from', str(ACTION_FILE)])
        if self.panel.run(job, self._on_threat_event, lambda code, stopped: self._on_threat_exit(action, code, stopped)):
            self.app.set_status(status)

    def _on_threat_event(self, ev):
        if ev.get('event') == 'item' and ev.get('file'):
            self._handled.append(ev['file'])

    def _on_threat_exit(self, action, code, stopped):
        handled = set(self._handled)
        if self.matches is not None:
            self.matches = [m for m in self.matches if m['file'] not in handled]
        verb = 'Quarantined' if action == 'quarantine' else 'Removed'
        count = len(handled)
        noun = 'file' if count == 1 else 'files'
        if stopped:
            self.app.set_status(f'Stopped after {count} {noun}', theme.TEXT_SECONDARY)
            return
        failed = len([f for f in self._pending if f not in handled])
        if code != 0 or failed:
            extra = f', {failed} failed' if failed else ''
            self.app.set_status(f'{verb} {count} {noun}{extra}', theme.ACCENT_RED)
        else:
            self.app.set_status(f'{verb} {count} {noun}', theme.ACCENT_GREEN)
