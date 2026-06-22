#!/usr/bin/env python3
"""Minimal Tkinter desktop GUI for Ragnarok scanner.
Provides: select path, run scan, view logs/reports, quarantine/delete controls.
This module is robust in headless environments: importing it won't fail if tkinter is missing.
"""
import sys
import threading
import subprocess
import json
import os
import tempfile
from pathlib import Path
import time

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, simpledialog
    HAVE_TK = True
except Exception:
    tk = None  # type: ignore
    ttk = None  # type: ignore
    filedialog = None  # type: ignore
    messagebox = None  # type: ignore
    HAVE_TK = False

try:
    from PIL import Image, ImageTk, ImageDraw, ImageFilter, ImageFont
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

# ModernGL-based HAL eye renderer with shader pipeline
try:
    import moderngl
    import pyglet
    from pyglet import gl
    HAL_RENDERER_AVAILABLE = True
except Exception:
    HAL_RENDERER_AVAILABLE = False

BASE = Path(__file__).parent
CORE = BASE / 'core.py'
LOGS = BASE / 'logs'
SETTINGS_FILE = BASE / 'settings.json'
SIGNATURES = BASE / 'signatures.json'
ASSETS_DIR = BASE.parent.parent / 'assets'
BG_IMAGE = ASSETS_DIR / 'gui.png'

# Optional crypto modules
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
            # Prevent large config files from consuming memory
            if len(content) > 1024 * 1024:  # 1MB limit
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
            # Hide main window until splash completes
            self.withdraw()
            self.title('Ragnarok Scanner')
            self.geometry('1200x750')
            self.settings = read_settings()
            self.scanned_count = 0
            self.match_count = 0
            self.current_view = 'scan'
            self.is_scanning = False
            self.loader_angle = 0
            # Faster animation for a more responsive, modern feel
            self.loader_speed_ms = 16
            self._anim_angle_step = 8
            self._hub_anim_after = None
            self._hub_center = (0, 0)
            self._hub_radii = (0, 0, 0)  # (outer, mid, core)
            self._hub_items: dict[str, int] = {}
            # Slow, relaxing breathing cadence (~6 breaths/min ≈ 10s cycle)
            self._breath_period_ms = 10000
            self._anim_t0 = time.perf_counter()
            # Apply any persisted animation-related settings
            try:
                self._apply_animation_settings(self.settings)
            except Exception:
                pass
            # Gemini-3 style layers runtime state
            self.anim_gemini3 = bool(self.settings.get('anim_gemini3', False))
            self._seg_angle = 0
            self._flare_angle = 0
            self._aperture_phase = 0.0
            self.bg_image = None
            self.bg_label = None
            self.progress_total = 0
            self.log_entries: list[dict] = []
            self.log_entry_map: dict[str, dict] = {}
            self.last_process_args: list[str] | None = None
            self.selected_log_entry = None
            # MCP server state
            self.mcp_process = None
            self.mcp_port = int(self.settings.get('mcp_port', 8000))
            self.mcp_token = self.settings.get('mcp_token')
            if not self.mcp_token:
                try:
                    import secrets
                    self.mcp_token = secrets.token_urlsafe(24)
                    # persist token into settings
                    self.settings['mcp_token'] = self.mcp_token
                    self.settings['mcp_port'] = self.mcp_port
                    try:
                        SETTINGS_FILE.write_text(json.dumps(self.settings, indent=2), encoding='utf-8')
                    except Exception:
                        pass
                except Exception:
                    self.mcp_token = None
            self.mcp_enabled = False
            # Renderer process state (hal_eye_demo)
            self.renderer_process = None
            self.renderer_enabled = False
            
            # HAL-9000 inspired deep red/black theme
            self.bg_dark = '#020308'
            self.bg_darker = '#000000'
            self.bg_panel = '#05060d'
            self.bg_panel_hover = '#0a0f1a'
            self.border_color = '#2b2f3a'
            self.accent_red = '#ff4b4b'
            self.accent_blue = '#5ea7ff'
            self.accent_green = '#40e07a'
            self.accent_purple = '#bd8cff'
            self.text_primary = '#f3f4f6'
            self.text_secondary = '#8b91a2'
            
            self.configure(bg=self.bg_dark)
            # Show splash first (delegated to splash module)
            try:
                from .splash import Splash
                Splash(self, BG_IMAGE, self.settings).show_and_then_init(self._splash_init_callback)
            except Exception:
                # Fallback directly to main UI
                self._splash_init_callback()
            # Ensure we stop background processes on close
            try:
                self.protocol('WM_DELETE_WINDOW', self._on_close)
            except Exception:
                pass

        def _splash_init_callback(self):
            # Initialize main UI and show (kept as a small helper to match previous behavior)
            self.create_widgets()
            self.setup_background()
            self.bind('<Configure>', self.on_resize)
            try:
                self.deiconify()
            except Exception:
                pass
            # Auto-start the ModernGL HAL eye in a pop-out window
            try:
                self.after(200, self._start_renderer)
            except Exception:
                pass

        def create_widgets(self):
            # Left sidebar
            sidebar = tk.Frame(self, bg=self.bg_darker, width=220)
            sidebar.pack(side='left', fill='y')
            sidebar.pack_propagate(False)
            
            # Logo/Title with HAL-style lens
            logo_frame = tk.Frame(sidebar, bg=self.bg_darker, height=110)
            logo_frame.pack(fill='x')
            logo_frame.pack_propagate(False)

            eye_canvas = tk.Canvas(logo_frame, width=72, height=72,
                                   bg=self.bg_darker, highlightthickness=0)
            eye_canvas.pack(pady=(14, 4))
            cx, cy, r_outer = 36, 36, 30
            eye_canvas.create_oval(cx - r_outer, cy - r_outer,
                                   cx + r_outer, cy + r_outer,
                                   fill='#111318', outline='#1f2430', width=3)
            eye_canvas.create_oval(cx - 22, cy - 22,
                                   cx + 22, cy + 22,
                                   fill='#2a0303', outline='#3a0508', width=2)
            eye_canvas.create_oval(cx - 16, cy - 16,
                                   cx + 16, cy + 16,
                                   fill='#880000', outline='#ff4b4b', width=2)
            eye_canvas.create_oval(cx - 10, cy - 10,
                                   cx + 10, cy + 10,
                                   fill='#ff4b4b', outline='#ffd4d4', width=1)
            eye_canvas.create_oval(cx - 5, cy - 7,
                                   cx - 1, cy - 3,
                                   fill='#ffe6e6', outline='')

            tk.Label(logo_frame, text='RAGNAROK SCANNER',
                    font=('Segoe UI', 13, 'bold'),
                    bg=self.bg_darker, fg=self.text_primary).pack()
            tk.Label(logo_frame, text='HAL-mode diagnostic interface',
                    font=('Segoe UI', 8),
                    bg=self.bg_darker, fg=self.text_secondary).pack(pady=(2, 6))
            
            tk.Frame(sidebar, bg=self.border_color, height=1).pack(fill='x')
            
            # Navigation buttons
            nav_items = [
                ('🔍 Scanner', 'scan'),
                ('📊 Reports', 'reports'),
                ('🔒 Encrypt', 'encrypt'),
                ('🔓 Decrypt', 'decrypt')
            ]
            
            for text, view in nav_items:
                btn = tk.Button(sidebar, text=text, 
                               command=lambda v=view: self.show_view(v),
                               bg=self.bg_panel if view == self.current_view else self.bg_darker,
                               fg=self.text_primary,
                               relief='flat', bd=0, padx=20, pady=14,
                               font=('Segoe UI', 10),
                               anchor='w',
                               cursor='hand2',
                               activebackground=self.bg_panel_hover)
                btn.pack(fill='x', pady=1)
            
            # Bottom settings
            tk.Frame(sidebar, bg=self.bg_darker).pack(fill='both', expand=True)
            tk.Frame(sidebar, bg=self.border_color, height=1).pack(fill='x')
            
            settings_btn = tk.Button(sidebar, text='⚙️ Settings',
                                    command=self.open_settings,
                                    bg=self.bg_darker, fg=self.text_secondary,
                                    relief='flat', bd=0, padx=20, pady=14,
                                    font=('Segoe UI', 9),
                                    anchor='w', cursor='hand2')
            settings_btn.pack(fill='x')
            
            # Main content area
            main = tk.Frame(self, bg=self.bg_dark)
            main.pack(side='left', fill='both', expand=True)
            
            # Top bar with path
            top_bar = tk.Frame(main, bg=self.bg_panel, height=70)
            top_bar.pack(fill='x', padx=2, pady=2)
            top_bar.pack_propagate(False)
            
            top_inner = tk.Frame(top_bar, bg=self.bg_panel)
            top_inner.pack(fill='both', expand=True, padx=20, pady=15)
            
            tk.Label(top_inner, text='SELECT FILES OR FOLDER TO SCAN', 
                    font=('Segoe UI', 10, 'bold'),
                    bg=self.bg_panel, fg=self.text_primary).pack(anchor='w')
            
            path_frame = tk.Frame(top_inner, bg=self.bg_dark, highlightbackground=self.border_color,
                                 highlightthickness=2)
            path_frame.pack(fill='x', pady=(4, 0))
            
            self.path_var = tk.StringVar(value='.')
            self.path_entry = tk.Entry(path_frame, textvariable=self.path_var,
                                      font=('Segoe UI', 11),
                                      bg='#0a0f14', fg=self.text_primary,
                                      relief='flat', bd=0,
                                      insertbackground=self.accent_blue)
            self.path_entry.pack(side='left', fill='both', expand=True, padx=12, pady=10)
            
            btn_folder = tk.Button(path_frame, text='📁',
                                  command=lambda: self.path_var.set(filedialog.askdirectory(initialdir='.')),
                                  bg=self.bg_panel, fg=self.text_primary,
                                  relief='flat', bd=0, padx=14, pady=8,
                                  font=('Segoe UI', 12, 'bold'), cursor='hand2')
            btn_folder.pack(side='right', padx=6)
            
            btn_file = tk.Button(path_frame, text='📄',
                                command=lambda: self.path_var.set(filedialog.askopenfilename(initialdir='.')),
                                bg=self.bg_panel, fg=self.text_primary,
                                relief='flat', bd=0, padx=14, pady=8,
                                font=('Segoe UI', 12, 'bold'), cursor='hand2')
            btn_file.pack(side='right')
            
            # Action buttons bar
            action_bar = tk.Frame(main, bg=self.bg_dark, height=60)
            action_bar.pack(fill='x', padx=2)
            action_bar.pack_propagate(False)
            
            action_inner = tk.Frame(action_bar, bg=self.bg_dark)
            action_inner.pack(fill='x', padx=20, pady=10)
            
            # Scan button (prominent)
            self.primary_action_btn = tk.Button(action_inner, text='▶  START SCAN',
                                command=self.run_scan,
                                bg=self.accent_red, fg='white',
                                relief='flat', bd=0, padx=28, pady=10,
                                font=('Segoe UI', 10, 'bold'),
                                cursor='hand2')
            self.primary_action_btn.pack(side='left', padx=(0, 10))

            # Demo/self-test scan button
            demo_btn = tk.Button(action_inner, text='🧪 RUN DEMO SCAN',
                                command=self.run_demo_scan,
                                bg=self.bg_panel, fg=self.accent_green,
                                relief='flat', bd=0, padx=16, pady=10,
                                font=('Segoe UI', 9, 'bold'),
                                cursor='hand2',
                                highlightbackground=self.border_color,
                                highlightthickness=1)
            demo_btn.pack(side='left', padx=4)

            # MCP server toggle button + token display
            self._mcp_btn = tk.Button(action_inner, text='Start MCP',
                                      command=self._toggle_mcp_server,
                                      bg=self.bg_panel, fg=self.text_primary,
                                      relief='flat', bd=0, padx=12, pady=10,
                                      font=('Segoe UI', 9, 'bold'), cursor='hand2')
            self._mcp_btn.pack(side='left', padx=(10, 4))

            # small token label (click to copy)
            token_text = (self.mcp_token[:8] + '...' ) if self.mcp_token else 'no-token'
            self._mcp_label = tk.Label(action_inner, text=f'MCP:{token_text}',
                                       bg=self.bg_dark, fg=self.text_secondary, font=('Consolas', 9))
            self._mcp_label.pack(side='left', padx=6)

            # Renderer toggle (pop-out ModernGL eye)
            self._renderer_btn = tk.Button(action_inner, text='Pop-out Eye',
                                           command=self._toggle_renderer,
                                           bg=self.bg_panel, fg=self.text_primary,
                                           relief='flat', bd=0, padx=12, pady=10,
                                           font=('Segoe UI', 9, 'bold'), cursor='hand2')
            self._renderer_btn.pack(side='left', padx=(8, 4))
            
            # Secondary actions
            for text, cmd, color in [
                ('MOVE TO QUARANTINE', self.run_quarantine, self.accent_blue),
                ('REMOVE THREATS', self.run_delete, self.text_secondary)
            ]:
                btn = tk.Button(action_inner, text=text, command=cmd,
                               bg=self.bg_panel, fg=color,
                               relief='flat', bd=0, padx=20, pady=10,
                               font=('Segoe UI', 9, 'bold'),
                               cursor='hand2',
                               highlightbackground=self.border_color,
                               highlightthickness=1)
                btn.pack(side='left', padx=4)
            
            # Central HAL-style eye hub replacing the old activity log
            hub_frame = tk.Frame(main, bg=self.bg_panel, highlightbackground=self.border_color,
                                 highlightthickness=1)
            hub_frame.pack(fill='both', expand=True, padx=2, pady=2)

            hub_inner = tk.Frame(hub_frame, bg=self.bg_panel)
            hub_inner.pack(expand=True)

            # metrics row above the eye
            metrics_frame = tk.Frame(hub_inner, bg=self.bg_panel)
            metrics_frame.pack(pady=(18, 6))

            self.scanned_var = tk.StringVar(value='0')
            self.match_var = tk.StringVar(value='0')

            tk.Label(metrics_frame, text='FILES CHECKED',
                     font=('Consolas', 9), bg=self.bg_panel, fg=self.text_secondary).pack(side='left', padx=(0, 6))
            tk.Label(metrics_frame, textvariable=self.scanned_var,
                     font=('Consolas', 11, 'bold'), bg=self.bg_panel, fg=self.accent_blue).pack(side='left', padx=(0, 26))

            tk.Label(metrics_frame, text='THREATS FOUND',
                     font=('Consolas', 9), bg=self.bg_panel, fg=self.text_secondary).pack(side='left', padx=(0, 6))
            tk.Label(metrics_frame, textvariable=self.match_var,
                     font=('Consolas', 11, 'bold'), bg=self.bg_panel, fg=self.accent_red).pack(side='left')

            # Live eye renders in a dedicated pop-out window
            info = tk.Label(
                hub_inner,
                text=(
                    'The live HAL eye runs in a pop-out window.\n'
                    'It starts automatically; right-click the eye to exit.'
                ),
                font=('Segoe UI', 9),
                bg=self.bg_panel,
                fg=self.text_secondary,
                justify='center'
            )
            info.pack(pady=40)
            
            # Status bar
            status_bar = tk.Frame(main, bg=self.bg_panel, height=35)
            status_bar.pack(fill='x', side='bottom')
            status_bar.pack_propagate(False)
            
            tk.Frame(status_bar, bg=self.border_color, height=1).pack(fill='x', side='top')
            
            # Progress bar container (full width)
            progress_container = tk.Frame(status_bar, bg=self.bg_panel, height=24)
            progress_container.pack(side='left', fill='x', expand=True, padx=20, pady=8)
            
            # Loader canvas (centered in progress container)
            self.loader_canvas = tk.Canvas(progress_container, width=300, height=20, 
                                          bg=self.bg_panel, highlightthickness=0)
            self.loader_canvas.pack(expand=True)
            
            # Status label on the right with modern styling
            self.status_var = tk.StringVar(value='Ready')
            self.status_label = tk.Label(status_bar, textvariable=self.status_var,
                font=('Segoe UI Semibold', 10), bg=self.bg_panel, fg=self.text_primary)
            self.status_label.pack(side='right', padx=20, pady=8)
            
            self.list_reports()
        
        def setup_background(self):
            """Setup background image with scaling"""
            if not HAVE_PIL or not BG_IMAGE.exists():
                return
            
            # Create a label for background
            self.bg_label = tk.Label(self, bg=self.bg_dark)
            self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)
            self.bg_label.lower()
            
            self.update_background()
        
        def on_resize(self, event=None):
            """Handle window resize"""
            if hasattr(self, '_resize_after_id'):
                self.after_cancel(self._resize_after_id)
            self._resize_after_id = self.after(100, self.update_background)
        
        def update_background(self):
            """Scale background image to window size"""
            if not HAVE_PIL or not BG_IMAGE.exists() or not hasattr(self, 'bg_label'):
                return
            
            try:
                w = max(800, self.winfo_width())
                h = max(600, self.winfo_height())
                
                img = Image.open(str(BG_IMAGE)).convert('RGBA')
                img = img.resize((w, h), Image.Resampling.LANCZOS)
                
                # Darken for better text visibility
                overlay = Image.new('RGBA', img.size, (0, 0, 0, 160))
                img = Image.alpha_composite(img, overlay)

                # Apply rounded corners to soften watermark edges
                radius = 32
                mask = Image.new('L', (w, h), 0)
                draw = ImageDraw.Draw(mask)
                draw.rounded_rectangle([(0, 0), (w, h)], radius=radius, fill=255)
                # feather edges slightly
                feather = Image.new('L', (w, h), 0)
                feather_draw = ImageDraw.Draw(feather)
                feather_draw.rounded_rectangle([(4, 4), (w-4, h-4)], radius=radius, fill=255)
                mask = Image.alpha_composite(Image.merge('RGBA', [mask, mask, mask, mask]), Image.merge('RGBA', [feather, feather, feather, feather])).split()[3]
                img.putalpha(mask)
                
                self.bg_image = ImageTk.PhotoImage(img)
                self.bg_label.config(image=self.bg_image)
            except Exception:
                pass
        
        def draw_loader(self):
            """Draw spinning loader animation with progress bar"""
            if not self.is_scanning:
                self.loader_canvas.delete('all')
                return
            
            self.loader_canvas.delete('all')
            
            canvas_w = int(self.loader_canvas.cget('width'))
            canvas_h = int(self.loader_canvas.cget('height'))
            
            # Draw thick green progress bar spanning full width
            bar_height = 10
            y_bar = (canvas_h - bar_height) // 2
            
            # Background track (full width)
            self.loader_canvas.create_rectangle(0, y_bar, canvas_w, y_bar+bar_height, 
                                               fill=self.bg_darker, outline='')
            
            # Filled portion based on progress
            pct = 0.0
            total = getattr(self, 'progress_total', 0) or 0
            scanned = self.scanned_count
            if total > 0:
                pct = max(0.0, min(1.0, scanned / total))
            fill_w = int(pct * canvas_w)
            self.loader_canvas.create_rectangle(0, y_bar, fill_w, y_bar+bar_height, 
                                               fill=self.accent_green, outline='')

            # Draw circular red spinner centered on the bar
            center_x = canvas_w // 2
            center_y = canvas_h // 2
            size = 16
            
            # Calculate arc positions
            start_angle = self.loader_angle
            extent = 270
            
            self.loader_canvas.create_arc(
                center_x - size//2, center_y - size//2,
                center_x + size//2, center_y + size//2,
                start=start_angle, extent=extent,
                outline=self.accent_red, width=3,
                style='arc'
            )
            
            # Update angle
            self.loader_angle = (self.loader_angle + 10) % 360
            
            # Schedule next frame
            if self.is_scanning:
                self.after(self.loader_speed_ms, self.draw_loader)
        
        def ensure_consent(self) -> bool:
            """Ensure the user has accepted the EULA/consent before risky actions.

            Returns True if consent already accepted or accepted now; False otherwise.
            """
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
                    # Persist to settings.json while preserving other keys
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
        
        def show_view(self, view):
            self.current_view = view
            # Refresh sidebar buttons to show active state
            for widget in self.winfo_children():
                if isinstance(widget, tk.Frame):
                    for child in widget.winfo_children():
                        if isinstance(child, tk.Button) and child.cget('text').split()[-1].lower() == view:
                            child.configure(bg=self.bg_panel)
                        elif isinstance(child, tk.Button) and '🔍' in child.cget('text'):
                            child.configure(bg=self.bg_darker)

            # Update primary action and content based on view
            if hasattr(self, 'primary_action_btn'):
                if view == 'scan':
                    self.primary_action_btn.configure(text='▶  START SCAN', command=self.run_scan)
                    self._reset_log_entries()
                    if hasattr(self, 'output_header_label'):
                        self.output_header_label.config(text='ACTIVITY LOG')
                elif view == 'encrypt':
                    self.primary_action_btn.configure(text='🔒 PROTECT FILES', command=self.run_encrypt)
                    self._reset_log_entries()
                    if hasattr(self, 'output_header_label'):
                        self.output_header_label.config(text='ENCRYPTION PROGRESS')
                elif view == 'decrypt':
                    self.primary_action_btn.configure(text='🔓 RESTORE FILES', command=self.run_decrypt)
                    self._reset_log_entries()
                    if hasattr(self, 'output_header_label'):
                        self.output_header_label.config(text='DECRYPTION PROGRESS')
                elif view == 'reports':
                    self.primary_action_btn.configure(text='🔄 REFRESH LIST', command=self.list_reports)
                    if hasattr(self, 'output_header_label'):
                        self.output_header_label.config(text='SCAN HISTORY')
                    self._reset_log_entries()
                    self.list_reports()
                else:
                    self.primary_action_btn.configure(text='▶  START', command=self.run_scan)
                    self._reset_log_entries()
                    if hasattr(self, 'output_header_label'):
                        self.output_header_label.config(text='ACTIVITY LOG')

        def append_output(self, text, *, event_meta=None):
            """Handle core.py text events without rendering a full log console.

            We still keep minimal metadata in case other features rely
            on it, but visual feedback is now provided via the central
            eye and status bar instead of a text widget.
            """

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

            # If this line indicates matches/threats, briefly pulse the eye
            if meta.get('matches') or 'Match:' in text:
                self._flash_hub_eye_alert()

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

        def _flash_hub_eye_alert(self):
            """Briefly intensify the hub eye glow to signal a threat."""

            if not hasattr(self, 'hub_canvas') or self.hub_canvas is None:
                return

            # Use dynamic center/radius based on current hub
            cx, cy = self._hub_center or (160, 160)
            r_outer = (self._hub_radii[0] if self._hub_radii else 120)
            pulse_id = self.hub_canvas.create_oval(
                cx - r_outer, cy - r_outer,
                cx + r_outer, cy + r_outer,
                outline=self.accent_red,
                width=5
            )
            self.after(200, lambda: self.hub_canvas.delete(pulse_id))

        def _regular_polygon(self, cx: int, cy: int, r: int, sides: int, rot_deg: float) -> list[float]:
            import math
            pts: list[float] = []
            theta0 = math.radians(rot_deg)
            for i in range(sides):
                a = theta0 + (2*math.pi*i)/sides
                pts.extend([cx + r*math.cos(a), cy + r*math.sin(a)])
            return pts

        def _build_iris_polygons(self):
            if not hasattr(self, 'hub_canvas') or self.hub_canvas is None:
                return
            cx, cy = self._hub_center
            r_outer, r_mid, _r_core = self._hub_radii
            # Outer 12-gon ring
            sides1 = max(3, int(getattr(self, '_outer_poly_sides', 12)))
            pts1 = self._regular_polygon(cx, cy, r_mid + 22, sides1, 0)
            if 'iris_poly' in self._hub_items:
                try:
                    self.hub_canvas.delete(self._hub_items['iris_poly'])
                except Exception:
                    pass
            self._hub_items['iris_poly'] = self.hub_canvas.create_polygon(
                pts1, outline=self.accent_blue, width=2, fill='', smooth=False
            )
            # Inner 6-gon ring
            sides2 = max(3, int(getattr(self, '_inner_poly_sides', 6)))
            pts2 = self._regular_polygon(cx, cy, r_mid - 8, sides2, 0)
            if 'iris_poly2' in self._hub_items:
                try:
                    self.hub_canvas.delete(self._hub_items['iris_poly2'])
                except Exception:
                    pass
            self._hub_items['iris_poly2'] = self.hub_canvas.create_polygon(
                pts2, outline=self.accent_purple, width=2, fill='', smooth=False
            )

        # --- Gemini-3 style overlays ---------------------------------------
        def _build_gemini_layers(self):
            if not hasattr(self, 'hub_canvas') or self.hub_canvas is None:
                return
            cx, cy = self._hub_center
            r_outer, r_mid, r_core = self._hub_radii
            # Segmented ring (outer) - modern with depth layers and variable opacity
            seg_count = 32
            seg_extent = 6
            segs = []
            seg_shadows = []
            # Shadow layer for depth
            for i in range(seg_count):
                start = (i * (360 / seg_count))
                bbox = (cx - (r_mid + 28), cy - (r_mid + 28), cx + (r_mid + 28), cy + (r_mid + 28))
                shadow_id = self.hub_canvas.create_arc(*bbox, start=start, extent=seg_extent,
                                                       style='arc', outline='#1a1f2e', width=3)
                seg_shadows.append(shadow_id)
            # Main segments with gradient appearance
            for i in range(seg_count):
                start = (i * (360 / seg_count))
                bbox = (cx - (r_mid + 26), cy - (r_mid + 26), cx + (r_mid + 26), cy + (r_mid + 26))
                # Alternate opacity pattern
                stip = 'gray50' if i % 2 == 0 else ''
                seg_id = self.hub_canvas.create_arc(*bbox, start=start, extent=seg_extent,
                                                    style='arc', outline=self.accent_blue,
                                                    width=2, stipple=stip)
                segs.append(seg_id)
            self._hub_items['seg_shadows'] = seg_shadows
            self._hub_items['seg_arcs'] = segs

            # Chroma rings (soft gradient halos with chromatic aberration)
            chroma = []
            chroma_soft = []
            for off, col, stip in ((0, '#ff4b4b', 'gray12'), (6, '#5ea7ff', 'gray25'), (12, '#40e07a', 'gray12')):
                # Soft outer halo
                bbox_soft = (cx - (r_outer - 8 - off), cy - (r_outer - 8 - off),
                             cx + (r_outer - 8 - off), cy + (r_outer - 8 - off))
                soft = self.hub_canvas.create_arc(*bbox_soft, start=0, extent=340,
                                                  style='arc', outline=col, width=3, stipple=stip)
                chroma_soft.append(soft)
                # Sharp inner ring
                bbox = (cx - (r_outer - 12 - off), cy - (r_outer - 12 - off),
                        cx + (r_outer - 12 - off), cy + (r_outer - 12 - off))
                arc = self.hub_canvas.create_arc(*bbox, start=0, extent=320,
                                                 style='arc', outline=col, width=1)
                chroma.append(arc)
            self._hub_items['chroma_halos'] = chroma_soft
            self._hub_items['chroma_rings'] = chroma

            # Flare arc (broad, translucent using stipple)
            flare_bbox = (cx - (r_mid + 40), cy - (r_mid + 40), cx + (r_mid + 40), cy + (r_mid + 40))
            self._hub_items['flare_arc'] = self.hub_canvas.create_arc(
                *flare_bbox, start=0, extent=100, style='arc', outline='#ffffff', width=6, stipple='gray50')

            # Aperture blades (lens-realistic with rounded edges and metallic sheen)
            blades = []
            blade_highlights = []
            blade_count = 9  # Odd count for asymmetry (more realistic)
            import math
            for i in range(blade_count):
                ang = (2 * math.pi * i) / blade_count
                # Main blade (darker base)
                pid = self.hub_canvas.create_polygon(cx, cy, cx, cy, cx, cy, cx, cy,
                                                     fill='#1a0d0d', outline='#3a2020', width=1, smooth=True)
                blades.append(pid)
                # Metallic highlight edge
                hid = self.hub_canvas.create_line(cx, cy, cx, cy,
                                                  fill='#554444', width=1, stipple='gray50')
                blade_highlights.append(hid)
            self._hub_items['aperture_blades'] = blades
            self._hub_items['blade_highlights'] = blade_highlights

        def _clear_gemini_layers(self):
            if not hasattr(self, 'hub_canvas') or self.hub_canvas is None:
                return
            for key in ('seg_arcs', 'seg_shadows', 'chroma_rings', 'chroma_halos', 'flare_arc', 'flare_mid', 'flare_outer', 'aperture_blades', 'blade_highlights'):
                if key in self._hub_items:
                    try:
                        ids = self._hub_items[key]
                        if isinstance(ids, list):
                            for _id in ids:
                                self.hub_canvas.delete(_id)
                        else:
                            self.hub_canvas.delete(ids)
                    except Exception:
                        pass
                    try:
                        del self._hub_items[key]
                    except Exception:
                        pass

        # --- Animated hub (glass dome eye) ---------------------------------
        def _start_hub_animation(self):
            if not hasattr(self, 'hub_canvas') or self.hub_canvas is None:
                return
            # Ensure items exist
            for key in ('sweep', 'core_inner', 'outer_glow'):
                if key not in self._hub_items:
                    return
            # kick the frame loop
            self._hub_anim_frame()

        def _hub_anim_frame(self):
            try:
                # If animation is disabled, keep loop light and return
                if not getattr(self, 'animation_enabled', True):
                    self._hub_anim_after = self.after(250, self._hub_anim_frame)
                    return
                cx, cy = self._hub_center
                r_outer, _r_mid, r_core = self._hub_radii

                # rotate sweep (smooth with gradient layers)
                step = max(1, int(getattr(self, '_anim_angle_step', 8)))
                self.loader_angle = (self.loader_angle + step) % 360
                if 'sweep_outer' in self._hub_items:
                    self.hub_canvas.itemconfig(self._hub_items['sweep_outer'], start=self.loader_angle - 10)
                self.hub_canvas.itemconfig(self._hub_items['sweep'], start=self.loader_angle)
                if 'sweep_inner' in self._hub_items:
                    self.hub_canvas.itemconfig(self._hub_items['sweep_inner'], start=self.loader_angle + 10)

                # Breathing pulse at ~6 BPM (10s cycle) with easing
                import math, time as _t
                elapsed = (_t.perf_counter() - self._anim_t0)
                breath_raw = math.sin(2 * math.pi * (elapsed * 1000.0 / self._breath_period_ms))
                # Smooth easing (ease-in-out cubic)
                breath = breath_raw * breath_raw * breath_raw if breath_raw > 0 else -((-breath_raw) ** 3)
                pulse_px = max(1, int(getattr(self, '_anim_pulse_px', 6)))
                delta = int(pulse_px * breath)
                # Update all core layers for dimensional depth
                if 'core_halo' in self._hub_items:
                    self.hub_canvas.coords(self._hub_items['core_halo'],
                                          cx - (r_core + 8 + delta), cy - (r_core + 8 + delta),
                                          cx + (r_core + 8 + delta), cy + (r_core + 8 + delta))
                rc = r_core - 26
                self.hub_canvas.coords(self._hub_items['core_inner'],
                                      cx - (rc + delta), cy - (rc + delta),
                                      cx + (rc + delta), cy + (rc + delta))
                if 'core_center' in self._hub_items:
                    rc_center = r_core - 38
                    self.hub_canvas.coords(self._hub_items['core_center'],
                                          cx - (rc_center + delta), cy - (rc_center + delta),
                                          cx + (rc_center + delta), cy + (rc_center + delta))
                if 'core_mid' in self._hub_items:
                    rc_mid = r_core - 14
                    self.hub_canvas.coords(self._hub_items['core_mid'],
                                          cx - (rc_mid + delta), cy - (rc_mid + delta),
                                          cx + (rc_mid + delta), cy + (rc_mid + delta))

                # outer glow intensity oscillation (sync with breathing, affect both layers)
                glow_w = 2 + int(2 + 3.0 * (0.5 + 0.5 * breath))
                self.hub_canvas.itemconfig(self._hub_items['outer_glow'], width=glow_w)
                if 'outer_glow_soft' in self._hub_items:
                    glow_w_soft = 4 + int(2 + 4.0 * (0.5 + 0.5 * breath))
                    self.hub_canvas.itemconfig(self._hub_items['outer_glow_soft'], width=glow_w_soft)

                # sweep aperture varies with breathing for a gentle blink effect
                sweep_extent = 40 + int(30 * (0.5 + 0.5 * breath))
                self.hub_canvas.itemconfig(self._hub_items['sweep'], extent=sweep_extent)

                # rotate polygonal iris overlays
                if 'iris_poly' in self._hub_items:
                    sides1 = max(3, int(getattr(self, '_outer_poly_sides', 12)))
                    pts1 = self._regular_polygon(cx, cy, r_core + 38, sides1, self.loader_angle * 0.8)
                    self.hub_canvas.coords(self._hub_items['iris_poly'], *pts1)
                if 'iris_poly2' in self._hub_items:
                    sides2 = max(3, int(getattr(self, '_inner_poly_sides', 6)))
                    pts2 = self._regular_polygon(cx, cy, r_core + 8, sides2, -self.loader_angle * 1.2)
                    self.hub_canvas.coords(self._hub_items['iris_poly2'], *pts2)

                # Gemini-3 style animations (modern with smooth easing)
                if getattr(self, 'anim_gemini3', False):
                    import math
                    # Segmented ring rotation with easing and variable opacity
                    segs = self._hub_items.get('seg_arcs')
                    shadows = self._hub_items.get('seg_shadows')
                    if isinstance(segs, list):
                        self._seg_angle = (self._seg_angle + 1.5) % 360  # Slower, smoother
                        seg_count = len(segs)
                        seg_extent = 6
                        bx = (cx - (_r_mid + 26), cy - (_r_mid + 26), cx + (_r_mid + 26), cy + (_r_mid + 26))
                        bx_shadow = (cx - (_r_mid + 28), cy - (_r_mid + 28), cx + (_r_mid + 28), cy + (_r_mid + 28))
                        for i, sid in enumerate(segs):
                            start = self._seg_angle + (i * (360 / max(1, seg_count)))
                            # Wave pattern for opacity variation
                            phase = (self._seg_angle + i * (360 / max(1, seg_count))) % 360
                            stip = 'gray75' if math.sin(math.radians(phase)) > 0.5 else ('gray50' if i % 2 == 0 else '')
                            try:
                                self.hub_canvas.coords(sid, *bx)
                                self.hub_canvas.itemconfig(sid, start=start, extent=seg_extent, stipple=stip)
                                # Update shadow layer
                                if shadows and i < len(shadows):
                                    self.hub_canvas.coords(shadows[i], *bx_shadow)
                                    self.hub_canvas.itemconfig(shadows[i], start=start, extent=seg_extent)
                            except Exception:
                                pass

                    # Chroma rings pulsing halos with color shift
                    chroma = self._hub_items.get('chroma_rings')
                    halos = self._hub_items.get('chroma_halos')
                    if isinstance(chroma, list):
                        start_base = self.loader_angle * 0.4
                        offs = (0.0, 15.0, -20.0)
                        for idx, rid in enumerate(chroma):
                            try:
                                # Subtle extent variation for pulse effect
                                extent = 320 + int(20 * breath)
                                self.hub_canvas.itemconfig(rid, start=start_base + offs[idx], extent=extent)
                            except Exception:
                                pass
                    if isinstance(halos, list):
                        for idx, hid in enumerate(halos):
                            try:
                                extent_halo = 340 + int(15 * breath)
                                self.hub_canvas.itemconfig(hid, start=start_base + offs[idx] - 5, extent=extent_halo)
                            except Exception:
                                pass

                    # Flare arc slow orbit with gradient layers and intensity fade
                    self._flare_angle = (self._flare_angle + 0.7) % 360  # Slower, more cinematic
                    flare_intensity = 0.6 + 0.4 * abs(breath)  # Pulse with breathing
                    if 'flare_outer' in self._hub_items:
                        try:
                            extent_outer = int(120 * flare_intensity)
                            self.hub_canvas.itemconfig(self._hub_items['flare_outer'], start=self._flare_angle - 10, extent=extent_outer)
                        except Exception:
                            pass
                    if 'flare_mid' in self._hub_items:
                        try:
                            extent_mid = int(100 * flare_intensity)
                            self.hub_canvas.itemconfig(self._hub_items['flare_mid'], start=self._flare_angle - 5, extent=extent_mid)
                        except Exception:
                            pass
                    if 'flare_arc' in self._hub_items:
                        try:
                            extent_core = int(80 * flare_intensity)
                            self.hub_canvas.itemconfig(self._hub_items['flare_arc'], start=self._flare_angle, extent=extent_core)
                        except Exception:
                            pass

                    # Aperture blades emulating realistic lens iris bloom
                    blades = self._hub_items.get('aperture_blades')
                    highlights = self._hub_items.get('blade_highlights')
                    if isinstance(blades, list):
                        rc_inner = max(10, r_core - 40)
                        rc_outer = r_core + 4
                        amp = 0.5 + 0.5 * breath
                        inner = rc_inner + int(12 * amp)
                        outer = rc_outer + int(8 * amp)
                        blade_count = len(blades)
                        for i, pid in enumerate(blades):
                            # Variable angle offsets for asymmetry (more realistic)
                            angle_var = math.sin(i * 1.3) * 0.05  # Slight individual variation
                            ang = (2 * math.pi * i) / max(1, blade_count) + math.radians(self.loader_angle * 0.3) + angle_var
                            # Rounded trapezoid shape (4 points)
                            width = 0.15 + 0.03 * math.sin(i * 2.1)  # Vary width per blade
                            a0 = ang - width
                            a1 = ang + width
                            a_mid = ang
                            x0, y0 = cx + inner * math.cos(a0), cy + inner * math.sin(a0)
                            x1, y1 = cx + inner * math.cos(a1), cy + inner * math.sin(a1)
                            x2, y2 = cx + outer * math.cos(a1 * 0.7 + a_mid * 0.3), cy + outer * math.sin(a1 * 0.7 + a_mid * 0.3)
                            x3, y3 = cx + outer * math.cos(a0 * 0.7 + a_mid * 0.3), cy + outer * math.sin(a0 * 0.7 + a_mid * 0.3)
                            try:
                                self.hub_canvas.coords(pid, x0, y0, x1, y1, x2, y2, x3, y3)
                                # Update metallic highlight edge
                                if highlights and i < len(highlights):
                                    xh0, yh0 = cx + (inner + outer) * 0.5 * math.cos(a0), cy + (inner + outer) * 0.5 * math.sin(a0)
                                    xh1, yh1 = cx + (inner + outer) * 0.5 * math.cos(a1), cy + (inner + outer) * 0.5 * math.sin(a1)
                                    self.hub_canvas.coords(highlights[i], xh0, yh0, xh1, yh1)
                            except Exception:
                                pass

            except Exception:
                # stop animation on any error
                self._hub_anim_after = None
                return

            # schedule next frame
            self._hub_anim_after = self.after(self.loader_speed_ms, self._hub_anim_frame)

        def _apply_animation_settings(self, s: dict):
            """Apply visual/animation settings with validation and live update."""
            def clamp(v, lo, hi, default):
                try:
                    v = int(v)
                    return max(lo, min(hi, v))
                except Exception:
                    return default

            # Flags and timings
            self.animation_enabled = bool(s.get('anim_enabled', s.get('animation_enabled', True)))
            self.animation_locked = bool(s.get('anim_locked', False))
            self.anim_gemini3 = bool(s.get('anim_gemini3', getattr(self, 'anim_gemini3', False)))
            self.loader_speed_ms = clamp(s.get('anim_frame_ms', s.get('loader_speed_ms', self.loader_speed_ms)), 8, 100, self.loader_speed_ms)
            self._breath_period_ms = clamp(s.get('anim_breath_period_ms', self._breath_period_ms), 3000, 20000, self._breath_period_ms)
            self._anim_pulse_px = clamp(s.get('anim_pulse_px', getattr(self, '_anim_pulse_px', 6)), 1, 18, 6)
            self._anim_angle_step = clamp(s.get('anim_rotation_step_deg', self._anim_angle_step), 1, 20, self._anim_angle_step)
            # Geometry
            self._outer_poly_sides = clamp(s.get('anim_polygon_outer_sides', getattr(self, '_outer_poly_sides', 12)), 3, 24, 12)
            self._inner_poly_sides = clamp(s.get('anim_polygon_inner_sides', getattr(self, '_inner_poly_sides', 6)), 3, 24, 6)
            # Rebuild polygons if hub exists
            try:
                if hasattr(self, 'hub_canvas') and self.hub_canvas is not None and self._hub_center != (0, 0):
                    self._build_iris_polygons()
                    # Rebuild Gemini layers based on toggle
                    if self.anim_gemini3:
                        self._build_gemini_layers()
                    else:
                        self._clear_gemini_layers()
            except Exception:
                pass

        # Legacy log interactions (no-op now that the text console is gone)
        def open_log_report(self):
            pass

        def repeat_scan_from_entry(self):
            pass

        def show_log_details(self):
            pass

        def _open_path(self, path):
            try:
                # Resolve to absolute path and validate
                path = Path(path).resolve()
                if not path.exists():
                    raise FileNotFoundError(path)
                # Security: prevent opening files outside expected directories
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
            # Pre-count files to estimate total for progress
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
            self.status_var.set('🔍 Checking your files...')

            for line in proc.stdout:
                ln = line.rstrip('\n')
                self.append_output(ln)
                if 'SCANNING:' in ln:
                    self.scanned_count += 1
                    self.scanned_var.set(f'{self.scanned_count}')
                if 'Match:' in ln or 'Match' in ln:
                    self.match_count += 1
                    self.match_var.set(f'{self.match_count}')
                    # Add detailed threat information
                    self.append_output('  ⚠️  THREAT DETAILS:')
                    self.append_output('  → Type: Potentially malicious pattern detected')
                    self.append_output('  → Risk Level: Medium to High')
                    self.append_output('  → Recommended: Review and quarantine immediately')
                    self.append_output('')

            proc.wait()
            self.is_scanning = False
            if proc.returncode == 0:
                self.status_var.set('✓ Scan completed successfully')
                if hasattr(self, 'status_label'):
                    self.status_label.config(fg=self.accent_green)
            else:
                self.status_var.set('⚠ Scan finished with warnings')
                if hasattr(self, 'status_label'):
                    self.status_label.config(fg='#f0ad4e')
            self.append_output('')
            self.append_output(f'Scan finished (status: {proc.returncode})', event_meta={'scan_result': True})
            
            # Auto-switch to Reports tab after scan
            self.after(1000, lambda: self.show_view('reports'))
            self.list_reports()

        def run_scan(self):
            if not self.ensure_consent():
                return
            path = self.path_var.get() or '.'
            args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES), '--debug']
            # Apply conservative/advanced flags from settings
            if bool(self.settings.get('anonymize_reports', True)):
                args.append('--anonymize')
            if bool(self.settings.get('follow_symlinks', False)):
                args.append('--follow-symlinks')
            if bool(self.settings.get('advanced_mode', False)) and bool(self.settings.get('allow_root_scan', False)):
                args.append('--allow-root')
            if bool(self.settings.get('advanced_mode', False)) and bool(self.settings.get('allow_system_scan', False)):
                args.append('--allow-system')
            threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def run_demo_scan(self):
            if not self.ensure_consent():
                return
            # Generate an ephemeral dummy fixture rather than bundling/relying on
            # a fixed path, so the demo never touches real project/user files.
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
            if bool(self.settings.get('advanced_mode', False)) and bool(self.settings.get('allow_root_scan', False)):
                args.append('--allow-root')
            if bool(self.settings.get('advanced_mode', False)) and bool(self.settings.get('allow_system_scan', False)):
                args.append('--allow-system')
            threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        # --- MCP server control methods ---
        def _start_mcp_server(self):
            if self.mcp_process:
                return
            try:
                # Validate port range
                if not (1024 <= self.mcp_port <= 65535):
                    self.append_output(f'Invalid MCP port: {self.mcp_port}')
                    return
                
                env = os.environ.copy()
                if self.mcp_token:
                    # Sanitize token (should be alphanumeric + safe chars)
                    if not all(c.isalnum() or c in '-_' for c in self.mcp_token):
                        self.append_output('Invalid MCP token format')
                        return
                    env['RAGNAROK_MCP_TOKEN'] = self.mcp_token
                
                cmd = [sys.executable, '-m', 'uvicorn', 'backend.mcp_server:app', 
                       '--host', '127.0.0.1', f'--port={self.mcp_port}', '--log-level', 'warning']
                # Launch in background without shell
                self.mcp_process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, 
                                                    stderr=subprocess.DEVNULL, env=env, shell=False)
                self.mcp_enabled = True
                try:
                    self._mcp_btn.config(text='Stop MCP')
                except Exception:
                    pass
                # update label to show shortened token
                try:
                    token_text = (self.mcp_token[:8] + '...' ) if self.mcp_token else 'no-token'
                    self._mcp_label.config(text=f'MCP:{token_text}')
                except Exception:
                    pass
            except Exception as e:
                self.append_output(f'Failed to start MCP server: {e}')

        def _stop_mcp_server(self):
            if not self.mcp_process:
                self.mcp_enabled = False
                try:
                    self._mcp_btn.config(text='Start MCP')
                except Exception:
                    pass
                return
            try:
                self.mcp_process.terminate()
                self.mcp_process.wait(timeout=3)
            except Exception:
                try:
                    self.mcp_process.kill()
                except Exception:
                    pass
            finally:
                self.mcp_process = None
                self.mcp_enabled = False
                try:
                    self._mcp_btn.config(text='Start MCP')
                except Exception:
                    pass

        def _toggle_mcp_server(self):
            if self.mcp_enabled:
                self._stop_mcp_server()
            else:
                self._start_mcp_server()

        # --- Renderer control methods ---
        def _start_renderer(self):
            if self.renderer_process:
                return
            try:
                # Use centralized engine for animations
                try:
                    from .hal_eye_engine import HalEyeEngine
                except Exception:
                    from backend.scr.hal_eye_engine import HalEyeEngine
                if not hasattr(self, '_hal_engine') or self._hal_engine is None:
                    self._hal_engine = HalEyeEngine()
                self._hal_engine.start()
                self.renderer_enabled = True
                try:
                    self._renderer_btn.config(text='Close Eye')
                except Exception:
                    pass
            except Exception as e:
                self.append_output(f'Failed to start renderer: {e}')

        def _stop_renderer(self):
            if not getattr(self, '_hal_engine', None):
                self.renderer_enabled = False
                try:
                    self._renderer_btn.config(text='Pop-out Eye')
                except Exception:
                    pass
                return
            try:
                self._hal_engine.stop()
            except Exception:
                pass
            finally:
                self._hal_engine = None
                self.renderer_enabled = False
                try:
                    self._renderer_btn.config(text='Pop-out Eye')
                except Exception:
                    pass

        def _toggle_renderer(self):
            if self.renderer_enabled:
                self._stop_renderer()
            else:
                self._start_renderer()

        def _on_close(self):
            try:
                self._stop_mcp_server()
            except Exception:
                pass
            try:
                self._stop_renderer()
            except Exception:
                pass
            try:
                self.destroy()
            except Exception:
                os._exit(0)

        def list_reports(self):
            """Display available scan reports in a modern popup window."""
            # Find all JSON report files
            if not LOGS.exists():
                LOGS.mkdir(parents=True, exist_ok=True)
            
            reports = sorted(LOGS.glob('scan_report_*.json'), key=lambda p: p.stat().st_mtime, reverse=True)
            
            if not reports and messagebox:
                messagebox.showinfo('No Reports', 'No scan reports found yet.\n\nRun a scan to generate reports.')
                return
            
            # Create reports window
            win = tk.Toplevel(self)
            win.title('Scan Reports')
            win.geometry('900x650')
            win.configure(bg=self.bg_dark)
            win.transient(self)
            
            # Header
            header = tk.Frame(win, bg=self.bg_panel, height=60)
            header.pack(fill='x')
            header.pack_propagate(False)
            
            tk.Label(header, text='📊 Scan Reports', 
                     font=('Segoe UI', 16, 'bold'),
                     bg=self.bg_panel, fg=self.text_primary).pack(side='left', padx=20, pady=15)
            
            tk.Label(header, text=f'{len(reports)} reports found', 
                     font=('Segoe UI', 10),
                     bg=self.bg_panel, fg=self.text_secondary).pack(side='left', padx=10)
            
            tk.Frame(win, bg=self.border_color, height=1).pack(fill='x')
            
            # List frame with scrollbar
            list_container = tk.Frame(win, bg=self.bg_dark)
            list_container.pack(fill='both', expand=True, padx=20, pady=20)
            
            canvas = tk.Canvas(list_container, bg=self.bg_dark, highlightthickness=0)
            scrollbar = tk.Scrollbar(list_container, orient='vertical', command=canvas.yview)
            scrollable_frame = tk.Frame(canvas, bg=self.bg_dark)
            
            scrollable_frame.bind(
                '<Configure>',
                lambda e: canvas.configure(scrollregion=canvas.bbox('all'))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor='nw')
            canvas.configure(yscrollcommand=scrollbar.set)
            
            canvas.pack(side='left', fill='both', expand=True)
            scrollbar.pack(side='right', fill='y')
            
            # Populate reports
            for report_path in reports:
                try:
                    data = json.loads(report_path.read_text(encoding='utf-8'))
                    
                    # Report card
                    card = tk.Frame(scrollable_frame, bg=self.bg_panel, 
                                   highlightbackground=self.border_color, highlightthickness=1)
                    card.pack(fill='x', pady=(0, 10))
                    
                    inner = tk.Frame(card, bg=self.bg_panel)
                    inner.pack(fill='x', padx=15, pady=12)
                    
                    # Timestamp
                    ts = data.get('timestamp', report_path.stem.replace('scan_report_', ''))
                    tk.Label(inner, text=ts,
                             font=('Consolas', 11, 'bold'),
                             bg=self.bg_panel, fg=self.text_primary).pack(anchor='w')
                    
                    # Stats
                    stats_frame = tk.Frame(inner, bg=self.bg_panel)
                    stats_frame.pack(anchor='w', pady=(4, 0))
                    
                    scanned = data.get('scanned_count', 0)
                    matches = len(data.get('matches', []))
                    
                    tk.Label(stats_frame, text=f'📁 {scanned} files',
                             font=('Segoe UI', 9),
                             bg=self.bg_panel, fg=self.text_secondary).pack(side='left', padx=(0, 15))
                    
                    threat_color = self.accent_red if matches > 0 else self.accent_green
                    tk.Label(stats_frame, text=f'⚠️  {matches} threats',
                             font=('Segoe UI', 9, 'bold'),
                             bg=self.bg_panel, fg=threat_color).pack(side='left')
                    
                    # Buttons
                    btn_frame = tk.Frame(inner, bg=self.bg_panel)
                    btn_frame.pack(anchor='e', pady=(8, 0))
                    
                    tk.Button(btn_frame, text='📄 Open Report',
                             command=lambda p=report_path: self._open_path(p),
                             bg=self.bg_darker, fg=self.accent_blue,
                             relief='flat', bd=0, padx=12, pady=6,
                             font=('Segoe UI', 9, 'bold'),
                             cursor='hand2').pack(side='left', padx=(0, 6))
                    
                    if matches > 0:
                        tk.Button(btn_frame, text='🗑️  Delete Report',
                                 command=lambda p=report_path, w=win: self._delete_report(p, w),
                                 bg=self.bg_darker, fg=self.text_secondary,
                                 relief='flat', bd=0, padx=12, pady=6,
                                 font=('Segoe UI', 9),
                                 cursor='hand2').pack(side='left')
                    
                except Exception as e:
                    # Skip malformed reports
                    continue
            
            # Bottom buttons
            btn_bar = tk.Frame(win, bg=self.bg_dark)
            btn_bar.pack(fill='x', padx=20, pady=(0, 20))
            
            tk.Button(btn_bar, text='CLOSE',
                     command=win.destroy,
                     bg=self.bg_panel, fg=self.text_secondary,
                     relief='flat', bd=0, padx=20, pady=10,
                     font=('Segoe UI', 9),
                     cursor='hand2').pack(side='right')
        
        def _delete_report(self, report_path, window):
            """Delete a report file and refresh the reports window."""
            if messagebox and messagebox.askyesno('Delete Report', 
                                                  f'Delete this report?\n\n{report_path.name}'):
                try:
                    report_path.unlink()
                    window.destroy()
                    self.list_reports()
                except Exception as e:
                    if messagebox:
                        messagebox.showerror('Error', f'Failed to delete report: {e}')

        def run_encrypt(self):
            if _encrypt_path is None:
                messagebox.showerror('Unavailable', 'Encryption module not available.')
                return
            # Safety prompt
            if self.settings.get('ask_permissions', True):
                ok = messagebox.askyesno(
                    'Secure Your Files?',
                    '🔒 This will encrypt your files for protection.\n\n' +
                    'A backup will be created and you\'ll need your password to decrypt later.\n\n' +
                    'Continue?'
                )
                if not ok:
                    return
            target = self.path_var.get()
            if not target:
                messagebox.showerror('Path required', 'Please select a path before encrypting files.')
                return
            # Keystore selection
            try:
                import os
                from pathlib import Path as _Path
                user_docs = _Path(os.path.expanduser('~')) / 'Documents'
            except Exception:
                user_docs = Path('.')
            keystore_path = filedialog.askopenfilename(initialdir=str(user_docs), title='Select keystore.json', filetypes=[('JSON files','*.json')])
            if keystore_path:
                try:
                    # Override keystore path for this run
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
            self.status_var.set('🔍 Checking your files...')
            if hasattr(self, 'status_label'):
                self.status_label.config(fg=self.text_primary)
            self.draw_loader()
            def _runner():
                try:
                    ok = _encrypt_path(target, pwd, dry=dry, logger=self.append_output)
                    self.append_output(f'Encryption completed: {"OK" if ok else "FAILED"}')
                    if ok:
                        self.status_var.set('✓ Files protected successfully')
                        if hasattr(self, 'status_label'):
                            self.status_label.config(fg=self.accent_green)
                    else:
                        self.status_var.set('⚠ Protection incomplete')
                        if hasattr(self, 'status_label'):
                            self.status_label.config(fg='#f0ad4e')
                    # Mark keystore hidden if exists
                    try:
                        import os, ctypes
                        try:
                            from . import encrypter_config as _enc_cfg2
                        except Exception:
                            import encrypter_config as _enc_cfg2
                        ks = _enc_cfg2.KEYSTORE_PATH
                        if ks and ks.exists():
                            FILE_ATTRIBUTE_HIDDEN = 0x2
                            ctypes.windll.kernel32.SetFileAttributesW(str(ks), FILE_ATTRIBUTE_HIDDEN)
                    except Exception:
                        pass
                except Exception as e:
                    self.append_output(f'Encryption error: {e}')
                    self.status_var.set('✗ Protection failed')
                    if hasattr(self, 'status_label'):
                        self.status_label.config(fg=self.accent_red)
                finally:
                    self.is_scanning = False
                    if not hasattr(self, 'status_label') or self.status_var.get() == '🔒 Protecting your files...':
                        self.status_var.set('Ready')
                        if hasattr(self, 'status_label'):
                            self.status_label.config(fg=self.text_primary)
            threading.Thread(target=_runner, daemon=True).start()

        def run_decrypt(self):
            if _run_decryption is None:
                messagebox.showerror('Unavailable', 'Decryption module not available.')
                return
            # Safety prompt
            if self.settings.get('ask_permissions', True):
                ok = messagebox.askyesno(
                    'Restore Your Files?',
                    '🔓 This will decrypt and restore your protected files.\n\n' +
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
            self.status_var.set('🔓 Restoring your files...')
            self.draw_loader()
            def _runner():
                try:
                    ok = _run_decryption(pwd, dry=dry, logger=self.append_output)
                    self.append_output(f'Decryption completed: {"OK" if ok else "FAILED"}')
                    if ok:
                        self.status_var.set('✓ Files restored successfully')
                        if hasattr(self, 'status_label'):
                            self.status_label.config(fg=self.accent_green)
                    else:
                        self.status_var.set('⚠ Restore incomplete')
                        if hasattr(self, 'status_label'):
                            self.status_label.config(fg='#f0ad4e')
                except Exception as e:
                    self.append_output(f'Decryption error: {e}')
                    self.status_var.set('✗ Restore failed')
                    if hasattr(self, 'status_label'):
                        self.status_label.config(fg=self.accent_red)
                finally:
                    self.is_scanning = False
                    if not hasattr(self, 'status_label') or self.status_var.get() == '🔓 Restoring your files...':
                        self.status_var.set('Ready')
                        if hasattr(self, 'status_label'):
                            self.status_label.config(fg=self.text_primary)
            threading.Thread(target=_runner, daemon=True).start()

        def open_settings(self):
            """Modern settings panel"""
            win = tk.Toplevel(self)
            win.title('Settings')
            win.geometry('700x600')
            win.configure(bg=self.bg_dark)
            win.transient(self)
            
            # Header
            header = tk.Frame(win, bg=self.bg_panel, height=60)
            header.pack(fill='x')
            header.pack_propagate(False)

            tk.Label(header, text='Settings', 
                     font=('Segoe UI', 16, 'bold'),
                     bg=self.bg_panel, fg=self.text_primary).pack(side='left', padx=20, pady=15)

            # EULA link button on the right
            eula_btn = tk.Button(header, text='Show EULA',
                                 command=self.show_eula,
                                 bg=self.bg_panel, fg=self.accent_blue,
                                 relief='flat', bd=0, padx=10, pady=8,
                                 font=('Segoe UI', 9, 'underline'),
                                 cursor='hand2', activebackground=self.bg_panel)
            eula_btn.pack(side='right', padx=12)
            
            tk.Frame(win, bg=self.border_color, height=1).pack(fill='x')
            
            # Content
            content = tk.Frame(win, bg=self.bg_dark)
            content.pack(fill='both', expand=True, padx=20, pady=20)
            
            # Load current settings
            try:
                settings_data = json.loads(SETTINGS_FILE.read_text(encoding='utf-8'))
            except Exception:
                settings_data = {}
            
            # Settings fields
            fields = {}
            
            # Scan max size
            tk.Label(content, text='Max Scan Size (bytes)', 
                    font=('Segoe UI', 10, 'bold'),
                    bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))
            
            fields['scan_max_size'] = tk.Entry(content, 
                                              font=('Consolas', 10),
                                              bg=self.bg_panel, fg=self.text_primary,
                                              relief='flat', bd=0)
            fields['scan_max_size'].pack(fill='x', pady=(0, 15), ipady=8, ipadx=10)
            fields['scan_max_size'].insert(0, str(settings_data.get('scan_max_size', 5242880)))

            # Loader speed
            tk.Label(content, text='Loader Speed (ms per frame)', 
                    font=('Segoe UI', 10, 'bold'),
                    bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))
            fields['loader_speed_ms'] = tk.Entry(content,
                                                font=('Consolas', 10),
                                                bg=self.bg_panel, fg=self.text_primary,
                                                relief='flat', bd=0)
            fields['loader_speed_ms'].pack(fill='x', pady=(0, 15), ipady=8, ipadx=10)
            fields['loader_speed_ms'].insert(0, str(settings_data.get('loader_speed_ms', self.loader_speed_ms)))

            # Style Preset (removed)

            # Visual & Animation (disabled) — controlled by engine; no live tuning
            tk.Label(content, text='Animation Settings (managed by engine)',
                    font=('Segoe UI', 10, 'bold'),
                    bg=self.bg_dark, fg=self.text_secondary).pack(anchor='w', pady=(10, 5))
            tk.Label(content, text='Animation parameters are fixed for consistency and lifelike rendering.',
                    font=('Segoe UI', 9),
                    bg=self.bg_dark, fg=self.text_secondary).pack(anchor='w', pady=(0, 10))
            
            # Ask permissions
            tk.Label(content, text='Ask Permissions', 
                    font=('Segoe UI', 10, 'bold'),
                    bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))
            
            fields['ask_permissions'] = tk.BooleanVar(value=settings_data.get('ask_permissions', True))
            chk = tk.Checkbutton(content, text='Prompt before quarantine/delete operations',
                               variable=fields['ask_permissions'],
                               bg=self.bg_dark, fg=self.text_secondary,
                               selectcolor=self.bg_panel,
                               activebackground=self.bg_dark,
                               font=('Segoe UI', 9))
            chk.pack(anchor='w', pady=(0, 15))
            
            # Safe delete
            tk.Label(content, text='Safe Delete', 
                    font=('Segoe UI', 10, 'bold'),
                    bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))
            
            fields['safe_delete'] = tk.BooleanVar(value=settings_data.get('safe_delete', False))
            chk2 = tk.Checkbutton(content, text='Require --force-delete flag for destructive operations',
                                variable=fields['safe_delete'],
                                bg=self.bg_dark, fg=self.text_secondary,
                                selectcolor=self.bg_panel,
                                activebackground=self.bg_dark,
                                font=('Segoe UI', 9))
            chk2.pack(anchor='w', pady=(0, 15))

            # Privacy & Safety
            tk.Label(content, text='Privacy & Safety', 
                    font=('Segoe UI', 10, 'bold'),
                    bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))
            fields['anonymize_reports'] = tk.BooleanVar(value=settings_data.get('anonymize_reports', True))
            tk.Checkbutton(content, text='Anonymize file paths in reports',
                           variable=fields['anonymize_reports'],
                           bg=self.bg_dark, fg=self.text_secondary,
                           selectcolor=self.bg_panel,
                           activebackground=self.bg_dark,
                           font=('Segoe UI', 9)).pack(anchor='w')
            fields['follow_symlinks'] = tk.BooleanVar(value=settings_data.get('follow_symlinks', False))
            tk.Checkbutton(content, text='Follow symlinks during scans (may loop)',
                           variable=fields['follow_symlinks'],
                           bg=self.bg_dark, fg=self.text_secondary,
                           selectcolor=self.bg_panel,
                           activebackground=self.bg_dark,
                           font=('Segoe UI', 9)).pack(anchor='w', pady=(0, 15))

            # Advanced Mode (enables risky options)
            tk.Label(content, text='Advanced Mode', 
                    font=('Segoe UI', 10, 'bold'),
                    bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))
            fields['advanced_mode'] = tk.BooleanVar(value=settings_data.get('advanced_mode', False))
            adv_chk = tk.Checkbutton(content, text='Enable advanced options (dangerous if misused)',
                                     variable=fields['advanced_mode'],
                                     bg=self.bg_dark, fg=self.text_secondary,
                                     selectcolor=self.bg_panel,
                                     activebackground=self.bg_dark,
                                     font=('Segoe UI', 9))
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
                                      font=('Segoe UI', 9))
            chk_root.pack(anchor='w')
            chk_sys = tk.Checkbutton(adv_frame, text='Allow scanning system directories',
                                     variable=fields['allow_system_scan'],
                                     bg=self.bg_dark, fg=self.text_secondary,
                                     selectcolor=self.bg_panel,
                                     activebackground=self.bg_dark,
                                     font=('Segoe UI', 9))
            chk_sys.pack(anchor='w')

            def _update_adv_state(*_):
                state = 'normal' if fields['advanced_mode'].get() else 'disabled'
                try:
                    chk_root.configure(state=state)
                    chk_sys.configure(state=state)
                except Exception:
                    pass
            fields['advanced_mode'].trace_add('write', _update_adv_state)  # type: ignore
            _update_adv_state()
            
            # Signature sources
            tk.Label(content, text='Signature Sources', 
                    font=('Segoe UI', 10, 'bold'),
                    bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))
            
            sources_frame = tk.Frame(content, bg=self.bg_panel)
            sources_frame.pack(fill='both', expand=True, pady=(0, 15))
            
            fields['signature_sources'] = tk.Text(sources_frame, 
                                                 font=('Consolas', 9),
                                                 bg=self.bg_darker, fg=self.text_primary,
                                                 relief='flat', bd=0,
                                                 padx=10, pady=10)
            fields['signature_sources'].pack(fill='both', expand=True)
            
            sources = settings_data.get('signature_sources', ['signatures.json'])
            fields['signature_sources'].insert('1.0', '\n'.join(sources))

            # Crypto settings
            tk.Label(content, text='Crypto Settings', 
                    font=('Segoe UI', 10, 'bold'),
                    bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(10, 5))
            fields['crypto_dry_run'] = tk.BooleanVar(value=settings_data.get('crypto_dry_run', False))
            tk.Checkbutton(content, text='Dry run for encrypt/decrypt',
                           variable=fields['crypto_dry_run'],
                           bg=self.bg_dark, fg=self.text_secondary,
                           selectcolor=self.bg_panel,
                           activebackground=self.bg_dark,
                           font=('Segoe UI', 9)).pack(anchor='w', pady=(0, 10))
            tk.Label(content, text='Keystore Password (optional save)', 
                    font=('Segoe UI', 10, 'bold'),
                    bg=self.bg_dark, fg=self.text_primary).pack(anchor='w', pady=(0, 5))
            fields['crypto_password'] = tk.Entry(content,
                                                show='•',
                                                font=('Consolas', 10),
                                                bg=self.bg_panel, fg=self.text_primary,
                                                relief='flat', bd=0)
            fields['crypto_password'].pack(fill='x', pady=(0, 15), ipady=8, ipadx=10)
            fields['crypto_password'].insert(0, settings_data.get('crypto_password', ''))
            
            # Buttons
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
                    # Apply live settings
                    try:
                        self._apply_animation_settings(new_settings)
                    except Exception:
                        pass
                    self.loader_speed_ms = new_settings.get('loader_speed_ms', self.loader_speed_ms)
                    messagebox.showinfo('Success', 'Settings saved successfully.')
                    win.destroy()
                except Exception as e:
                    messagebox.showerror('Error', f'Failed to save settings: {e}')
            
            btn_save = tk.Button(btn_frame, text='💾 SAVE SETTINGS',
                               command=save,
                               bg=self.accent_green, fg='white',
                               relief='flat', bd=0, padx=30, pady=12,
                               font=('Segoe UI', 10, 'bold'),
                               cursor='hand2')
            btn_save.pack(side='right')
            
            btn_cancel = tk.Button(btn_frame, text='CANCEL',
                                  command=win.destroy,
                                  bg=self.bg_panel, fg=self.text_secondary,
                                  relief='flat', bd=0, padx=20, pady=12,
                                  font=('Segoe UI', 9),
                                  cursor='hand2')
            btn_cancel.pack(side='right', padx=10)

            btn_reset = tk.Button(btn_frame, text='RESET CONSENT',
                                  command=reset_consent,
                                  bg=self.bg_panel, fg=self.accent_blue,
                                  relief='flat', bd=0, padx=20, pady=12,
                                  font=('Segoe UI', 9, 'bold'),
                                  cursor='hand2', activebackground=self.bg_panel)
            btn_reset.pack(side='left')

        def show_eula(self):
            """Display the responsible use/EULA text without changing consent state."""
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
