"""Scheduler stub: stores schedules and provides a CLI to list them.
This is intentionally simple and does not run scheduled jobs.
"""
from pathlib import Path
import json

SCHED = Path(__file__).with_name('schedules.json')


def list_schedules():
    if not SCHED.exists():
        print('No schedules found')
        return
    data = json.loads(SCHED.read_text(encoding='utf-8'))
    for idx, e in enumerate(data, 1):
        print(f"{idx}. when={e.get('when')} path={e.get('path')} created_at={e.get('created_at')}")


if __name__ == '__main__':
    list_schedules()
