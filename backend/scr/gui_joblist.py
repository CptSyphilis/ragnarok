import math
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
except ImportError:
    import gui_theme as theme
    from cleaner_files import human_size

POLL_MS = 50
LOG_LIMIT = 500
BAR_HEIGHT = 10

STOP_COPY = {
    'scan': ('Stop scan?', 'The scan will end now and no report will be written for it.'),
    'quarantine': ('Stop moving files?', 'The file being moved finishes first. Files already moved stay in quarantine.'),
    'remove': ('Stop removing files?', 'The file being removed finishes first. Files already removed cannot be brought back.'),
    'encrypt': ('Stop encryption?', 'The file being encrypted finishes first. Your original files are not changed.'),
    'decrypt': ('Stop restoring files?', 'The file being restored finishes first. Files already restored are kept.'),
}


def _pill(canvas, x0, y0, x1, y1, fill):
    r = (y1 - y0) / 2
    if x1 - x0 < 2 * r:
        x1 = x0 + 2 * r
    canvas.create_oval(x0, y0, x0 + 2 * r, y1, fill=fill, outline='')
    canvas.create_oval(x1 - 2 * r, y0, x1, y1, fill=fill, outline='')
    canvas.create_rectangle(x0 + r, y0, x1 - r, y1, fill=fill, outline='')


def describe(event):
    kind = event.get('event')
    if kind in ('log', 'error'):
        return event.get('text', '')
    if kind == 'item':
        if 'status' in event:
            text = f"{event.get('name') or event.get('id')}: {event['status']}"
            return text + (f", freed {human_size(event['freed'])}" if event.get('freed') else '')
        if 'size' in event and 'name' in event:
            return f"{event['name']}: {human_size(event['size'])}"
        if 'to' in event:
            return f"Moved {event.get('file')} -> {event.get('to')}"
        if 'signature' in event:
            return f"Threat: {event.get('file')} ({event.get('signature')})"
        return f"Done: {event.get('file')}"
    return ''


class JobPanel:
    def __init__(self, parent, app, accent, primary_text, on_primary):
        self.app = app
        self.accent = accent
        self.primary_text = primary_text
        self.on_primary = on_primary
        self.job = None
        self.total = 0
        self.done = 0
        self._offset = 0
        self._anim = 0
        self._done_event = None
        self._stop_asked = False
        self._status_before_pause = None
        self._on_event = None
        self._on_exit = None
        self._extra = []

        self.top = tk.Frame(parent, bg=theme.BG_DARK)
        self.top.pack(fill='x', side='top')
        self.row = tk.Frame(self.top, bg=theme.BG_DARK)
        self.row.pack(fill='x', padx=20, pady=10)
        primary_fg = 'white' if accent == theme.ACCENT_RED else theme.BG_DARKER
        self.primary = theme.button(self.row, primary_text, self._primary_clicked, primary_fg,
                                    primary_bg=accent, padx=28, font=('Fira Sans', 10, 'bold'))
        self.primary.pack(side='left', padx=(0, 10))
        self.stop_btn = theme.button(self.row, 'STOP', self._stop_clicked, theme.ACCENT_RED)

        self.bottom = tk.Frame(parent, bg=theme.BG_DARK)
        self.bottom.pack(fill='x', side='bottom')
        self.bar = tk.Canvas(self.bottom, height=20, bg=theme.BG_DARK, highlightthickness=0)
        self.bar.pack(fill='x', padx=20, pady=(6, 2))
        tk.Label(self.bottom, text='ACTIVITY LOG', font=('Fira Mono', 9),
                 bg=theme.BG_DARK, fg=theme.TEXT_SECONDARY).pack(anchor='w', padx=20)
        log_frame = tk.Frame(self.bottom, bg=theme.BG_DARKER)
        log_frame.pack(fill='x', padx=20, pady=(2, 10))
        scroll = tk.Scrollbar(log_frame, orient='vertical')
        scroll.pack(side='right', fill='y')
        self.log = tk.Text(log_frame, height=7, bg=theme.BG_DARKER, fg=theme.TEXT_SECONDARY,
                           font=('Fira Mono', 9), relief='flat', bd=0, highlightthickness=0, wrap='none', padx=10, pady=6,
                           yscrollcommand=scroll.set, state='disabled')
        self.log.pack(side='left', fill='x', expand=True)
        scroll.config(command=self.log.yview)

    @property
    def busy(self):
        return self.job is not None

    def add_button(self, text, command, fg):
        btn = theme.button(self.row, text, command, fg)
        btn.pack(side='left', padx=4)
        self._extra.append(btn)
        return btn

    def log_line(self, text):
        if not text:
            return
        self.log.configure(state='normal')
        self.log.insert('end', text + '\n')
        lines = int(self.log.index('end-1c').split('.')[0])
        if lines > LOG_LIMIT:
            self.log.delete('1.0', f'{lines - LOG_LIMIT}.0')
        self.log.configure(state='disabled')
        self.log.see('end')

    def clear_log(self):
        self.log.configure(state='normal')
        self.log.delete('1.0', 'end')
        self.log.configure(state='disabled')

    def run(self, job, on_event=None, on_exit=None):
        if self.job is not None:
            return False
        self.total = 0
        self.done = 0
        self._offset = 0
        self._done_event = None
        self._stop_asked = False
        self._on_event = on_event
        self._on_exit = on_exit
        try:
            job.start()
        except OSError as e:
            self.log_line(f'Could not start: {e}')
            return False
        self.job = job
        self._set_controls()
        self._tick()
        return True

    def stop_now(self):
        if self.job is not None:
            self._stop_asked = True
            self.job.stop()

    def _set_controls(self):
        running = self.job is not None
        if running:
            text = 'RESUME' if self.job.paused else 'PAUSE'
            self.primary.configure(text=text)
            self.stop_btn.pack(side='left', padx=4, after=self.primary)
        else:
            self.primary.configure(text=self.primary_text)
            self.stop_btn.pack_forget()
        for btn in self._extra:
            btn.configure(state='disabled' if running else 'normal')

    def _primary_clicked(self):
        job = self.job
        if job is None:
            self.on_primary()
            return
        if job.paused:
            job.resume()
            if self._status_before_pause:
                self.app.set_status(self._status_before_pause)
        else:
            self._status_before_pause = self.app.status_var.get()
            job.pause()
            if job.paused:
                self.app.set_status('Paused', theme.WARNING)
        self._set_controls()
        self._draw()

    def _stop_clicked(self):
        if self.job is None:
            return
        title, message = STOP_COPY.get(self.job.action, ('Stop?', 'The running task will end.'))
        if not self.app.dialogs.confirm(title, message, yes='Stop', no='Keep going', danger=True):
            return
        if self.job is None or not self.job.running:
            return
        self._stop_asked = True
        self.job.stop()
        self._set_controls()
        self.app.set_status('Stopping...', theme.TEXT_SECONDARY)

    def _tick(self):
        job = self.job
        if job is None:
            return
        for ev in job.poll_events():
            if ev.get('event') == 'exit':
                self._finish(ev.get('code', 1))
                return
            try:
                self._handle(ev)
            except Exception as e:
                self.log_line(f'Display error: {e}')
        self._draw()
        self.top.after(POLL_MS, self._tick)

    def _handle(self, ev):
        kind = ev.get('event')
        if kind == 'total':
            self._offset = self.total
            self.total += int(ev.get('count', 0))
            self.done = self._offset
        elif kind == 'progress':
            self.done = self._offset + int(ev.get('done', 0))
        elif kind == 'done':
            self._done_event = ev
        self.log_line(describe(ev))
        if self._on_event:
            self._on_event(ev)

    def _finish(self, code):
        done = self._done_event
        stopped = bool(done.get('stopped')) if done else self._stop_asked
        self.job = None
        self._status_before_pause = None
        self._set_controls()
        self.bar.delete('all')
        if self._on_exit:
            self._on_exit(code, stopped)

    def _draw(self):
        c = self.bar
        c.delete('all')
        if self.job is None:
            return
        w = c.winfo_width()
        h = int(c.cget('height'))
        if w < 2 * BAR_HEIGHT:
            return
        y0 = (h - BAR_HEIGHT) // 2
        y1 = y0 + BAR_HEIGHT
        _pill(c, 0, y0, w, y1, theme.BG_DARKER)
        paused = self.job.paused
        color = theme.WARNING if paused else self.accent
        if self.total > 0:
            fill = max(BAR_HEIGHT, int(w * min(1.0, self.done / self.total)))
            _pill(c, 0, y0, fill, y1, color)
        else:
            seg = max(BAR_HEIGHT, w // 4)
            pos = int((w - seg) * (0.5 + 0.5 * math.sin(math.radians(self._anim))))
            _pill(c, pos, y0, pos + seg, y1, color)
            if not paused:
                self._anim = (self._anim + self._anim_step()) % 360

    def _anim_step(self):
        try:
            speed = max(8, min(100, int(self.app.settings.get('loader_speed_ms', 16))))
        except (TypeError, ValueError):
            speed = 16
        return 6 * POLL_MS / speed
