#!/usr/bin/env python3
"""
Convert ISO-8601 UTC timestamps (ending with Z) in `intro.md` to local OS timezone.

This script finds timestamp tokens like `2025-11-25T19:45:00.000Z` in the `changes:`
section and replaces them with the local-time ISO string (including offset), e.g.
`2025-11-25T20:45:00.000+01:00`.

Run from the repository root: `python scripts/convert_changelog_timestamps.py`
"""
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTRO = ROOT / "intro.md"

ISO_Z_RE = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z)")


def z_to_local(iso_z: str) -> str:
    # replace Z with +00:00 for fromisoformat
    iso = iso_z.replace("Z", "+00:00")
    dt = datetime.fromisoformat(iso)
    # convert to local timezone
    local = dt.astimezone()
    # Preserve milliseconds if present, and output offset-aware ISO
    # Python's isoformat includes seconds with microseconds; we'll trim to milliseconds
    s = local.isoformat()
    # Convert microseconds to milliseconds for readability if present
    if local.microsecond:
        ms = int(local.microsecond / 1000)
        # remove microseconds part then add milliseconds
        s = local.strftime("%Y-%m-%dT%H:%M:%S") + f".{ms:03d}" + local.strftime("%z")
        # insert colon in offset (+HHMM -> +HH:MM)
        s = s[:-5] + s[-5:-2] + ":" + s[-2:]
    else:
        # add colon into offset (+HHMM -> +HH:MM)
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        elif re.search(r"[+-]\d{4}$", s):
            s = s[:-5] + s[-5:-2] + ":" + s[-2:]
    return s


def convert_file(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    changed = False

    def repl(m: re.Match) -> str:
        nonlocal changed
        orig = m.group(1)
        new = z_to_local(orig)
        if new != orig:
            changed = True
            return new
        return orig

    new_text = ISO_Z_RE.sub(repl, text)
    if changed:
        path.write_text(new_text, encoding="utf-8")
        print(f"Updated timestamps in {path}")
        return 0
    else:
        print(f"No UTC 'Z' timestamps found in {path}")
        return 0


if __name__ == "__main__":
    if not INTRO.exists():
        print(f"File not found: {INTRO}")
        raise SystemExit(2)
    raise SystemExit(convert_file(INTRO))
