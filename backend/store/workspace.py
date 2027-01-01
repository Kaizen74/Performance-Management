"""
A workspace: one group's strategy, goals, results and reviews.

Nothing is shared between workspaces. Each is kept in memory while in use and
written to disk after every change, so a restart loses nothing but a run that
was in progress, and that run can be picked up again.
"""

import threading
from typing import Any, Dict, Optional

from .database import Database


class Busy(Exception):
    """Something else is changing this workspace."""


class Workspace:
    # Each section is stored as one JSON value
    EMPTY = {
        'documents': dict,   # uploaded files, by document ID
        'framework': dict,   # the strategy as read, or empty
        'analyses': dict,    # results for each person, by document ID
        'failures': list,    # people who could not be analysed, and why
        'cascade': dict,     # line of sight, or empty
        'coaching': dict,    # questions for each person, by document ID
        'portfolio': dict,   # the group summary, or empty
        'benchmark': dict,   # how closely the app agrees with two HR raters, or empty
        'partial': dict,     # results of a run that did not finish
        'decisions': dict,   # keep, change or drop, by goal key
        'cards': dict,       # team goal cards, by manager
        'checks': list,      # saved checks, oldest first
    }

    def __init__(self, key: str, database: Optional[Database] = None):
        self.id, self._database = key, database
        self.lock = threading.RLock()
        self.job = None
        saved = database.load_sections(key) if database else {}
        for name, empty in self.EMPTY.items():
            setattr(self, name, saved.get(name, empty()))

    def save(self, *names: str) -> None:
        if self._database:
            with self.lock:
                self._database.save_sections(self.id, {n: getattr(self, n) for n in names})

    def documents_of(self, kind: str) -> list:
        return [d for d in self.documents.values() if d.get('documentType') == kind]

    def replace_documents(self, kind: str, documents: list) -> None:
        kept = {k: d for k, d in self.documents.items() if d.get('documentType') != kind}
        self.documents = {**kept, **{d['documentId']: d for d in documents}}

    def clear_results(self) -> None:
        """Forget everything worked out by the last run. People's decisions and saved checks stay."""
        for name in ('analyses', 'failures', 'cascade', 'coaching', 'portfolio', 'benchmark'):
            setattr(self, name, self.EMPTY[name]())

    def clear(self) -> None:
        for name, empty in self.EMPTY.items():
            setattr(self, name, empty())

    def require_idle(self) -> None:
        if self.job and self.job.active:
            raise Busy('An analysis is running in this workspace. Wait for it to finish, or stop it first.')


class Workspaces:
    """The workspaces in use. One copy of each, however many people have it open."""

    def __init__(self, database: Database):
        self._database, self._open = database, {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Workspace:
        with self._lock:
            if key not in self._open:
                self._open[key] = Workspace(key, self._database)
            return self._open[key]

    def forget(self, key: str) -> None:
        with self._lock:
            workspace = self._open.pop(key, None)
        if workspace and workspace.job:
            workspace.job.stop()
        if workspace:
            workspace._database = None  # a run that is still winding down must not write it back
