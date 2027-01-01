"""The download templates: what we hand out must come back in and be read correctly."""

import io
import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'backend'))

from fastapi.testclient import TestClient

from exports.templates import GOALS_EXAMPLE, STRATEGY_EXAMPLE
from main import app


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        test_client.post('/api/reset')
        yield test_client
        test_client.post('/api/reset')


def download(client, kind, example=False):
    response = client.get(f'/api/templates/{kind}', params={'example': example})
    assert response.status_code == 200
    return response.content


def upload(client, kind, content):
    path = '/api/upload/strategy' if kind == 'strategy' else '/api/upload/goals-table'
    return client.post(path, files={'file': (f'{kind}.xlsx', content)})


def fill(content, tab, rows):
    book = load_workbook(io.BytesIO(content))
    for r, row in enumerate(rows, 2):
        for c, value in enumerate(row, 1):
            book[tab].cell(r, c).value = value
    file = io.BytesIO()
    book.save(file)
    return file.getvalue()


def analyse(client):
    framework = client.post('/api/analyze/strategy', json={'api_key': ''})
    assert framework.status_code == 200, framework.text
    goals = client.post('/api/analyze/goals', json={'api_key': ''})
    assert goals.status_code == 200, goals.text
    return framework.json(), goals.json()['analyses']


def test_example_files_run_from_start_to_finish(client):
    for kind in ('strategy', 'goals'):
        assert upload(client, kind, download(client, kind, example=True)).status_code == 200
    framework, analyses = analyse(client)
    objectives = [o['id'] for p in framework['strategicPerspectives'].values() for o in p['objectives']]
    assert sorted(objectives) == sorted(row[0] for row in STRATEGY_EXAMPLE)  # once each: the help tabs are not read
    assert framework['organizationalPurpose']['vision'].startswith('A well-made home')
    assert sum(len(a['goals']) for a in analyses) == len(GOALS_EXAMPLE)


def test_example_comments_match_the_results(client):
    """The example tells people what is strong and weak. The app has to agree."""
    for kind in ('strategy', 'goals'):
        upload(client, kind, download(client, kind, example=True))
    _, analyses = analyse(client)
    cascade = client.get('/api/cascade').json()
    scored = {(a['employeeContext']['employeeName'], g['goalText']): g for a in analyses for g in a['goals']}
    placed = {g['code']: g for g in cascade['goals']}
    expected = {'Strong': 'translated', 'Copied': 'copied', 'Drifted': 'drifted', 'Weak': 'unlinked', 'Has': 'unlinked'}
    for row in GOALS_EXAMPLE:
        person, text, code, comment = row[0], row[4], row[6], row[-1]
        goal, step = scored[person, text], placed[code]
        assert step['label'] == expected[comment.replace(',', '.').split()[0].strip('.')], code
        if step['label'] == 'unlinked':
            assert goal['linkStrength'] == 'none', code
        if 'Owns KPI' in comment:
            assert step['trail'][0]['id'] == comment.split('KPI ')[1][:2] and goal['qualityScore'] == 100
    # The particular things the comments point out
    assert placed['107']['explainedByOwner'] is True
    assert {k['id']: k['status'] for k in cascade['kpis']}['P2'] == 'no_owner'
    assert [(p['from'], p['to'], p['status']) for p in cascade['partnerships']] == [
        ('E004', 'E002', 'one_sided'), ('E001', 'E002', 'confirmed')]
    assert [g['code'] for g in cascade['goals'] if g['guardrailAdvice']] == ['112']
    assert cascade['issues'] == []


def test_completed_blank_templates_are_read(client):
    strategy = fill(download(client, 'strategy'), 'Strategy', [(None, 'Lost books', 'Customer', 'Fewer than 10 a year', 100, 'missing books')])
    strategy = fill(strategy, 'About', [('Whose strategy is this?', 'Department'), ('Name', 'Library Services')])
    goals = fill(download(client, 'goals'), 'Goals', [
        ('A1', 'Librarian', 'Library', 'Individual contributor', 'Cut missing books from 30 to 10 by June 2027', 60),
        ('A1', 'Librarian', 'Library', 'Individual contributor', 'Attend two fairs', 40),
        ('B2', 'Head Librarian', 'Library', 'Senior management', 'Paint the door', None),
    ])
    assert upload(client, 'strategy', strategy).status_code == 200
    result = upload(client, 'goals', goals).json()
    assert (result['employeeCount'], result['totalGoals']) == (2, 3)
    assert [e['seniorityLevel'] for e in result['employees']] == ['individual contributor', 'senior management']
    framework, analyses = analyse(client)
    assert (framework['strategyScope'], framework['scopeEntity']) == ('department', 'Library Services')
    assert analyses[0]['overallAlignmentScore'] == 60  # 60% of the weight is on the linked goal


def test_uploading_a_blank_template_is_explained(client):
    response = upload(client, 'goals', download(client, 'goals'))
    assert response.status_code == 400 and 'no data' in response.json()['detail']
    upload(client, 'strategy', download(client, 'strategy'))
    upload(client, 'goals', download(client, 'goals', example=True))
    client.post('/api/analyze/strategy', json={'api_key': ''})
    response = client.post('/api/analyze/goals', json={'api_key': ''})
    assert response.status_code == 400 and 'No KPIs or priorities were found' in response.json()['detail']


def test_several_strategy_files_are_all_kept(client):
    """Each upload used to delete the one before, so only the last file counted."""
    first = fill(download(client, 'strategy'), 'Strategy', [('A1', 'Revenue')])
    second = fill(download(client, 'strategy'), 'Strategy', [('B1', 'Safety')])
    upload(client, 'strategy', first)
    client.post('/api/upload/strategy', params={'add': True}, files={'file': ('b.xlsx', second)})
    framework = client.post('/api/analyze/strategy', json={'api_key': ''}).json()
    assert {o['id'] for p in framework['strategicPerspectives'].values() for o in p['objectives']} == {'A1', 'B1'}
    upload(client, 'strategy', first)  # a new set replaces the old one
    framework = client.post('/api/analyze/strategy', json={'api_key': ''}).json()
    assert framework['metadata']['sourceDocuments'] == 1


def test_unknown_template(client):
    assert client.get('/api/templates/payroll').status_code == 404
