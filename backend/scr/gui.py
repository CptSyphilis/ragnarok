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

BASE = Path(__file__).parent
CORE = BASE / 'core.py'
LOGS = BASE / 'logs'
SETTINGS_FILE = BASE / 'settings.json'
SIGNATURES = BASE / 'signatures.json'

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
            self.geometry('900x650')
            self.settings = read_settings()
            self.scanned_count = 0
            self.match_count = 0
            self.create_widgets()

        def create_widgets(self):
            # Path selection
            frm_container = ttk.Frame(self, padding=(12, 12))
            frm_container.pack(fill='x')
            frm = ttk.Frame(frm_container)
            frm.pack(fill='x', padx=6, pady=6)

            ttk.Label(frm, text='Path to scan:').pack(side='left')
            self.path_var = tk.StringVar(value='.')
            self.path_entry = ttk.Entry(frm, textvariable=self.path_var, width=60)
            self.path_entry.pack(side='left', padx=6)
            ttk.Button(frm, text='Select Folder', command=lambda: self.path_var.set(filedialog.askdirectory(initialdir='.'))).pack(side='left', padx=4)
            ttk.Button(frm, text='Select File', command=lambda: self.path_var.set(filedialog.askopenfilename(initialdir='.'))).pack(side='left', padx=4)

            # Buttons
            btn_frame = ttk.Frame(frm_container)
            btn_frame.pack(fill='x', padx=6, pady=6)
            ttk.Button(btn_frame, text='Run Scan', command=self.run_scan).pack(side='left', padx=4)
            ttk.Button(btn_frame, text='Quarantine Matches', command=self.run_quarantine).pack(side='left', padx=4)
            ttk.Button(btn_frame, text='Delete Matches', command=self.run_delete).pack(side='left', padx=4)
            ttk.Button(btn_frame, text='Refresh Reports', command=self.list_reports).pack(side='left', padx=4)
            ttk.Button(btn_frame, text='Settings', command=self.open_settings).pack(side='left', padx=4)

            # Output area
            output_frame = ttk.Frame(self, padding=(12, 6))
            output_frame.pack(fill='both', expand=True)
            ttk.Label(output_frame, text='Output').pack(anchor='w')
            self.output = tk.Text(output_frame, wrap='none', bg='#1e1e1e', fg='#d4d4d4', insertbackground='#d4d4d4')
            self.output.pack(fill='both', expand=True, pady=6)

            # Status bar
            status_bar = ttk.Frame(self)
            status_bar.pack(side='bottom', fill='x')
            self.scanned_var = tk.StringVar(value='Scanned: 0')
            self.match_var = tk.StringVar(value='Matches: 0')
            self.status_var = tk.StringVar(value='Idle')
            ttk.Label(status_bar, textvariable=self.scanned_var).pack(side='left', padx=6)
            ttk.Label(status_bar, textvariable=self.match_var).pack(side='left', padx=6)
            ttk.Label(status_bar, textvariable=self.status_var).pack(side='right', padx=6)

            self.list_reports()

        def append_output(self, text):
            self.output.insert('end', text + '\n')
            self.output.see('end')

        def run_process(self, args):
            try:
                proc = subprocess.Popen([sys.executable] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            except Exception as e:
                self.append_output(f'Failed to start process: {e}')
                return

            self.scanned_count = 0
            self.match_count = 0
            self.scanned_var.set('Scanned: 0')
            self.match_var.set('Matches: 0')
            self.status_var.set('Scanning...')

            for line in proc.stdout:
                ln = line.rstrip('\n')
                self.append_output(ln)
                if 'SCANNING:' in ln:
                    self.scanned_count += 1
                    self.scanned_var.set(f'Scanned: {self.scanned_count}')
                if 'Match:' in ln or 'Match' in ln:
                    self.match_count += 1
                    self.match_var.set(f'Matches: {self.match_count}')

            proc.wait()
            self.status_var.set(f'Idle (exit {proc.returncode})')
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
            win = tk.Toplevel(self)
            win.title('Settings')
            win.geometry('600x420')
            txt = tk.Text(win)
            txt.pack(fill='both', expand=True, padx=6, pady=6)
            try:
                txt.insert('1.0', SETTINGS_FILE.read_text(encoding='utf-8'))
            except Exception:
                txt.insert('1.0', '{}')

            def save():
                txt_content = txt.get('1.0', 'end').strip()
                try:
                    data = json.loads(txt_content) if txt_content else {}
                    SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8')
                    self.settings = data
                    messagebox.showinfo('Saved', 'Settings saved successfully.')
                    win.destroy()
                except Exception as e:
                    messagebox.showerror('Error', f'Failed to save settings: {e}')

            ttk.Button(win, text='Save', command=save).pack(pady=6)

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
