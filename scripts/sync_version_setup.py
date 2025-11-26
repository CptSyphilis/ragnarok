import re
from pathlib import Path
from typing import Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
intro = ROOT / 'intro.md'
setup_root = ROOT / 'setup.iss'
setup_installer = ROOT / 'installer' / 'Ragnarok.iss'

version_re = re.compile(r'^version:\s*([0-9]+\.[0-9]+\.[0-9]+)\s*$', re.IGNORECASE)
appver_re = re.compile(r'^(AppVersion=)(.*)$', re.IGNORECASE)
appver_value_re = re.compile(r'^AppVersion=([0-9]+\.[0-9]+\.[0-9]+)\s*$', re.IGNORECASE)


def get_version_from_intro(md: Path) -> str:
    for line in md.read_text(encoding='utf-8').splitlines():
        m = version_re.match(line.strip())
        if m:
            return m.group(1)
    raise RuntimeError('Version not found in intro.md')


def update_intro_version(md: Path, version: str) -> bool:
    lines = md.read_text(encoding='utf-8').splitlines()
    changed = False
    for i, ln in enumerate(lines):
        m = version_re.match(ln.strip())
        if m and m.group(1) != version:
            leading = ln[:len(ln)-len(ln.lstrip())]
            lines[i] = f"{leading}version: {version}"
            changed = True
            break
    if changed:
        md.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return changed


def get_appversion(file: Path) -> Optional[str]:
    if not file.exists():
        return None
    for ln in file.read_text(encoding='utf-8').splitlines():
        m = appver_value_re.match(ln.strip())
        if m:
            return m.group(1)
    return None


def parse_semver(v: str) -> Tuple[int, int, int]:
    major, minor, patch = v.split('.')
    return int(major), int(minor), int(patch)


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
    # Gather versions from all sources
    try:
        v_intro = get_version_from_intro(intro)
    except Exception:
        v_intro = None
    v_root = get_appversion(setup_root)
    v_inst = get_appversion(setup_installer)

    versions = [v for v in [v_intro, v_root, v_inst] if v]
    if not versions:
        raise SystemExit('No versions found in any source')

    # Choose newest (highest semver)
    newest = sorted(versions, key=parse_semver)[-1]
    print(f"Detected versions: intro={v_intro}, setup.iss={v_root}, installer/Ragnarok.iss={v_inst}. Using newest={newest}")

    changed_any = False
    # Sync intro.md to newest
    if v_intro != newest and v_intro is not None:
        if update_intro_version(intro, newest):
            print(f'Updated {intro} to version: {newest}')
            changed_any = True

    # Sync both installers to newest
    for iss in [setup_root, setup_installer]:
        if iss.exists():
            if update_appversion(iss, newest):
                print(f'Updated {iss} to AppVersion={newest}')
                changed_any = True
            else:
                print(f'No AppVersion change in {iss}')
        else:
            print(f'Skipped missing: {iss}')

    if not changed_any:
        print('No changes made.')

if __name__ == '__main__':
    main()
