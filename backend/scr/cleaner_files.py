import os
import stat
import time
from fnmatch import fnmatch

PROGRESS_INTERVAL = 0.1
DAY = 86400


def _device_of(path):
    return os.lstat(path).st_dev


def _wanted(name, st, category, cutoff, uid):
    if category.include and not any(fnmatch(name, pat) for pat in category.include):
        return False
    if cutoff is not None and st.st_mtime >= cutoff:
        return False
    if uid is not None and st.st_uid != uid:
        return False
    return True


def _candidates(category, now, should_stop, state):
    now = time.time() if now is None else now
    cutoff = now - category.min_age_days * DAY if category.min_age_days else None
    uid = os.getuid() if category.owner_only else None
    for root in category.roots:
        root = str(root)
        try:
            st = os.lstat(root)
        except OSError:
            state['skipped'] += 1
            continue
        if stat.S_ISREG(st.st_mode):
            if _wanted(os.path.basename(root), st, category, cutoff, uid):
                if should_stop and should_stop():
                    state['stopped'] = True
                    return
                yield root, st.st_size
            continue
        if not stat.S_ISDIR(st.st_mode):
            continue
        device = _device_of(root)
        stack = [(root, True)]
        while stack:
            folder, top = stack.pop()
            try:
                entries = os.scandir(folder)
            except OSError:
                state['skipped'] += 1
                continue
            with entries:
                for entry in entries:
                    if top and any(fnmatch(entry.name, pat) for pat in category.exclude):
                        continue
                    try:
                        est = entry.stat(follow_symlinks=False)
                    except OSError:
                        state['skipped'] += 1
                        continue
                    if stat.S_ISDIR(est.st_mode):
                        try:
                            if _device_of(entry.path) != device:
                                continue
                        except OSError:
                            state['skipped'] += 1
                            continue
                        stack.append((entry.path, False))
                        state['dirs'].append(entry.path)
                    elif stat.S_ISREG(est.st_mode) or stat.S_ISLNK(est.st_mode):
                        if not _wanted(entry.name, est, category, cutoff, uid):
                            continue
                        if should_stop and should_stop():
                            state['stopped'] = True
                            return
                        yield entry.path, est.st_size


def _state():
    return {'skipped': 0, 'stopped': False, 'dirs': []}


def measure(category, now=None, should_stop=None):
    state = _state()
    size = files = 0
    for _, n in _candidates(category, now, should_stop, state):
        size += n
        files += 1
    return size, files


def clean(category, now=None, should_stop=None, on_progress=None):
    state = _state()
    freed = removed = 0
    last = 0.0
    for path, size in _candidates(category, now, should_stop, state):
        try:
            os.unlink(path)
        except OSError:
            state['skipped'] += 1
            continue
        freed += size
        removed += 1
        if on_progress:
            tick = time.monotonic()
            if tick - last >= PROGRESS_INTERVAL:
                last = tick
                on_progress(freed)
    for folder in reversed(state['dirs']):
        try:
            os.rmdir(folder)
        except OSError:
            pass
    if on_progress:
        on_progress(freed)
    return {'freed': freed, 'removed': removed, 'skipped': state['skipped'], 'stopped': state['stopped']}


def human_size(n):
    if n <= 0:
        return '-'
    if n < 1024:
        return f'{n} B'
    value = float(n)
    for unit in ('KB', 'MB', 'GB', 'TB'):
        value /= 1024
        if value < 1024 or unit == 'TB':
            return f'{value:.1f} {unit}'
