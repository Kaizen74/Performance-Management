"""
Starts SGAA on your own computer. On Windows, double-click "Start SGAA.bat".

The first start downloads the parts the app needs, which takes a few minutes and
the internet. Later starts take seconds and work offline. Parts and saved work
are kept outside this folder, so you can replace it with a newer version.
"""

import hashlib
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEEDED = HERE / 'backend' / 'requirements.txt'


def home() -> Path:
    if os.environ.get('SGAA_HOME'):
        return Path(os.environ['SGAA_HOME'])
    if os.name == 'nt':
        # Local, so OneDrive and roaming profiles do not copy goals elsewhere
        return Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / 'SGAA'
    return Path.home() / '.sgaa'


def parts(folder: Path) -> Path:
    """A private Python with the app's parts. Returns its python program."""
    version = f'{sys.version_info[0]}.{sys.version_info[1]}'
    wanted = f'parts-{version}-' + hashlib.sha256(NEEDED.read_bytes().replace(b'\r\n', b'\n')).hexdigest()[:10]
    place = folder / wanted
    python = place / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if (place / 'ready').exists() and python.exists():
        return python

    doing = ('Updating SGAA. Your saved work stays.' if any(folder.glob('parts-*'))
             else 'Setting up SGAA for the first time.')
    print(f'{doing} This downloads about 130 MB and takes a few minutes.')
    shutil.rmtree(place, ignore_errors=True)  # a setup that was cut short
    venv.create(place, with_pip=True)
    done = subprocess.run([str(python), '-m', 'pip', 'install', '--disable-pip-version-check', '--only-binary=:all:',
                           '--quiet', '--progress-bar', 'off', '-r', str(NEEDED)])
    if done.returncode:
        shutil.rmtree(place, ignore_errors=True)
        raise SystemExit('\nThe download did not finish. Check your internet connection and try again.\n'
                         'On a work computer, ask IT whether Python may download packages from pypi.org.')
    (place / 'ready').touch()
    for old in folder.glob('parts-*'):
        if old != place:
            shutil.rmtree(old, ignore_errors=True)
    return python


def main() -> int:
    if not (3, 11) <= sys.version_info[:2] <= (3, 14):
        print(f'This computer has Python {sys.version_info[0]}.{sys.version_info[1]}. SGAA needs Python 3.11 to 3.14.')
        return 1
    folder = home()
    folder.mkdir(parents=True, exist_ok=True)
    python = parts(folder)
    print('Starting SGAA...', flush=True)
    settings = {**os.environ, 'SGAA_DATA': str(folder / 'data'), 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
    try:
        return subprocess.run([str(python), str(HERE / 'backend' / 'laptop.py')], env=settings).returncode
    except KeyboardInterrupt:
        return 0


if __name__ == '__main__':
    sys.exit(main())
