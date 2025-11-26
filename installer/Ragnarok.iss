; Inno Setup script generated for Ragnarok
; Build with Inno Setup on Windows (https://jrsoftware.org/isinfo.php)

[Setup]
AppName=Ragnarok
AppVersion=0.0.12
DefaultDirName={pf}\Ragnarok
DefaultGroupName=Ragnarok
OutputBaseFilename=RagnarokInstaller
Compression=lzma
SolidCompression=yes
DefaultBitmapVisible=no

; Use the largest icon for the installer and smaller icons for the executable
SetupIconFile=..\assets\LettKrypt_icon256.ico

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
; Backend scripts
Source: "..\backend\scr\core.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\encrypter.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\decrypter.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\encrypter_config.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\encrypter_settings.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\encrypter_stats.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\licensing.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\quarantine_encrypt.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\scheduler_worker.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\scheduler.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\signatures_updater.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\signatures_autoupdater.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\pathmanager.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\config_path.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\signatures.json"; DestDir: "{app}\backend\scr"; Flags: ignoreversion
Source: "..\backend\scr\gui.py"; DestDir: "{app}\backend\scr"; Flags: ignoreversion

; Frontend
Source: "..\frontend\*"; DestDir: "{app}\frontend"; Flags: ignoreversion recursesubdirs createallsubdirs

; Assets
Source: "..\assets\LettKrypt_icon16.ico"; DestDir: "{app}\assets"; Flags: ignoreversion
Source: "..\assets\LettKrypt_icon32.ico"; DestDir: "{app}\assets"; Flags: ignoreversion
Source: "..\assets\LettKrypt_icon256.ico"; DestDir: "{app}\assets"; Flags: ignoreversion

; Documentation
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "INSTALLER_README.md"; DestDir: "{app}"; DestName: "QUICK_START.md"; Flags: ignoreversion

; Launcher
Source: "ragnarok.cmd"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Ragnarok"; Filename: "{app}\ragnarok.cmd"; IconFilename: "{app}\assets\LettKrypt_icon32.ico"
Name: "{commondesktop}\Ragnarok"; Filename: "{app}\ragnarok.cmd"; IconFilename: "{app}\assets\LettKrypt_icon32.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\ragnarok.cmd"; Description: "Run Ragnarok"; Flags: nowait postinstall skipifsilent

[Dirs]
; Create writable dirs for logs/quarantine (do not ship contents)
Name: "{app}\backend\scr\logs"; Flags: uninsalwaysuninstall
Name: "{app}\backend\scr\backups"; Flags: uninsalwaysuninstall
Name: "{app}\backend\scr\restored"; Flags: uninsalwaysuninstall
Name: "{app}\backend\scr\quarantine"; Flags: uninsalwaysuninstall

[InstallDelete]
; Ensure sensitive or temp files are not included or left behind
Type: filesandordirs; Name: "{app}\backend\scr\secure"
Type: filesandordirs; Name: "{app}\backend\scr\backups"
Type: filesandordirs; Name: "{app}\backend\scr\restored"
Type: filesandordirs; Name: "{app}\backend\scr\quarantine"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop icon"; GroupDescription: "Additional icons:"; Flags: unchecked
