import json
import sys
from pathlib import Path

try:
    import tkinter as tk
    HAVE_TK = True
except Exception:
    tk = None
    HAVE_TK = False

try:
    from PIL import Image, ImageTk, ImageDraw
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

BASE = Path(__file__).parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

try:
    from . import gui_theme, gui_settings
    from .pathmanager import LOGS_DIR, SETTINGS_FILE, ASSETS_DIR, load_settings
except ImportError:
    import gui_theme
    import gui_settings
    from pathmanager import LOGS_DIR, SETTINGS_FILE, ASSETS_DIR, load_settings

BG_IMAGE = ASSETS_DIR / 'gui.png'
LOGS_DIR.mkdir(parents=True, exist_ok=True)

if HAVE_TK:
    try:
        from .gui_dialogs import Dialogs
        from .page_scanner import ScannerPage
        from .page_cleaner import CleanerPage
        from .page_reports import ReportsPage
        from .page_encrypt import EncryptPage
        from .page_decrypt import DecryptPage
    except ImportError:
        from gui_dialogs import Dialogs
        from page_scanner import ScannerPage
        from page_cleaner import CleanerPage
        from page_reports import ReportsPage
        from page_encrypt import EncryptPage
        from page_decrypt import DecryptPage

    PAGES = [ScannerPage, CleanerPage, ReportsPage, EncryptPage, DecryptPage]

    class RagnarokGUI(tk.Tk):
        def __init__(self):
            super().__init__(className='Ragnarok')
            self.withdraw()
            self.title('Ragnarok Scanner')
            self.geometry('1200x750')
            self.settings = load_settings()
            self.bg_image = None
            self.bg_label = None
            self.current = None
            self.frames = {}
            gui_theme.apply_to(self)
            self.dialogs = Dialogs(self)
            self.pages = {cls.key: cls(self) for cls in PAGES}
            self.configure(bg=gui_theme.BG_DARK)
            self.option_add('*Button.highlightThickness', 0)
            try:
                try:
                    from .splash import Splash
                except ImportError:
                    from splash import Splash
                Splash(self, BG_IMAGE, self.settings).show_and_then_init(self._init_after_splash)
            except Exception:
                self._init_after_splash()
            self.protocol('WM_DELETE_WINDOW', self._on_close)

        def _init_after_splash(self):
            self.create_widgets()
            self.setup_background()
            self.bind('<Configure>', self.on_resize)
            self.show_page(PAGES[0].key)
            try:
                self.deiconify()
            except Exception:
                pass

        def create_widgets(self):
            sidebar = tk.Frame(self, bg=gui_theme.BG_DARKER, width=220)
            sidebar.pack(side='left', fill='y')
            sidebar.pack_propagate(False)
            logo = tk.Frame(sidebar, bg=gui_theme.BG_DARKER, height=110)
            logo.pack(fill='x')
            logo.pack_propagate(False)
            tk.Label(logo, text='RAGNAROK SCANNER', font=('Fira Sans', 13, 'bold'),
                     bg=gui_theme.BG_DARKER, fg=gui_theme.TEXT_PRIMARY).pack(pady=(28, 0))
            tk.Label(logo, text='Signature-based malware scanner', font=('Fira Sans', 8),
                     bg=gui_theme.BG_DARKER, fg=gui_theme.TEXT_SECONDARY).pack(pady=(2, 6))
            tk.Frame(sidebar, bg=gui_theme.BORDER, height=1).pack(fill='x')

            self.nav_buttons = {}
            for page in self.pages.values():
                row = tk.Frame(sidebar, bg=gui_theme.BG_DARKER)
                row.pack(fill='x', pady=1)
                tk.Frame(row, bg=page.accent, width=4).pack(side='left', fill='y')
                btn = tk.Button(row, text=page.title, command=lambda k=page.key: self.show_page(k),
                                bg=gui_theme.BG_DARKER, fg=gui_theme.TEXT_PRIMARY, relief='flat', bd=0,
                                padx=20, pady=14, font=('Fira Sans', 10), anchor='w', cursor='hand2',
                                activebackground=gui_theme.BG_PANEL_HOVER)
                btn.pack(side='left', fill='x', expand=True)
                self.nav_buttons[page.key] = btn

            tk.Frame(sidebar, bg=gui_theme.BG_DARKER).pack(fill='both', expand=True)
            tk.Frame(sidebar, bg=gui_theme.BORDER, height=1).pack(fill='x')
            tk.Button(sidebar, text='Settings', command=self.open_settings, bg=gui_theme.BG_DARKER,
                      fg=gui_theme.TEXT_SECONDARY, relief='flat', bd=0, padx=20, pady=14,
                      font=('Fira Sans', 9), anchor='w', cursor='hand2').pack(fill='x')

            main = tk.Frame(self, bg=gui_theme.BG_DARK)
            main.pack(side='left', fill='both', expand=True)
            self.accent_line = tk.Frame(main, bg=gui_theme.ACCENT_RED, height=3)
            self.accent_line.pack(fill='x')

            status_bar = tk.Frame(main, bg=gui_theme.BG_PANEL, height=35)
            status_bar.pack(fill='x', side='bottom')
            status_bar.pack_propagate(False)
            tk.Frame(status_bar, bg=gui_theme.BORDER, height=1).pack(fill='x', side='top')
            self.status_var = tk.StringVar(value='Ready')
            self.status_label = tk.Label(status_bar, textvariable=self.status_var, font=('Fira Sans', 10, 'bold'),
                                         bg=gui_theme.BG_PANEL, fg=gui_theme.TEXT_PRIMARY)
            self.status_label.pack(side='right', padx=20, pady=8)

            self.page_host = tk.Frame(main, bg=gui_theme.BG_DARK)
            self.page_host.pack(fill='both', expand=True)

        def set_status(self, text, color=None):
            self.status_var.set(text)
            self.status_label.configure(fg=color or gui_theme.TEXT_PRIMARY)

        def show_page(self, key):
            page = self.pages[key]
            if self.current == key:
                return
            if self.current is not None:
                self.frames[self.current].pack_forget()
                self.pages[self.current].on_hide()
            if key not in self.frames:
                self.frames[key] = page.build(self.page_host)
            self.frames[key].pack(fill='both', expand=True)
            self.current = key
            for name, btn in self.nav_buttons.items():
                if name == key:
                    btn.configure(bg=gui_theme.BG_PANEL, fg=page.accent, font=('Fira Sans', 10, 'bold'))
                else:
                    btn.configure(bg=gui_theme.BG_DARKER, fg=gui_theme.TEXT_PRIMARY, font=('Fira Sans', 10))
            self.accent_line.configure(bg=page.accent)
            page.on_show()

        def ensure_consent(self) -> bool:
            if self.settings.get('consent_accepted', False):
                return True
            msg = ("This tool can modify files and system state.\n\n"
                   "By continuing you confirm that you have backups, understand the risks, "
                   "and agree to use this software responsibly and in accordance with all applicable laws.")
            if not self.dialogs.confirm('Responsible use', msg, yes='I agree', no='Decline', danger=True):
                self.set_status('Cancelled: terms not accepted')
                return False
            self.settings['consent_accepted'] = True
            try:
                current = load_settings()
                current['consent_accepted'] = True
                SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
                SETTINGS_FILE.write_text(json.dumps(current, indent=2), encoding='utf-8')
            except OSError:
                pass
            return True

        def open_settings(self):
            gui_settings.open_settings(self, self.dialogs, self.settings, self._on_settings_saved)

        def _on_settings_saved(self, new_settings):
            self.settings = new_settings

        def setup_background(self):
            if not HAVE_PIL or not BG_IMAGE.exists():
                return
            self.bg_label = tk.Label(self, bg=gui_theme.BG_DARK)
            self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)
            self.bg_label.lower()
            self.update_background()

        def on_resize(self, event=None):
            if event is not None and event.widget is not self:
                return
            if hasattr(self, '_resize_after_id'):
                self.after_cancel(self._resize_after_id)
            self._resize_after_id = self.after(100, self.update_background)

        def update_background(self):
            if not HAVE_PIL or not BG_IMAGE.exists() or self.bg_label is None:
                return
            try:
                w = max(800, self.winfo_width())
                h = max(600, self.winfo_height())
                img = Image.open(str(BG_IMAGE)).convert('RGBA').resize((w, h), Image.Resampling.LANCZOS)
                img = Image.alpha_composite(img, Image.new('RGBA', img.size, (0, 0, 0, 160)))
                mask = Image.new('L', (w, h), 0)
                ImageDraw.Draw(mask).rounded_rectangle([(0, 0), (w, h)], radius=32, fill=255)
                img.putalpha(mask)
                self.bg_image = ImageTk.PhotoImage(img)
                self.bg_label.config(image=self.bg_image)
            except Exception:
                pass

        def _on_close(self):
            for page in self.pages.values():
                if page.busy:
                    page.panel.stop_now()
            try:
                self.destroy()
            except Exception:
                pass

else:
    class RagnarokGUI:
        def __init__(self):
            print('tkinter not available in this environment. GUI disabled.')

        def mainloop(self):
            print('Exiting (no GUI).')


if __name__ == '__main__':
    app = RagnarokGUI()
    try:
        app.mainloop()
    except KeyboardInterrupt:
        pass
