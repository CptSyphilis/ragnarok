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
    from .pathmanager import LOGS_DIR
except ImportError:
    import gui_theme as theme
    from pathmanager import LOGS_DIR


def load_reports():
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    return sorted(LOGS_DIR.glob('scan_report_*.json'), key=lambda p: p.stat().st_mtime, reverse=True)


def format_report_text(data):
    lines = [f"Scan time: {data.get('timestamp', 'unknown')}", f"Files scanned: {data.get('scanned_count', 0)}", '']
    matches = data.get('matches', [])
    if not matches:
        lines.append('No threats found. This scan came back clean.')
        return '\n'.join(lines)
    by_file = {}
    for m in matches:
        by_file.setdefault(m.get('file', 'unknown'), []).append(m.get('signature', 'unknown'))
    lines.append(f'{len(matches)} threat(s) found in {len(by_file)} file(s):')
    lines.append('')
    for fname, sigs in by_file.items():
        lines.append(fname)
        for sig in sigs:
            if sig.startswith('clamav:'):
                lines.append(f'    - ClamAV detection: {sig[len("clamav:"):]}')
            else:
                lines.append(f'    - Matched signature: {sig}')
        lines.append('')
    return '\n'.join(lines)


def _small_button(parent, text, command, fg, bold=True):
    return tk.Button(parent, text=text, command=command, bg=theme.BG_PANEL, fg=fg, relief='flat', bd=0,
                     padx=12, pady=6, font=('Fira Sans', 9, 'bold' if bold else 'normal'), cursor='hand2')


def fill_report_list(app, container, reports, refresh, bg):
    for child in container.winfo_children():
        child.destroy()
    if not reports:
        tk.Label(container, text='No scan reports yet. Run a scan to generate one.',
                 font=('Fira Sans', 11), bg=bg, fg=theme.TEXT_SECONDARY).pack(pady=40)
        return
    canvas = tk.Canvas(container, bg=bg, highlightthickness=0)
    scrollbar = tk.Scrollbar(container, orient='vertical', command=canvas.yview)
    inner = tk.Frame(canvas, bg=bg)
    inner.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
    window_id = canvas.create_window((0, 0), window=inner, anchor='nw')
    canvas.bind('<Configure>', lambda e: canvas.itemconfigure(window_id, width=e.width))
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side='left', fill='both', expand=True)
    scrollbar.pack(side='right', fill='y')

    for report_path in reports:
        try:
            data = json.loads(report_path.read_text(encoding='utf-8'))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        card = tk.Frame(inner, bg=theme.BG_DARKER, highlightbackground=theme.BORDER, highlightthickness=1)
        card.pack(fill='x', pady=(0, 10))
        body = tk.Frame(card, bg=theme.BG_DARKER)
        body.pack(fill='x', padx=15, pady=12)
        ts = data.get('timestamp', report_path.stem.replace('scan_report_', ''))
        tk.Label(body, text=ts, font=('Fira Mono', 11, 'bold'),
                 bg=theme.BG_DARKER, fg=theme.TEXT_PRIMARY).pack(anchor='w')
        stats = tk.Frame(body, bg=theme.BG_DARKER)
        stats.pack(anchor='w', pady=(4, 0))
        found = len(data.get('matches', []))
        tk.Label(stats, text=f"{data.get('scanned_count', 0)} files", font=('Fira Sans', 9),
                 bg=theme.BG_DARKER, fg=theme.TEXT_SECONDARY).pack(side='left', padx=(0, 15))
        tk.Label(stats, text=f'{found} threats', font=('Fira Sans', 9, 'bold'), bg=theme.BG_DARKER,
                 fg=theme.ACCENT_RED if found else theme.ACCENT_GREEN).pack(side='left')
        buttons = tk.Frame(body, bg=theme.BG_DARKER)
        buttons.pack(anchor='e', pady=(8, 0))
        _small_button(buttons, 'Open Report', lambda p=report_path, d=data: show_report_detail(app, p, d),
                      theme.ACCENT_BLUE).pack(side='left', padx=(0, 6))
        if found:
            _small_button(buttons, 'Delete Report', lambda p=report_path: delete_report(app, p, refresh),
                          theme.TEXT_SECONDARY, bold=False).pack(side='left')


def open_reports_window(app):
    reports = load_reports()
    if not reports:
        app.dialogs.info('No reports yet', 'Run a scan to generate a report.')
        return
    win = tk.Toplevel(app)
    win.title('Scan Reports')
    win.geometry('900x650')
    win.configure(bg=theme.BG_DARK)
    win.transient(app)
    header = tk.Frame(win, bg=theme.BG_PANEL, height=60)
    header.pack(fill='x')
    header.pack_propagate(False)
    tk.Label(header, text='Scan Reports', font=('Fira Sans', 16, 'bold'),
             bg=theme.BG_PANEL, fg=theme.TEXT_PRIMARY).pack(side='left', padx=20, pady=15)
    tk.Label(header, text=f'{len(reports)} reports found', font=('Fira Sans', 10),
             bg=theme.BG_PANEL, fg=theme.TEXT_SECONDARY).pack(side='left', padx=10)
    tk.Frame(win, bg=theme.BORDER, height=1).pack(fill='x')
    bar = tk.Frame(win, bg=theme.BG_DARK)
    bar.pack(fill='x', side='bottom', padx=20, pady=(0, 20))
    theme.button(bar, 'CLOSE', win.destroy, theme.TEXT_SECONDARY, font=('Fira Sans', 9)).pack(side='right')
    container = tk.Frame(win, bg=theme.BG_DARK)
    container.pack(fill='both', expand=True, padx=20, pady=20)

    def refresh():
        win.destroy()
        open_reports_window(app)
    fill_report_list(app, container, reports, refresh, theme.BG_DARK)


def show_report_detail(app, report_path, data):
    old = getattr(app, '_report_detail_win', None)
    if old is not None:
        try:
            old.destroy()
        except Exception:
            pass
    win = tk.Toplevel(app)
    app._report_detail_win = win
    win.title(report_path.name)
    win.geometry(f'{win.winfo_screenwidth()}x{win.winfo_screenheight()}+0+0')
    win.configure(bg=theme.BG_DARK)
    win.transient(app)
    header = tk.Frame(win, bg=theme.BG_PANEL, height=60)
    header.pack(fill='x')
    header.pack_propagate(False)
    tk.Label(header, text=report_path.name, font=('Fira Sans', 14, 'bold'),
             bg=theme.BG_PANEL, fg=theme.TEXT_PRIMARY).pack(side='left', padx=20, pady=15)
    theme.button(win, 'CLOSE', win.destroy, theme.TEXT_SECONDARY, font=('Fira Sans', 9)).pack(side='bottom', pady=(0, 15))
    frame = tk.Frame(win, bg=theme.BG_DARK)
    frame.pack(fill='both', expand=True, padx=40, pady=20)
    scrollbar = tk.Scrollbar(frame, orient='vertical')
    scrollbar.pack(side='right', fill='y')
    text = tk.Text(frame, bg=theme.BG_PANEL, fg=theme.TEXT_PRIMARY, font=('Fira Mono', 13), relief='flat', bd=0,
                   wrap='word', padx=20, pady=20, spacing1=2, spacing3=4, yscrollcommand=scrollbar.set)
    text.pack(side='left', fill='both', expand=True)
    scrollbar.config(command=text.yview)
    text.insert('1.0', format_report_text(data))
    text.config(state='disabled')
    win.bind('<Escape>', lambda e: win.destroy())


def delete_report(app, report_path, refresh):
    if not app.dialogs.confirm('Delete report?', report_path.name, yes='Delete', danger=True):
        return
    try:
        report_path.unlink()
    except FileNotFoundError:
        pass
    except Exception as e:
        app.dialogs.error('Could not delete report', str(e))
        return
    refresh()
    page = app.pages.get('reports')
    if page is not None and refresh != page.refresh:
        page.refresh()


class ReportsPage:
    key = 'reports'
    title = 'Reports'
    accent = theme.ACCENT_PURPLE
    busy = False

    def __init__(self, app):
        self.app = app
        self.list_frame = None

    def build(self, parent):
        frame = tk.Frame(parent, bg=theme.BG_DARK)
        row = tk.Frame(frame, bg=theme.BG_DARK)
        row.pack(fill='x', padx=20, pady=10)
        theme.button(row, 'REFRESH LIST', self.refresh, theme.BG_DARKER, primary_bg=self.accent,
                     padx=28, font=('Fira Sans', 10, 'bold')).pack(side='left')
        hub = tk.Frame(frame, bg=theme.BG_PANEL, highlightbackground=theme.BORDER, highlightthickness=1)
        hub.pack(fill='both', expand=True, padx=2, pady=2)
        self.list_frame = tk.Frame(hub, bg=theme.BG_PANEL)
        self.list_frame.pack(fill='both', expand=True, padx=20, pady=20)
        return frame

    def refresh(self):
        if self.list_frame is not None and self.list_frame.winfo_exists():
            fill_report_list(self.app, self.list_frame, load_reports(), self.refresh, theme.BG_PANEL)

    def on_show(self):
        self.refresh()

    def on_hide(self):
        pass
