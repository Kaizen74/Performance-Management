"""
Logins, workspaces and background runs.

These sign in for real. The rule that matters most: nobody sees goals they were
not given access to, on any route, including ones added later.
"""

import re
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from analyzers import AlignmentAnalyzer
from api import access
from api.routes import router as goal_routes
from main import app
from scoring import BuiltInChecker

PASSWORD = 'a long test password'
GOALS = 'Employee Name,Goal,Manager\nAna,Grow company sales by 6% by December 2027,\nBen,Grow store sales by 9% by June 2027,Ana\nCai,Cut the product return rate from 9% to 6% by June 2027,Dee\n'


@pytest.fixture(autouse=True)
def fresh(signed_in_editor, tmp_path):
    """A new, empty installation with the real sign-in check."""
    app.dependency_overrides.clear()
    access._failures.clear()
    access.storage.reopen(tmp_path)


@pytest.fixture()
def admin():
    with TestClient(app) as client:
        reply = client.post('/api/session/setup', json={'username': 'Admin', 'password': PASSWORD, 'workspace': 'North'})
        assert reply.status_code == 200, reply.text
        client.home = reply.json()['workspaces'][0]['id']
        yield client


def join(admin, username, workspace, role, manager=''):
    """Add a person and sign them in with a password of their own."""
    reply = admin.post('/api/accounts', json={'username': username, 'workspaceId': workspace, 'role': role, 'manager': manager})
    assert reply.status_code == 200, reply.text
    client = TestClient(app)
    temporary = reply.json()['temporaryPassword']
    assert client.post('/api/session', json={'username': username, 'password': temporary}).status_code == 200
    assert client.post('/api/session/password', json={'current': temporary, 'new': PASSWORD}).status_code == 200
    return client


def load(client, goals=GOALS, **at):
    strategy = client.get('/api/templates/strategy?example=true').content
    assert client.post('/api/upload/strategy', files={'file': ('s.xlsx', strategy)}, **at).status_code == 200
    assert client.post('/api/upload/goals-table', files={'file': ('g.csv', goals.encode())}, **at).status_code == 200


def wait(client, *wanted):
    for _ in range(200):
        run = client.get('/api/analyze').json()
        if run['status'] in wanted:
            return run
        time.sleep(0.02)
    raise AssertionError(run)


def every_goal_route():
    for route in goal_routes.routes:
        for method in route.methods:
            yield method, '/api' + re.sub(r'\{\w+\}', 'x', route.path)


class TestSigningIn:
    def test_first_person_sets_up_and_nobody_can_do_it_again(self, admin):
        assert admin.get('/api/session').json()['account'] == {'username': 'admin', 'admin': True, 'mustChangePassword': False}
        again = TestClient(app).post('/api/session/setup', json={'username': 'eve', 'password': PASSWORD, 'workspace': 'x'})
        assert again.status_code == 400

    def test_every_route_needs_a_sign_in(self, admin):
        stranger = TestClient(app)
        for method, path in every_goal_route():
            assert stranger.request(method, path).status_code == 401, f'{method} {path} is open to anyone'
        assert stranger.get('/api/accounts').status_code == 401
        assert stranger.get('/api/session').json() == {'laptop': False, 'setupNeeded': False, 'account': None, 'workspaces': []}

    def test_wrong_password_and_unknown_name_look_the_same(self, admin):
        replies = [TestClient(app).post('/api/session', json={'username': n, 'password': 'wrong'}) for n in ('admin', 'nobody')]
        assert [r.status_code for r in replies] == [401, 401] and replies[0].json() == replies[1].json()

    def test_guessing_is_slowed_down(self, admin):
        other = TestClient(app)
        for _ in range(access.ATTEMPTS):
            other.post('/api/session', json={'username': 'admin', 'password': 'wrong'})
        assert other.post('/api/session', json={'username': 'admin', 'password': PASSWORD}).status_code == 429

    def test_temporary_password_must_be_changed_first(self, admin):
        reply = admin.post('/api/accounts', json={'username': 'Eve', 'workspaceId': admin.home, 'role': 'editor'}).json()
        eve = TestClient(app)
        eve.post('/api/session', json={'username': 'eve', 'password': reply['temporaryPassword']})
        assert eve.get('/api/workspace').status_code == 403
        short = eve.post('/api/session/password', json={'current': reply['temporaryPassword'], 'new': 'short'})
        assert short.status_code == 400 and '12' in short.json()['detail']

    def test_signing_out_and_losing_an_account_end_access(self, admin):
        eve = join(admin, 'eve', admin.home, 'editor')
        assert eve.get('/api/workspace').status_code == 200
        admin.delete('/api/accounts/eve')
        assert eve.get('/api/workspace').status_code == 401
        token = admin.cookies[access.COOKIE]
        admin.delete('/api/session')
        assert TestClient(app, cookies={access.COOKIE: token}).get('/api/workspace').status_code == 401

    def test_a_new_password_signs_the_person_out_everywhere(self, admin):
        eve = join(admin, 'eve', admin.home, 'editor')
        temporary = admin.post('/api/accounts/eve/reset').json()['temporaryPassword']
        assert eve.get('/api/workspace').status_code == 401
        replies = [TestClient(app).post('/api/session', json={'username': 'eve', 'password': p}).status_code for p in (PASSWORD, temporary)]
        assert replies == [401, 200]

    def test_a_locked_out_administrator_can_get_back_in(self, admin, capsys):
        import reset_password
        assert reset_password.main(['nobody']) == 1 and 'Accounts: admin' in capsys.readouterr().out
        assert reset_password.main(['Admin']) == 0
        temporary = capsys.readouterr().out.split()[2]
        assert admin.get('/api/workspace').status_code == 401
        assert admin.post('/api/session', json={'username': 'admin', 'password': temporary}).json()['account']['mustChangePassword'] is True

    def test_cookie_cannot_be_read_by_scripts_or_used_by_other_sites(self, admin):
        for scheme, secure in (('http', False), ('https', True)):
            cookie = TestClient(app).post('/api/session', json={'username': 'admin', 'password': PASSWORD},
                                          headers={'x-forwarded-proto': scheme}).headers['set-cookie'].lower()
            assert 'httponly' in cookie and 'samesite=strict' in cookie
            assert ('secure' in cookie) is secure

    def test_nothing_secret_is_stored_as_typed(self, admin, tmp_path):
        load(admin)
        admin.post('/api/analyze/strategy', json={'api_key': ''})
        content = (tmp_path / 'sgaa.db').read_bytes()
        assert PASSWORD.encode() not in content and admin.cookies[access.COOKIE].encode() not in content
        assert (tmp_path / 'sgaa.db').stat().st_mode & 0o077 == 0


class TestWorkspacesAreSeparate:
    def test_two_people_no_longer_overwrite_each_other(self, admin):
        south = next(w['id'] for w in admin.post('/api/workspaces', json={'name': 'South'}).json()['workspaces'] if w['name'] == 'South')
        eve = join(admin, 'eve', south, 'editor')
        load(admin, headers={'X-Workspace': admin.home})
        load(eve, 'Employee Name,Goal\nZed,Raise customer satisfaction from 70 to 80 by June 2027\n')
        names = lambda client, **at: [d['fileName'] for d in client.get('/api/workspace', **at).json()['goalDocuments']]
        assert len(names(admin, headers={'X-Workspace': admin.home})) == 3 and len(names(eve)) == 1

    def test_naming_someone_elses_workspace_gets_nothing(self, admin):
        south = next(w['id'] for w in admin.post('/api/workspaces', json={'name': 'South'}).json()['workspaces'] if w['name'] == 'South')
        eve = join(admin, 'eve', south, 'editor')
        for at in ({'headers': {'X-Workspace': admin.home}}, {'params': {'workspace': admin.home}}):
            assert eve.get('/api/workspace', **at).status_code == 403

    def test_with_two_workspaces_one_must_be_named(self, admin):
        """Guessing could put one group's goals into another's workspace."""
        admin.post('/api/workspaces', json={'name': 'South'})
        assert admin.get('/api/workspace').status_code == 400

    def test_an_administrator_does_not_see_every_workspace(self, admin):
        admin.put('/api/accounts/admin/access', json={'workspaceId': admin.home, 'role': None})
        assert admin.get('/api/workspace', headers={'X-Workspace': admin.home}).status_code == 403

    def test_only_an_administrator_manages_accounts(self, admin):
        eve = join(admin, 'eve', admin.home, 'editor')
        for method, path in (('GET', '/accounts'), ('POST', '/accounts'), ('POST', '/workspaces'), ('DELETE', f'/workspaces/{admin.home}'),
                             ('DELETE', '/accounts/admin'), ('POST', '/accounts/admin/reset'), ('PUT', '/accounts/eve/access')):
            assert eve.request(method, '/api' + path, json={}).status_code == 403, path
        assert admin.delete('/api/accounts/admin').status_code == 400  # nobody can lock everyone out

    def test_deleting_a_workspace_removes_its_goals_from_the_disk(self, admin, tmp_path):
        load(admin)
        assert b'Grow store sales' in (tmp_path / 'sgaa.db').read_bytes()
        admin.delete(f'/api/workspaces/{admin.home}')
        assert b'Grow store sales' not in (tmp_path / 'sgaa.db').read_bytes()


class TestSavedWork:
    def test_everything_is_there_after_a_restart(self, admin, tmp_path):
        load(admin)
        admin.post('/api/analyze', json={'api_key': ''})
        wait(admin, 'done')
        before = admin.get('/api/workspace').json()
        access.storage.reopen(tmp_path)
        after = admin.get('/api/workspace').json()
        assert len(after['analyses']) == 3
        assert {k: v for k, v in before.items() if k != 'run'} == {k: v for k, v in after.items() if k != 'run'}
        assert admin.post('/api/export/pdf').content[:4] == b'%PDF'


def test_two_workspaces_cannot_share_a_name(admin):
    """They would look the same in the list, and the wrong one could be deleted."""
    assert admin.post('/api/workspaces', json={'name': 'South'}).status_code == 200
    again = admin.post('/api/workspaces', json={'name': ' south '})
    assert again.status_code == 400 and 'already a workspace' in again.json()['detail']


class Slow(BuiltInChecker):
    """Takes long enough for a test to get in the way, and remembers what it read."""
    read, pause, fail_on = [], 0.0, None

    def read_goals(self, items, goals):
        if not any(g.get('claimed') for g in goals):
            time.sleep(self.pause)
            if self.fail_on and self.fail_on in goals[0]['goalText']:
                raise RuntimeError('Anthropic is busy.')
            Slow.read.append(goals[0]['goalText'])
        return super().read_goals(items, goals)


class TestBackgroundRuns:
    MANY = 'Employee Name,Goal\n' + ''.join(f'P{i},Grow store {i} sales by 9% by June 2027\n' for i in range(60))

    @pytest.fixture(autouse=True)
    def slow(self, monkeypatch):
        Slow.read, Slow.pause, Slow.fail_on = [], 0.0, None
        monkeypatch.setattr('api.routes.BuiltInChecker', Slow)

    def test_same_answer_as_waiting_for_it(self, admin):
        load(admin)
        admin.post('/api/analyze/strategy', json={'api_key': ''})
        waited = admin.post('/api/analyze/goals', json={'api_key': ''}).json()
        assert admin.post('/api/analyze', json={'api_key': ''}).status_code == 200
        run = wait(admin, 'done')
        assert (run['done'], run['total'], run['startedBy']) == (3, 3, 'admin')
        background = admin.get('/api/workspace').json()
        strip = lambda rows: [{k: v for k, v in r.items() if k != 'metadata'} for r in rows]
        assert strip(background['analyses']) == strip(waited['analyses']) and background['cascade'] == waited['cascade']

    def test_others_can_work_but_not_change_the_files_under_it(self, admin):
        Slow.pause = 0.05
        load(admin, self.MANY)
        admin.post('/api/analyze', json={'api_key': ''})
        for reply in (admin.post('/api/analyze', json={'api_key': ''}), admin.post('/api/reset'),
                      admin.post('/api/upload/goals-table', files={'file': ('g.csv', GOALS.encode())})):
            assert reply.status_code == 409
        started = time.time()
        assert admin.get('/api/models').status_code == 200 and time.time() - started < 0.5
        wait(admin, 'done')

    def test_stop_then_continue_reads_nobody_twice(self, admin):
        Slow.pause = 0.03
        load(admin, self.MANY)
        admin.post('/api/analyze', json={'api_key': ''})
        while len(Slow.read) < 12:
            time.sleep(0.01)
        admin.delete('/api/analyze')
        run = wait(admin, 'stopped')
        assert run['canContinue'] and 12 <= run['done'] < 60
        Slow.pause = 0
        admin.post('/api/analyze', json={'api_key': ''})
        wait(admin, 'done')
        assert len(Slow.read) == len(set(Slow.read)) == 60
        assert len(admin.get('/api/workspace').json()['analyses']) == 60

    def test_a_restart_in_the_middle_can_be_continued(self, admin, tmp_path):
        Slow.pause = 0.03
        load(admin, self.MANY)
        admin.post('/api/analyze', json={'api_key': ''})
        while len(Slow.read) < 25:
            time.sleep(0.01)
        copy = sqlite3.connect(tmp_path / 'sgaa.db')  # what is on the disk if the power goes now
        (tmp_path / 'after').mkdir()
        target = sqlite3.connect(tmp_path / 'after' / 'sgaa.db')
        copy.backup(target)
        target.close(), copy.close()
        admin.delete('/api/analyze')
        wait(admin, 'stopped')
        access.storage.reopen(tmp_path / 'after')
        run = admin.get('/api/analyze').json()
        assert run['status'] == 'interrupted' and run['canContinue'] and run['done'] >= 20
        Slow.read, Slow.pause = [], 0
        admin.post('/api/analyze', json={'api_key': ''})
        wait(admin, 'done')
        assert len(Slow.read) == 60 - run['done']

    def test_only_the_people_who_failed_are_read_again(self, admin):
        Slow.fail_on = 'store 7 '
        load(admin, self.MANY)
        admin.post('/api/analyze', json={'api_key': ''})
        run = wait(admin, 'done')
        assert run['canContinue']
        assert sum('error' in a for a in admin.get('/api/workspace').json()['analyses']) == 1
        Slow.read, Slow.fail_on = [], None
        admin.post('/api/analyze', json={'api_key': ''})
        assert wait(admin, 'done')['canContinue'] is False
        assert Slow.read == ['Grow store 7 sales by 9% by June 2027']

    def test_changing_the_reader_reads_the_strategy_again_too(self, admin, monkeypatch):
        Slow.fail_on = 'store 7 '
        load(admin, self.MANY)
        admin.post('/api/analyze', json={'api_key': ''})
        wait(admin, 'done')
        before = admin.get('/api/workspace').json()['framework']['metadata']['frameworkId']
        Slow.read, Slow.fail_on = [], None
        monkeypatch.setattr(Slow, 'model', 'another', raising=False)
        admin.post('/api/analyze', json={'api_key': ''})
        wait(admin, 'done')
        assert admin.get('/api/workspace').json()['framework']['metadata']['frameworkId'] != before
        assert len(Slow.read) == 60

    def test_a_new_file_starts_again(self, admin):
        Slow.fail_on = 'store 7 '
        load(admin, self.MANY)
        admin.post('/api/analyze', json={'api_key': ''})
        wait(admin, 'done')
        admin.post('/api/upload/goals-table', files={'file': ('g.csv', GOALS.encode())})
        assert admin.get('/api/analyze').json()['canContinue'] is False

    def test_a_failed_run_keeps_the_results_from_before(self, admin):
        load(admin, 'Employee Name,Goal\nAna,Grow sales by 9% by June 2027\n')
        admin.post('/api/analyze', json={'api_key': ''})
        wait(admin, 'done')
        before = admin.get('/api/workspace').json()['analyses']
        Slow.fail_on = 'sales'
        admin.post('/api/analyze', json={'api_key': ''})
        wait(admin, 'failed')
        assert before and admin.get('/api/workspace').json()['analyses'] == before

    def test_failure_says_why(self, admin):
        Slow.fail_on = 'sales'
        load(admin, 'Employee Name,Goal\nAna,Grow sales by 9% by June 2027\n')
        admin.post('/api/analyze', json={'api_key': ''})
        assert 'busy' in wait(admin, 'failed')['error']


def test_batch_keeps_its_order_when_some_are_known():
    framework = {'strategicPerspectives': {'financial': {'objectives': [{'id': 'F1', 'objective': 'Sales growth', 'keyMeasures': []}]}}}
    documents = [{'documentId': str(i), 'extractedText': 'x', 'employeeMetadata': {
        'employeeName': str(i), 'goalsWithWeights': [{'goalText': f'Grow sales by {i}%'}]}} for i in range(5)]
    analyzer = AlignmentAnalyzer(framework, claude_client=BuiltInChecker())
    known = {'2': analyzer.analyze(documents[2])}
    assert [a['documentId'] for a in analyzer.analyze_batch(documents, known=known)] == list('01234')
