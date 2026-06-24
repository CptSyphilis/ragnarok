import time
import json
from pathlib import Path
import subprocess
from datetime import datetime

SCHED_FILE = Path(__file__).with_name('schedules.json')
STATE_FILE = Path(__file__).with_name('schedules_state.json')


def load_schedules():
    if not SCHED_FILE.exists():
        return []
    try:
        return json.loads(SCHED_FILE.read_text(encoding='utf-8'))
    except Exception:
        return []


def load_state():
    if not STATE_FILE.exists():
        return {}
    try:
        return json.loads(STATE_FILE.read_text(encoding='utf-8'))
    except Exception:
        return {}


def save_state(state):
    STATE_FILE.write_text(json.dumps(state), encoding='utf-8')


def cron_match(expr: str, dt: datetime) -> bool:
    parts = expr.split()
    if len(parts) != 5:
        return False
    vals = [dt.minute, dt.hour, dt.day, dt.month, dt.weekday()]
    for part, actual in zip(parts, vals):
        if part == '*':
            continue
        # support comma-separated integers
        ok = False
        for token in part.split(','):
            token = token.strip()
            if not token:
                continue
            try:
                if int(token) == actual:
                    ok = True
                    break
            except Exception:
                continue
        if not ok:
            return False
    return True


def run_scan(entry):
    path = entry.get('path')
    if not path:
        print(f"[scheduler_worker] Skipping entry with no path: {entry}")
        return
    sigs = entry.get('signatures')
    args = ['python3', str(Path(__file__).with_name('core.py')) ,'scan','--path', path, '--debug']
    if sigs:
        args += ['--signatures', sigs]
    subprocess.Popen(args)


def main(poll_interval=30):
    state = load_state()
    while True:
        schedules = load_schedules()
        now = datetime.now()
        for idx, s in enumerate(schedules):
            cron = s.get('when')
            if not cron:
                continue
            key = f'sched_{idx}_last'
            if cron_match(cron, now):
                last = state.get(key)
                # avoid running twice in same minute
                if last == now.strftime('%Y%m%d%H%M'):
                    continue
                run_scan(s)
                state[key] = now.strftime('%Y%m%d%H%M')
        save_state(state)
        time.sleep(poll_interval)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Ragnarok schedule poller')
    parser.add_argument('--poll', type=int, default=30, help='Poll interval in seconds')
    args = parser.parse_args()
    main(poll_interval=args.poll)
