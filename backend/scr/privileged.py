import subprocess
import sys
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import cleaner_rules
except ImportError:
    import cleaner_rules

COMMANDS = {
    'apt_cache': 'apt-get clean',
    'journal': 'journalctl --vacuum-time=14d',
    'old_logs': "find /var/log -type f \\( -name '*.gz' -o -name '*.[0-9]' -o -name '*.old' \\) -delete",
    'crash_reports': 'find /var/crash -mindepth 1 -delete',
}
CANCELLED_CODES = (126, 127)
MARKER = 'ragnarok:'


def _known(ids):
    return [i for i in dict.fromkeys(ids) if i in COMMANDS]


def build_script(ids):
    known = _known(ids)
    if not known:
        return ''
    lines = ['export PATH=/usr/sbin:/usr/bin:/sbin:/bin']
    for i in known:
        lines.append(COMMANDS[i])
        lines.append(f'echo "{MARKER}{i}:$?"')
    return '\n'.join(lines) + '\n'


def command_prefix():
    if cleaner_rules.IN_FLATPAK:
        return ['flatpak-spawn', '--host', 'pkexec']
    return ['pkexec']


def run(ids, runner=subprocess.run):
    script = build_script(ids)
    if not script:
        return {}
    proc = runner(command_prefix() + ['/bin/sh', '-c', script], capture_output=True, text=True)
    if proc.returncode in CANCELLED_CODES:
        return None
    results = {i: False for i in _known(ids)}
    for line in (proc.stdout or '').splitlines():
        if not line.startswith(MARKER):
            continue
        name, _, code = line[len(MARKER):].rpartition(':')
        if name in results:
            results[name] = code.strip() == '0'
    return results
