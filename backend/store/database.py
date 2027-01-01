"""
One SQLite file holds the accounts, sessions and workspaces.

Passwords are stored as scrypt hashes and session tokens as SHA-256 hashes, so
neither can be read back from the file. Anthropic keys are never stored. The
goals and results themselves are stored as they are: whoever can read the file
can read them, so the disk it sits on should be encrypted.
"""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

ROLES = ('editor', 'manager')
SESSION_HOURS = 12
MIN_PASSWORD = 12
SCRYPT = {'n': 2 ** 14, 'r': 8, 'p': 1}

TABLES = """
CREATE TABLE IF NOT EXISTS accounts (
    username TEXT PRIMARY KEY, password TEXT NOT NULL, admin INTEGER NOT NULL, must_change INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES accounts ON DELETE CASCADE, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS workspaces (id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS members (
    workspace TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
    username TEXT NOT NULL REFERENCES accounts ON DELETE CASCADE,
    role TEXT NOT NULL, manager TEXT NOT NULL, PRIMARY KEY (workspace, username));
CREATE TABLE IF NOT EXISTS sections (
    workspace TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
    name TEXT NOT NULL, content TEXT NOT NULL, PRIMARY KEY (workspace, name));
"""


def _hash(password: str, salt: bytes) -> str:
    return salt.hex() + ':' + hashlib.scrypt(password.encode(), salt=salt, **SCRYPT).hex()


NOBODY = _hash('nobody', b'0' * 16)


def _token_key(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def clean_username(username: str) -> str:
    name = ' '.join(str(username or '').split()).lower()
    if not 2 <= len(name) <= 80:
        raise ValueError('Enter a username of 2 to 80 characters.')
    return name


def check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD:
        raise ValueError(f'Use a password of at least {MIN_PASSWORD} characters. A short sentence works well.')


class Database:
    def __init__(self, folder: Path):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / 'sgaa.db'
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(path, check_same_thread=False)
        os.chmod(path, 0o600)  # only the account running the app may read it
        self._connection.row_factory = sqlite3.Row
        self._connection.execute('PRAGMA foreign_keys = ON')
        self._connection.execute('PRAGMA secure_delete = ON')  # deleted goals are overwritten, not just unlinked
        self._connection.executescript(TABLES)

    def close(self) -> None:
        self._connection.close()

    @contextmanager
    def _write(self):
        with self._lock, self._connection:
            yield self._connection

    def _rows(self, query: str, *values) -> List[sqlite3.Row]:
        with self._lock:
            return self._connection.execute(query, values).fetchall()

    def _row(self, query: str, *values) -> Optional[sqlite3.Row]:
        return next(iter(self._rows(query, *values)), None)

    # Accounts

    def has_accounts(self) -> bool:
        return self._row('SELECT 1 FROM accounts LIMIT 1') is not None

    def create_first_account(self, username: str, password: str, workspace: str) -> str:
        """The first person to open the app runs it. Everyone else is added by an administrator."""
        check_password(password)
        with self._lock:
            if self.has_accounts():
                raise ValueError('This app already has an administrator. Ask them for an account.')
            name = self.create_account(username, password, admin=True)
            self.set_member(self.create_workspace(workspace), name, 'editor')
            return name

    def create_account(self, username: str, password: str, admin: bool = False, must_change: bool = False) -> str:
        name = clean_username(username)
        try:
            with self._write() as db:
                db.execute('INSERT INTO accounts VALUES (?, ?, ?, ?)',
                           (name, _hash(password, secrets.token_bytes(16)), int(admin), int(must_change)))
        except sqlite3.IntegrityError:
            raise ValueError(f'There is already an account called "{name}".')
        return name

    def account(self, username: str) -> Optional[Dict[str, Any]]:
        row = self._row('SELECT username, admin, must_change FROM accounts WHERE username = ?', username)
        return {'username': row['username'], 'admin': bool(row['admin']), 'mustChangePassword': bool(row['must_change'])} if row else None

    def password_matches(self, username: str, password: str) -> bool:
        row = self._row('SELECT password FROM accounts WHERE username = ?', username)
        # An unknown name takes as long as a wrong password, so neither gives the other away
        stored = row['password'] if row else NOBODY
        return hmac.compare_digest(_hash(password, bytes.fromhex(stored.split(':')[0])), stored) and row is not None

    def set_password(self, username: str, password: str, must_change: bool = False) -> None:
        """Also signs the person out everywhere."""
        with self._write() as db:
            db.execute('UPDATE accounts SET password = ?, must_change = ? WHERE username = ?',
                       (_hash(password, secrets.token_bytes(16)), int(must_change), username))
            db.execute('DELETE FROM sessions WHERE username = ?', (username,))

    def delete_account(self, username: str) -> None:
        with self._write() as db:
            db.execute('DELETE FROM accounts WHERE username = ?', (username,))

    def accounts(self) -> List[Dict[str, Any]]:
        members = self._rows('SELECT * FROM members')
        return [{
            'username': a['username'], 'admin': bool(a['admin']),
            'access': [{'workspaceId': m['workspace'], 'role': m['role'], 'manager': m['manager']}
                       for m in members if m['username'] == a['username']],
        } for a in self._rows('SELECT username, admin FROM accounts ORDER BY username')]

    # Sessions

    def sign_in(self, username: str, hours: float = SESSION_HOURS) -> str:
        token = secrets.token_urlsafe(32)
        with self._write() as db:
            db.execute('DELETE FROM sessions WHERE expires < ?', (time.time(),))
            db.execute('INSERT INTO sessions VALUES (?, ?, ?)', (_token_key(token), username, time.time() + hours * 3600))
        return token

    def signed_in(self, token: Optional[str]) -> Optional[Dict[str, Any]]:
        row = self._row('SELECT username FROM sessions WHERE token = ? AND expires > ?', _token_key(token or ''), time.time())
        return self.account(row['username']) if row else None

    def sign_out(self, token: Optional[str]) -> None:
        with self._write() as db:
            db.execute('DELETE FROM sessions WHERE token = ?', (_token_key(token or ''),))

    # Workspaces

    def create_workspace(self, name: str) -> str:
        name = ' '.join(str(name or '').split())[:80]
        if not name:
            raise ValueError('Give the workspace a name.')
        if any(w['name'].casefold() == name.casefold() for w in self.workspaces()):
            raise ValueError(f'There is already a workspace called "{name}". Choose another name.')
        key = uuid.uuid4().hex
        with self._write() as db:
            db.execute('INSERT INTO workspaces VALUES (?, ?)', (key, name))
        return key

    def workspaces(self) -> List[Dict[str, str]]:
        return [dict(w) for w in self._rows('SELECT id, name FROM workspaces ORDER BY name')]

    def delete_workspace(self, workspace: str) -> None:
        with self._write() as db:
            db.execute('DELETE FROM workspaces WHERE id = ?', (workspace,))

    def memberships(self, username: str) -> List[Dict[str, str]]:
        return [dict(m) for m in self._rows(
            'SELECT w.id, w.name, m.role, m.manager FROM members m JOIN workspaces w ON w.id = m.workspace '
            'WHERE m.username = ? ORDER BY w.name', username)]

    def set_member(self, workspace: str, username: str, role: Optional[str], manager: str = '') -> None:
        """Give, change or (with no role) remove access."""
        manager = ' '.join(str(manager or '').split())
        if role and role not in ROLES:
            raise ValueError('Access is either editor or manager.')
        if role == 'manager' and not manager:
            raise ValueError("Enter the manager's name or code as it appears in the goals file.")
        with self._write() as db:
            if not role:
                db.execute('DELETE FROM members WHERE workspace = ? AND username = ?', (workspace, username))
                return
            try:
                db.execute('INSERT OR REPLACE INTO members VALUES (?, ?, ?, ?)',
                           (workspace, username, role, manager if role == 'manager' else ''))
            except sqlite3.IntegrityError:
                raise ValueError('That account or workspace no longer exists.')

    # What a workspace holds

    def load_sections(self, workspace: str) -> Dict[str, Any]:
        return {r['name']: json.loads(r['content'])
                for r in self._rows('SELECT name, content FROM sections WHERE workspace = ?', workspace)}

    def save_sections(self, workspace: str, sections: Dict[str, Any]) -> None:
        rows = [(workspace, name, json.dumps(content, ensure_ascii=False, default=str)) for name, content in sections.items()]
        with self._write() as db:
            db.executemany('INSERT OR REPLACE INTO sections VALUES (?, ?, ?)', rows)
