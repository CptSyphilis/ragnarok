#!/usr/bin/env python3
"""Minimal Tkinter desktop GUI for Ragnarok scanner.
Provides: select path, run scan, view logs/reports, quarantine/delete controls.
This module is robust in headless environments: importing it won't fail if tkinter is missing.
"""
import sys
import threading
import subprocess
import json
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    HAVE_TK = True
except Exception:
    tk = None  # type: ignore
    ttk = None  # type: ignore
    filedialog = None  # type: ignore
    messagebox = None  # type: ignore
    HAVE_TK = False

try:
    from PIL import Image, ImageTk, ImageDraw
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

LOGS.mkdir(parents=True, exist_ok=True)


def read_settings():
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding='utf-8'))
    except Exception:
        return {}


if HAVE_TK:
    class RagnarokGUI(tk.Tk):
        def __init__(self):
            super().__init__()
            self.title('Ragnarok Scanner')
            self.geometry('1200x750')
            self.settings = read_settings()
            self.scanned_count = 0
            self.match_count = 0
            self.current_view = 'scan'
            self.is_scanning = False
            self.loader_angle = 0
            self.bg_image = None
            self.bg_label = None
            
            # Dark cybersecurity theme
            self.bg_dark = '#0d1117'
            self.bg_darker = '#010409'
            self.bg_panel = '#161b22'
            self.bg_panel_hover = '#1c2128'
            self.border_color = '#30363d'
            self.accent_red = '#f85149'
            self.accent_blue = '#58a6ff'
            self.accent_green = '#3fb950'
            self.accent_purple = '#bc8cff'
            self.text_primary = '#e6edf3'
            self.text_secondary = '#7d8590'
            
            self.configure(bg=self.bg_dark)
            self.create_widgets()
            self.setup_background()
            self.bind('<Configure>', self.on_resize)

        def create_widgets(self):
            # Left sidebar
            sidebar = tk.Frame(self, bg=self.bg_darker, width=220)
            sidebar.pack(side='left', fill='y')
            sidebar.pack_propagate(False)
            
            # Logo/Title
            logo_frame = tk.Frame(sidebar, bg=self.bg_darker, height=80)
            logo_frame.pack(fill='x')
            logo_frame.pack_propagate(False)
            
            tk.Label(logo_frame, text='⚡ RAGNAROK', 
                    font=('Segoe UI', 16, 'bold'),
                    bg=self.bg_darker, fg=self.accent_red).pack(pady=20)
            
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
            
            tk.Label(top_inner, text='TARGET PATH', 
                    font=('Segoe UI', 8, 'bold'),
                    bg=self.bg_panel, fg=self.text_secondary).pack(anchor='w')
            
            path_frame = tk.Frame(top_inner, bg=self.bg_dark, highlightbackground=self.border_color,
                                 highlightthickness=1)
            path_frame.pack(fill='x', pady=(4, 0))
            
            self.path_var = tk.StringVar(value='.')
            self.path_entry = tk.Entry(path_frame, textvariable=self.path_var,
                                      font=('Consolas', 10),
                                      bg=self.bg_dark, fg=self.text_primary,
                                      relief='flat', bd=0,
                                      insertbackground=self.accent_blue)
            self.path_entry.pack(side='left', fill='both', expand=True, padx=10, pady=8)
            
            btn_folder = tk.Button(path_frame, text='📁',
                                  command=lambda: self.path_var.set(filedialog.askdirectory(initialdir='.')),
                                  bg=self.bg_panel, fg=self.text_secondary,
                                  relief='flat', bd=0, padx=12, pady=6,
                                  font=('Segoe UI', 11), cursor='hand2')
            btn_folder.pack(side='right', padx=4)
            
            btn_file = tk.Button(path_frame, text='📄',
                                command=lambda: self.path_var.set(filedialog.askopenfilename(initialdir='.')),
                                bg=self.bg_panel, fg=self.text_secondary,
                                relief='flat', bd=0, padx=12, pady=6,
                                font=('Segoe UI', 11), cursor='hand2')
            btn_file.pack(side='right')
            
            # Action buttons bar
            action_bar = tk.Frame(main, bg=self.bg_dark, height=60)
            action_bar.pack(fill='x', padx=2)
            action_bar.pack_propagate(False)
            
            action_inner = tk.Frame(action_bar, bg=self.bg_dark)
            action_inner.pack(fill='x', padx=20, pady=10)
            
            # Scan button (prominent)
            scan_btn = tk.Button(action_inner, text='▶  RUN SCAN',
                                command=self.run_scan,
                                bg=self.accent_red, fg='white',
                                relief='flat', bd=0, padx=28, pady=10,
                                font=('Segoe UI', 10, 'bold'),
                                cursor='hand2')
            scan_btn.pack(side='left', padx=(0, 10))
            
            # Secondary actions
            for text, cmd, color in [
                ('QUARANTINE', self.run_quarantine, self.accent_blue),
                ('DELETE', self.run_delete, self.text_secondary)
            ]:
                btn = tk.Button(action_inner, text=text, command=cmd,
                               bg=self.bg_panel, fg=color,
                               relief='flat', bd=0, padx=20, pady=10,
                               font=('Segoe UI', 9, 'bold'),
                               cursor='hand2',
                               highlightbackground=self.border_color,
                               highlightthickness=1)
                btn.pack(side='left', padx=4)
            
            # Output panel
            output_frame = tk.Frame(main, bg=self.bg_panel, highlightbackground=self.border_color,
                                   highlightthickness=1)
            output_frame.pack(fill='both', expand=True, padx=2, pady=2)
            
            output_header = tk.Frame(output_frame, bg=self.bg_panel, height=40)
            output_header.pack(fill='x')
            output_header.pack_propagate(False)
            
            tk.Label(output_header, text='CONSOLE OUTPUT',
                    font=('Segoe UI', 8, 'bold'),
                    bg=self.bg_panel, fg=self.text_secondary).pack(side='left', padx=20, pady=10)
            
            # Metrics on header
            metrics_frame = tk.Frame(output_header, bg=self.bg_panel)
            metrics_frame.pack(side='right', padx=20)
            
            self.scanned_var = tk.StringVar(value='0')
            self.match_var = tk.StringVar(value='0')
            
            tk.Label(metrics_frame, text='FILES:',
                    font=('Segoe UI', 8), bg=self.bg_panel, fg=self.text_secondary).pack(side='left', padx=(0, 4))
            tk.Label(metrics_frame, textvariable=self.scanned_var,
                    font=('Segoe UI', 10, 'bold'), bg=self.bg_panel, fg=self.accent_blue).pack(side='left', padx=(0, 16))
            
            tk.Label(metrics_frame, text='THREATS:',
                    font=('Segoe UI', 8), bg=self.bg_panel, fg=self.text_secondary).pack(side='left', padx=(0, 4))
            tk.Label(metrics_frame, textvariable=self.match_var,
                    font=('Segoe UI', 10, 'bold'), bg=self.bg_panel, fg=self.accent_red).pack(side='left')
            
            tk.Frame(output_frame, bg=self.border_color, height=1).pack(fill='x')
            
            # Console
            self.output = tk.Text(output_frame, wrap='word',
                                 bg=self.bg_darker, fg=self.text_primary,
                                 font=('Consolas', 9),
                                 relief='flat', bd=0,
                                 padx=20, pady=15,
                                 insertbackground=self.accent_green)
            self.output.pack(fill='both', expand=True)
            
            # Status bar
            status_bar = tk.Frame(main, bg=self.bg_panel, height=35)
            status_bar.pack(fill='x', side='bottom')
            status_bar.pack_propagate(False)
            
            tk.Frame(status_bar, bg=self.border_color, height=1).pack(fill='x', side='top')
            
            # Loader canvas
            self.loader_canvas = tk.Canvas(status_bar, width=20, height=20, 
                                          bg=self.bg_panel, highlightthickness=0)
            self.loader_canvas.pack(side='left', padx=(20, 10), pady=8)
            
            self.status_var = tk.StringVar(value='Ready')
            tk.Label(status_bar, textvariable=self.status_var,
                    font=('Segoe UI', 9), bg=self.bg_panel, fg=self.text_secondary).pack(side='left', pady=8)
            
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
                overlay = Image.new('RGBA', img.size, (0, 0, 0, 180))
                img = Image.alpha_composite(img, overlay)
                
                self.bg_image = ImageTk.PhotoImage(img)
                self.bg_label.config(image=self.bg_image)
            except Exception:
                pass
        
        def draw_loader(self):
            """Draw spinning loader animation"""
            if not self.is_scanning:
                self.loader_canvas.delete('all')
                return
            
            self.loader_canvas.delete('all')
            
            # Draw circular loader
            size = 16
            center = 10
            
            # Calculate arc positions
            start_angle = self.loader_angle
            extent = 270
            
            self.loader_canvas.create_arc(
                center - size//2, center - size//2,
                center + size//2, center + size//2,
                start=start_angle, extent=extent,
                outline=self.accent_blue, width=2,
                style='arc'
            )
            
            # Update angle
            self.loader_angle = (self.loader_angle + 10) % 360
            
            # Schedule next frame
            if self.is_scanning:
                self.after(50, self.draw_loader)
        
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

        def append_output(self, text):
            self.output.insert('end', text + '\n')
            self.output.see('end')

        def run_process(self, args):
            try:
                proc = subprocess.Popen([sys.executable] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            except Exception as e:
                self.append_output(f'Failed to start process: {e}')
                return

            self.is_scanning = True
            self.draw_loader()
            
            self.scanned_count = 0
            self.match_count = 0
            self.scanned_var.set('0')
            self.match_var.set('0')
            self.status_var.set('Scanning...')

            for line in proc.stdout:
                ln = line.rstrip('\n')
                self.append_output(ln)
                if 'SCANNING:' in ln:
                    self.scanned_count += 1
                    self.scanned_var.set(f'{self.scanned_count}')
                if 'Match:' in ln or 'Match' in ln:
                    self.match_count += 1
                    self.match_var.set(f'{self.match_count}')

            proc.wait()
            self.is_scanning = False
            self.status_var.set(f'Complete (exit {proc.returncode})')
            self.append_output(f'Process exited with {proc.returncode}')
            self.list_reports()

        def run_scan(self):
            path = self.path_var.get() or '.'
            args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES), '--debug']
            threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def run_quarantine(self):
            path = self.path_var.get() or '.'
            args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES), '--quarantine', '--debug']
            threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def run_delete(self):
            path = self.path_var.get() or '.'
            if not messagebox.askyesno('Confirm', 'Delete matched files? (This is destructive)'):
                return
            args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES), '--delete', '--yes', '--debug']
            threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def list_reports(self):
            pass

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
            
            tk.Label(header, text='⚙️ Settings', 
                    font=('Segoe UI', 16, 'bold'),
                    bg=self.bg_panel, fg=self.text_primary).pack(side='left', padx=20, pady=15)
            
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
            
            # Buttons
            btn_frame = tk.Frame(win, bg=self.bg_dark)
            btn_frame.pack(fill='x', padx=20, pady=20)
            
            def save():
                try:
                    new_settings = {
                        'scan_max_size': int(fields['scan_max_size'].get()),
                        'ask_permissions': fields['ask_permissions'].get(),
                        'safe_delete': fields['safe_delete'].get(),
                        'signature_sources': [
                            line.strip() 
                            for line in fields['signature_sources'].get('1.0', 'end').strip().split('\n')
                            if line.strip()
                        ]
                    }
                    
                    SETTINGS_FILE.write_text(json.dumps(new_settings, indent=2), encoding='utf-8')
                    self.settings = new_settings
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
