"""
The screens and the server have to agree.

These tests read the screen code itself and compare it with what the server
really sends, so a field, label or address changed on one side only is caught.
"""

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SRC = ROOT / 'frontend' / 'src'
sys.path.insert(0, str(ROOT / 'backend'))

from fastapi.testclient import TestClient

from exports.notes import KPI_LABELS, STEP_LABELS
from main import app
from scoring.benchmark import compare

TYPES = (SRC / 'contexts' / 'AnalysisContext.tsx').read_text(encoding='utf-8')
SCREENS = {p.name: p.read_text(encoding='utf-8') for p in SRC.rglob('*.ts*')}


def fields(name):
    """{field: is it always present?} for an interface in the screen code."""
    text = next(t for t in SCREENS.values() if f'export interface {name} {{' in t)
    body = text[text.index(f'export interface {name} {{') + len(f'export interface {name} {{'):]
    found, depth = {}, 0
    for line in re.sub(r'/\*.*?\*/', '', body, flags=re.S).split('\n'):
        if depth == 0:
            if line.startswith('}'):
                return found
            match = re.match(r'\s+(\w+)(\??):', line)
            if match:
                found[match[1]] = not match[2]
        depth += line.count('{') - line.count('}')
    raise AssertionError(f'{name} not found')


@pytest.fixture(scope='module')
def replies():
    """Every reply the screens use, from a real run of the worked example."""
    with TestClient(app) as client:
        get = lambda path: client.get('/api' + path)
        post = lambda path, body: client.post('/api' + path, json=body).json()
        client.post('/api/reset')
        client.post('/api/session', json={'username': 'tester', 'password': 'a long test password'})
        client.post('/api/upload/strategy', files={'file': ('s.xlsx', get('/templates/strategy?example=true').content)})
        upload = client.post('/api/upload/goals-table', files={'file': ('g.xlsx', get('/templates/goals?example=true').content)}).json()
        framework = post('/analyze/strategy', {'api_key': ''})
        goals = post('/analyze/goals', {'api_key': ''})
        person = next(a for a in goals['analyses'] if a['employeeContext']['employeeName'] == 'E001')
        saved = post('/checks', {'name': 'Q1'})
        ours = {'documentId': person['documentId'], 'goalId': 'G1'}
        decision = client.put('/api/team/decision', json={**ours, 'choice': 'keep'}).json()['decision']
        workspace_id = get('/session').json()['workspaces'][0]['id']
        yield {
            'upload': upload, 'framework': framework, 'goals': goals, 'person': person, 'checks': saved, 'decision': decision,
            'coaching': post(f"/coaching/{person['documentId']}", {'api_key': ''}),
            'models': get('/models').json()['models'],
            'session': client.get('/api/session').json(),
            'workspace': get(f'/workspace?workspace={workspace_id}').json(),
            'teams': get('/teams').json()['teams'], 'team': get('/team?manager=E005').json(),
            'card': get('/team/card?manager=E005').json(),
            'movement': get(f"/movement?check={saved['checks'][0]['id']}").json(),
            'wording': post('/team/wording', {**ours, 'text': 'Grow store sales by 9%'}),
        }
        client.post('/api/reset')


def test_every_field_the_screens_read_is_sent(replies):
    person, cascade = replies['person'], replies['goals']['cascade']
    rating = {'G-1': {'link': 'direct', 'item': '', 'result': True, 'items': [], 'text': 'x'}}
    objectives = [o for p in replies['framework']['strategicPerspectives'].values() for o in p['objectives']]
    for name, replies_ in {
        'GoalsTableResponse': [replies['upload']], 'StrategicFramework': [replies['framework']], 'StrategicObjective': objectives,
        'GoalAnalysis': replies['goals']['analyses'], 'CoherenceIndex': [person['coherenceIndex']],
        'AnalysedGoal': person['goals'], 'GoalLink': [l for g in person['goals'] for l in g['links']],
        'CoachingSet': [replies['coaching']], 'CoachingGoal': replies['coaching']['goals'],
        'Session': [replies['session']], 'WorkspaceState': [replies['workspace']], 'RunState': [replies['workspace']['run']],
        'ProcessedDocument': replies['workspace']['strategyDocuments'] + replies['workspace']['goalDocuments'],
        'TeamSummary': replies['teams'], 'Team': [replies['team']], 'GoalDecision': [replies['decision']],
        'TeamGoal': [g for p in replies['team']['people'] for g in p['goals']],
        'SavedCard': [replies['card']], 'TeamCard': [replies['card']['card']], 'WordingCheck': [replies['wording']],
        'CheckList': [replies['checks']], 'SavedCheck': replies['checks']['checks'],
        'Movement': [replies['movement']], 'MovedGoal': replies['movement']['goals'],
        'BenchmarkResult': [compare(rating, rating, rating)], 'ClaudeModel': replies['models'],
        'Cascade': [cascade], 'CascadeGoal': cascade['goals'], 'CascadeKpi': cascade['kpis'],
    }.items():
        assert replies_, f'nothing to compare {name} with'
        needed = {f for f, always in fields(name).items() if always}
        for reply in replies_:
            assert needed <= set(reply), f'{name}: the server does not send {needed - set(reply)}'


def test_summary_counts_match_the_details(replies):
    cascade = replies['goals']['cascade']
    block = TYPES[TYPES.index('export interface Cascade {'):]
    named = set(re.findall(r'^    (\w+):', block[block.index('summary: {'):block.index('goals: CascadeGoal[]')], re.M))
    assert named == set(cascade['summary'])
    assert sum(cascade['summary']['labels'].values()) == cascade['summary']['goals'] == len(cascade['goals'])
    assert cascade['summary']['goals'] == sum(len(a['goals']) for a in replies['goals']['analyses'])


def test_upload_reply_is_plain_text(replies):
    """A nested value here would blank the upload screen."""
    assert all(isinstance(v, str) for v in replies['upload']['columnMapping'].values())


@pytest.mark.parametrize('constant,server', [('STEP_LABELS', STEP_LABELS), ('KPI_LABELS', KPI_LABELS)])
def test_screens_and_reports_use_the_same_words(constant, server):
    block = re.search(rf'{constant}[^=]*= \{{(.*?)\n\}};', SCREENS['cascade.ts'], re.S)[1]
    shown = {k: a or b for k, a, b in re.findall(r"^  (\w+): \{ label: (?:'([^']*)'|\"([^\"]*)\")", block, re.M)}
    assert shown == server


def test_movement_figures_match(replies):
    block = SCREENS['RecheckPanel.tsx'].split('export interface Movement {')[1]
    named = set(re.findall(r'^    (\w+):', block[block.index('summary: {'):block.index('goals: MovedGoal[]')], re.M))
    assert named == set(replies['movement']['summary'])


def test_every_address_the_screens_call_exists():
    # A part in braces can be anything, on either side
    parts = lambda path: [None if '{' in part else part for part in path.split('/')]
    alike = lambda a, b: len(a) == len(b) and all(x == y or None in (x, y) for x, y in zip(a, b))
    served = [(m.upper(), parts(path[4:])) for path, methods in app.openapi()['paths'].items() for m in methods]
    calls = 0
    for name, text in SCREENS.items():
        if name == 'api.ts':
            continue
        assert 'fetch(' not in text, f'{name} should call the server through lib/api.ts, which names the workspace'
        found = list(re.finditer(r"[`'\"](/[a-z][^`'\"\s]*)[`'\"]", text))
        for match, following in zip(found, [*found[1:], None]):
            path = match[1].split('?')[0]
            rest = text[match.end():following.start() if following else None].split(';')[0]
            method = (re.search(r"method: '(\w+)'", rest) or [None, 'GET'])[1]
            calls += 1
            assert any(m == method and alike(p, parts(path)) for m, p in served), f'{name} calls {method} {path}'
    assert calls >= 30


def test_the_user_guide_uses_the_words_on_screen():
    """The README says bold words in sections 2 to 5 are exactly what people see. Renaming a button must not break that."""
    guide = (ROOT / 'README.md').read_text(encoding='utf-8')
    guide = guide[guide.index('## 2. Try it'):guide.index('## 6. Follow')]
    told = {' '.join(words.split()) for words in re.findall(r'\*\*(.+?)\*\*', guide, re.S)}
    on_screen = ' '.join(' '.join(SCREENS.values()).replace('&rarr;', '→').split())
    labels = {words for words in told if words[-1] not in '.?,'}  # the others are advice, which ends a sentence or clause
    assert len(labels) >= 30
    assert not {words for words in labels if words not in on_screen}


def test_every_screen_can_be_reached():
    steps = re.findall(r"\| '(\w+)'", TYPES[TYPES.index('export type AnalysisStep'):TYPES.index('interface AnalysisState {')])
    app_code = SCREENS['App.tsx']
    for step in steps:
        assert f"currentStep === '{step}'" in app_code, f'{step} has no screen'
        assert re.search(rf"analysisSteps: \[[^\]]*'{step}'", app_code), f'{step} is missing from the progress bar'
        assert step == 'apiConfig' or any(f"setCurrentStep('{step}')" in t or f"step: '{step}'" in t for n, t in SCREENS.items() if n != 'App.tsx'), f'nothing leads to {step}'
