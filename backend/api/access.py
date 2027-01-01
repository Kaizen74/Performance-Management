"""
Who may see what.

An administrator manages accounts and workspaces, and sees goals only in the
workspaces they belong to. In a workspace an editor sees everything, and a
manager sees only the people who name them in the goals file's Manager column.
"""

import os
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Cookie, Depends, Header, HTTPException, Query, Request, Response

from store import Database, Workspace, Workspaces
from store.database import SESSION_HOURS, check_password, clean_username

COOKIE = 'sgaa_session'
DATA_FOLDER = Path(os.environ.get('SGAA_DATA') or Path(__file__).resolve().parents[2] / 'data')
ATTEMPTS, WAIT_MINUTES = 5, 5

router = APIRouter()


class Storage:
    """Opened on first use, so importing the app creates no files."""

    def __init__(self, folder: Path):
        self.folder, self._database, self._workspaces = Path(folder), None, None
        self.laptop = False  # one person on their own computer, signed in by laptop.py

    @property
    def database(self) -> Database:
        if not self._database:
            self._database = Database(self.folder)
        return self._database

    @property
    def workspaces(self) -> Workspaces:
        if not self._workspaces:
            self._workspaces = Workspaces(self.database)
        return self._workspaces

    def reopen(self, folder: Optional[Path] = None) -> None:
        if self._database:
            self._database.close()
        self.__init__(folder or self.folder)


storage = Storage(DATA_FOLDER)
_failures: Dict[str, List[float]] = {}


@dataclass
class Access:
    """One person in one workspace."""
    username: str
    workspace: Workspace
    role: str
    manager: str = ''


def signed_in(sgaa_session: Optional[str] = Cookie(None)) -> Dict[str, Any]:
    account = storage.database.signed_in(sgaa_session)
    if not account:
        raise HTTPException(status_code=401, detail='Please sign in.')
    return account


def active(account: Dict[str, Any] = Depends(signed_in)) -> Dict[str, Any]:
    """Signed in, and not still using a password someone else gave them."""
    if account['mustChangePassword']:
        raise HTTPException(status_code=403, detail='Choose your own password first.')
    return account


def administrator(account: Dict[str, Any] = Depends(active)) -> Dict[str, Any]:
    if not account['admin']:
        raise HTTPException(status_code=403, detail='Only an administrator can do this.')
    return account


def member(
    account: Dict[str, Any] = Depends(active),
    x_workspace: Optional[str] = Header(None),
    workspace: Optional[str] = Query(None),
) -> Access:
    """The workspace named in the request. Download links cannot send a header, so they name it in the address."""
    mine = storage.database.memberships(account['username'])
    wanted = x_workspace or workspace
    if not wanted and len(mine) > 1:
        raise HTTPException(status_code=400, detail='Choose a workspace.')
    found = next((m for m in mine if m['id'] == wanted or not wanted), None)
    if not found:
        raise HTTPException(status_code=403, detail='You do not have access to this workspace.')
    return Access(account['username'], storage.workspaces.get(found['id']), found['role'], found['manager'])


def editing(access: Access = Depends(member)) -> Access:
    if access.role != 'editor':
        raise HTTPException(status_code=403, detail='Managers see only their own team.')
    return access


def editor(access: Access = Depends(editing)) -> Workspace:
    """The workspace, for routes that do not need to know who is asking."""
    return access.workspace


def _bad_request(action, *args, **kwargs):
    try:
        return action(*args, **kwargs)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


def _start_session(request: Request, response: Response, username: str) -> Dict[str, Any]:
    secure = request.headers.get('x-forwarded-proto', request.url.scheme) == 'https'
    # Strict keeps other websites from using the session
    response.set_cookie(COOKIE, storage.database.sign_in(username), max_age=SESSION_HOURS * 3600,
                        httponly=True, samesite='strict', secure=secure, path='/')
    return _describe(storage.database.account(username))


def _describe(account: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        'laptop': storage.laptop,
        'setupNeeded': not storage.database.has_accounts(),
        'account': account,
        'workspaces': storage.database.memberships(account['username']) if account else [],
    }


@router.get('/session')
def session(sgaa_session: Optional[str] = Cookie(None)):
    """Who is signed in, and which workspaces they can open."""
    return _describe(storage.database.signed_in(sgaa_session))


@router.post('/session/setup')
def set_up(request: Request, response: Response, username: str = Body(...), password: str = Body(...), workspace: str = Body(...)):
    """Create the first account. Works once, while there are no accounts."""
    return _start_session(request, response, _bad_request(storage.database.create_first_account, username, password, workspace))


@router.post('/session')
def sign_in(request: Request, response: Response, username: str = Body(...), password: str = Body(...)):
    name = ' '.join(username.split()).lower()
    recent = [t for t in _failures.get(name, []) if t > time.time() - WAIT_MINUTES * 60]
    if len(recent) >= ATTEMPTS:
        raise HTTPException(status_code=429, detail=f'Too many attempts. Try again in {WAIT_MINUTES} minutes.')
    if not storage.database.password_matches(name, password):
        _failures[name] = recent + [time.time()]
        raise HTTPException(status_code=401, detail='That username and password do not match.')
    _failures.pop(name, None)
    return _start_session(request, response, name)


@router.delete('/session')
def sign_out(response: Response, sgaa_session: Optional[str] = Cookie(None)):
    storage.database.sign_out(sgaa_session)
    response.delete_cookie(COOKIE, path='/')
    return {'signedOut': True}


@router.post('/session/password')
def change_password(
    request: Request, response: Response, current: str = Body(...), new: str = Body(...),
    account: Dict[str, Any] = Depends(signed_in)
):
    if not storage.database.password_matches(account['username'], current):
        raise HTTPException(status_code=400, detail='Your current password is not right.')
    if new == current:
        raise HTTPException(status_code=400, detail='Choose a password you have not been using.')
    _bad_request(check_password, new)
    storage.database.set_password(account['username'], new)
    return _start_session(request, response, account['username'])


@router.get('/accounts')
def list_accounts(_: Dict[str, Any] = Depends(administrator)):
    return {'accounts': storage.database.accounts(), 'workspaces': storage.database.workspaces()}


@router.post('/accounts')
def add_account(
    username: str = Body(...), admin: bool = Body(False), workspaceId: Optional[str] = Body(None),
    role: Optional[str] = Body(None), manager: str = Body(''), _: Dict[str, Any] = Depends(administrator)
):
    """Add a person. The temporary password is shown once and has to be changed at first sign-in."""
    temporary = secrets.token_urlsafe(12)
    if role == 'manager' and not manager.strip():
        raise HTTPException(status_code=400, detail="Enter the manager's name or code as it appears in the goals file.")
    name = _bad_request(storage.database.create_account, username, temporary, admin, must_change=True)
    if workspaceId and role:
        _bad_request(storage.database.set_member, workspaceId, name, role, manager)
    return {'username': name, 'temporaryPassword': temporary}


def _existing(username: str) -> Dict[str, Any]:
    account = storage.database.account(_bad_request(clean_username, username))
    if not account:
        raise HTTPException(status_code=404, detail='There is no such account.')
    return account


@router.put('/accounts/{username}/access')
def change_access(
    username: str, workspaceId: str = Body(...), role: Optional[str] = Body(None), manager: str = Body(''),
    _: Dict[str, Any] = Depends(administrator)
):
    _bad_request(storage.database.set_member, workspaceId, _existing(username)['username'], role, manager)
    return list_accounts(_)


@router.post('/accounts/{username}/reset')
def reset_password(username: str, me: Dict[str, Any] = Depends(administrator)):
    name = _existing(username)['username']
    if name == me['username']:
        raise HTTPException(status_code=400, detail='Change your own password from the account menu.')
    temporary = secrets.token_urlsafe(12)
    storage.database.set_password(name, temporary, must_change=True)
    _failures.pop(name, None)
    return {'username': name, 'temporaryPassword': temporary}


@router.delete('/accounts/{username}')
def remove_account(username: str, me: Dict[str, Any] = Depends(administrator)):
    name = _existing(username)['username']
    if name == me['username']:
        raise HTTPException(status_code=400, detail='You cannot remove your own account.')
    storage.database.delete_account(name)
    return list_accounts(me)


@router.post('/workspaces')
def add_workspace(name: str = Body(..., embed=True), me: Dict[str, Any] = Depends(administrator)):
    """Add a workspace. Its creator can edit it until access is changed."""
    key = _bad_request(storage.database.create_workspace, name)
    storage.database.set_member(key, me['username'], 'editor')
    return list_accounts(me)


@router.delete('/workspaces/{key}')
def remove_workspace(key: str, me: Dict[str, Any] = Depends(administrator)):
    """Delete a workspace with its strategy, goals, results and saved checks. This cannot be undone."""
    storage.workspaces.forget(key)
    storage.database.delete_workspace(key)
    return list_accounts(me)
