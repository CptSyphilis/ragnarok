# Ragnarok Installer - Post-Installation Guide

## Welcome to Ragnarok!

Thank you for installing Ragnarok, the advanced signature-based malware scanner.

## Quick Start

### Launch Ragnarok

**Option 1: Desktop/Start Menu Shortcut**
- Click the "Ragnarok" shortcut from your Start Menu or Desktop
- The GUI will launch automatically

**Option 2: Command Line**
- Open PowerShell or Command Prompt
- Navigate to installation directory: `cd "C:\Program Files\Ragnarok"`
- Run: `.\ragnarok.cmd`

### First Scan (GUI)

1. **Accept the EULA**: On first launch, you'll see the responsible use consent dialog - review and accept to continue
2. **Browse**: Click "Browse" to select a folder to scan
3. **Scan**: Click "Scan" to start malware detection
4. **Review**: Check the scan report in the results pane
5. **Action**: Quarantine or delete suspicious files as needed

### First Scan (CLI)

```powershell
# Scan a specific directory
ragnarok.cmd scan --path "C:\Users\YourName\Downloads" --debug

# Scan current directory with anonymized paths in report
ragnarok.cmd scan --path . --anonymize
```

## Update Signatures

**GUI Method:**
- Click "Settings" → "Update Signatures"
- Signatures are downloaded from the latest database automatically

**CLI Method:**
```powershell
# From installation directory
cd "C:\Program Files\Ragnarok\backend\scr"
python signatures_updater.py path\to\new_signatures.txt --merge
```

## Premium Features (Licensing)

To unlock decryption and restore capabilities:

1. Purchase a license key from the website
2. Set environment variable:
   ```powershell
   # PowerShell (per-session)
   $env:RAGNAROK_LICENSE_KEY = "your_license_key_here"
   
   # PowerShell (persistent - System)
   [System.Environment]::SetEnvironmentVariable("RAGNAROK_LICENSE_KEY", "your_license_key_here", "Machine")
   ```
3. Restart Ragnarok to activate the license

## File Locations

- **Installation**: `C:\Program Files\Ragnarok\`
- **Logs**: `C:\Program Files\Ragnarok\backend\scr\logs\`
- **Quarantine**: `C:\Program Files\Ragnarok\backend\scr\quarantine\`
- **Encrypted Backups**: `C:\Program Files\Ragnarok\backend\scr\backups\encrypted\`
- **User Config**: `C:\Users\YourName\Documents\LettKrypt_Config\` (keystore, settings)

## Settings

**Access Settings**: Click "Settings" button in GUI

**Privacy & Safety**:
- **Anonymize Reports**: Hash file paths in JSON reports (SHA256)
- **Follow Symlinks**: Scan through symbolic links (off by default)

**Advanced Mode** (toggle to unlock):
- **Allow Root Scan**: Scan root/system directories (dangerous - off by default)
- **Allow System Scan**: Scan Windows system directories (dangerous - off by default)

**Consent**:
- **Show EULA**: Re-display the responsible use agreement
- **Reset Consent**: Clear your consent flag (will prompt again on next action)

## Troubleshooting

**"Python not found" error:**
- Install Python 3.8+ from [python.org](https://www.python.org/downloads/)
- Ensure Python is in your PATH
- Restart your terminal/command prompt

**GUI doesn't launch:**
- Run `ragnarok.cmd` from Command Prompt to see error messages
- Check if tkinter is installed: `python -m tkinter`
- Reinstall Python with "tcl/tk and IDLE" option checked

**Permission errors on scan:**
- Run Command Prompt or PowerShell as Administrator
- Or: exclude protected system directories from scan

**Missing dependencies:**
```powershell
cd "C:\Program Files\Ragnarok\backend"
pip install -r requirements.txt
```

## Documentation

For full documentation, see `README.md` in the installation directory or visit the project repository.

## Uninstall

1. Run "Add or Remove Programs" from Windows Settings
2. Select "Ragnarok" and click Uninstall
3. Follow the uninstaller prompts

Quarantined files and encrypted backups are preserved during uninstall. To remove them:
```powershell
Remove-Item -Recurse "C:\Program Files\Ragnarok\backend\scr\quarantine"
Remove-Item -Recurse "C:\Program Files\Ragnarok\backend\scr\backups"
```

## Support

- Issues/Bugs: [GitHub Issues](https://github.com/CptSyphilis/ragnarok/issues)
- Documentation: [GitHub README](https://github.com/CptSyphilis/ragnarok)

---

**Responsible Use Notice**: Ragnarok is a security tool. Use it lawfully, ethically, and with proper authorization. See EULA in Settings for full terms.
