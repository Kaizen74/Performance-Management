"""
The whole app as one program on one person's computer.

start.py runs this. It serves the screens and the server together, listens only
on this computer, and opens the browser already signed in. There is no password
to remember, because the computer's own login protects it. The session cookie
still matters: without it, any website open in the browser could ask this
address for the goals.
"""

import getpass
import glob
import json
import mimetypes
import os
import secrets
import socket
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent
PORT = 8420
ONE_MONTH = 24 * 30
STARTING_SECONDS = 30

# Windows can hold a wrong type for these, and the browser then refuses the page
mimetypes.add_type('text/javascript', '.js')
mimetypes.add_type('text/css', '.css')
mimetypes.add_type('font/woff2', '.woff2')


def build(folder: Path, key: str):
    """The app with its screens, and a private address that signs this person in."""
    from fastapi import HTTPException
    from fastapi.responses import RedirectResponse
    from fastapi.staticfiles import StaticFiles
    from starlette.middleware.trustedhost import TrustedHostMiddleware

    from api.access import COOKIE, storage
    from main import app

    storage.reopen(folder)
    storage.laptop = True
    database = storage.database
    if not database.has_accounts():
        try:
            name = getpass.getuser()
            database.create_first_account(name, secrets.token_urlsafe(32), 'My workspace')
        except Exception:  # some computers give no usable name
            database.create_first_account('owner', secrets.token_urlsafe(32), 'My workspace')
    owner = next(a['username'] for a in database.accounts() if a['admin'])

    def open_app(key_given: str = ''):
        if not secrets.compare_digest(key_given.encode(), key.encode()):
            raise HTTPException(status_code=403, detail='Start SGAA again to open it.')
        reply = RedirectResponse('/', status_code=303)
        reply.set_cookie(COOKIE, database.sign_in(owner, ONE_MONTH), max_age=ONE_MONTH * 3600,
                         httponly=True, samesite='strict', path='/')
        return reply

    # The plain server answers "/" with a short message; here it is the first page
    app.router.routes = [r for r in app.router.routes if getattr(r, 'path', None) != '/']
    app.add_api_route('/open', open_app, include_in_schema=False)
    app.mount('/', StaticFiles(directory=HERE / 'screens', html=True))
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost'])
    return app


def address(port: int, key: str) -> str:
    return f'http://127.0.0.1:{port}/open?key_given={key}'


def answers(port: int) -> bool:
    """True when this app is already running on that port."""
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=2) as reply:
            return json.load(reply).get('app') == 'sgaa'
    except Exception:
        return False


def hold(port: int) -> Optional[socket.socket]:
    """Hold a port so nothing else can take it, or None when something already has."""
    listener = socket.socket()
    try:
        if os.name != 'nt':  # Windows frees a closed port at once; others do so only when asked
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(('127.0.0.1', port))
        listener.listen()
        return listener
    except OSError:
        listener.close()
        return None


def take_port() -> socket.socket:
    for port in (*range(PORT, PORT + 10), 0):
        listener = hold(port)
        if listener:
            return listener
    raise OSError('No free port')


def already_open(note: Path) -> Optional[dict]:
    """
    The copy of the app that is open on this data, or None.

    A second double-click can come while the first copy is still starting. That copy
    already holds its port, so it is given time to answer. If nothing holds the port,
    the note was left by a sudden shutdown.
    """
    for _ in range(3):  # the note may be half written
        try:
            running = json.loads(note.read_text())
            break
        except FileNotFoundError:
            return None
        except (OSError, ValueError):
            time.sleep(0.2)
    else:
        running = None
    while running:
        if answers(running['port']):
            return running
        unused = hold(running['port'])
        if unused:
            unused.close()
            break
        try:
            if time.time() - note.stat().st_mtime > STARTING_SECONDS:
                break  # some other program has the port now
        except FileNotFoundError:
            return None
        time.sleep(0.3)
    note.unlink(missing_ok=True)
    return None


def clear_leftovers() -> None:
    """Copies of uploads and reports that a sudden shutdown left behind."""
    for path in glob.glob(os.path.join(tempfile.gettempdir(), 'sgaa_*')):
        try:
            os.unlink(path)
        except OSError:
            pass


def main(folder: Path, browser: bool = True) -> int:
    folder.mkdir(parents=True, exist_ok=True)
    note = folder / 'running.json'
    key = secrets.token_urlsafe(24)
    while True:
        running = already_open(note)
        if running:
            print('SGAA is already running. Opening it in your browser.')
            if browser:
                webbrowser.open(address(**running))
            return 0
        listener = take_port()
        port = listener.getsockname()[1]
        try:
            with open(note, 'x') as file:  # only one copy can create it
                file.write(json.dumps({'port': port, 'key': key}))
            break
        except FileExistsError:
            listener.close()

    try:
        return serve(folder, key, listener, browser)
    finally:
        note.unlink(missing_ok=True)


def serve(folder: Path, key: str, listener: socket.socket, browser: bool) -> int:
    port = listener.getsockname()[1]
    clear_leftovers()
    app = build(folder, key)

    def announce():
        while not answers(port):
            time.sleep(0.2)
        print(f'\nSGAA is running at http://127.0.0.1:{port}')
        print('Keep this window open while you work. Close it to stop the app. Your work is saved.\n', flush=True)
        if browser:
            webbrowser.open(address(port, key))

    threading.Thread(target=announce, daemon=True).start()
    import uvicorn
    try:
        uvicorn.Server(uvicorn.Config(app, log_level='warning')).run(sockets=[listener])
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
    sys.exit(main(Path(os.environ['SGAA_DATA']), browser=os.environ.get('SGAA_BROWSER', 'yes') == 'yes'))
