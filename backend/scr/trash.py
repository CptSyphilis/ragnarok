import os
from pathlib import Path

MOUNT_PREFIXES = ('/mnt/', '/media/', '/run/media/')


def _mount_points():
    points = []
    try:
        with open('/proc/self/mounts', encoding='utf-8', errors='surrogateescape') as fh:
            for line in fh:
                parts = line.split()
                if len(parts) < 2:
                    continue
                point = parts[1].replace('\\040', ' ').replace('\\011', '\t').replace('\\134', '\\')
                if point.startswith(MOUNT_PREFIXES):
                    points.append(Path(point))
    except OSError:
        pass
    return points


def trash_dirs(home=None, mounts=None):
    home = Path(home) if home is not None else Path.home()
    mounts = _mount_points() if mounts is None else mounts
    found = []
    main = home / '.local/share/Trash'
    if main.is_dir():
        found.append(main)
    name = f'.Trash-{os.getuid()}'
    for mount in mounts:
        candidate = Path(mount) / name
        if candidate.is_dir() and candidate not in found:
            found.append(candidate)
    return found
