import sys
import threading
import subprocess
import json
import math
import os
import signal
import tempfile
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import ttk, filedialog
    HAVE_TK = True
except Exception:
    tk = None
    ttk = None
    filedialog = None
    HAVE_TK = False

try:
    from PIL import Image, ImageTk, ImageDraw, ImageFilter, ImageFont
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

BASE = Path(__file__).parent
CORE = BASE / 'core.py'
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

try:
    from .pathmanager import LOGS_DIR as LOGS, SETTINGS_FILE, ASSETS_DIR
    from .clamav_scan import clamscan_available
except ImportError:
    from pathmanager import LOGS_DIR as LOGS, SETTINGS_FILE, ASSETS_DIR
    from clamav_scan import clamscan_available
BG_IMAGE = ASSETS_DIR / 'gui.png'

try:
    from .core import quarantine_files as _quarantine_files
except ImportError:
    from core import quarantine_files as _quarantine_files

MATCHES_FILE = LOGS / 'last_scan_matches.json'

try:
    from .encrypter import encrypt_path as _encrypt_path
except ImportError:
    try:
        from encrypter import encrypt_path as _encrypt_path
    except Exception:
        _encrypt_path = None
except Exception:
    _encrypt_path = None
try:
    from .decrypter import run_decryption as _run_decryption
except ImportError:
    try:
        from decrypter import run_decryption as _run_decryption
    except Exception:
        _run_decryption = None
except Exception:
    _run_decryption = None

LOGS.mkdir(parents=True, exist_ok=True)


def read_settings():
    try:
        if SETTINGS_FILE.exists():
            content = SETTINGS_FILE.read_text(encoding='utf-8')
            if len(content) > 1024 * 1024:
                return {}
            return json.loads(content)
        return {}
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}
    except Exception:
        return {}


if HAVE_TK:
    class RagnarokGUI(tk.Tk):
        def __init__(self):
            super().__init__(className='Ragnarok')
            self.withdraw()
            self.title('Ragnarok Scanner')
            self.geometry('1200x750')
            self.settings = read_settings()
            self.scanned_count = 0
            self.match_count = 0
            self.current_view = 'scan'
            self.is_scanning = False
            self.scan_proc = None
            self.scan_paused = False
            self.scan_stopped = False
            self.scan_status = 'Scanning...'
            self.last_matches = None
            self.loader_angle = 0
            self.loader_speed_ms = max(8, min(100, int(self.settings.get('loader_speed_ms', 16))))
            self.bg_image = None
            self.bg_label = None
            self.progress_total = 0
            self.log_entries: list[dict] = []
            self.log_entry_map: dict[str, dict] = {}
            self.last_process_args: list[str] | None = None
            self.selected_log_entry = None
            self.bg_dark = '#14171c'
            self.bg_darker = '#0d0f13'
            self.bg_panel = '#1b1f26'
            self.bg_panel_hover = '#242932'
            self.border_color = '#2c313b'
            self.accent_red = '#e2596b'
            self.accent_blue = '#5fd0c0'
            self.accent_green = '#6cce85'
            self.accent_purple = '#9d8cff'
            self.text_primary = '#eef0f4'
            self.text_secondary = '#8e95a3'
            self.tab_colors = {
                'scan': self.accent_red,
                'reports': self.accent_purple,
                'encrypt': self.accent_blue,
                'decrypt': self.accent_green,
            }

            self.configure(bg=self.bg_dark)
            self.option_add('*Button.highlightThickness', 0)
            try:
                try:
                    from .splash import Splash
                except ImportError:
                    from splash import Splash
                Splash(self, BG_IMAGE, self.settings).show_and_then_init(self._splash_init_callback)
            except Exception:
                self._splash_init_callback()
            try:
                self.protocol('WM_DELETE_WINDOW', self._on_close)
            except Exception:
                pass

        def _splash_init_callback(self):
            self.create_widgets()
            self.setup_background()
            self.bind('<Configure>', self.on_resize)
            try:
                self.deiconify()
            except Exception:
                pass

        def create_widgets(self):
            sidebar = tk.Frame(self, bg=self.bg_darker, width=220)
            sidebar.pack(side='left', fill='y')
            sidebar.pack_propagate(False)
            
            logo_frame = tk.Frame(sidebar, bg=self.bg_darker, height=110)
            logo_frame.pack(fill='x')
            logo_frame.pack_propagate(False)

            tk.Label(logo_frame, text='RAGNAROK SCANNER',
                    font=('Fira Sans', 13, 'bold'),
                    bg=self.bg_darker, fg=self.text_primary).pack(pady=(28, 0))
            tk.Label(logo_frame, text='Signature-based malware scanner',
                    font=('Fira Sans', 8),
                    bg=self.bg_darker, fg=self.text_secondary).pack(pady=(2, 6))
            
            tk.Frame(sidebar, bg=self.border_color, height=1).pack(fill='x')
            
            nav_items = [
                ('Scanner', 'scan'),
                ('Reports', 'reports'),
                ('Encrypt', 'encrypt'),
                ('Decrypt', 'decrypt')
            ]
            
            self.nav_buttons = {}
            for text, view in nav_items:
                row = tk.Frame(sidebar, bg=self.bg_darker)
                row.pack(fill='x', pady=1)
                tk.Frame(row, bg=self.tab_colors[view], width=4).pack(side='left', fill='y')
                btn = tk.Button(row, text=text,
                               command=lambda v=view: self.show_view(v),
                               bg=self.bg_darker,
                               fg=self.text_primary,
                               relief='flat', bd=0, padx=20, pady=14,
                               font=('Fira Sans', 10),
                               anchor='w',
                               cursor='hand2',
                               activebackground=self.bg_panel_hover)
                btn.pack(side='left', fill='x', expand=True)
                self.nav_buttons[view] = btn
            
            tk.Frame(sidebar, bg=self.bg_darker).pack(fill='both', expand=True)
            tk.Frame(sidebar, bg=self.border_color, height=1).pack(fill='x')
            
            settings_btn = tk.Button(sidebar, text='Settings',
                                    command=self.open_settings,
                                    bg=self.bg_darker, fg=self.text_secondary,
                                    relief='flat', bd=0, padx=20, pady=14,
                                    font=('Fira Sans', 9),
                                    anchor='w', cursor='hand2')
            settings_btn.pack(fill='x')
            
            main = tk.Frame(self, bg=self.bg_dark)
            main.pack(side='left', fill='both', expand=True)
            
            self.scan_targets = None

            self.accent_line = tk.Frame(main, bg=self.tab_colors['scan'], height=3)
            self.accent_line.pack(fill='x')

            action_bar = tk.Frame(main, bg=self.bg_dark, height=60)
            action_bar.pack(fill='x', padx=2)
            action_bar.pack_propagate(False)
            
            action_inner = tk.Frame(action_bar, bg=self.bg_dark)
            action_inner.pack(fill='x', padx=20, pady=10)
            
            self.primary_action_btn = tk.Button(action_inner, text='START SCAN',
                                command=self.run_scan,
                                bg=self.accent_red, fg='white',
                                relief='flat', bd=0, padx=28, pady=10,
                                font=('Fira Sans', 10, 'bold'),
                                cursor='hand2')
            self.primary_action_btn.pack(side='left', padx=(0, 10))

            demo_btn = tk.Button(action_inner, text='RUN DEMO SCAN',
                                command=self.run_demo_scan,
                                bg=self.bg_panel, fg=self.accent_green,
                                relief='flat', bd=0, padx=16, pady=10,
                                font=('Fira Sans', 9, 'bold'),
                                cursor='hand2',
                                highlightbackground=self.border_color,
                                highlightthickness=1)
            demo_btn.pack(side='left', padx=4)

            self.pick_menu = tk.Menu(self, tearoff=0, bg=self.bg_panel, fg=self.text_primary,
                                     activebackground=self.bg_panel_hover, activeforeground=self.text_primary,
                                     relief='flat', bd=1, font=('Fira Sans', 10))
            self.pick_menu.add_command(label='Choose folder...', command=self.run_folder_scan)
            self.pick_menu.add_command(label='Choose files...', command=self.run_files_scan)
            self.pick_btn = tk.Button(action_inner, text='SCAN SELECTED FOLDER/FILES',
                                      command=self._open_pick_menu,
                                      bg=self.bg_panel, fg=self.text_primary,
                                      relief='flat', bd=0, padx=16, pady=10,
                                      font=('Fira Sans', 9, 'bold'), cursor='hand2',
                                      highlightbackground=self.border_color, highlightthickness=1)
            self.pick_btn.pack(side='left', padx=4, before=demo_btn)

            for text, cmd, color in [
                ('MOVE TO QUARANTINE', self.run_quarantine, self.accent_blue),
                ('REMOVE THREATS', self.run_delete, self.text_secondary)
            ]:
                btn = tk.Button(action_inner, text=text, command=cmd,
                               bg=self.bg_panel, fg=color,
                               relief='flat', bd=0, padx=20, pady=10,
                               font=('Fira Sans', 9, 'bold'),
                               cursor='hand2',
                               highlightbackground=self.border_color,
                               highlightthickness=1)
                btn.pack(side='left', padx=4)

            self.stop_btn = tk.Button(action_inner, text='STOP', command=self.stop_scan,
                                      bg=self.bg_panel, fg=self.accent_red,
                                      activebackground=self.bg_panel_hover, activeforeground=self.accent_red,
                                      relief='flat', bd=0, padx=20, pady=10,
                                      font=('Fira Sans', 9, 'bold'), cursor='hand2',
                                      highlightbackground=self.border_color, highlightthickness=1)

            hub_frame = tk.Frame(main, bg=self.bg_panel, highlightbackground=self.border_color,
                                 highlightthickness=1)
            hub_frame.pack(fill='both', expand=True, padx=2, pady=2)

            hub_inner = tk.Frame(hub_frame, bg=self.bg_panel)
            hub_inner.pack(expand=True)
            self.hub_inner = hub_inner
            self.reports_panel = tk.Frame(hub_frame, bg=self.bg_panel)

            metrics_frame = tk.Frame(hub_inner, bg=self.bg_panel)
            metrics_frame.pack(pady=(18, 6))

            self.scanned_var = tk.StringVar(value='0')
            self.match_var = tk.StringVar(value='0')

            tk.Label(metrics_frame, text='FILES CHECKED',
                     font=('Fira Mono', 9), bg=self.bg_panel, fg=self.text_secondary).pack(side='left', padx=(0, 6))
            tk.Label(metrics_frame, textvariable=self.scanned_var,
                     font=('Fira Mono', 11, 'bold'), bg=self.bg_panel, fg=self.accent_blue).pack(side='left', padx=(0, 26))

            tk.Label(metrics_frame, text='THREATS FOUND',
                     font=('Fira Mono', 9), bg=self.bg_panel, fg=self.text_secondary).pack(side='left', padx=(0, 6))
            tk.Label(metrics_frame, textvariable=self.match_var,
                     font=('Fira Mono', 11, 'bold'), bg=self.bg_panel, fg=self.accent_red).pack(side='left')

            status_bar = tk.Frame(main, bg=self.bg_panel, height=35)
            status_bar.pack(fill='x', side='bottom')
            status_bar.pack_propagate(False)
            
            tk.Frame(status_bar, bg=self.border_color, height=1).pack(fill='x', side='top')
            
            progress_container = tk.Frame(status_bar, bg=self.bg_panel, height=24)
            progress_container.pack(side='left', fill='x', expand=True, padx=20, pady=8)
            
            self.loader_canvas = tk.Canvas(progress_container, width=300, height=20, 
                                          bg=self.bg_panel, highlightthickness=0)
            self.loader_canvas.pack(expand=True)
            
            self.status_var = tk.StringVar(value='Ready')
            self.status_label = tk.Label(status_bar, textvariable=self.status_var,
                font=('Segoe UI Semibold', 10), bg=self.bg_panel, fg=self.text_primary)
            self.status_label.pack(side='right', padx=20, pady=8)

            self._apply_tab_colors(self.current_view)

        def setup_background(self):
            if not HAVE_PIL or not BG_IMAGE.exists():
                return
            
            self.bg_label = tk.Label(self, bg=self.bg_dark)
            self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)
            self.bg_label.lower()
            
            self.update_background()
        
        def on_resize(self, event=None):
            if hasattr(self, '_resize_after_id'):
                self.after_cancel(self._resize_after_id)
            self._resize_after_id = self.after(100, self.update_background)
        
        def update_background(self):
            if not HAVE_PIL or not BG_IMAGE.exists() or not hasattr(self, 'bg_label'):
                return
            
            try:
                w = max(800, self.winfo_width())
                h = max(600, self.winfo_height())
                
                img = Image.open(str(BG_IMAGE)).convert('RGBA')
                img = img.resize((w, h), Image.Resampling.LANCZOS)

                overlay = Image.new('RGBA', img.size, (0, 0, 0, 160))
                img = Image.alpha_composite(img, overlay)

                radius = 32
                mask = Image.new('L', (w, h), 0)
                draw = ImageDraw.Draw(mask)
                draw.rounded_rectangle([(0, 0), (w, h)], radius=radius, fill=255)
                feather = Image.new('L', (w, h), 0)
                feather_draw = ImageDraw.Draw(feather)
                feather_draw.rounded_rectangle([(4, 4), (w-4, h-4)], radius=radius, fill=255)
                mask = Image.alpha_composite(Image.merge('RGBA', [mask, mask, mask, mask]), Image.merge('RGBA', [feather, feather, feather, feather])).split()[3]
                img.putalpha(mask)
                
                self.bg_image = ImageTk.PhotoImage(img)
                self.bg_label.config(image=self.bg_image)
            except Exception:
                pass
        
        def _draw_pill(self, canvas, x0, y0, x1, y1, fill):
            r = (y1 - y0) / 2
            if x1 - x0 < 1:
                return
            if x1 - x0 < 2 * r:
                x1 = x0 + 2 * r
            canvas.create_oval(x0, y0, x0 + 2 * r, y1, fill=fill, outline='')
            canvas.create_oval(x1 - 2 * r, y0, x1, y1, fill=fill, outline='')
            canvas.create_rectangle(x0 + r, y0, x1 - r, y1, fill=fill, outline='')

        def draw_loader(self):
            if not self.is_scanning:
                self.loader_canvas.delete('all')
                return

            self.loader_canvas.delete('all')

            canvas_w = int(self.loader_canvas.cget('width'))
            canvas_h = int(self.loader_canvas.cget('height'))

            bar_height = 10
            y_bar = (canvas_h - bar_height) // 2

            self._draw_pill(self.loader_canvas, 0, y_bar, canvas_w, y_bar + bar_height, self.bg_darker)

            bar_color = '#f0ad4e' if self.scan_paused else self.accent_blue
            total = getattr(self, 'progress_total', 0) or 0
            scanned = self.scanned_count
            if total > 0:
                pct = max(0.0, min(1.0, scanned / total))
                fill_w = max(bar_height, int(pct * canvas_w))
                self._draw_pill(self.loader_canvas, 0, y_bar, fill_w, y_bar + bar_height, bar_color)
            else:
                seg_w = max(bar_height, canvas_w // 4)
                span = canvas_w - seg_w
                pos = int(span * (0.5 + 0.5 * math.sin(math.radians(self.loader_angle)))) if span > 0 else 0
                self._draw_pill(self.loader_canvas, pos, y_bar, pos + seg_w, y_bar + bar_height, bar_color)

            if not self.scan_paused:
                self.loader_angle = (self.loader_angle + 6) % 360

            if self.is_scanning:
                self.after(self.loader_speed_ms, self.draw_loader)
        
        def ensure_consent(self) -> bool:
            try:
                accepted = bool(self.settings.get('consent_accepted', False))
            except Exception:
                accepted = False
            if accepted:
                return True

            msg = (
                "This tool can modify files and system state.\n\n"
                "By continuing you confirm that you have backups, understand the risks, "
                "and agree to use this software responsibly and in accordance with all applicable laws."
            )
            if self._confirm('Responsible use', msg, yes='I agree', no='Decline', danger=True):
                try:
                    self.settings['consent_accepted'] = True
                    try:
                        current = json.loads(SETTINGS_FILE.read_text(encoding='utf-8')) if SETTINGS_FILE.exists() else {}
                    except Exception:
                        current = {}
                    current.update(self.settings)
                    SETTINGS_FILE.write_text(json.dumps(current, indent=2), encoding='utf-8')
                except Exception:
                    pass
                return True
            self.status_var.set('Cancelled: terms not accepted')
            return False

        def _dialog(self, title, message, *, buttons=(('OK', True, True),), cancel_value=None,
                    accent=None, entry_show=None):
            try:
                parent = self.focus_get().winfo_toplevel()
                if not (parent.winfo_exists() and parent.winfo_viewable()):
                    parent = self
            except Exception:
                parent = self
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
            self.wait_window(win)
            return result['value']

        def _info(self, title, message):
            self._dialog(title, message)

        def _error(self, title, message):
            self._dialog(title, message, accent=self.accent_red)

        def _confirm(self, title, message, yes='Continue', no='Cancel', danger=False):
            return bool(self._dialog(title, message,
                                     buttons=((no, False, False), (yes, True, True)),
                                     cancel_value=False,
                                     accent=self.accent_red if danger else self.accent_blue))

        def _ask_password(self, title, message):
            return self._dialog(title, message,
                                buttons=(('Cancel', None, False), ('OK', True, True)),
                                entry_show='•')

        def _apply_tab_colors(self, view):
            color = self.tab_colors.get(view, self.accent_red)
            for name, btn in getattr(self, 'nav_buttons', {}).items():
                if name == view:
                    btn.configure(bg=self.bg_panel, fg=color, font=('Fira Sans', 10, 'bold'))
                else:
                    btn.configure(bg=self.bg_darker, fg=self.text_primary, font=('Fira Sans', 10))
            if hasattr(self, 'accent_line'):
                self.accent_line.configure(bg=color)
            if hasattr(self, 'primary_action_btn'):
                fg = 'white' if view == 'scan' else self.bg_darker
                self.primary_action_btn.configure(bg=color, fg=fg, activebackground=color, activeforeground=fg)

        def show_view(self, view):
            self.current_view = view
            self._apply_tab_colors(view)

            if hasattr(self, 'reports_panel'):
                if view == 'reports':
                    self.hub_inner.pack_forget()
                    self.reports_panel.pack(fill='both', expand=True, padx=20, pady=20)
                else:
                    self.reports_panel.pack_forget()
                    self.hub_inner.pack(expand=True)

            if hasattr(self, 'primary_action_btn'):
                if view == 'scan':
                    self._update_scan_controls()
                    self._reset_log_entries()
                    if hasattr(self, 'output_header_label'):
                        self.output_header_label.config(text='ACTIVITY LOG')
                elif view == 'encrypt':
                    self.primary_action_btn.configure(text='PROTECT FILES', command=self.run_encrypt)
                    self._reset_log_entries()
                    if hasattr(self, 'output_header_label'):
                        self.output_header_label.config(text='ENCRYPTION PROGRESS')
                elif view == 'decrypt':
                    self.primary_action_btn.configure(text='RESTORE FILES', command=self.run_decrypt)
                    self._reset_log_entries()
                    if hasattr(self, 'output_header_label'):
                        self.output_header_label.config(text='DECRYPTION PROGRESS')
                elif view == 'reports':
                    self.primary_action_btn.configure(text='REFRESH LIST', command=self.show_inline_reports)
                    if hasattr(self, 'output_header_label'):
                        self.output_header_label.config(text='SCAN HISTORY')
                    self._reset_log_entries()
                    self.show_inline_reports()
                else:
                    self.primary_action_btn.configure(text='START', command=self.run_scan)
                    self._reset_log_entries()
                    if hasattr(self, 'output_header_label'):
                        self.output_header_label.config(text='ACTIVITY LOG')

        def append_output(self, text, *, event_meta=None):
            if not isinstance(text, str):
                text = str(text)
            if not text.strip():
                return

            meta = self._derive_log_metadata(text)
            if self.last_process_args:
                meta.setdefault('command_args', self.last_process_args)
            if event_meta:
                meta.update(event_meta)

            entry = {'tag': f'log_line_{len(self.log_entries)}', 'text': text, 'meta': meta}
            self.log_entries.append(entry)

        def _derive_log_metadata(self, text):
            meta = {}
            if 'Report written to:' in text:
                try:
                    path_part = text.split('Report written to:', 1)[1].strip()
                    candidate = Path(path_part)
                    if not candidate.exists():
                        alt = LOGS / candidate.name
                        if alt.exists():
                            candidate = alt
                    meta['report_path'] = candidate
                    meta['action'] = 'open_report'
                except Exception:
                    pass
            if text.startswith('Scan finished') or text.startswith('Scan complete'):
                meta['scan_result'] = True
            if 'Match:' in text:
                meta.setdefault('matches', 0)
                meta['matches'] += 1
            if 'SCANNING:' in text:
                meta['status'] = 'scanning'
            return meta

        def _reset_log_entries(self):
            self.log_entries.clear()
            self.log_entry_map.clear()
            self.selected_log_entry = None

        def _open_path(self, path):
            try:
                path = Path(path).resolve()
                if not path.exists():
                    raise FileNotFoundError(path)
                if not path.is_file():
                    raise ValueError(f"Not a regular file: {path}")
                if os.name == 'nt':
                    os.startfile(str(path))
                elif sys.platform == 'darwin':
                    subprocess.Popen(['open', str(path)])
                else:
                    subprocess.Popen(['xdg-open', str(path)])
            except Exception as exc:
                self._error('Could not open file', f'{path}\n\n{exc}')

        def _signal_scan(self, sig):
            try:
                os.killpg(self.scan_proc.pid, sig)
            except Exception:
                self.scan_proc.send_signal(sig)

        def _scan_running(self):
            return self.scan_proc is not None and self.scan_proc.poll() is None

        def _update_scan_controls(self):
            running = self._scan_running() and self.is_scanning
            if self.current_view == 'scan':
                if running:
                    text = 'RESUME' if self.scan_paused else 'PAUSE'
                    self.primary_action_btn.configure(text=text, command=self.toggle_pause)
                else:
                    self.primary_action_btn.configure(text='START SCAN', command=self.run_scan)
            if running:
                self.stop_btn.pack(side='left', padx=4, after=self.primary_action_btn)
            else:
                self.stop_btn.pack_forget()

        def toggle_pause(self):
            if not self._scan_running():
                return
            try:
                if self.scan_paused:
                    self._signal_scan(signal.SIGCONT)
                    self.scan_paused = False
                    self._update_scan_controls()
                    self.status_var.set(self.scan_status)
                    self.status_label.config(fg=self.text_primary)
                    self.append_output('Scan resumed')
                else:
                    self._signal_scan(signal.SIGSTOP)
                    self.scan_paused = True
                    self._update_scan_controls()
                    self.status_var.set('Scan paused')
                    self.status_label.config(fg='#f0ad4e')
                    self.append_output('Scan paused')
            except Exception as e:
                self.append_output(f'Could not pause or resume the scan: {e}')

        def stop_scan(self):
            if not self._scan_running():
                return
            if not self._confirm('Stop scan?',
                                 'The scan will end now and no report will be written for it.',
                                 yes='Stop scan', no='Keep scanning', danger=True):
                return
            if not self._scan_running():
                return
            self.scan_stopped = True
            try:
                self._signal_scan(signal.SIGTERM)
                if self.scan_paused:
                    self._signal_scan(signal.SIGCONT)
            except Exception as e:
                self.append_output(f'Could not stop the scan: {e}')

        def run_process(self, args):
            if self._scan_running():
                self.append_output('A scan is already running.')
                return
            is_scan = len(args) > 1 and args[1] == 'scan'
            if is_scan:
                self.last_matches = None
                try:
                    MATCHES_FILE.unlink()
                except FileNotFoundError:
                    pass
                except Exception as e:
                    self.append_output(f'Could not clear old scan results: {e}')
                args = args + ['--matches-out', str(MATCHES_FILE)]
            self.last_process_args = args[:]
            try:
                proc = subprocess.Popen([sys.executable, '-u'] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, start_new_session=True)
            except Exception as e:
                self.append_output(f'Failed to start process: {e}')
                return

            self.scan_proc = proc
            self.scan_paused = False
            self.scan_stopped = False
            self.is_scanning = True
            self.after(0, self._update_scan_controls)
            self.draw_loader()
            
            self.scanned_count = 0
            self.match_count = 0
            self.progress_total = 0
            self.scanned_var.set('0')
            self.match_var.set('0')
            self.scan_status = 'Finding files...'
            self.status_var.set(self.scan_status)
            if hasattr(self, 'status_label'):
                self.status_label.config(fg=self.text_primary)

            for line in proc.stdout:
                ln = line.rstrip('\n')
                self.append_output(ln)
                if '[DEBUG] TOTAL:' in ln:
                    try:
                        self.progress_total += int(ln.rsplit(':', 1)[1])
                    except ValueError:
                        pass
                    self.scan_status = f'Checking {self.progress_total:,} files...'
                    if not self.scan_paused:
                        self.status_var.set(self.scan_status)
                if 'SCANNING:' in ln:
                    self.scanned_count += 1
                    self.scanned_var.set(f'{self.scanned_count}')
                if 'Match:' in ln:
                    self.match_count += 1
                    self.match_var.set(f'{self.match_count}')

            proc.wait()
            if is_scan:
                self._load_scan_matches()
            self.is_scanning = False
            self.scan_paused = False
            self.after(0, self._update_scan_controls)
            if self.scan_stopped:
                self.scan_stopped = False
                self.status_var.set('Scan stopped')
                if hasattr(self, 'status_label'):
                    self.status_label.config(fg=self.text_secondary)
                self.append_output('')
                self.append_output('Scan stopped before it finished.')
                return
            if proc.returncode == 0:
                self.status_var.set('Scan completed successfully')
                if hasattr(self, 'status_label'):
                    self.status_label.config(fg=self.accent_green)
            else:
                self.status_var.set('Scan finished with warnings')
                if hasattr(self, 'status_label'):
                    self.status_label.config(fg='#f0ad4e')
            self.append_output('')
            self.append_output(f'Scan finished (status: {proc.returncode})', event_meta={'scan_result': True})
            
            self.after(1000, self.list_reports)

        def _scan_args(self, paths, *action):
            args = [str(CORE), 'scan', '--path', *paths, *action, '--debug']
            if list(paths) == ['/']:
                args.append('--allow-root')
            if bool(self.settings.get('anonymize_reports', True)):
                args.append('--anonymize')
            if bool(self.settings.get('follow_symlinks', False)):
                args.append('--follow-symlinks')
            if bool(self.settings.get('use_clamav', True)) and clamscan_available():
                args.append('--clamav')
            if (bool(self.settings.get('advanced_mode', False)) and bool(self.settings.get('allow_root_scan', False))
                    and '--allow-root' not in args):
                args.append('--allow-root')
            if bool(self.settings.get('advanced_mode', False)) and bool(self.settings.get('allow_system_scan', False)):
                args.append('--allow-system')
            return args

        def _start_scan(self, targets, *action):
            self.scan_targets = list(targets)
            if self.scan_targets == ['/']:
                self.append_output('Scanning the whole computer')
            else:
                self.append_output('Scanning: ' + ', '.join(self.scan_targets))
            args = self._scan_args(self.scan_targets, *action)
            threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def run_scan(self):
            if self._scan_running() or not self.ensure_consent():
                return
            self._start_scan(['/'])

        def _open_pick_menu(self):
            if self._scan_running():
                return
            btn = self.pick_btn
            self.pick_menu.tk_popup(btn.winfo_rootx(), btn.winfo_rooty() + btn.winfo_height())

        def run_folder_scan(self):
            if not self.ensure_consent():
                return
            folder = filedialog.askdirectory(parent=self, initialdir=os.path.expanduser('~'),
                                             title='Choose a folder to scan')
            if folder:
                self._start_scan([folder])

        def run_files_scan(self):
            if not self.ensure_consent():
                return
            files = filedialog.askopenfilenames(parent=self, initialdir=os.path.expanduser('~'),
                                                title='Choose files to scan')
            if files:
                self._start_scan(files)

        def run_demo_scan(self):
            if not self.ensure_consent():
                return
            demo_dir = Path(tempfile.mkdtemp(prefix='ragnarok_demo_'))
            (demo_dir / 'dummy_malicious.txt').write_text(
                'MALWARE_SIGNATURE_EXAMPLE suspicious_function_call() evil_payload',
                encoding='utf-8',
            )
            demo_path = str(demo_dir)
            self.scan_targets = [demo_path]
            args = [str(CORE), 'scan', '--path', demo_path, '--debug']
            if bool(self.settings.get('anonymize_reports', True)):
                args.append('--anonymize')
            if bool(self.settings.get('follow_symlinks', False)):
                args.append('--follow-symlinks')
            threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def _load_scan_matches(self):
            try:
                data = json.loads(MATCHES_FILE.read_text(encoding='utf-8'))
                self.last_matches = [m for m in data if isinstance(m, dict) and m.get('file')]
            except FileNotFoundError:
                self.last_matches = None
            except Exception as e:
                self.last_matches = None
                self.append_output(f'Could not read scan results: {e}')
            finally:
                try:
                    MATCHES_FILE.unlink()
                except Exception:
                    pass

        def _pending_threats(self):
            if self.last_matches is None:
                self._error('No scan results', 'Run a scan first. Quarantine and Remove Threats act on what the last finished scan found.')
                return None
            files = []
            for m in self.last_matches:
                f = m['file']
                if f not in files and Path(f).is_file():
                    files.append(f)
            if not files:
                self._info('Nothing to do', 'The last scan found no threats, or they have already been handled.')
                return None
            return files

        def _threat_summary(self, files):
            shown = '\n'.join(files[:5])
            more = f'\n...and {len(files) - 5} more' if len(files) > 5 else ''
            noun = 'file' if len(files) == 1 else 'files'
            return f'{len(files)} {noun} found by the last scan:\n\n{shown}{more}'

        def _finish_threat_action(self, done, verb, failed):
            handled = set(done)
            self.last_matches = [m for m in (self.last_matches or []) if m['file'] not in handled]
            self.is_scanning = False
            self.append_output(f'{verb} {len(done)} file(s)' + (f', {failed} failed' if failed else ''))
            self.status_var.set(f'{verb} {len(done)} file(s)')
            if hasattr(self, 'status_label'):
                self.status_label.config(fg=self.accent_red if failed else self.accent_green)

        def run_quarantine(self):
            if self._scan_running() or self.is_scanning or not self.ensure_consent():
                return
            files = self._pending_threats()
            if not files:
                return
            if not self._confirm('Move to quarantine?',
                                 self._threat_summary(files) + '\n\nThey will be moved, not deleted.',
                                 yes='Move'):
                return
            self.is_scanning = True
            self.status_var.set('Moving files to quarantine...')

            def _runner():
                moved = []
                try:
                    moved = _quarantine_files([{'file': f} for f in files])
                    for m in moved:
                        self.append_output(f"Quarantined: {m['from']} -> {m['to']}")
                except Exception as e:
                    self.append_output(f'Quarantine error: {e}')
                done = [m['from'] for m in moved]
                self.after(0, self._finish_threat_action, done, 'Quarantined', len(files) - len(done))
            threading.Thread(target=_runner, daemon=True).start()

        def run_delete(self):
            if self._scan_running() or self.is_scanning or not self.ensure_consent():
                return
            files = self._pending_threats()
            if not files:
                return
            if self.settings.get('safe_delete'):
                self._error('Safe delete is on',
                            'Turn off Safe delete in Settings to permanently remove files, or use Move to Quarantine instead.')
                return
            if not self._confirm('Remove threats?',
                                 self._threat_summary(files) + '\n\nThey will be permanently deleted. This cannot be undone.',
                                 yes='Remove', danger=True):
                return
            self.is_scanning = True
            self.status_var.set('Removing threats...')

            def _runner():
                done = []
                for f in files:
                    try:
                        os.remove(f)
                        done.append(f)
                        self.append_output(f'Removed: {f}')
                    except Exception as e:
                        self.append_output(f'Could not remove {f}: {e}')
                self.after(0, self._finish_threat_action, done, 'Removed', len(files) - len(done))
            threading.Thread(target=_runner, daemon=True).start()

        def _on_close(self):
            if self._scan_running():
                try:
                    self._signal_scan(signal.SIGTERM)
                    if self.scan_paused:
                        self._signal_scan(signal.SIGCONT)
                except Exception:
                    pass
            try:
                self.destroy()
            except Exception:
                os._exit(0)

        def _load_reports(self):
            LOGS.mkdir(parents=True, exist_ok=True)
            return sorted(LOGS.glob('scan_report_*.json'), key=lambda p: p.stat().st_mtime, reverse=True)

        def _fill_report_list(self, container, reports, refresh, bg):
            for child in container.winfo_children():
                child.destroy()

            if not reports:
                tk.Label(container, text='No scan reports yet. Run a scan to generate one.',
                         font=('Fira Sans', 11), bg=bg, fg=self.text_secondary).pack(pady=40)
                return

            canvas = tk.Canvas(container, bg=bg, highlightthickness=0)
            scrollbar = tk.Scrollbar(container, orient='vertical', command=canvas.yview)
            scrollable_frame = tk.Frame(canvas, bg=bg)

            scrollable_frame.bind(
                '<Configure>',
                lambda e: canvas.configure(scrollregion=canvas.bbox('all'))
            )

            window_id = canvas.create_window((0, 0), window=scrollable_frame, anchor='nw')
            canvas.bind('<Configure>', lambda e: canvas.itemconfigure(window_id, width=e.width))
            canvas.configure(yscrollcommand=scrollbar.set)

            canvas.pack(side='left', fill='both', expand=True)
            scrollbar.pack(side='right', fill='y')

            for report_path in reports:
                try:
                    data = json.loads(report_path.read_text(encoding='utf-8'))

                    card = tk.Frame(scrollable_frame, bg=self.bg_darker,
                                   highlightbackground=self.border_color, highlightthickness=1)
                    card.pack(fill='x', pady=(0, 10))

                    inner = tk.Frame(card, bg=self.bg_darker)
                    inner.pack(fill='x', padx=15, pady=12)

                    ts = data.get('timestamp', report_path.stem.replace('scan_report_', ''))
                    tk.Label(inner, text=ts,
                             font=('Fira Mono', 11, 'bold'),
                             bg=self.bg_darker, fg=self.text_primary).pack(anchor='w')

                    stats_frame = tk.Frame(inner, bg=self.bg_darker)
                    stats_frame.pack(anchor='w', pady=(4, 0))

                    scanned = data.get('scanned_count', 0)
                    matches = len(data.get('matches', []))

                    tk.Label(stats_frame, text=f'{scanned} files',
                             font=('Fira Sans', 9),
                             bg=self.bg_darker, fg=self.text_secondary).pack(side='left', padx=(0, 15))

                    threat_color = self.accent_red if matches > 0 else self.accent_green
                    tk.Label(stats_frame, text=f'{matches} threats',
                             font=('Fira Sans', 9, 'bold'),
                             bg=self.bg_darker, fg=threat_color).pack(side='left')

                    btn_frame = tk.Frame(inner, bg=self.bg_darker)
                    btn_frame.pack(anchor='e', pady=(8, 0))

                    tk.Button(btn_frame, text='Open Report',
                             command=lambda p=report_path, d=data: self._show_report_detail(p, d),
                             bg=self.bg_panel, fg=self.accent_blue,
                             relief='flat', bd=0, padx=12, pady=6,
                             font=('Fira Sans', 9, 'bold'),
                             cursor='hand2').pack(side='left', padx=(0, 6))

                    if matches > 0:
                        tk.Button(btn_frame, text='Delete Report',
                                 command=lambda p=report_path: self._delete_report(p, refresh),
                                 bg=self.bg_panel, fg=self.text_secondary,
                                 relief='flat', bd=0, padx=12, pady=6,
                                 font=('Fira Sans', 9),
                                 cursor='hand2').pack(side='left')

                except Exception:
                    continue

        def show_inline_reports(self):
            if not hasattr(self, 'reports_panel'):
                return
            self._fill_report_list(self.reports_panel, self._load_reports(),
                                   self.show_inline_reports, self.bg_panel)

        def list_reports(self):
            reports = self._load_reports()

            if not reports:
                self._info('No reports yet', 'Run a scan to generate a report.')
                return

            win = tk.Toplevel(self)
            win.title('Scan Reports')
            win.geometry('900x650')
            win.configure(bg=self.bg_dark)
            win.transient(self)

            header = tk.Frame(win, bg=self.bg_panel, height=60)
            header.pack(fill='x')
            header.pack_propagate(False)

            tk.Label(header, text='Scan Reports',
                     font=('Fira Sans', 16, 'bold'),
                     bg=self.bg_panel, fg=self.text_primary).pack(side='left', padx=20, pady=15)

            tk.Label(header, text=f'{len(reports)} reports found',
                     font=('Fira Sans', 10),
                     bg=self.bg_panel, fg=self.text_secondary).pack(side='left', padx=10)

            tk.Frame(win, bg=self.border_color, height=1).pack(fill='x')

            btn_bar = tk.Frame(win, bg=self.bg_dark)
            btn_bar.pack(fill='x', side='bottom', padx=20, pady=(0, 20))

            tk.Button(btn_bar, text='CLOSE',
                     command=win.destroy,
                     bg=self.bg_panel, fg=self.text_secondary,
                     relief='flat', bd=0, padx=20, pady=10,
                     font=('Fira Sans', 9),
                     cursor='hand2').pack(side='right')

            list_container = tk.Frame(win, bg=self.bg_dark)
            list_container.pack(fill='both', expand=True, padx=20, pady=20)

            def _refresh():
                win.destroy()
                self.list_reports()

            self._fill_report_list(list_container, reports, _refresh, self.bg_dark)

        def _format_report_text(self, data):
            ts = data.get('timestamp', 'unknown')
            scanned = data.get('scanned_count', 0)
            matches = data.get('matches', [])
            lines = [f'Scan time: {ts}', f'Files scanned: {scanned}', '']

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

        def _show_report_detail(self, report_path, data):
            existing = getattr(self, '_report_detail_win', None)
            if existing is not None:
                try:
                    existing.destroy()
                except Exception:
                    pass

            win = tk.Toplevel(self)
            self._report_detail_win = win
            win.title(report_path.name)
            sw = win.winfo_screenwidth()
            sh = win.winfo_screenheight()
            win.geometry(f'{sw}x{sh}+0+0')
            win.configure(bg=self.bg_dark)
            win.transient(self)

            header = tk.Frame(win, bg=self.bg_panel, height=60)
            header.pack(fill='x')
            header.pack_propagate(False)
            tk.Label(header, text=report_path.name,
                     font=('Fira Sans', 14, 'bold'),
                     bg=self.bg_panel, fg=self.text_primary).pack(side='left', padx=20, pady=15)

            text_frame = tk.Frame(win, bg=self.bg_dark)
            text_frame.pack(fill='both', expand=True, padx=40, pady=20)

            scrollbar = tk.Scrollbar(text_frame, orient='vertical')
            scrollbar.pack(side='right', fill='y')

            text = tk.Text(text_frame, bg=self.bg_panel, fg=self.text_primary,
                            font=('Fira Mono', 13), relief='flat', bd=0, wrap='word',
                            padx=20, pady=20, spacing1=2, spacing3=4,
                            yscrollcommand=scrollbar.set)
            text.pack(side='left', fill='both', expand=True)
            scrollbar.config(command=text.yview)

            text.insert('1.0', self._format_report_text(data))
            text.config(state='disabled')

            win.bind('<Escape>', lambda e: win.destroy())
            tk.Button(win, text='CLOSE', command=win.destroy,
                     bg=self.bg_panel, fg=self.text_secondary,
                     relief='flat', bd=0, padx=20, pady=10,
                     font=('Fira Sans', 9),
                     cursor='hand2').pack(pady=(0, 15))

        def _delete_report(self, report_path, refresh):
            if self._confirm('Delete report?', report_path.name, yes='Delete', danger=True):
                try:
                    report_path.unlink()
                    refresh()
                    if self.current_view == 'reports':
                        self.show_inline_reports()
                except Exception as e:
                    self._error('Could not delete report', str(e))

        def run_encrypt(self):
            if _encrypt_path is None:
                self._error('Unavailable', 'The encryption module could not be loaded.')
                return
            if self.settings.get('ask_permissions', True):
                ok = self._confirm(
                    'Encrypt files?',
                    'The selected files will be encrypted. A backup is created first, '
                    'and you will need your password to decrypt them later.',
                    yes='Encrypt'
                )
                if not ok:
                    return
            target = filedialog.askdirectory(parent=self, initialdir=os.path.expanduser('~'),
                                             title='Choose a folder to encrypt')
            if not target:
                return
            try:
                import os
                from pathlib import Path as _Path
                user_docs = _Path(os.path.expanduser('~')) / 'Documents'
            except Exception:
                user_docs = Path('.')
            keystore_path = filedialog.askopenfilename(initialdir=str(user_docs), title='Select keystore.json', filetypes=[('JSON files','*.json')])
            if keystore_path:
                try:
                    from . import encrypter_config as _enc_cfg
                except Exception:
                    import encrypter_config as _enc_cfg
                try:
                    _enc_cfg.KEYSTORE_PATH = Path(keystore_path)
                except Exception:
                    pass
            pwd = self._ask_password('Keystore password', 'Enter the password for your keystore.')
            if not pwd:
                return
            dry = bool(self.settings.get('crypto_dry_run', False))
            self.is_scanning = True
            self.status_var.set('Checking your files...')
            if hasattr(self, 'status_label'):
                self.status_label.config(fg=self.text_primary)
            self.draw_loader()
            def _runner():
                try:
                    ok = _encrypt_path(target, pwd, dry=dry, logger=self.append_output)
                    self.append_output(f'Encryption completed: {"OK" if ok else "FAILED"}')
                    if ok:
                        self.status_var.set('Files protected successfully')
                        if hasattr(self, 'status_label'):
                            self.status_label.config(fg=self.accent_green)
                    else:
                        self.status_var.set('Protection incomplete')
                        if hasattr(self, 'status_label'):
                            self.status_label.config(fg='#f0ad4e')
                except Exception as e:
                    self.append_output(f'Encryption error: {e}')
                    self.status_var.set('Protection failed')
                    if hasattr(self, 'status_label'):
                        self.status_label.config(fg=self.accent_red)
                finally:
                    self.is_scanning = False
                    if not hasattr(self, 'status_label') or self.status_var.get() == 'Protecting your files...':
                        self.status_var.set('Ready')
                        if hasattr(self, 'status_label'):
                            self.status_label.config(fg=self.text_primary)
            threading.Thread(target=_runner, daemon=True).start()

        def run_decrypt(self):
            if _run_decryption is None:
                self._error('Unavailable', 'The decryption module could not be loaded.')
                return
            if self.settings.get('ask_permissions', True):
                ok = self._confirm(
                    'Decrypt files?',
                    'Your encrypted files will be decrypted and restored. '
                    'Make sure you have the correct password.',
                    yes='Decrypt'
                )
                if not ok:
                    return
            pwd = self._ask_password('Keystore password', 'Enter the password for your keystore.')
            if not pwd:
                return
            dry = bool(self.settings.get('crypto_dry_run', False))
            self.is_scanning = True
            self.status_var.set('Restoring your files...')
            self.draw_loader()
            def _runner():
                try:
                    ok = _run_decryption(pwd, dry=dry, logger=self.append_output)
                    self.append_output(f'Decryption completed: {"OK" if ok else "FAILED"}')
                    if ok:
                        self.status_var.set('Files restored successfully')
                        if hasattr(self, 'status_label'):
                            self.status_label.config(fg=self.accent_green)
                    else:
                        self.status_var.set('Restore incomplete')
                        if hasattr(self, 'status_label'):
                            self.status_label.config(fg='#f0ad4e')
                except Exception as e:
                    self.append_output(f'Decryption error: {e}')
                    self.status_var.set('Restore failed')
                    if hasattr(self, 'status_label'):
                        self.status_label.config(fg=self.accent_red)
                finally:
                    self.is_scanning = False
                    if not hasattr(self, 'status_label') or self.status_var.get() == 'Restoring your files...':
                        self.status_var.set('Ready')
                        if hasattr(self, 'status_label'):
                            self.status_label.config(fg=self.text_primary)
            threading.Thread(target=_runner, daemon=True).start()

        def open_settings(self):
            win = tk.Toplevel(self)
            win.title('Settings')
            win.geometry('700x600')
            win.configure(bg=self.bg_dark)
            win.transient(self)
            
            header = tk.Frame(win, bg=self.bg_panel, height=60)
            header.pack(fill='x')
            header.pack_propagate(False)

            tk.Label(header, text='Settings', 
                     font=('Fira Sans', 16, 'bold'),
                     bg=self.bg_panel, fg=self.text_primary).pack(side='left', padx=20, pady=15)

            eula_btn = tk.Button(header, text='Show EULA',
                                 command=self.show_eula,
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
            fields['loader_speed_ms'].insert(0, str(settings_data.get('loader_speed_ms', self.loader_speed_ms)))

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
                    self._info('Consent reset', 'You will be asked to accept the terms again on the next action.')
                except Exception as e:
                    self._error('Could not reset consent', str(e))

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
                    
                    SETTINGS_FILE.write_text(json.dumps(new_settings, indent=2), encoding='utf-8')
                    self.settings = new_settings
                    self.loader_speed_ms = max(8, min(100, int(new_settings.get('loader_speed_ms', self.loader_speed_ms))))
                    self._info('Settings saved', 'Your settings have been saved.')
                    win.destroy()
                except Exception as e:
                    self._error('Could not save settings', str(e))
            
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

        def show_eula(self):
            eula_text = (
                "This tool can modify files and system state. By using it, you agree to:\n\n"
                "•  Keep current backups of important data.\n"
                "•  Review and understand actions before proceeding.\n"
                "•  Use the software responsibly, lawfully, and at your own risk.\n\n"
                "No warranty is provided. The authors are not liable for data loss, "
                "damage, or misuse. See the README for details."
            )
            self._info('Responsible use and EULA', eula_text)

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
    except Exception:
        pass
