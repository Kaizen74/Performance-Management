"""
The laptop version: one program, started by a double-click, for one person.

These run the real program. What matters: it opens without a password, nothing
else can reach it, work survives a restart, and it needs nothing from outside.
"""

import http.cookiejar
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SCREENS = ROOT / 'backend' / 'screens'


def load(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def launch(folder, **more):
    own = folder / 'temporary'  # it tidies its temporary folder, which other tests may be using
    own.mkdir(parents=True, exist_ok=True)
    settings = {**os.environ, 'TMPDIR': str(own), 'TEMP': str(own), 'SGAA_DATA': str(folder), 'SGAA_BROWSER': 'no', 'PYTHONDONTWRITEBYTECODE': '1', 'NO_PROXY': '*', **more}
    return subprocess.Popen([sys.executable, str(ROOT / 'backend' / 'laptop.py')], env=settings,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


class Laptop:
    def __init__(self, folder):
        self.folder = folder
        self.start()

    def start(self):
        self.program = launch(self.folder)
        note = self.folder / 'running.json'
        for _ in range(150):
            if note.exists():
                try:
                    self.port, self.key = (json.loads(note.read_text())[k] for k in ('port', 'key'))
                    if self.status('/health') == 200:
                        return
                except (ValueError, OSError):
                    pass
            time.sleep(0.1)
        raise AssertionError('It did not start')

    def stop(self):
        self.program.terminate()
        self.program.wait(10)

    def get(self, path, opener=None, **headers):
        opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return opener.open(urllib.request.Request(f'http://127.0.0.1:{self.port}{path}', headers=headers), timeout=10)

    def status(self, path, **headers):
        try:
            return self.get(path, **headers).status
        except urllib.error.HTTPError as e:
            return e.code

    def browser(self):
        """A browser opened the way the program opens it."""
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        page = self.get(f'/open?key_given={self.key}', opener).read().decode()
        return opener, page


@pytest.fixture(scope='module')
def laptop(tmp_path_factory):
    running = Laptop(tmp_path_factory.mktemp('laptop'))
    yield running
    running.stop()


def test_opens_signed_in_without_a_password(laptop):
    browser, page = laptop.browser()
    assert '<div id="root">' in page
    session = json.load(laptop.get('/api/session', browser))
    assert session['laptop'] is True and session['setupNeeded'] is False and session['account']['mustChangePassword'] is False
    assert [w['name'] for w in session['workspaces']] == ['My workspace']
    assert json.load(laptop.get('/api/workspace', browser))['analyses'] == []


def test_nobody_else_gets_in(laptop):
    assert laptop.status('/api/workspace') == 401
    assert laptop.status('/open?key_given=guess') == 403 and laptop.status('/open') == 403
    # A website that points its own name at this computer
    assert laptop.status('/', Host='evil.example') == 400


def test_the_pages_are_served_with_types_a_browser_accepts(laptop):
    page = laptop.get('/').read().decode()
    for file in re.findall(r'(?:src|href)="(/assets/[^"]+)"', page):
        kind = laptop.get(file).headers['content-type']
        assert kind.startswith('text/javascript' if file.endswith('.js') else 'text/css'), (file, kind)


def test_a_second_double_click_opens_the_same_app(laptop):
    second = launch(laptop.folder)
    assert 'already running' in second.communicate(timeout=20)[0] and second.returncode == 0
    assert laptop.status('/health') == 200


def test_double_clicks_at_the_same_moment_open_one_app(tmp_path):
    """Two copies writing the same data would each save over the other's work."""
    copies = [launch(tmp_path) for _ in range(3)]
    try:
        app = Laptop(tmp_path)
        copies.append(app.program)
        assert app.status('/health') == 200
        deadline = time.time() + 20
        while sum(c.poll() is None for c in copies) > 1 and time.time() < deadline:
            time.sleep(0.1)
        left = [c for c in copies if c.poll() is None]
        assert len(left) == 1
        for copy in copies:
            if copy is not left[0]:
                assert copy.returncode == 0 and 'already running' in copy.stdout.read()
        assert (tmp_path / 'running.json').exists() and app.status('/health') == 200
    finally:
        for copy in copies:
            copy.terminate()
            copy.wait()


def test_work_and_sign_in_survive_a_restart(tmp_path):
    app = Laptop(tmp_path)
    browser, _ = app.browser()
    request = urllib.request.Request(f'http://127.0.0.1:{app.port}/api/workspaces', b'{"name": "Stores"}', {'content-type': 'application/json'})
    browser.open(request)
    app.stop()
    app.start()
    try:
        names = [w['name'] for w in json.load(app.get('/api/session', browser))['workspaces']]
        assert names == ['My workspace', 'Stores']
    finally:
        app.stop()


def test_a_sudden_shutdown_does_not_block_the_next_start(tmp_path):
    (tmp_path / 'running.json').write_text('{"port": 9, "key": "old"}')
    app = Laptop(tmp_path)
    assert app.key != 'old'
    app.stop()


def test_nothing_is_loaded_from_the_internet():
    for file in SCREENS.rglob('*'):
        if file.suffix in ('.html', '.css', '.js'):
            text = file.read_text(encoding='utf-8')
            assert not re.search(r'(?:src|href)="https?:|url\(["\']?https?:|@import', text), file.name
            assert 'googleapis' not in text


def test_the_screens_were_rebuilt_after_the_last_change():
    """If this fails, run: python tools/build_screens.py"""
    assert (SCREENS / 'built-from.txt').read_text().strip() == load('tools/build_screens.py').fingerprint()


def test_the_start_file_suits_windows():
    content = (ROOT / 'Start SGAA.bat').read_bytes()
    content.decode('ascii')
    assert content.count(b'\n') == content.count(b'\r\n') > 10


def test_every_part_is_an_exact_tested_version():
    lines = [l.split('#')[0].strip() for l in (ROOT / 'backend' / 'requirements.txt').read_text().splitlines()]
    assert all(re.fullmatch(r'[\w-]+==[\d.]+', l) for l in lines if l)


def test_a_failed_download_explains_itself_and_leaves_nothing_half_done(tmp_path, monkeypatch, capsys):
    start = load('start.py')
    monkeypatch.setattr(start.venv, 'create', lambda place, with_pip: Path(place).mkdir(parents=True))
    monkeypatch.setattr(start.subprocess, 'run', lambda *a, **k: subprocess.CompletedProcess(a, 1))
    with pytest.raises(SystemExit, match='pypi.org'):
        start.parts(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_word_files_keep_their_characters_on_windows(tmp_path):
    """Windows reads program output in an old alphabet unless told otherwise, which garbled quotes and Chinese."""
    import docx
    document = docx.Document()
    document.add_paragraph('Raise “customer delight” 顾客 from 78 to 85')
    document.save(tmp_path / 'a.docx')
    code = ('import sys; sys.path.insert(0, sys.argv[1]); from processors.docx_extractor import DOCXExtractor as D; '
            'sys.stdout.buffer.write(D().extract(sys.argv[2])["extractedText"].encode())')
    out = subprocess.run([sys.executable, '-c', code, str(ROOT / 'backend'), str(tmp_path / 'a.docx')], capture_output=True,
                         env={**os.environ, 'PYTHONUTF8': '0', 'PYTHONCOERCECLOCALE': '0', 'LC_ALL': 'en_US.ISO-8859-1', 'PYTHONDONTWRITEBYTECODE': '1'})
    assert 'customer delight' in out.stdout.decode() and '顾客' in out.stdout.decode(), out.stderr.decode()[-300:]
