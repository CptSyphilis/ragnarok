#!/usr/bin/env python3
"""Minimal Tkinter desktop GUI for Ragnarok scanner.
Provides: select path, run scan, view logs/reports, quarantine/delete controls.
Runs backend/scr/core.py as a subprocess to avoid import-time side effects.
This module is robust in headless environments: importing it won't fail if tkinter/Pillow are missing.
"""
import sys
import threading
import subprocess
import json
from pathlib import Path
import platform
import re

# optional drag-and-drop support via TkinterDnD2 (pip install TkinterDnD2)
HAVE_DND = False
tkdnd = None
try:
    import TkinterDnD2 as tkdnd
    HAVE_DND = True
except Exception:
    try:
        import tkinterdnd2 as tkdnd
        HAVE_DND = True
    except Exception:
        HAVE_DND = False

# on Windows detect dark mode preference
try:
    if platform.system() == 'Windows':
        import winreg
    else:
        winreg = None
except Exception:
    winreg = None

try:
    import tkinter as tk
    # Prefer ttkbootstrap for modern themes; fall back to ttk
    try:
        import ttkbootstrap as tb
        from ttkbootstrap import Style
        from ttkbootstrap import ttk
        BOOTSTRAP = True
    except Exception:
        BOOTSTRAP = False
        from tkinter import ttk
    from tkinter import filedialog, messagebox
    HAVE_TK = True
except Exception:
    # tkinter not available in this environment (e.g., headless CI); provide safe fallbacks
    tk = None
    ttk = None
    filedialog = None
    messagebox = None
    BOOTSTRAP = False
    HAVE_TK = False

# Optional Pillow for advanced image handling (scaling, blur, overlay)
try:
    from PIL import Image, ImageTk, ImageFilter, ImageOps
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

BASE = Path(__file__).parent
CORE = BASE / 'core.py'
LOGS = BASE / 'logs'
SETTINGS_FILE = BASE / 'settings.json'
SIGNATURES = BASE / 'signatures.json'
ASSETS_IMG = BASE.parent.parent / 'assets' / 'gui.png'

LOGS.mkdir(parents=True, exist_ok=True)


def read_settings():
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding='utf-8'))
    except Exception:
        return {}


# GUI base class: use tk.Tk when available, otherwise fall back to object so import is safe
GUI_BASE = tk.Tk if HAVE_TK else object


class RagnarokGUI(GUI_BASE):
    def __init__(self):
        # If tkinter isn't available, provide a lightweight CLI message and return
        if not HAVE_TK:
            print('tkinter not available in this environment. GUI disabled.')
            return

        # initialize with ttkbootstrap if available for a modern look
        if BOOTSTRAP:
            try:
                self.style = Style(theme='darkly' if self._detect_dark() else 'flatly')
                super().__init__()
            except Exception:
                super().__init__()
        else:
            super().__init__()

        self.title('Ragnarok Scanner')
        self.geometry('900x650')
        self.settings = read_settings()
        # counters for UI
        self.scanned_count = 0
        self.match_count = 0
        # store palette info
        self.dark = self._detect_dark()
        self.create_widgets()

    def _detect_dark(self):
        try:
            if winreg is not None:
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize')
                val, _ = winreg.QueryValueEx(key, 'AppsUseLightTheme')
                return (val == 0)
        except Exception:
            pass
        return False

    def create_widgets(self):
        frm_container = ttk.Frame(self, padding=(12, 12))
        frm_container.pack(fill='x')
        frm = ttk.Frame(frm_container)
        frm.pack(fill='x', padx=6, pady=6)

        ttk.Label(frm, text='Path to scan:').pack(side='left')
        self.path_var = tk.StringVar(value='.')
        # keep a reference to the entry so we can register drag-and-drop
        self.path_entry = ttk.Entry(frm, textvariable=self.path_var, width=60)
        self.path_entry.pack(side='left', padx=6)
        ttk.Button(frm, text='Select Folder', command=lambda: self.path_var.set(filedialog.askdirectory(initialdir='.'))).pack(side='left', padx=4)
        ttk.Button(frm, text='Select File', command=lambda: self.path_var.set(filedialog.askopenfilename(initialdir='.'))).pack(side='left', padx=4)

        # register drag-and-drop if available (requires TkinterDnD2)
        if HAVE_DND:
            try:
                if hasattr(self.path_entry, 'drop_target_register'):
                    self.path_entry.drop_target_register(tkdnd.DND_FILES)
                    self.path_entry.dnd_bind('<<Drop>>', self._on_drop)
            except Exception:
                pass

        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill='x', padx=10)
        ttk.Button(btn_frame, text='Run Scan', command=self.run_scan).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Quarantine Matches', command=self.run_quarantine).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Delete Matches', command=self.run_delete).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Refresh Reports', command=self.list_reports).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Settings', command=self.open_settings).pack(side='left', padx=4)

        # output area
        content_wrap = tk.Frame(self, bg='#0b0b0b', bd=2, relief='solid')
        content_wrap.pack(side='left', fill='both', expand=True, padx=8, pady=8)

        scan_frame = tk.Frame(content_wrap, bg='#0b0b0b')
        scan_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
        ttk.Label(scan_frame, text='Output', background='#0b0b0b', foreground='#e6e6e6').pack(anchor='w', padx=6, pady=6)
        self.output = tk.Text(scan_frame, wrap='none', bg='#141414', fg='#e6e6e6', insertbackground='#e6e6e6', bd=0, highlightthickness=0)
        self.output.pack(fill='both', expand=True, padx=6, pady=6)

        # Reports frame
        reports_frame = tk.Frame(content_wrap, bg='#0b0b0b')
        reports_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
        ttk.Label(reports_frame, text='Reports', background='#0b0b0b', foreground='#e6e6e6').pack(anchor='w', padx=6, pady=6)
        self.reports_list = tk.Listbox(reports_frame, bg='#141414', fg='#e6e6e6', bd=0, highlightthickness=0)
        self.reports_list.pack(fill='both', expand=True, padx=6, pady=6)
        ttk.Button(reports_frame, text='Open Report', command=self.open_report).pack(pady=6)

        # status bar
        status_bar = ttk.Frame(self)
        status_bar.pack(side='bottom', fill='x')
        self.scanned_var = tk.StringVar(value='Scanned: 0')
        self.match_var = tk.StringVar(value='Matches: 0')
        self.status_var = tk.StringVar(value='Idle')
        ttk.Label(status_bar, textvariable=self.scanned_var).pack(side='left', padx=6)
        ttk.Label(status_bar, textvariable=self.match_var).pack(side='left', padx=6)
        ttk.Label(status_bar, textvariable=self.status_var).pack(side='right', padx=6)

        self.list_reports()

    def _on_drop(self, event):
        data = event.data
        try:
            matches = re.findall(r'{([^}]*)}', data)
            if matches:
                first = matches[0]
            else:
                first = data.strip().split()[0]
            if first.startswith('file://'):
                first = first.replace('file://', '')
            self.path_var.set(first)
        except Exception:
            pass

    def append_output(self, text):
        try:
            self.output.insert('end', text + '\n')
            self.output.see('end')
        except Exception:
            print(text)

    def run_process(self, args):
        try:
            proc = subprocess.Popen([sys.executable] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        except Exception as e:
            self.append_output(f'Failed to start process: {e}')
            return

        # reset counters and start
        self.scanned_count = 0
        self.match_count = 0
        try:
            self.scanned_var.set('Scanned: 0')
            self.match_var.set('Matches: 0')
            self.status_var.set('Scanning...')
        except Exception:
            pass

        for line in proc.stdout:
            ln = line.rstrip('\n')
            self.append_output(ln)
            try:
                if 'TOTAL:' in ln:
                    m = re.search(r'TOTAL: (\d+)', ln)
                    if m:
                        total = int(m.group(1))
                if 'SCANNING:' in ln:
                    self.scanned_count += 1
                    try:
                        self.scanned_var.set(f'Scanned: {self.scanned_count}')
                    except Exception:
                        pass
                if 'Match:' in ln or 'Match' in ln:
                    self.match_count += 1
                    try:
                        self.match_var.set(f'Matches: {self.match_count}')
                    except Exception:
                        pass
            except Exception:
                pass

        proc.wait()
        try:
            self.status_var.set(f'Idle (exit {proc.returncode})')
        except Exception:
            pass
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
        settings = self.settings
        safe = settings.get('safe_delete', True)
        if safe:
            if not messagebox.askyesno('Confirm', 'Settings require safe_delete. Use force-delete?'):
                return
            force = True
        else:
            if not messagebox.askyesno('Confirm', 'Delete matched files? (This is destructive)'):
                return
            force = False
        args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES), '--delete', '--yes', '--debug']
        if force:
            args.append('--force-delete')
        threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

    def list_reports(self):
        try:
            self.reports_list.delete(0, 'end')
        except Exception:
            pass
        try:
            files = sorted(LOGS.glob('scan_*.json'), key=lambda p: p.stat().st_mtime, reverse=True)
            for p in files:
                try:
                    self.reports_list.insert('end', p.name)
                except Exception:
                    pass
        except Exception:
            pass

    def open_settings(self):
        try:
            win = tk.Toplevel(self)
        except Exception:
            return
        win.title('Settings')
        win.geometry('600x420')
        txt = tk.Text(win)
        txt.pack(fill='both', expand=True, padx=6, pady=6)
        try:
            txt.insert('1.0', SETTINGS_FILE.read_text(encoding='utf-8'))
        except Exception:
            txt.insert('1.0', '{}')

        def _save():
            txt_content = txt.get('1.0', 'end').strip()
            try:
                data = json.loads(txt_content) if txt_content else {}
                SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8')
                self.settings = data
                messagebox.showinfo('Saved', 'Settings saved successfully.')
                win.destroy()
            except Exception as e:
                messagebox.showerror('Error', f'Failed to save settings: {e}')

        ttk.Button(win, text='Save', command=_save).pack(pady=6)


if HAVE_TK:
    class ReportWindow(tk.Toplevel):
        def __init__(self, parent, data):
            super().__init__(parent)
            self.title('Scan Report')
            self.geometry('600x400')
            text = tk.Text(self)
            text.pack(fill='both', expand=True)
            text.insert('1.0', json.dumps(data, indent=2))
            text.config(state='disabled')
else:
    class ReportWindow:
        def __init__(self, parent, data):
            # tkinter not available; provide a simple console fallback
            print('Report:', json.dumps(data, indent=2))


if __name__ == '__main__':
    app = RagnarokGUI()
    # If tkinter not available, RagnarokGUI.__init__ prints a message and mainloop does nothing
    try:
        if HAVE_TK:
            app.mainloop()
    except Exception:
        pass
#!/usr/bin/env python3
"""Minimal Tkinter desktop GUI for Ragnarok scanner.
Provides: select path, run scan, view logs/reports, quarantine/delete controls.
Runs backend/scr/core.py as a subprocess to avoid import-time side effects.
This module is robust in headless environments: importing it won't fail if tkinter/Pillow are missing.
"""
import sys
import threading
import subprocess
import json
from pathlib import Path
import platform
import re

# optional drag-and-drop support via TkinterDnD2 (pip install TkinterDnD2)
HAVE_DND = False
tkdnd = None
try:
    import TkinterDnD2 as tkdnd
    HAVE_DND = True
except Exception:
    try:
        import tkinterdnd2 as tkdnd
        HAVE_DND = True
    except Exception:
        HAVE_DND = False

# on Windows detect dark mode preference
try:
    if platform.system() == 'Windows':
        import winreg
    else:
        winreg = None
except Exception:
    winreg = None

try:
    import tkinter as tk
    # Prefer ttkbootstrap for modern themes; fall back to ttk
    try:
        import ttkbootstrap as tb
        from ttkbootstrap import Style
        from ttkbootstrap import ttk
        BOOTSTRAP = True
    except Exception:
        BOOTSTRAP = False
        from tkinter import ttk
    from tkinter import filedialog, messagebox
    HAVE_TK = True
except Exception:
    # tkinter not available in this environment (e.g., headless CI); provide safe fallbacks
    tk = None
    ttk = None
    filedialog = None
    messagebox = None
    BOOTSTRAP = False
    HAVE_TK = False

# Optional Pillow for advanced image handling (scaling, blur, overlay)
try:
    from PIL import Image, ImageTk, ImageFilter, ImageOps
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

BASE = Path(__file__).parent
CORE = BASE / 'core.py'
LOGS = BASE / 'logs'
SETTINGS_FILE = BASE / 'settings.json'
SIGNATURES = BASE / 'signatures.json'
ASSETS_IMG = BASE.parent.parent / 'assets' / 'gui.png'

LOGS.mkdir(parents=True, exist_ok=True)


def read_settings():
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding='utf-8'))
    except Exception:
        return {}


# GUI base class: use tk.Tk when available, otherwise fall back to object so import is safe
GUI_BASE = tk.Tk if HAVE_TK else object


class RagnarokGUI(GUI_BASE):
    def __init__(self):
        # If tkinter isn't available, provide a lightweight CLI message and return
        if not HAVE_TK:
            print('tkinter not available in this environment. GUI disabled.')
            return

        # initialize with ttkbootstrap if available for a modern look
        if BOOTSTRAP:
            try:
                self.style = Style(theme='darkly' if self._detect_dark() else 'flatly')
                super().__init__()
            except Exception:
                super().__init__()
        else:
            super().__init__()

        self.title('Ragnarok Scanner')
        self.geometry('900x650')
        self.settings = read_settings()
        # counters for UI
        self.scanned_count = 0
        self.match_count = 0
        # store palette info
        self.dark = self._detect_dark()
        self.create_widgets()

    def _detect_dark(self):
        try:
            if winreg is not None:
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize')
                val, _ = winreg.QueryValueEx(key, 'AppsUseLightTheme')
                return (val == 0)
        except Exception:
            pass
        return False

    def create_widgets(self):
        frm_container = ttk.Frame(self, padding=(12, 12))
        frm_container.pack(fill='x')
        frm = ttk.Frame(frm_container)
        frm.pack(fill='x', padx=6, pady=6)

        ttk.Label(frm, text='Path to scan:').pack(side='left')
        self.path_var = tk.StringVar(value='.')
        # keep a reference to the entry so we can register drag-and-drop
        self.path_entry = ttk.Entry(frm, textvariable=self.path_var, width=60)
        self.path_entry.pack(side='left', padx=6)
        ttk.Button(frm, text='Select Folder', command=lambda: self.path_var.set(filedialog.askdirectory(initialdir='.'))).pack(side='left', padx=4)
        ttk.Button(frm, text='Select File', command=lambda: self.path_var.set(filedialog.askopenfilename(initialdir='.'))).pack(side='left', padx=4)

        # register drag-and-drop if available (requires TkinterDnD2)
        if HAVE_DND:
            try:
                if hasattr(self.path_entry, 'drop_target_register'):
                    self.path_entry.drop_target_register(tkdnd.DND_FILES)
                    self.path_entry.dnd_bind('<<Drop>>', self._on_drop)
            except Exception:
                pass

        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill='x', padx=10)
        ttk.Button(btn_frame, text='Run Scan', command=self.run_scan).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Quarantine Matches', command=self.run_quarantine).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Delete Matches', command=self.run_delete).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Refresh Reports', command=self.list_reports).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Settings', command=self.open_settings).pack(side='left', padx=4)

        # output area
        content_wrap = tk.Frame(self, bg='#0b0b0b', bd=2, relief='solid')
        content_wrap.pack(side='left', fill='both', expand=True, padx=8, pady=8)

        scan_frame = tk.Frame(content_wrap, bg='#0b0b0b')
        scan_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
        ttk.Label(scan_frame, text='Output', background='#0b0b0b', foreground='#e6e6e6').pack(anchor='w', padx=6, pady=6)
        self.output = tk.Text(scan_frame, wrap='none', bg='#141414', fg='#e6e6e6', insertbackground='#e6e6e6', bd=0, highlightthickness=0)
        self.output.pack(fill='both', expand=True, padx=6, pady=6)

        # Reports frame
        reports_frame = tk.Frame(content_wrap, bg='#0b0b0b')
        reports_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
        ttk.Label(reports_frame, text='Reports', background='#0b0b0b', foreground='#e6e6e6').pack(anchor='w', padx=6, pady=6)
        self.reports_list = tk.Listbox(reports_frame, bg='#141414', fg='#e6e6e6', bd=0, highlightthickness=0)
        self.reports_list.pack(fill='both', expand=True, padx=6, pady=6)
        ttk.Button(reports_frame, text='Open Report', command=self.open_report).pack(pady=6)

        # status bar
        status_bar = ttk.Frame(self)
        status_bar.pack(side='bottom', fill='x')
        self.scanned_var = tk.StringVar(value='Scanned: 0')
        self.match_var = tk.StringVar(value='Matches: 0')
        self.status_var = tk.StringVar(value='Idle')
        ttk.Label(status_bar, textvariable=self.scanned_var).pack(side='left', padx=6)
        ttk.Label(status_bar, textvariable=self.match_var).pack(side='left', padx=6)
        ttk.Label(status_bar, textvariable=self.status_var).pack(side='right', padx=6)

        self.list_reports()

    def _on_drop(self, event):
        data = event.data
        try:
            matches = re.findall(r'{([^}]*)}', data)
            if matches:
                first = matches[0]
            else:
                first = data.strip().split()[0]
            if first.startswith('file://'):
                first = first.replace('file://', '')
            self.path_var.set(first)
        except Exception:
            pass

    def append_output(self, text):
        try:
            self.output.insert('end', text + '\n')
            self.output.see('end')
        except Exception:
            print(text)

    def run_process(self, args):
        try:
            proc = subprocess.Popen([sys.executable] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        except Exception as e:
            self.append_output(f'Failed to start process: {e}')
            return

        # reset counters and start
        self.scanned_count = 0
        self.match_count = 0
        try:
            self.scanned_var.set('Scanned: 0')
            self.match_var.set('Matches: 0')
            self.status_var.set('Scanning...')
        except Exception:
            pass

        for line in proc.stdout:
            ln = line.rstrip('\n')
            self.append_output(ln)
            try:
                if 'TOTAL:' in ln:
                    m = re.search(r'TOTAL: (\d+)', ln)
                    if m:
                        total = int(m.group(1))
                if 'SCANNING:' in ln:
                    self.scanned_count += 1
                    try:
                        self.scanned_var.set(f'Scanned: {self.scanned_count}')
                    except Exception:
                        pass
                if 'Match:' in ln or 'Match' in ln:
                    self.match_count += 1
                    try:
                        self.match_var.set(f'Matches: {self.match_count}')
                    except Exception:
                        pass
            except Exception:
                pass

        proc.wait()
        try:
            self.status_var.set(f'Idle (exit {proc.returncode})')
        except Exception:
            pass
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
        settings = self.settings
        safe = settings.get('safe_delete', True)
        if safe:
            if not messagebox.askyesno('Confirm', 'Settings require safe_delete. Use force-delete?'):
                return
            force = True
        else:
            if not messagebox.askyesno('Confirm', 'Delete matched files? (This is destructive)'):
                return
            force = False
        args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES), '--delete', '--yes', '--debug']
        if force:
            args.append('--force-delete')
        threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

    def list_reports(self):
        try:
            self.reports_list.delete(0, 'end')
        except Exception:
            pass
        try:
            files = sorted(LOGS.glob('scan_*.json'), key=lambda p: p.stat().st_mtime, reverse=True)
            for p in files:
                try:
                    self.reports_list.insert('end', p.name)
                except Exception:
                    pass
        except Exception:
            pass

    def open_settings(self):
        try:
            win = tk.Toplevel(self)
        except Exception:
            return
        win.title('Settings')
        win.geometry('600x420')
        txt = tk.Text(win)
        txt.pack(fill='both', expand=True, padx=6, pady=6)
        try:
            txt.insert('1.0', SETTINGS_FILE.read_text(encoding='utf-8'))
        except Exception:
            txt.insert('1.0', '{}')

        def _save():
            txt_content = txt.get('1.0', 'end').strip()
            try:
                data = json.loads(txt_content) if txt_content else {}
                SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8')
                self.settings = data
                messagebox.showinfo('Saved', 'Settings saved successfully.')
                win.destroy()
            except Exception as e:
                messagebox.showerror('Error', f'Failed to save settings: {e}')

        ttk.Button(win, text='Save', command=_save).pack(pady=6)


class ReportWindow(tk.Toplevel) if HAVE_TK else object:
    if HAVE_TK:
        def __init__(self, parent, data):
            super().__init__(parent)
            self.title('Scan Report')
            self.geometry('600x400')
            text = tk.Text(self)
            text.pack(fill='both', expand=True)
            text.insert('1.0', json.dumps(data, indent=2))
            text.config(state='disabled')


if __name__ == '__main__':
    app = RagnarokGUI()
    # If tkinter not available, RagnarokGUI.__init__ prints a message and mainloop does nothing
    try:
        if HAVE_TK:
            app.mainloop()
    except Exception:
        pass
 

        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill='x', padx=10)
        ttk.Button(btn_frame, text='Run Scan', command=self.run_scan).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Quarantine Matches', command=self.run_quarantine).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Delete Matches', command=self.run_delete).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Refresh Reports', command=self.list_reports).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Settings', command=self.open_settings).pack(side='left', padx=4)

        # background image (if available) - will be updated on resize
        self.bg_label = None
        self.bg_photo = None
        if ASSETS_IMG.exists():
            if HAVE_PIL:
                try:
                    self.bg_label = tk.Label(self)
                    self.bg_label.place(relx=0, rely=0, relwidth=1, relheight=1)
                except Exception:
                    self.bg_label = None
            else:
                # fallback: use Tk PhotoImage (may not scale or support all PNGs)
                try:
                    self.bg_photo = tk.PhotoImage(file=str(ASSETS_IMG))
                    self.bg_label = tk.Label(self, image=self.bg_photo)
                    self.bg_label.place(relx=0, rely=0, relwidth=1, relheight=1)
                except Exception:
                    self.bg_label = None
        # Left navigation and content area
        # bind resize to update background scaling
        try:
            self.bind('<Configure>', lambda e: self._update_background_async())
            self._bg_update_scheduled = False
        except Exception:
            pass
        btn_style = 'primary' if BOOTSTRAP else None
        left_nav = ttk.Frame(self, width=160)
        left_nav.pack(side='left', fill='y', padx=8, pady=8)
        nav_buttons = [ ('Scan','scan'), ('Reports','reports'), ('Encrypt','encrypt'), ('Decrypt','decrypt') ]
        for label, name in nav_buttons:
            btn = ttk.Button(left_nav, text=label, command=(lambda n=name: self.show_frame(n)), width=18, bootstyle=('primary' if BOOTSTRAP else None))
            btn.pack(pady=6)
        ttk.Separator(left_nav, orient='horizontal').pack(fill='x', pady=8)
        ttk.Button(left_nav, text='Settings', command=self.open_settings).pack(pady=6)

        # content area with dark background and red accent border
        content_wrap = tk.Frame(self, bg='#0b0b0b', bd=2, relief='solid')
        content_wrap.pack(side='left', fill='both', expand=True, padx=8, pady=8)

        # frames for each view
        self.frames = {}
        for name in ('scan','reports','encrypt','decrypt'):
            f = tk.Frame(content_wrap, bg='#0b0b0b')
            f.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.frames[name] = f

        # Scan frame
        scan_frame = self.frames['scan']
        ttk.Label(scan_frame, text='Output', background='#0b0b0b', foreground='#e6e6e6').pack(anchor='w', padx=6, pady=6)
        self.scan_canvas = tk.Canvas(scan_frame, highlightthickness=0, bg='#0b0b0b')
        self.scan_canvas.pack(fill='both', expand=True, padx=6, pady=6)
        self.output = tk.Text(scan_frame, wrap='none', bg='#141414', fg='#e6e6e6', insertbackground='#e6e6e6', bd=0, highlightthickness=0)
        # create window after overlay so z-order correct (overlay drawn first)
        self.scan_text_window = self.scan_canvas.create_window(12, 36, anchor='nw', window=self.output, width=760, height=420)
        # prepare translucent overlay placeholders
        self._panel_img = None
        self._panel_img_tk = None
        self.after(100, lambda: self.update_overlay())
        # style text to match overlay (no white)
        try:
            self.output.config(bg='#141414', fg='#e6e6e6', insertbackground='#e6e6e6', relief='flat', borderwidth=0)
        except Exception:
            pass

        # Reports frame
        reports_frame = self.frames['reports']
        ttk.Label(reports_frame, text='Reports', background='#0b0b0b', foreground='#e6e6e6').pack(anchor='w', padx=6, pady=6)
        self.reports_list = tk.Listbox(reports_frame, bg='#141414', fg='#e6e6e6', bd=0, highlightthickness=0)
        self.reports_list.pack(fill='both', expand=True, padx=6, pady=6)
        ttk.Button(reports_frame, text='Open Report', command=self.open_report).pack(pady=6)

        # Encrypt frame
        enc_frame = self.frames['encrypt']
        enc_container = ttk.Frame(enc_frame)
        enc_container.place(relx=0.5, rely=0.2, anchor='n')
        self.enc_path_var = tk.StringVar(value='')
        ttk.Label(enc_container, text='File or directory:').grid(row=0, column=0, sticky='w', pady=(6,2))
        entry_frame = ttk.Frame(enc_container)
        entry_frame.grid(row=1, column=0, pady=(0,8))
        ttk.Entry(entry_frame, textvariable=self.enc_path_var, width=60).pack(side='left', padx=(0,6))
        ttk.Button(entry_frame, text='Select File', command=lambda: self.enc_path_var.set(filedialog.askopenfilename(initialdir='.'))).pack(side='left', padx=4)
        ttk.Button(entry_frame, text='Select Folder', command=lambda: self.enc_path_var.set(filedialog.askdirectory(initialdir='.'))).pack(side='left', padx=4)
        ttk.Label(enc_container, text='Password:').grid(row=2, column=0, sticky='w')
        self.enc_pass = tk.StringVar()
        ttk.Entry(enc_container, textvariable=self.enc_pass, show='*', width=40).grid(row=3, column=0, pady=(4,8))
        ttk.Button(enc_container, text='Encrypt', command=self.run_encrypt).grid(row=4, column=0, pady=6)

        # Decrypt frame
        dec_frame = self.frames['decrypt']
        dec_container = ttk.Frame(dec_frame)
        dec_container.place(relx=0.5, rely=0.2, anchor='n')
        self.dec_path_var = tk.StringVar(value='')
        ttk.Label(dec_container, text='Select encrypted file:').grid(row=0, column=0, sticky='w', pady=(6,2))
        dec_entry_frame = ttk.Frame(dec_container)
        dec_entry_frame.grid(row=1, column=0, pady=(0,8))
        ttk.Entry(dec_entry_frame, textvariable=self.dec_path_var, width=60).pack(side='left', padx=(0,6))
        ttk.Button(dec_entry_frame, text='Select File', command=lambda: self.dec_path_var.set(filedialog.askopenfilename(initialdir=str(BASE / 'backups')))).pack(side='left', padx=4)
        ttk.Button(dec_entry_frame, text='Select Folder', command=lambda: self.dec_path_var.set(filedialog.askdirectory(initialdir=str(BASE / 'backups')))).pack(side='left', padx=4)
        ttk.Label(dec_container, text='Password:').grid(row=2, column=0, sticky='w')
        self.dec_pass = tk.StringVar()
        ttk.Entry(dec_container, textvariable=self.dec_pass, show='*', width=40).grid(row=3, column=0, pady=(4,8))
        ttk.Button(dec_container, text='Decrypt', command=self.run_decrypt).grid(row=4, column=0, pady=6)

        self.list_reports()

        def show_frame(self, name):
        # lift the requested frame, lower others
        for k, f in self.frames.items():
            if k == name:
                f.lift()
            else:
                f.lower()

        def _update_background_async(self):
        # debounce frequent resize events
        if getattr(self, '_bg_update_scheduled', False):
            return
        self._bg_update_scheduled = True
        self.after(100, self.update_background)

        def update_background(self):
        self._bg_update_scheduled = False
        if not HAVE_PIL or not ASSETS_IMG.exists() or self.bg_label is None:
            return
        try:
            w = max(200, self.winfo_width())
            h = max(200, self.winfo_height())
            img = Image.open(str(ASSETS_IMG)).convert('RGBA')
            # scale to cover (crop if necessary)
            img = ImageOps.fit(img, (w, h), Image.LANCZOS)
            # apply moderate blur and darken for legibility
            img = img.filter(ImageFilter.GaussianBlur(radius=4))
            dark = Image.new('RGBA', img.size, (0,0,0,160))
            img = Image.alpha_composite(img, dark)
            self._bg_img = ImageTk.PhotoImage(img)
            self.bg_label.config(image=self._bg_img)
            # regenerate overlay when background changes
            self.update_overlay()
        except Exception:
            pass

        def update_overlay(self):
        if not HAVE_PIL:
            return
        try:
            # overlay size matches canvas
            c = self.scan_canvas
            w = max(200, c.winfo_width())
            h = max(200, c.winfo_height())
            panel_w = max(300, int(w * 0.9))
            panel_h = max(200, int(h * 0.9))
            # create rounded rectangle overlay
            overlay = Image.new('RGBA', (panel_w, panel_h), (0,0,0,100))
            # draw rounded corners by mask
            mask = Image.new('L', (panel_w, panel_h), 0)
            from PIL import ImageDraw
            draw = ImageDraw.Draw(mask)
            radius = 12
            draw.rounded_rectangle((0,0,panel_w, panel_h), radius=radius, fill=200)
            overlay.putalpha(mask)
            self._panel_img = overlay
            self._panel_img_tk = ImageTk.PhotoImage(overlay)
            # place on canvas behind text
            c.delete('panel')
            c.create_image( (w - panel_w)//2, (h - panel_h)//6, anchor='nw', image=self._panel_img_tk, tags='panel')
            c.tag_lower('panel')
            # pick a representative background color from the overlay center and apply to text/list widgets
            try:
                px = overlay.getpixel((panel_w//2, panel_h//2))
                r,g,b,a = px
                solid = '#%02x%02x%02x' % (r,g,b)
                self.output.config(bg=solid)
                try:
                    self.reports_list.config(bg=solid)
                except Exception:
                    pass
            except Exception:
                pass
            # adjust text window to sit on the panel
            margin_x = (w - panel_w)//2 + 20
            margin_y = (h - panel_h)//6 + 20
            text_w = panel_w - 40
            text_h = panel_h - 40
            c.coords(self.scan_text_window, margin_x, margin_y)
            c.itemconfigure(self.scan_text_window, width=text_w, height=text_h)
        except Exception:
            pass

        def browse(self):
        # allow selecting a directory or a single file (directory preferred)
        d = filedialog.askdirectory(initialdir='.')
        if d:
            self.path_var.set(d)
            return
        # fallback to file selection
        f = filedialog.askopenfilename(initialdir='.')
        if f:
            self.path_var.set(f)

        def _on_drop(self, event):
        # event.data may contain one or more paths, possibly wrapped in braces
        data = event.data
        try:
            matches = re.findall(r'{([^}]*)}', data)
            if matches:
                first = matches[0]
            else:
                first = data.strip().split()[0]
            # strip file:// prefix if present
            if first.startswith('file://'):
                first = first.replace('file://', '')
            self.path_var.set(first)
        except Exception:
            pass

        def append_output(self, text):
        self.output.insert('end', text + '\n')
        self.output.see('end')

        def run_process(self, args):
        # Run a subprocess and stream output to the text widget
        try:
            proc = subprocess.Popen([sys.executable] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        except Exception as e:
            self.append_output(f'Failed to start process: {e}')
            return
        # reset counters and start progress
        self.scanned_count = 0
        self.match_count = 0
        try:
            self.scanned_var.set('Scanned: 0')
            self.match_var.set('Matches: 0')
            self.progress.start()
            self.status_var.set('Scanning...')
        except Exception:
            pass
        for line in proc.stdout:
            ln = line.rstrip('\n')
            self.append_output(ln)
            # parse debug lines for UI updates
            try:
                if 'TOTAL:' in ln:
                    m = re.search(r'TOTAL: (\d+)', ln)
                    if m:
                        total = int(m.group(1))
                        try:
                            self.progress.config(mode='determinate', maximum=total)
                        except Exception:
                            pass
                if 'SCANNING:' in ln:
                    self.scanned_count += 1
                    self.scanned_var.set(f'Scanned: {self.scanned_count}')
                    try:
                        self.progress['value'] = self.scanned_count
                    except Exception:
                        pass
                    m = re.search(r'SCANNING: (.*)', ln)
                    if m:
                        self.status_var.set(f'Scanning: {m.group(1)}')
                if 'Match:' in ln or 'Match' in ln:
                    self.match_count += 1
                    self.match_var.set(f'Matches: {self.match_count}')
            except Exception:
                pass
        proc.wait()
        try:
            self.progress.stop()
            self.status_var.set(f'Idle (exit {proc.returncode})')
        except Exception:
            pass
        self.append_output(f'Process exited with {proc.returncode}')
        self.list_reports()

        def run_scan(self):
        path = self.path_var.get() or '.'
        args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES)]
        # always run in debug from GUI to get output
        args += ['--debug']
        threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def run_quarantine(self):
        path = self.path_var.get() or '.'
        args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES), '--quarantine', '--debug']
        threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def run_delete(self):
        path = self.path_var.get() or '.'
        settings = self.settings
        safe = settings.get('safe_delete', True)
        if safe:
            if not messagebox.askyesno('Confirm', 'Settings require safe_delete. Use force-delete?'):
                return
            force = True
        else:
            if not messagebox.askyesno('Confirm', 'Delete matched files? (This is destructive)'):
                return
            force = False
        args = [str(CORE), 'scan', '--path', path, '--signatures', str(SIGNATURES), '--delete', '--yes', '--debug']
        if force:
            args.append('--force-delete')
        threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

    # Encryption / Decryption helpers
        def browse_encrypt(self):
        # prefer file selection; allow directory as fallback
        f = filedialog.askopenfilename(initialdir='.')
        if f:
            self.enc_path_var.set(f)
            return
        d = filedialog.askdirectory(initialdir='.')
        if d:
            self.enc_path_var.set(d)

        def browse_decrypt(self):
        # prefer selecting a file, fallback to directory
        f = filedialog.askopenfilename(initialdir=str(BASE / 'backups'))
        if f:
            self.dec_path_var.set(f)
            return
        d = filedialog.askdirectory(initialdir=str(BASE / 'backups'))
        if d:
            self.dec_path_var.set(d)

        def run_encrypt(self):
        target = self.enc_path_var.get() or '.'
        pwd = self.enc_pass.get() if hasattr(self, 'enc_pass') else ''
        if not pwd:
            messagebox.showerror('Error', 'Password is required for encryption')
            return
        args = [str(BASE / 'encrypter.py'), target, '--password', pwd]
        threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def run_decrypt(self):
        target = self.dec_path_var.get() or str(BASE / 'backups')
        pwd = self.dec_pass.get() if hasattr(self, 'dec_pass') else ''
        if not pwd:
            messagebox.showerror('Error', 'Password is required for decryption')
            return
        args = [str(BASE / 'decrypter.py'), '--password', pwd, target]
        threading.Thread(target=self.run_process, args=(args,), daemon=True).start()

        def list_reports(self):
        self.reports_list.delete(0, 'end')
        try:
            files = sorted(LOGS.glob('scan_*.json'), key=lambda p: p.stat().st_mtime, reverse=True)
            for p in files:
                self.reports_list.insert('end', p.name)
        except Exception:
            pass
        # populate settings text if present
        try:
            txt = SETTINGS_FILE.read_text(encoding='utf-8')
            if hasattr(self, 'settings_text'):
                self.settings_text.delete('1.0', 'end')
                self.settings_text.insert('1.0', txt)
        except Exception:
            pass

        def save_settings(self):
        # Deprecated for main window; settings are edited in a separate window via open_settings
        return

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
        def _save():
            txt_content = txt.get('1.0', 'end').strip()
            try:
                data = json.loads(txt_content) if txt_content else {}
                SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8')
                self.settings = data
                messagebox.showinfo('Saved', 'Settings saved successfully.')
                win.destroy()
            except Exception as e:
                messagebox.showerror('Error', f'Failed to save settings: {e}')
        ttk.Button(win, text='Save', command=_save).pack(pady=6)

        def open_report(self):
        sel = self.reports_list.curselection()
        if not sel:
            return
        name = self.reports_list.get(sel[0])
        p = LOGS / name
        try:
            data = json.loads(p.read_text(encoding='utf-8'))
            ReportWindow(self, data)
        except Exception as e:
            messagebox.showerror('Error', f'Failed to open report: {e}')


    class ReportWindow(tk.Toplevel):
        def __init__(self, parent, data):
            super().__init__(parent)
            self.title('Scan Report')
            self.geometry('600x400')
            text = tk.Text(self)
            text.pack(fill='both', expand=True)
            text.insert('1.0', json.dumps(data, indent=2))
            text.config(state='disabled')


else:
    # Fallback non-GUI stub when tkinter is not available (e.g., headless CI)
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
        # If the GUI is disabled or mainloop fails, exit gracefully
        pass
