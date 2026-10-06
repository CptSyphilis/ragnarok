import sys
import threading
import subprocess
import json
import math
import os
import tempfile
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, simpledialog
    HAVE_TK = True
except Exception:
    tk = None
    ttk = None
    filedialog = None
    messagebox = None
    HAVE_TK = False

try:
    from PIL import Image, ImageTk, ImageDraw, ImageFilter, ImageFont
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

BASE = Path(__file__).parent
CORE = BASE / 'core.py'
LOGS = BASE / 'logs'
SETTINGS_FILE = BASE / 'settings.json'
SIGNATURES = BASE / 'signatures.json'
ASSETS_DIR = BASE.parent.parent / 'assets'
BG_IMAGE = ASSETS_DIR / 'gui.png'

try:
    from .encrypter import encrypt_path as _encrypt_path
except Exception:
    _encrypt_path = None
try:
    from .decrypter import run_decryption as _run_decryption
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
            super().__init__()
            self.withdraw()
            self.title('Ragnarok Scanner')
            self.geometry('1200x750')
            self.settings = read_settings()
            self.scanned_count = 0
            self.match_count = 0
            self.current_view = 'scan'
            self.is_scanning = False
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
                from .splash import Splash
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
            
            top_bar = tk.Frame(main, bg=self.bg_panel, height=110)
            top_bar.pack(fill='x', padx=2, pady=2)
            top_bar.pack_propagate(False)
            
            top_inner = tk.Frame(top_bar, bg=self.bg_panel)
            top_inner.pack(fill='both', expand=True, padx=20, pady=15)
            
            tk.Label(top_inner, text='SELECT FILES OR FOLDER TO SCAN', 
                    font=('Fira Sans', 10, 'bold'),
                    bg=self.bg_panel, fg=self.text_primary).pack(anchor='w')
            
            path_frame = tk.Frame(top_inner, bg=self.bg_darker, highlightbackground=self.border_color,
                                 highlightthickness=1)
            path_frame.pack(fill='x', pady=(4, 0))

            self.path_var = tk.StringVar(value='.')
            self.path_entry = tk.Entry(path_frame, textvariable=self.path_var,
                                      font=('Fira Mono', 11),
                                      bg=self.bg_panel, fg=self.text_primary,
                                      relief='flat', bd=0,
                                      highlightthickness=0,
                                      insertbackground=self.accent_blue)
            self.path_entry.pack(side='left', fill='both', expand=True, padx=(12, 6), pady=8, ipady=4)

            btn_folder = tk.Button(path_frame, text='Folder',
                                  command=lambda: self._pick_path(filedialog.askdirectory),
                                  bg=self.bg_panel, fg=self.text_primary,
                                  relief='flat', bd=0, padx=14, pady=8,
                                  highlightthickness=0,
                                  font=('Fira Sans', 11, 'bold'), cursor='hand2')
            btn_folder.pack(side='right', padx=(0, 8), pady=8)

            btn_file = tk.Button(path_frame, text='File',
                                command=lambda: self._pick_path(filedialog.askopenfilename),
                                bg=self.bg_panel, fg=self.text_primary,
                                relief='flat', bd=0, padx=14, pady=8,
                                highlightthickness=0,
                                font=('Fira Sans', 11, 'bold'), cursor='hand2')
            btn_file.pack(side='right', pady=8)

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

            total = getattr(self, 'progress_total', 0) or 0
            scanned = self.scanned_count
            if total > 0:
                pct = max(0.0, min(1.0, scanned / total))
                fill_w = max(bar_height, int(pct * canvas_w))
                self._draw_pill(self.loader_canvas, 0, y_bar, fill_w, y_bar + bar_height, self.accent_blue)
            else:
                seg_w = max(bar_height, canvas_w // 4)
                span = canvas_w - seg_w
                pos = int(span * (0.5 + 0.5 * math.sin(math.radians(self.loader_angle)))) if span > 0 else 0
                self._draw_pill(self.loader_canvas, pos, y_bar, pos + seg_w, y_bar + bar_height, self.accent_blue)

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

            if messagebox is None:
                return False

            msg = (
                "This tool can modify files and system state.\n\n"
                "By proceeding you confirm you have backups, understand the risks, and agree\n"
                "to use this software responsibly and in accordance with all applicable laws.\n\n"
                "Click 'Yes' to accept and continue."
            )
            if messagebox.askyesno('Responsible Use and EULA', msg, icon='warning'):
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
            else:
                messagebox.showinfo('Notice', 'Consent not accepted. Operation cancelled.')
                return False
        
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
                    self.primary_action_btn.configure(text='START SCAN', command=self.run_scan)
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
                messagebox.showerror('Open file', f'Could not open {path}: {exc}')

        def run_process(self, args):
            self.last_process_args = args[:]
            try:
                proc = subprocess.Popen([sys.executable] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            except Exception as e:
                self.append_output(f'Failed to start process: {e}')
                return

            self.is_scanning = True
            self.draw_loader()
            
            self.scanned_count = 0
            self.match_count = 0
            try:
                tgt = Path(self.path_var.get() or '.')
                if tgt.is_file():
                    self.progress_total = 1
                else:
                    self.progress_total = sum(1 for _ in tgt.rglob('*') if _.is_file())
            except Exception:
                self.progress_total = 0
            self.scanned_var.set('0')
            self.match_var.set('0')
            self.status_var.set('Checking your files...')

            for line in proc.stdout:
                ln = line.rstrip('\n')
                self.append_output(ln)
                if 'SCANNING:' in ln:
                    self.scanned_count += 1
                    self.scanned_var.set(f'{self.scanned_count}')
                if 'Match:' in ln:
                    self.match_count += 1
                    self.match_var.set(f'{self.match_count}')

            proc.wait()
            self.is_scanning = False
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

        def _pick_path(self, dialog_fn):
            current = self.path_var.get().strip()
            start_dir = current if current and Path(current).is_dir() else str(Path(current).parent) if current and Path(current).parent.exists() else os.path.expanduser('~')
            chosen = dialog_fn(initialdir=start_dir)
            if chosen:
                self.path_var.set(chosen)

        def run_scan(self):
            if not self.ensure_consent():
                return
            path = self.path_var.get() or '.'
            args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES), '--debug']
            if bool(self.settings.get('anonymize_reports', True)):
                args.append('--anonymize')
            if bool(self.settings.get('follow_symlinks', False)):
                args.append('--follow-symlinks')
            if bool(self.settings.get('use_clamav', True)):
                args.append('--clamav')
            if bool(self.settings.get('advanced_mode', False)) and bool(self.settings.get('allow_root_scan', False)):
                args.append('--allow-root')
            if bool(self.settings.get('advanced_mode', False)) and bool(self.settings.get('allow_system_scan', False)):
                args.append('--allow-system')
            threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def run_demo_scan(self):
            if not self.ensure_consent():
                return
            demo_dir = Path(tempfile.mkdtemp(prefix='ragnarok_demo_'))
            (demo_dir / 'dummy_malicious.txt').write_text(
                'MALWARE_SIGNATURE_EXAMPLE suspicious_function_call() evil_payload',
                encoding='utf-8',
            )
            demo_path = str(demo_dir)
            self.path_var.set(demo_path)
            args = [str(CORE), 'scan', '--path', demo_path, '--signatures', str(SIGNATURES), '--debug']
            if bool(self.settings.get('anonymize_reports', True)):
                args.append('--anonymize')
            if bool(self.settings.get('follow_symlinks', False)):
                args.append('--follow-symlinks')
            threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def run_quarantine(self):
            if not self.ensure_consent():
                return
            path = self.path_var.get()
            if not path:
                messagebox.showerror('Path required', 'Please select a path before quarantining files.')
                return
            args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES), '--quarantine', '--debug']
            if bool(self.settings.get('anonymize_reports', True)):
                args.append('--anonymize')
            if bool(self.settings.get('follow_symlinks', False)):
                args.append('--follow-symlinks')
            if bool(self.settings.get('use_clamav', True)):
                args.append('--clamav')
            if bool(self.settings.get('advanced_mode', False)) and bool(self.settings.get('allow_root_scan', False)):
                args.append('--allow-root')
            if bool(self.settings.get('advanced_mode', False)) and bool(self.settings.get('allow_system_scan', False)):
                args.append('--allow-system')
            threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def run_delete(self):
            if not self.ensure_consent():
                return
            path = self.path_var.get()
            if not path:
                messagebox.showerror('Path required', 'Please select a path before deleting files.')
                return
            if not messagebox.askyesno('Confirm Removal',
                                      'Are you sure you want to permanently remove all detected threats?\n\n' +
                                      'This action cannot be undone.'):
                return
            args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES), '--delete', '--yes', '--debug']
            if bool(self.settings.get('anonymize_reports', True)):
                args.append('--anonymize')
            if bool(self.settings.get('follow_symlinks', False)):
                args.append('--follow-symlinks')
            if bool(self.settings.get('use_clamav', True)):
                args.append('--clamav')
            if bool(self.settings.get('advanced_mode', False)) and bool(self.settings.get('allow_root_scan', False)):
                args.append('--allow-root')
            if bool(self.settings.get('advanced_mode', False)) and bool(self.settings.get('allow_system_scan', False)):
                args.append('--allow-system')
            threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def _on_close(self):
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

            if not reports and messagebox:
                messagebox.showinfo('No Reports', 'No scan reports found yet.\n\nRun a scan to generate reports.')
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
            if messagebox and messagebox.askyesno('Delete Report',
                                                  f'Delete this report?\n\n{report_path.name}'):
                try:
                    report_path.unlink()
                    refresh()
                    if self.current_view == 'reports':
                        self.show_inline_reports()
                except Exception as e:
                    if messagebox:
                        messagebox.showerror('Error', f'Failed to delete report: {e}')

        def run_encrypt(self):
            if _encrypt_path is None:
                messagebox.showerror('Unavailable', 'Encryption module not available.')
                return
            if self.settings.get('ask_permissions', True):
                ok = messagebox.askyesno(
                    'Secure Your Files?',
                    'This will encrypt your files for protection.\n\n' +
                    'A backup will be created and you\'ll need your password to decrypt later.\n\n' +
                    'Continue?'
                )
                if not ok:
                    return
            target = self.path_var.get()
            if not target:
                messagebox.showerror('Path required', 'Please select a path before encrypting files.')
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
            pwd = self.settings.get('crypto_password') or simpledialog.askstring('Password', 'Enter keystore password:', show='•')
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
                messagebox.showerror('Unavailable', 'Decryption module not available.')
                return
            if self.settings.get('ask_permissions', True):
                ok = messagebox.askyesno(
                    'Restore Your Files?',
                    'This will decrypt and restore your protected files.\n\n' +
                    'Make sure you have the correct password.\n\n' +
                    'Continue?'
                )
                if not ok:
                    return
            pwd = self.settings.get('crypto_password') or simpledialog.askstring('Password', 'Enter keystore password:', show='•')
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
            tk.Checkbutton(content, text='Also scan with ClamAV (requires clamscan installed)',
                           variable=fields['use_clamav'],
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
            tk.Label(content, text='Keystore Password (optional save)', 
                    font=('Fira Sans', 10, 'bold'),
                    bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))
            fields['crypto_password'] = tk.Entry(content,
                                                show='•',
                                                font=('Fira Mono', 10),
                                                bg=self.bg_panel, fg=self.text_primary,
                                                relief='flat', bd=0)
            fields['crypto_password'].pack(fill='x', pady=(0, 15), ipady=8, ipadx=10)
            fields['crypto_password'].insert(0, settings_data.get('crypto_password', ''))
            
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
                    if messagebox is not None:
                        messagebox.showinfo('Consent Reset', 'Consent will be requested on the next action.')
                except Exception as e:
                    if messagebox is not None:
                        messagebox.showerror('Error', f'Failed to reset consent: {e}')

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
                        'crypto_password': fields['crypto_password'].get(),
                    }
                    
                    SETTINGS_FILE.write_text(json.dumps(new_settings, indent=2), encoding='utf-8')
                    self.settings = new_settings
                    self.loader_speed_ms = max(8, min(100, int(new_settings.get('loader_speed_ms', self.loader_speed_ms))))
                    messagebox.showinfo('Success', 'Settings saved successfully.')
                    win.destroy()
                except Exception as e:
                    messagebox.showerror('Error', f'Failed to save settings: {e}')
            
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
            if messagebox is None:
                return
            eula_text = (
                "Responsible Use and EULA\n\n"
                "This tool can modify files and system state. By using it, you agree to:\n"
                "• Maintain current backups of important data.\n"
                "• Review and understand actions before proceeding.\n"
                "• Use the software responsibly, lawfully, and at your own risk.\n\n"
                "No warranty is provided. The authors are not liable for data loss,\n"
                "damage, or misuse. See README for details."
            )
            try:
                messagebox.showinfo('Responsible Use and EULA', eula_text)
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
    except Exception:
        pass
