"""
The repository is public, so no real goals or strategy file may be in it.

.gitignore keeps them out. This catches one that was forced in or added on the
GitHub website, which ignores .gitignore.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
MADE_UP = {f'tests/fixtures/{name}' for name in (
    'mock_employee_goals.docx', 'mock_kpi_tracker.xlsx', 'mock_strategy_doc.pdf', 'mock_strategy_presentation.pptx')}
TYPES = ('xlsx', 'xlsm', 'xlsb', 'xls', 'csv', 'tsv', 'ods', 'numbers', 'pdf', 'docx', 'doc', 'odt', 'rtf', 'pptx', 'ppt', 'odp', 'key', 'db')

pytestmark = pytest.mark.skipif(
    not (ROOT / '.git').exists() or not shutil.which('git'), reason='needs the git repository')


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True)


def test_only_the_made_up_documents_are_in_the_repository():
    files = git('ls-files', '-z').stdout.split('\0')
    assert files != ['']
    documents = {f for f in files if f.lower().endswith(tuple(f'.{t}' for t in TYPES))}
    assert documents == MADE_UP, 'Remove these files before pushing. Anyone can read this repository.'


@pytest.mark.parametrize('kind', TYPES)
def test_new_documents_are_ignored(kind):
    for folder in ('', 'data/', 'tests/fixtures/'):
        assert git('check-ignore', '--no-index', '-q', f'{folder}goals.{kind}').returncode == 0
