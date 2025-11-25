Build instructions for Ragnarok Inno Setup installer

Requirements:
- Windows machine with Inno Setup (https://jrsoftware.org/)
- Copy the repository to Windows or mount the project files where Inno Setup can access them.

Steps:
1. Open Inno Setup Compiler.
2. Open installer\Ragnarok.iss.
3. Press Compile. The output will be in the same directory as specified by OutputBaseFilename.

Notes:
- The script expects assets and backend paths relative to the installer directory; ensure the repository layout is preserved.
- keystore.json WILL NOT be packaged; ensure it is not present when building installers to avoid bundling secrets.
