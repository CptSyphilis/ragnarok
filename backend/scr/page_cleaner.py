import json
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    import tkinter as tk
except Exception:
    tk = None

try:
    from . import gui_theme as theme
    from .cleaner_files import human_size
    from .gui_joblist import JobPanel
    from .jobs import Job
    from .pathmanager import SETTINGS_FILE, load_settings
except ImportError:
    import gui_theme as theme
    from cleaner_files import human_size
    from gui_joblist import JobPanel
    from jobs import Job
    from pathmanager import SETTINGS_FILE, load_settings

GROUP_TITLES = {'System': 'SYSTEM (asks for your password)'}
PASSWORD_LINE = 'You will be asked for your admin password.'


def initial_selection(items, saved):
    chosen = set()
    for it in items:
        if it.get('blocked'):
            continue
        tick = saved.get(it['id'], it.get('default', False)) if isinstance(saved, dict) else it.get('default', False)
        if tick:
            chosen.add(it['id'])
    return chosen


def confirm_text(items, selected):
    picked = [it for it in items if it['id'] in selected]
    lines = [f"{it['name']}  {human_size(it.get('size', 0))}" for it in picked]
    lines.append('')
    lines.append(f"Total: {human_size(sum(it.get('size', 0) for it in picked))}")
    warnings = [f"{it['name']}: {it['warning']}" for it in picked if it.get('group') == 'Privacy' and it.get('warning')]
    if warnings:
        lines.append('')
        lines.extend(warnings)
    if any(it.get('needs_root') for it in picked):
        lines.append('')
        lines.append(PASSWORD_LINE)
    return '\n'.join(lines)


class CleanerPage:
    key = 'clean'
    title = 'Cleaner'
    accent = theme.ACCENT_YELLOW

    def __init__(self, app):
        self.app = app
        self.panel = None
        self.items = None
        self.vars = {}
        self._pending = []
        self._done = None
        self._keep_status = None

    @property
    def busy(self):
        return self.panel is not None and self.panel.busy

    def build(self, parent):
        frame = tk.Frame(parent, bg=theme.BG_DARK)
        self.panel = JobPanel(frame, self.app, self.accent, 'CLEAN', self.run_clean)
        self.panel.add_button('ANALYZE AGAIN', self.analyze, theme.TEXT_PRIMARY)
        hub = tk.Frame(frame, bg=theme.BG_PANEL, highlightbackground=theme.BORDER, highlightthickness=1)
        hub.pack(fill='both', expand=True, padx=2, pady=2)
        self.selected_var = tk.StringVar(value='')
        tk.Label(hub, textvariable=self.selected_var, font=('Fira Sans', 11, 'bold'),
                 bg=theme.BG_PANEL, fg=theme.TEXT_PRIMARY).pack(anchor='w', padx=20, pady=(14, 6))
        holder = tk.Frame(hub, bg=theme.BG_PANEL)
        holder.pack(fill='both', expand=True, padx=(20, 4), pady=(0, 10))
        canvas = tk.Canvas(holder, bg=theme.BG_PANEL, highlightthickness=0)
        scroll = tk.Scrollbar(holder, orient='vertical', command=canvas.yview)
        self.rows = tk.Frame(canvas, bg=theme.BG_PANEL)
        self.rows.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        window = canvas.create_window((0, 0), window=self.rows, anchor='nw')
        canvas.bind('<Configure>', lambda e: canvas.itemconfigure(window, width=e.width))
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side='left', fill='both', expand=True)
        scroll.pack(side='right', fill='y')
        self.rows.columnconfigure(1, weight=1)
        return frame

    def on_show(self):
        if self.items is None and not self.busy:
            self.analyze()

    def on_hide(self):
        pass

    def analyze(self, keep_status=None):
        if self.busy:
            return
        self._keep_status = keep_status
        self._pending = []
        self._done = None
        self.panel.clear_log()
        if self.panel.run(Job('analyze', []), self._on_analyze_event, self._on_analyze_exit):
            self.app.set_status('Looking for junk...')

    def _on_analyze_event(self, ev):
        if ev.get('event') == 'item' and ev.get('id'):
            self._pending.append(ev)
        elif ev.get('event') == 'done':
            self._done = ev

    def _on_analyze_exit(self, code, stopped):
        if stopped:
            self.app.set_status('Analysis stopped', theme.TEXT_SECONDARY)
            if self.items is None:
                self.items = []
            return
        if code != 0:
            self.app.set_status('Analysis failed, see the activity log', theme.ACCENT_RED)
            return
        self.items = self._pending
        self._render()
        total = sum(it.get('size', 0) for it in self.items)
        if self._keep_status:
            self.app.set_status(*self._keep_status)
        else:
            self.app.set_status(f'Found {human_size(total)} of junk')

    def _render(self):
        for child in self.rows.winfo_children():
            child.destroy()
        selected = initial_selection(self.items, self.app.settings.get('clean_selection'))
        self.vars = {}
        row = 0
        for group in ('Caches', 'Browsers', 'Privacy', 'AI tools', 'System'):
            members = [it for it in self.items if it.get('group') == group]
            if not members:
                continue
            tk.Label(self.rows, text=GROUP_TITLES.get(group, group.upper()), font=('Fira Mono', 9),
                     bg=theme.BG_PANEL, fg=theme.TEXT_SECONDARY).grid(row=row, column=0, columnspan=4,
                                                                    sticky='w', pady=(10, 2))
            row += 1
            for it in members:
                var = tk.BooleanVar(value=it['id'] in selected)
                blocked = bool(it.get('blocked'))
                tk.Checkbutton(self.rows, variable=var, command=self._update_total, bg=theme.BG_PANEL,
                               activebackground=theme.BG_PANEL, selectcolor=theme.BG_DARKER,
                               highlightthickness=0, bd=0, state='disabled' if blocked else 'normal'
                               ).grid(row=row, column=0, sticky='w')
                tk.Label(self.rows, text=it['name'], font=('Fira Sans', 10), bg=theme.BG_PANEL,
                         fg=theme.TEXT_SECONDARY if blocked else theme.TEXT_PRIMARY).grid(row=row, column=1, sticky='w')
                tk.Label(self.rows, text=human_size(it.get('size', 0)), font=('Fira Mono', 10), bg=theme.BG_PANEL,
                         fg=theme.TEXT_PRIMARY).grid(row=row, column=2, sticky='e', padx=(10, 16))
                note = it.get('blocked') or it.get('warning') or ''
                tk.Label(self.rows, text=note, font=('Fira Sans', 9), bg=theme.BG_PANEL,
                         fg=theme.WARNING if blocked else theme.TEXT_SECONDARY).grid(row=row, column=3, sticky='w')
                self.vars[it['id']] = var
                row += 1
        if not self.items:
            tk.Label(self.rows, text='Nothing to clean was found.', font=('Fira Sans', 11),
                     bg=theme.BG_PANEL, fg=theme.TEXT_SECONDARY).grid(row=0, column=0, columnspan=4, pady=30)
        self._update_total()

    def _selected(self):
        return {cid for cid, var in self.vars.items() if var.get()}

    def _update_total(self):
        chosen = self._selected()
        total = sum(it.get('size', 0) for it in (self.items or []) if it['id'] in chosen)
        self.selected_var.set(f'Selected: {human_size(total)}' if chosen else 'Nothing selected')

    def _save_selection(self):
        choice = {cid: bool(var.get()) for cid, var in self.vars.items()
                  if not next((it for it in self.items if it['id'] == cid), {}).get('blocked')}
        saved = dict(self.app.settings.get('clean_selection') or {}) if isinstance(
            self.app.settings.get('clean_selection'), dict) else {}
        saved.update(choice)
        self.app.settings['clean_selection'] = saved
        try:
            current = load_settings()
            current['clean_selection'] = saved
            SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
            SETTINGS_FILE.write_text(json.dumps(current, indent=2), encoding='utf-8')
        except OSError:
            pass

    def run_clean(self):
        if self.busy:
            return
        if self.items is None:
            self.analyze()
            return
        chosen = self._selected()
        ids = [it['id'] for it in self.items if it['id'] in chosen and not it.get('blocked')]
        if not ids:
            self.app.dialogs.info('Nothing selected', 'Tick at least one category to clean.')
            return
        danger = any(it.get('group') == 'Privacy' for it in self.items if it['id'] in chosen)
        if not self.app.dialogs.confirm('Clean now?', confirm_text(self.items, set(ids)), yes='Clean', danger=danger):
            return
        self._save_selection()
        self._done = None
        self.panel.clear_log()
        if self.panel.run(Job('clean', ['--only', ','.join(ids), '--yes']), self._on_clean_event, self._on_clean_exit):
            self.app.set_status('Cleaning...')

    def _on_clean_event(self, ev):
        if ev.get('event') == 'done':
            self._done = ev

    def _on_clean_exit(self, code, stopped):
        freed = (self._done or {}).get('freed', 0)
        if stopped:
            self.app.set_status(f'Cleaning stopped, freed {human_size(freed)}', theme.TEXT_SECONDARY)
        elif code != 0 or self._done is None:
            self.app.set_status(f'Cleaning finished with problems, freed {human_size(freed)}', theme.ACCENT_RED)
        else:
            self.app.set_status(f'Freed {human_size(freed)}', theme.ACCENT_GREEN)
        keep = (self.app.status_var.get(), self.app.status_label.cget('fg'))
        self.items = None
        self.app.after(200, lambda: self.analyze(keep))
