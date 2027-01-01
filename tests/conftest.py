"""
Most tests are about goals, not accounts, so they run as one signed-in editor
with an empty workspace. tests/test_access.py signs in for real.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from api import access
from main import app


@pytest.fixture(scope='module', autouse=True)
def signed_in_editor(tmp_path_factory):
    access.storage.reopen(tmp_path_factory.mktemp('data'))
    access.storage.database.create_first_account('tester', 'a long test password', 'Test workspace')
    app.dependency_overrides[access.signed_in] = lambda: access.storage.database.account('tester')
    yield
    app.dependency_overrides.clear()


@pytest.fixture()
def workspace():
    """The workspace the test client works in."""
    return access.storage.workspaces.get(access.storage.database.workspaces()[0]['id'])
