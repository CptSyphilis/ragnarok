import glob
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

_SCR_DIR = Path(__file__).parent
if str(_SCR_DIR) not in sys.path:
    sys.path.insert(0, str(_SCR_DIR))

try:
    from . import events
except ImportError:
    import events

RULES_FILE = Path(__file__).with_name('cleaners.json')
GROUPS = ['Caches', 'Browsers', 'Privacy', 'AI tools', 'System']
KINDS = ('files', 'trash', 'firefox_history', 'system')
IN_FLATPAK = Path('/.flatpak-info').exists()
HOST_ROOT = '/run/host/root'
SYSTEM_PATHS = ('/var/cache/apt/archives', '/var/log', '/var/log/journal', '/var/crash')
MAX_RULES_BYTES = 1024 * 1024


@dataclass
class Category:
    id: str
    name: str
    group: str
    kind: str
    default: bool
    warning: str = ''
    needs_root: bool = False
    roots: list = field(default_factory=list)
    include: list = field(default_factory=list)
    exclude: list = field(default_factory=list)
    min_age_days: int = 0
    owner_only: bool = False
    command: str | None = None
    blocked: str | None = None


def _home_path_problem(path):
    if not isinstance(path, str) or not path.startswith('~/'):
        return f'{path!r} must start with ~/'
    if '..' in path.split('/'):
        return f'{path!r} must not contain ..'
    return None


def _str_list(value):
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def validate_rule(rule):
    if not isinstance(rule, dict):
        return 'rule is not an object'
    for key in ('id', 'name'):
        if not isinstance(rule.get(key), str) or not rule.get(key):
            return f'missing {key}'
    if rule.get('group') not in GROUPS:
        return f'unknown group {rule.get("group")!r}'
    kind = rule.get('kind')
    if kind not in KINDS:
        return f'unknown kind {kind!r}'
    if not isinstance(rule.get('default'), bool):
        return 'default must be true or false'
    paths = rule.get('paths')
    if not _str_list(paths) or (not paths and kind != 'trash'):
        return 'paths must be a list of strings'
    for key in ('include', 'exclude', 'locks', 'skip'):
        if key in rule and not _str_list(rule[key]):
            return f'{key} must be a list of strings'
    age = rule.get('min_age_days', 0)
    if not isinstance(age, int) or isinstance(age, bool) or age < 0:
        return 'min_age_days must be a whole number'
    for path in paths:
        if kind == 'system':
            if path not in SYSTEM_PATHS:
                return f'{path!r} is not an allowed system path'
            continue
        if path == '/tmp' and kind == 'files' and rule.get('owner_only') is True:
            continue
        problem = _home_path_problem(path)
        if problem:
            return problem
    for key in ('locks', 'skip'):
        for path in rule.get(key, []):
            problem = _home_path_problem(path)
            if problem:
                return problem
    if not isinstance(rule.get('lock_pids', False), bool):
        return 'lock_pids must be true or false'
    if kind == 'system' and (rule.get('needs_root') is not True or not isinstance(rule.get('command'), str)):
        return 'system rules need needs_root and a command'
    if kind != 'system' and rule.get('needs_root'):
        return 'only system rules may need root'
    return None


def load_rules(path=None):
    source = Path(path) if path else RULES_FILE
    try:
        if source.stat().st_size > MAX_RULES_BYTES:
            raise ValueError
        data = json.loads(source.read_text(encoding='utf-8'))
    except Exception:
        raise ValueError('Clean rules are unreadable')
    if not isinstance(data, list):
        raise ValueError('Clean rules are unreadable')
    rules = []
    seen = set()
    for rule in data:
        problem = validate_rule(rule)
        if problem is None and rule['id'] in seen:
            problem = 'duplicate id'
        if problem:
            events.debug(f'Skipping clean rule {rule.get("id") if isinstance(rule, dict) else rule!r}: {problem}')
            continue
        seen.add(rule['id'])
        rules.append(rule)
    return rules


def host_path(path):
    if IN_FLATPAK:
        return Path(HOST_ROOT + path)
    return Path(path)


def _expand(pattern, home):
    if pattern.startswith('~/'):
        full = glob.escape(str(home)) + pattern[1:]
        literal = str(home) + pattern[1:]
    else:
        literal = str(host_path(pattern))
        full = glob.escape(literal)
    if any(ch in pattern for ch in '*?['):
        return [Path(p) for p in sorted(glob.glob(full))]
    return [Path(literal)]


def _safe_root(path, home, in_home):
    text = os.path.abspath(path)
    if not os.path.lexists(text) or os.path.realpath(text) != text:
        return False
    if in_home:
        base = str(home)
        return text != base and text.startswith(base + os.sep)
    return True


def _roots(rule, home, mounts):
    if rule['kind'] == 'trash':
        try:
            from . import trash
        except ImportError:
            try:
                import trash
            except ImportError:
                return []
        roots = []
        for d in trash.trash_dirs(home, mounts):
            roots.extend(d / sub for sub in ('files', 'info', 'expunged'))
        return [r for r in roots if _safe_root(r, home, False)]
    skip = {os.path.abspath(p) for s in rule.get('skip', []) for p in _expand(s, home)}
    roots = []
    for pattern in rule['paths']:
        in_home = pattern.startswith('~/')
        for p in _expand(pattern, home):
            if os.path.abspath(p) in skip or p in roots:
                continue
            if _safe_root(p, home, in_home):
                roots.append(p)
    return roots


def _lock_held(path, rule):
    if not os.path.lexists(path):
        return False
    if rule.get('lock_pids') and not IN_FLATPAK:
        pid = os.path.basename(path).split('.')[0]
        if pid.isdigit() and not os.path.exists(f'/proc/{pid}'):
            return False
    return True


def discover(rules, home=None, mounts=None):
    home = Path(os.path.realpath(home if home is not None else Path.home()))
    found = []
    for rule in rules:
        roots = _roots(rule, home, mounts)
        if not roots:
            continue
        blocked = None
        if any(_lock_held(p, rule) for lock in rule.get('locks', []) for p in _expand(lock, home)):
            blocked = f'Close {rule.get("app", rule["name"])} to clean this'
        found.append(Category(
            id=rule['id'], name=rule['name'], group=rule['group'], kind=rule['kind'], default=rule['default'],
            warning=rule.get('warning', ''), needs_root=bool(rule.get('needs_root', False)), roots=roots,
            include=list(rule.get('include', [])), exclude=list(rule.get('exclude', [])),
            min_age_days=int(rule.get('min_age_days', 0)), owner_only=bool(rule.get('owner_only', False)),
            command=rule.get('command'), blocked=blocked))
    return found
