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

; Secure keystore - include if present
; Keystore packaging intentionally removed to avoid bundling secrets. Manage keystore out-of-band and do not include it in installer builds.

[Icons]
Name: "{group}\Ragnarok"; Filename: "{app}\backend\scr\core.py"; IconFilename: "{app}\assets\LettKrypt_icon32.ico"

[Run]
Filename: "{app}\backend\scr\core.py"; Description: "Run Ragnarok scanner"; Flags: nowait postinstall skipifsilent
