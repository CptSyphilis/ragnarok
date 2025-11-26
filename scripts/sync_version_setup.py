import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
intro = ROOT / 'intro.md'
setup_root = ROOT / 'setup.iss'
setup_installer = ROOT / 'installer' / 'Ragnarok.iss'

version_re = re.compile(r'^version:\s*([0-9]+\.[0-9]+\.[0-9]+)\s*$', re.IGNORECASE)
appver_re = re.compile(r'^(AppVersion=)(.*)$', re.IGNORECASE)


def get_version_from_intro(md: Path) -> str:
    for line in md.read_text(encoding='utf-8').splitlines():
        m = version_re.match(line.strip())
        if m:
            return m.group(1)
    raise RuntimeError('Version not found in intro.md')


def update_appversion(file: Path, version: str) -> bool:
    if not file.exists():
        return False
    lines = file.read_text(encoding='utf-8').splitlines()
    changed = False
    new_lines = []
    for ln in lines:
        m = appver_re.match(ln.strip())
        if m:
            prefix = m.group(1)
            new_ln = f'{prefix}{version}'
            # keep original indentation if any
            leading = ln[:len(ln)-len(ln.lstrip())]
            new_lines.append(leading + new_ln)
            changed = True
        else:
            new_lines.append(ln)
    if changed:
        file.write_text('\n'.join(new_lines) + '\n', encoding='utf-8')
    return changed


def main():
    version = get_version_from_intro(intro)
    changed_any = False
    for iss in [setup_root, setup_installer]:
        if iss.exists():
            if update_appversion(iss, version):
                print(f'Updated {iss} to AppVersion={version}')
                changed_any = True
            else:
                print(f'No AppVersion line changed in {iss} (may already match)')
        else:
            print(f'Skipped missing: {iss}')
    if not changed_any:
        print('No changes made.')

if __name__ == '__main__':
    main()
