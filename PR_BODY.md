# GUI: pop-out HAL eye; docs & cleanup (v0.0.14)

## Summary
- Replace legacy Tk canvas “eye” with a dedicated ModernGL pop-out window.
- Auto-start the eye after the splash; right-click inside the eye to exit.
- Updated docs to clarify pop-out behavior and env controls.
- Added safe cleanup script to prevent chat/transcript artifacts from landing in the repo.

## Changes
- `backend/scr/gui.py`: remove canvas hub, auto-start pop-out renderer, rename button to “Pop-out Eye”/“Close Eye”.
- `backend/scr/HAL_EYE_README.md`: document pop-out flow, standalone launcher (`run_eye.py --debug`), env knobs.
- `intro.md`: bump to v0.0.14; add Quick Start, Where To Start, Maintainer Checklist.
- `.gitignore`: ignore chat/transcript artifacts (`chat_logs/`, `*.chat.*`, `*.transcript.*`, etc.).
- `scripts/cleanup_chat_artifacts.ps1`: list/remove chat/transcript artifacts (safe by default).

## User Impact
- Eye now runs as a separate window for higher fidelity and stability.
- No extra setup: auto-starts after splash; button toggles it on demand.
- Right-click to close the renderer window.

## Env Controls (optional)
- `HAL_EYE_SIZE` (e.g., `520`)
- `HAL_EYE_POP` (`1` to place window top-left)
- `HAL_EYE_VIGNETTE` (0.0–1.0)
- `HAL_EYE_FOLLOW_STRENGTH` (0.0–1.0)

## Testing Steps
1. `python backend/scr/gui.py` (Windows PowerShell)
2. Observe pop-out eye auto-start, breathing and mouse-follow.
3. Right-click inside the eye to exit; re-open via “Pop-out Eye” button.
4. Optionally set:
   ```powershell
   $env:HAL_EYE_SIZE='520'
   $env:HAL_EYE_POP='1'
   python backend/scr/gui.py
   ```

## Security Notes
- Subprocess use remains `shell=False`.
- Size limits and input validation intact in core/scripts.
- `.gitignore` and cleanup script reduce risk of committing chat/transcripts.

## Backwards Compatibility
- GUI functions unchanged for scanning/encrypt/decrypt.
- Standalone renderer preserved via `backend/scr/run_eye.py --debug`.
