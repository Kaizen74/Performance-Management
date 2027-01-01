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

from api.routes import router
from exports.notes import KPI_LABELS, STEP_LABELS
from main import app
from scoring.benchmark import compare

TYPES = (SRC / 'contexts' / 'AnalysisContext.tsx').read_text(encoding='utf-8')
SCREENS = {p.name: p.read_text(encoding='utf-8') for p in SRC.rglob('*.ts*')}


def fields(name):
    """{field: is it always present?} for an interface in the screen code."""
    body = TYPES[re.search(rf'export interface {name} \{{', TYPES).end():]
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
        client.post('/api/upload/strategy', files={'file': ('s.xlsx', get('/templates/strategy?example=true').content)})
        upload = client.post('/api/upload/goals-table', files={'file': ('g.xlsx', get('/templates/goals?example=true').content)}).json()
        framework = post('/analyze/strategy', {'api_key': ''})
        goals = post('/analyze/goals', {'api_key': ''})
        person = next(a for a in goals['analyses'] if a['employeeContext']['employeeName'] == 'E001')
        yield {
            'upload': upload, 'framework': framework, 'goals': goals, 'person': person,
            'suggestions': post(f"/recommendations/{person['documentId']}", {'api_key': ''}),
            'models': get('/models').json()['models'],
        }
        client.post('/api/reset')


def test_every_field_the_screens_read_is_sent(replies):
    person, cascade = replies['person'], replies['goals']['cascade']
    rating = {'G-1': {'link': 'direct', 'item': '', 'result': True, 'items': [], 'text': 'x'}}
    objectives = [o for p in replies['framework']['strategicPerspectives'].values() for o in p['objectives']]
    for name, replies_ in {
        'StrategicFramework': [replies['framework']], 'StrategicObjective': objectives,
        'GoalAnalysis': replies['goals']['analyses'], 'CoherenceIndex': [person['coherenceIndex']],
        'AnalysedGoal': person['goals'], 'GoalLink': [l for g in person['goals'] for l in g['links']],
        'RecommendationSet': [replies['suggestions']], 'GoalRecommendation': replies['suggestions']['recommendations'],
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


def test_every_address_the_screens_call_exists():
    served = [(m, re.sub(r'\{\w+\}', '[^/]+', r.path)) for r in router.routes for m in r.methods]
    calls = 0
    for name, text in SCREENS.items():
        for match in re.finditer(r"(fetch\(|href=\{?)\s*[`'\"](/api)([^`'\"]*)[`'\"](?:,\s*\{\s*method: '(\w+)')?", text):
            path = re.sub(r'\$\{[^}]+\}', 'x', match[3]).split('?')[0]
            method = match[4] or 'GET'
            calls += 1
            assert any(m == method and re.fullmatch(p, path) for m, p in served), f'{name} calls {method} {path}'
    assert calls >= 15


def test_every_screen_can_be_reached():
    steps = re.findall(r"\| '(\w+)'", TYPES[TYPES.index('export type AnalysisStep'):TYPES.index('interface AnalysisState {')])
    app_code = SCREENS['App.tsx']
    for step in steps:
        assert f"currentStep === '{step}'" in app_code, f'{step} has no screen'
        assert re.search(rf"analysisSteps: \[[^\]]*'{step}'", app_code), f'{step} is missing from the progress bar'
        assert step == 'apiConfig' or any(f"setCurrentStep('{step}')" in t for n, t in SCREENS.items() if n != 'App.tsx'), f'nothing leads to {step}'
