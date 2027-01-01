"""
A manager's review, the team card, and the quarterly check.

The rules that matter: a manager sees their own people and nothing else, no
scores appear next to a name, and movement counts only what really changed.
"""

import io
import re

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from api import access
from main import app
from .test_access import PASSWORD, join

OPEN_TO_ALL = {'/session', '/session/setup', '/session/password'}
OPEN_TO_MANAGERS = {'/teams', '/team', '/team/decision', '/team/wording', '/team/card', '/models', '/templates/{kind}', '/test-connection'}

HEAD = 'Employee Name,Goal,Goal ID,Manager,Supports,"Own, Contribute or Monitor",Department\n'
Q1 = HEAD + '''Ana,Grow company sales by 6% by December 2027,101,,F1,Own,Stores
Ben,Grow store sales by 9% by June 2027,102,Ana,101,Contribute,Stores
Ben,Support sales,103,Ana,101,Contribute,Stores
Cai,Grow company sales by 6% by December 2027,104,Ana,101,Contribute,Stores
Dee,Cut the product return rate from 9% to 6% by June 2027,105,Eve,P1,Own,Supply
Fay,Repaint 2 office doors,106,Eve,,,Supply
'''


@pytest.fixture()
def admin(tmp_path):
    app.dependency_overrides.clear()
    access._failures.clear()
    access.storage.reopen(tmp_path)
    with TestClient(app) as client:
        client.home = client.post('/api/session/setup', json={
            'username': 'admin', 'password': PASSWORD, 'workspace': 'North'}).json()['workspaces'][0]['id']
        client.post('/api/upload/strategy', files={'file': ('s.xlsx', client.get('/api/templates/strategy?example=true').content)})
        client.post('/api/analyze/strategy', json={'api_key': ''})
        upload(client, Q1)
        yield client


def upload(client, csv):
    reply = client.post('/api/upload/goals-table', files={'file': ('g.csv', csv.encode())})
    assert reply.status_code == 200, reply.text
    assert client.post('/api/analyze/goals', json={'api_key': ''}).status_code == 200
    return reply.json()


def goals_of(client, manager=None):
    """{goal ID in the file: goal}, each with its person's document ID."""
    team = client.get('/api/team', params={'manager': manager} if manager else {}).json()
    return {g['code']: {**g, 'documentId': p['documentId'], 'person': p['name']} for p in team['people'] for g in p['goals']}


def decide(client, goal, choice, **more):
    return client.put('/api/team/decision', json={'documentId': goal['documentId'], 'goalId': goal['goalId'], 'choice': choice, **more})


def every_route():
    """Every address the app really serves, so one added later is checked too."""
    found = [(path[4:], [m.upper() for m in methods]) for path, methods in app.openapi()['paths'].items() if path.startswith('/api')]
    assert len(found) > 30
    return found


class TestManagersSeeOnlyTheirTeam:
    def test_every_other_route_is_closed_to_them(self, admin):
        ana = join(admin, 'ana', admin.home, 'manager', 'Ana')
        seen = set()
        for path, methods in every_route():
            if path in OPEN_TO_ALL | OPEN_TO_MANAGERS:
                seen.add(path)
                continue
            for method in methods:
                reply = ana.request(method, '/api' + re.sub(r'\{\w+\}', 'x', path))
                assert reply.status_code == 403, f'{method} {path} answered a manager with {reply.status_code}'
        assert seen == OPEN_TO_ALL | OPEN_TO_MANAGERS

    def test_every_route_needs_a_sign_in(self, admin):
        for path, methods in every_route():
            for method in methods if path not in {'/session', '/session/setup'} else ():
                reply = TestClient(app).request(method, '/api' + re.sub(r'\{\w+\}', 'x', path))
                assert reply.status_code == 401, f'{method} {path}'

    def test_own_people_only(self, admin):
        ana = join(admin, 'ana', admin.home, 'manager', ' ana ')
        assert [t['manager'] for t in ana.get('/api/teams').json()['teams']] == ['Ana']
        assert {g['person'] for g in goals_of(ana).values()} == {'Ben', 'Cai'}
        for path in ('/api/team', '/api/team/card'):
            assert ana.get(path, params={'manager': 'Eve'}).status_code == 403
            assert ana.get(path, params={'manager': ''}).status_code == 403
        other = goals_of(admin, 'Eve')['105']
        assert decide(ana, other, 'drop').status_code == 404
        assert ana.post('/api/team/wording', json={'documentId': other['documentId'], 'goalId': 'G1', 'text': 'x y z'}).status_code == 404

    def test_no_scores_are_sent(self, admin):
        text = admin.get('/api/team', params={'manager': 'Ana'}).text
        assert 'score' not in text.lower() and 'tier' not in text.lower()

    def test_people_without_a_manager_are_not_lost(self, admin):
        teams = admin.get('/api/teams').json()['teams']
        assert [(t['manager'], t['people']) for t in teams] == [('Ana', 2), ('Eve', 2), ('', 1)]


class TestTheConversation:
    def test_what_to_ask_fits_the_goal(self, admin):
        ana, eve = goals_of(admin, 'Ana'), goals_of(admin, 'Eve')
        assert ana['102']['questions'] == [] and ana['102']['toDiscuss'] is bool(ana['102']['guardrailAdvice'])
        assert 'own part' in ana['104']['questions'][0]
        assert 'how does it move Sales growth' in ana['103']['questions'][0]
        assert 'Which KPI or priority' in eve['106']['questions'][0]

    def test_decision_is_kept_through_a_second_run(self, admin):
        goal = goals_of(admin, 'Ana')['103']
        assert decide(admin, goal, 'change', note='Agreed on Monday', wording=' Grow  online sales by 5% by June 2027 ').status_code == 200
        admin.post('/api/analyze/strategy', json={'api_key': ''})
        admin.post('/api/analyze/goals', json={'api_key': ''})
        kept = goals_of(admin, 'Ana')['103']['decision']
        assert (kept['choice'], kept['note'], kept['wording'], kept['by']) == (
            'change', 'Agreed on Monday', 'Grow online sales by 5% by June 2027', 'admin')
        decide(admin, goal, None)
        assert goals_of(admin, 'Ana')['103']['decision'] is None
        assert decide(admin, goal, 'promote').status_code == 422

    def test_trying_wording_changes_nothing(self, admin):
        ana = join(admin, 'ana', admin.home, 'manager', 'Ana')
        goal, before = goals_of(ana)['103'], admin.get('/api/workspace').json()
        reply = ana.post('/api/team/wording', json={
            'documentId': goal['documentId'], 'goalId': goal['goalId'], 'text': 'Grow online sales by 5% by June 2027'}).json()
        assert reply['before']['linkStrength'] == 'partial' and reply['after']['linkStrength'] == 'direct'
        assert reply['after']['gaps'] == [] and reply['readBy'] == 'builtin'
        assert admin.get('/api/workspace').json() == before


class TestTeamCard:
    def test_draft_uses_the_supervisors_goals_and_names_nobody(self, admin):
        reply = admin.get('/api/team/card', params={'manager': 'Ana'}).json()
        assert reply == {'saved': False, 'card': {'title': 'Stores', 'goals': [
            {'text': 'Grow company sales by 6% by December 2027', 'why': 'Sales growth', 'protect': ''}]}}

    def test_saved_in_any_language_and_kept_to_three_goals(self, admin):
        ana = join(admin, 'ana', admin.home, 'manager', 'Ana')
        card = {'title': 'Kedai Utara', 'goals': [{'text': '把退货率从9%降到6%', 'why': 'Pelanggan gembira', 'protect': ''}]}
        assert ana.put('/api/team/card', json=card).status_code == 200
        assert admin.get('/api/team/card', params={'manager': 'ANA'}).json() == {'card': card, 'saved': True}
        assert ana.put('/api/team/card', json={**card, 'goals': card['goals'] * 4}).status_code == 422


class TestQuarterlyCheck:
    def agree(self, admin):
        """Ben's vague goal changes, Cai's copy is dropped, the doors stay."""
        ana, eve = goals_of(admin, 'Ana'), goals_of(admin, 'Eve')
        decide(admin, ana['103'], 'change', wording='Raise online orders from 200 to 260 a day by June 2027')
        decide(admin, ana['104'], 'drop')
        decide(admin, eve['106'], 'keep')

    def test_decisions_are_carried_into_the_next_file(self, admin):
        self.agree(admin)
        sheet = load_workbook(io.BytesIO(admin.get('/api/goals/next').content))['Goals']
        rows = {r[6]: r[4] for r in sheet.iter_rows(min_row=2, max_row=7, values_only=True) if r[0]}
        assert rows[103] == 'Raise online orders from 200 to 260 a day by June 2027'
        assert 104 not in rows and len(rows) == 5

    def test_movement_counts_only_what_changed(self, admin):
        self.agree(admin)
        assert admin.get('/api/movement').status_code == 404
        assert admin.post('/api/checks', json={'name': 'Q1'}).json()['saved'] is True
        assert admin.get('/api/movement').status_code == 404  # a check is not compared with itself
        # Ben reworded without IDs, Cai kept the copy, Fay lost the doors and has a new goal, Dee left, Gus joined
        upload(admin, HEAD + '''Ana,Grow company sales by 6% by December 2027,,,F1,Own,Stores
Ben,Grow store sales by 11% by June 2027,,Ana,,Contribute,Stores
Ben,Raise online orders from 200 to 260 a day by June 2027,,Ana,,Contribute,Stores
Cai,Grow company sales by 6% by December 2027,,Ana,,Contribute,Stores
Fay,Raise customer satisfaction from 70 to 80 by June 2027,,Eve,C1,Own,Supply
Gus,Cut the product return rate from 6% to 5% by December 2027,,Eve,P1,Own,Supply
''')
        moved = admin.get('/api/movement').json()
        assert moved['check']['name'] == 'Q1' and moved['notes'] == []
        summary = moved['summary']
        assert {k: summary[k] for k in ('people', 'joined', 'left', 'goalsBefore', 'goalsAfter')} == {
            'people': 4, 'joined': 1, 'left': 1, 'goalsBefore': 5, 'goalsAfter': 5}
        assert {k: summary[k] for k in ('same', 'changed', 'added', 'dropped', 'followUps')} == {
            'same': 2, 'changed': 2, 'added': 1, 'dropped': 1, 'followUps': 2}
        by_text = {g['before']: g for g in moved['goals'] if g['before']}
        assert by_text['Support sales']['after'].startswith('Raise online orders')
        assert by_text['Repaint 2 office doors']['followUp'] == 'It was going to be kept, and is no longer here.'
        assert next(g for g in moved['goals'] if g['owner'] == 'Cai')['followUp'] == 'It was going to be dropped, and is still here.'
        kpis = {k['id']: (k['before'], k['after']) for k in moved['kpis']}
        assert kpis['C1'] == ('untouched', 'owned') and kpis['P1'] == ('owned', 'owned')
        assert 'Dee' not in str(moved) and 'score' not in str(moved).lower()

    def test_unsaved_decisions_survive_a_new_file(self, admin):
        assert upload(admin, Q1)['previousSaved'] is False  # nothing was agreed, so nothing to keep
        self.agree(admin)
        assert upload(admin, Q1)['previousSaved'] is True
        checks = admin.get('/api/checks').json()['checks']
        assert [c['name'] for c in checks] == ['Saved before a new goals file']
        assert admin.get('/api/movement').json()['summary']['followUps'] == 2
        admin.delete(f"/api/checks/{checks[0]['id']}")
        assert admin.get('/api/checks').json()['checks'] == []

    def test_a_different_reader_or_strategy_is_pointed_out(self, admin):
        admin.post('/api/checks', json={'name': 'Q1'})
        ws = access.storage.workspaces.get(admin.home)
        older = {k: v for k, v in ws.checks[0].items() if k != 'rules'}  # saved before rules were recorded
        new, ws.checks[0] = ws.checks[0], older
        assert any('finds more links' in n for n in admin.get('/api/movement', params={'check': older['id']}).json()['notes'])
        ws.checks[0] = new
        ws.checks[0]['readBy'] = {'method': 'claude', 'model': 'x'}
        ws.checks[0]['kpis'][0]['text'] = 'Something else'
        moved = admin.get('/api/movement', params={'check': ws.checks[0]['id']}).json()
        assert len(moved['notes']) == 2
        assert next(k for k in moved['kpis'] if k['id'] == 'F1')['before'] is None
