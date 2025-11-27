# Ragnarok v0.0.14

Highlights
- ModernGL pop‑out HAL eye: The eye now runs in its own window for crisp visuals and stability. It auto‑starts after the splash and can be closed with a right‑click inside the eye. The GUI button toggles it (Pop‑out Eye / Close Eye).
- Docs & Quick Start: Clear instructions for launching the GUI, using the standalone renderer, and tuning env vars.
- Repo hygiene: Added ignore rules and a cleanup script to help avoid committing chat/transcript artifacts.

How to Launch
- GUI (Windows PowerShell):
  ```powershell
  python backend/scr/gui.py
  ```
- Standalone renderer (debug):
  ```powershell
  python backend/scr/run_eye.py --debug
  ```

Optional Env Knobs
- `HAL_EYE_SIZE` (e.g., `520`)
- `HAL_EYE_POP` (`1` to place the window top‑left)
- `HAL_EYE_VIGNETTE` (0.0–1.0)
- `HAL_EYE_FOLLOW_STRENGTH` (0.0–1.0)

Upgrade Notes
- The legacy Tk canvas eye has been removed from the main GUI; visuals now come from the pop‑out renderer.
- No action needed for most users — defaults are sensible. Power users can tweak env vars.

Security & Stability
- Subprocess calls use `shell=False`.
- Size limits remain enforced for JSON/files.
- `.gitignore` blocks chat/transcript patterns; use `scripts/cleanup_chat_artifacts.ps1` to list/remove any local artifacts.

Acknowledgements
- Thanks for testing and feedback on renderer stability and UX polish.
