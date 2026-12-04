<p align="center">
  <img src="assets/gui.png" alt="Ragnarok - End of Days for Malware" width="720">
</p>

<p align="center">
  A signature-based malware scanner for Linux, with quarantine and file encryption built in.<br>
  Desktop GUI or command line.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/platform-Linux-informational" alt="Linux">
  <img src="https://img.shields.io/badge/python-3.10%2B-blue" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT license">
</p>

---

Ragnarok scans files against a list of string, regex and hex signatures, writes a JSON report, and can move matches into quarantine or encrypt them. It can also run ClamAV alongside its own signatures, and scan on a schedule.

> [!WARNING]
> Ragnarok is an educational project, not a replacement for a commercial antivirus. Quarantine, delete and encrypt change real files on your disk. Keep backups and check what an action does before you confirm it. There is no warranty, and a lost encryption password cannot be recovered.

## Install

As a Flatpak (recommended). This builds Ragnarok with everything it needs and adds it to your app menu:

```bash
git clone https://github.com/CptSyphilis/ragnarok.git
cd ragnarok
flatpak install --user flathub org.freedesktop.Platform//26.08 org.freedesktop.Sdk//26.08
flatpak-builder --user --install --force-clean build-dir flatpak/io.github.CptSyphilis.Ragnarok.yml
flatpak run io.github.CptSyphilis.Ragnarok
```

The Flatpak can read and change files anywhere on your computer, so it can scan all of it, but it has no internet access, and keeps its settings, reports and quarantine in `~/.var/app/io.github.CptSyphilis.Ragnarok/`. ClamAV isn't available inside the Flatpak.

From source, with Python 3.10 or newer:

```bash
git clone https://github.com/CptSyphilis/ragnarok.git
cd ragnarok
pip install -r backend/requirements.txt
sudo apt install python3-tk      # for the GUI (Debian, Ubuntu, Pop!_OS)
sudo apt install clamav          # optional, for --clamav
```

Run from source, Ragnarok keeps its settings in `~/.config/ragnarok/` and its reports, quarantine and backups in `~/.local/share/ragnarok/`.

## Usage

Start the desktop app from your app menu, or:

```bash
flatpak run io.github.CptSyphilis.Ragnarok      # Flatpak
python3 backend/scr/gui.py                      # from source
```

START SCAN scans the whole computer and skips `/proc`, `/sys`, `/dev` and `/run`. To scan only part of it, use SCAN SELECTED FOLDER/FILES. While a scan runs you can pause, resume or stop it.

Or use the command line. A plain scan only reports what it finds; nothing is moved or deleted.

```bash
flatpak run --command=ragnarok-cli io.github.CptSyphilis.Ragnarok scan --path ~/Downloads   # Flatpak
python3 backend/scr/core.py scan --path ~/Downloads                                         # from source
```

`--path` takes several files or folders at once.

The other commands below are shown for the source version.

| Option | What it does |
| --- | --- |
| `--quarantine` | Move matched files into quarantine |
| `--delete --yes` | Permanently delete matched files |
| `--clamav` | Also scan with ClamAV |
| `--anonymize` | Store hashed file paths in the report instead of real ones |
| `--max-size N` | Skip files larger than N bytes (default 5 MB) |
| `--follow-symlinks` | Follow symbolic links (off by default) |
| `--allow-root`, `--allow-system` | Allow scanning `/` or system folders like `/proc` and `/dev` (blocked by default) |

Act on what a scan found. `--matches-out` saves the list of matched files, and `quarantine` and `remove` work from that list without scanning again. `remove` deletes for good and is refused while Safe delete is on in the settings, unless you add `--force-delete`:

```bash
python3 backend/scr/core.py scan --path ~/Downloads --matches-out matches.json
python3 backend/scr/core.py quarantine --from matches.json
python3 backend/scr/core.py remove --from matches.json
```

Every command takes `--json` to print its progress as one JSON object per line, which is what the desktop app reads.

Quarantine and encrypt in one step. Matches are backed up, moved to quarantine, and the backups are encrypted:

```bash
python -m backend.scr.quarantine_encrypt --path ~/Downloads --password PASSWORD
```

Encrypt or decrypt files directly. Both ask for the keystore password, or read it from standard input when it is piped in, so it never ends up in your shell history or the process list. Encrypt saves encrypted copies in the backups folder and leaves the originals alone; decrypt restores them into the `restored` folder:

```bash
python3 backend/scr/core.py encrypt --path /path/to/folder
python3 backend/scr/core.py decrypt
```

The first encryption creates a password-protected key at `~/.config/ragnarok/keystore.json`. `--keystore FILE` uses a different one.

Scheduled scans. The first command saves a schedule; the second keeps running and starts scans when the schedule matches:

```bash
python3 backend/scr/core.py schedule --cron "*/30 * * * *" --path ~/Downloads
python3 backend/scr/scheduler_worker.py --poll 30
```

Update signatures from a local file, or from a URL that returns `{"signatures": [...], "sha256": "..."}`:

```bash
python3 backend/scr/signatures_updater.py signatures.txt --merge
python3 backend/scr/signatures_autoupdater.py https://raw.githubusercontent.com/you/repo/main/sigs.json
```

## Troubleshooting

- **GUI won't start:** install Tkinter with `sudo apt install python3-tk`, or use the command line.
- **Import errors:** run `pip install -r backend/requirements.txt` and check that you're on Python 3.10+.
- **Permission denied:** you're scanning a folder you don't own, or a protected system path.
- **Decryption fails:** the password is wrong, or the `cryptography` package is missing.
- **No signatures loaded:** check that `backend/scr/signatures.json` exists.

## License

MIT. See [LICENSE](LICENSE).
