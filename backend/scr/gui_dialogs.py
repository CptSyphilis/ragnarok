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
    from . import gui_theme
except ImportError:
    import gui_theme


class Dialogs:
    def __init__(self, root):
        self.root = root
        gui_theme.apply_to(self)

    def _dialog(self, title, message, *, buttons=(('OK', True, True),), cancel_value=None,
                accent=None, entry_show=None):
        try:
            parent = self.root.focus_get().winfo_toplevel()
            if not (parent.winfo_exists() and parent.winfo_viewable()):
                parent = self.root
        except Exception:
            parent = self.root
        accent = accent or self.accent_blue
        result = {'value': cancel_value}

        win = tk.Toplevel(parent)
        win.withdraw()
        win.title(title)
        win.configure(bg=self.bg_panel, highlightthickness=1, highlightbackground=self.border_color)
        win.resizable(False, False)
        win.transient(parent)

        tk.Frame(win, bg=accent, height=3).pack(fill='x')
        body = tk.Frame(win, bg=self.bg_panel)
        body.pack(fill='both', expand=True, padx=28, pady=(22, 20))
        tk.Label(body, text=title, font=('Fira Sans', 14, 'bold'),
                 bg=self.bg_panel, fg=self.text_primary,
                 anchor='w', justify='left').pack(fill='x')
        tk.Label(body, text=message, font=('Fira Sans', 10),
                 bg=self.bg_panel, fg=self.text_secondary,
                 anchor='w', justify='left', wraplength=440).pack(fill='x', pady=(10, 0))

        entry = None
        if entry_show is not None:
            entry = tk.Entry(body, show=entry_show, font=('Fira Sans', 11),
                             bg=self.bg_darker, fg=self.text_primary,
                             insertbackground=self.text_primary, relief='flat',
                             highlightthickness=1, highlightbackground=self.border_color,
                             highlightcolor=accent)
            entry.pack(fill='x', pady=(14, 0), ipady=6)

        footer = tk.Frame(win, bg=self.bg_darker)
        footer.pack(fill='x')
        inner = tk.Frame(footer, bg=self.bg_darker)
        inner.pack(side='right', padx=20, pady=14)

        def _close(value):
            if entry is not None and value is not cancel_value:
                value = entry.get()
            result['value'] = value
            win.grab_release()
            win.destroy()

        primary_value = cancel_value
        for label, value, primary in buttons:
            if primary:
                primary_value = value
                fg = 'white' if accent == self.accent_red else self.bg_darker
                bg, active = accent, accent
            else:
                fg, bg, active = self.text_primary, self.bg_panel_hover, self.border_color
            tk.Button(inner, text=label.upper(), command=lambda v=value: _close(v),
                      bg=bg, fg=fg, activebackground=active, activeforeground=fg,
                      relief='flat', bd=0, padx=20, pady=9,
                      font=('Fira Sans', 9, 'bold'), cursor='hand2').pack(side='left', padx=(10, 0))

        win.protocol('WM_DELETE_WINDOW', lambda: _close(cancel_value))
        win.bind('<Escape>', lambda e: _close(cancel_value))
        win.bind('<Return>', lambda e: _close(primary_value))

        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - w) // 2)
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - h) // 3)
        win.geometry(f'+{x}+{y}')
        win.deiconify()
        try:
            win.wait_visibility()
            win.grab_set()
        except Exception:
            pass
        (entry or win).focus_set()
        self.root.wait_window(win)
        return result['value']

    def info(self, title, message):
        self._dialog(title, message)

    def error(self, title, message):
        self._dialog(title, message, accent=self.accent_red)

    def confirm(self, title, message, yes='Continue', no='Cancel', danger=False):
        return bool(self._dialog(title, message,
                                 buttons=((no, False, False), (yes, True, True)),
                                 cancel_value=False,
                                 accent=self.accent_red if danger else self.accent_blue))

    def ask_password(self, title, message):
        return self._dialog(title, message,
                            buttons=(('Cancel', None, False), ('OK', True, True)),
                            entry_show='•')

    def show_eula(self):
        eula_text = (
            "This tool can modify files and system state. By using it, you agree to:\n\n"
            "•  Keep current backups of important data.\n"
            "•  Review and understand actions before proceeding.\n"
            "•  Use the software responsibly, lawfully, and at your own risk.\n\n"
            "No warranty is provided. The authors are not liable for data loss, "
            "damage, or misuse. See the README for details."
        )
        self.info('Responsible use and EULA', eula_text)
