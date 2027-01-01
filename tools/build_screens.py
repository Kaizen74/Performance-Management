"""
Builds the screens into backend/screens, so that the laptop version needs no Node.

Run it after changing anything in frontend. tests/test_laptop.py fails if you forget.
"""

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND, SCREENS = ROOT / 'frontend', ROOT / 'backend' / 'screens'


def fingerprint() -> str:
    """Changes whenever the source of the screens does."""
    files = [p for p in sorted((FRONTEND / 'src').rglob('*')) + sorted((FRONTEND / 'public').rglob('*')) if p.is_file()]
    files += [FRONTEND / name for name in ('index.html', 'package-lock.json', 'tailwind.config.js', 'vite.config.ts')]
    whole = hashlib.sha256()
    for path in files:
        whole.update(path.relative_to(FRONTEND).as_posix().encode() + path.read_bytes().replace(b'\r\n', b'\n'))
    return whole.hexdigest()


if __name__ == '__main__':
    done = subprocess.run('npx tsc --noEmit && npx vite build --outDir ../backend/screens --emptyOutDir', shell=True, cwd=FRONTEND)
    if done.returncode:
        sys.exit(done.returncode)
    (SCREENS / 'built-from.txt').write_text(fingerprint() + '\n')
