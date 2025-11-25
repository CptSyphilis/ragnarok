#!/usr/bin/env python3
"""Safe GUI wrapper for Ragnarok scanner.
This is an opt-in, simpler GUI that degrades cleanly when tkinter is unavailable.
Use it instead of `gui.py` if you want a more stable import experience.
"""
import sys
import threading
import subprocess
import json
from pathlib import Path
import re

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    HAVE_TK = True
except Exception:
    tk = None
    ttk = None
    filedialog = None
    messagebox = None
    HAVE_TK = False

BASE = Path(__file__).parent
CORE = BASE / 'core.py'
LOGS = BASE / 'logs'
SIGNATURES = BASE / 'signatures.json'


class RagnarokGUI:
    """Simple wrapper: launches a minimal Tk window when available, otherwise prints usage."""
    def __init__(self):
        if not HAVE_TK:
            print('tkinter not available. Run scanner from CLI: python backend/scr/core.py scan --path .')
            return
        self.root = tk.Tk()
        self.root.title('Ragnarok Scanner (Safe)')
        self.root.geometry('800x500')
        self.path_var = tk.StringVar(value='.')
        frm = ttk.Frame(self.root, padding=8)
        frm.pack(fill='x')
        ttk.Label(frm, text='Path:').pack(side='left')
        ttk.Entry(frm, textvariable=self.path_var, width=60).pack(side='left', padx=6)
        ttk.Button(frm, text='Scan', command=self.run_scan).pack(side='left', padx=6)

        self.output = tk.Text(self.root, bg='#111', fg='#eee')
        self.output.pack(fill='both', expand=True, padx=8, pady=8)

    def append_output(self, text):
        if not HAVE_TK:
            print(text)
            return
        self.output.insert('end', text + '\n')
        self.output.see('end')

    def run_process(self, args):
        try:
            proc = subprocess.Popen([sys.executable] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        except Exception as e:
            self.append_output(f'Failed to start process: {e}')
            return
        for line in proc.stdout:
            self.append_output(line.rstrip('\n'))
        proc.wait()
        self.append_output(f'Process exited with {proc.returncode}')

    def run_scan(self):
        path = self.path_var.get() or '.'
        args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES), '--debug']
        threading.Thread(target=self.run_process, args=(args,), daemon=True).start()


if __name__ == '__main__':
    gui = RagnarokGUI()
    if HAVE_TK:
        gui.root.mainloop()
    else:
        print('GUI unavailable; run the scanner using the CLI.')
