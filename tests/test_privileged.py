import subprocess

from backend.scr import cleaner_rules, privileged


class Recorder:
    def __init__(self, returncode=0, stdout=''):
        self.calls = []
        self.returncode = returncode
        self.stdout = stdout

    def __call__(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, self.returncode, self.stdout, '')


def test_script_only_contains_allow_listed_commands():
    script = privileged.build_script(['apt_cache', 'x; rm -rf ~'])
    assert 'apt-get clean' in script and 'ragnarok:apt_cache:' in script
    assert 'rm -rf' not in script and 'x;' not in script


def test_prefix_inside_flatpak(monkeypatch):
    monkeypatch.setattr(cleaner_rules, 'IN_FLATPAK', True)
    assert privileged.command_prefix() == ['flatpak-spawn', '--host', 'pkexec']
    monkeypatch.setattr(cleaner_rules, 'IN_FLATPAK', False)
    assert privileged.command_prefix() == ['pkexec']


def test_run_makes_one_call_and_parses_results(monkeypatch):
    monkeypatch.setattr(cleaner_rules, 'IN_FLATPAK', False)
    rec = Recorder(stdout='Reading...\nragnarok:apt_cache:0\nragnarok:journal:1\n')
    assert privileged.run(['apt_cache', 'journal'], runner=rec) == {'apt_cache': True, 'journal': False}
    assert len(rec.calls) == 1
    argv = rec.calls[0][0]
    assert argv[:3] == ['pkexec', '/bin/sh', '-c'] and 'apt-get clean' in argv[3]


def test_cancelled_prompt_returns_none():
    assert privileged.run(['apt_cache'], runner=Recorder(returncode=126)) is None
    assert privileged.run(['apt_cache'], runner=Recorder(returncode=127)) is None


def test_nothing_known_means_no_call():
    rec = Recorder()
    assert privileged.run(['unknown'], runner=rec) == {}
    assert rec.calls == []
