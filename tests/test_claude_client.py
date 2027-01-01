"""
The Claude path, tested against a stand-in for Anthropic's server.

The real client library talks to a small local server that refuses what the
real service refuses: retired models, bad keys, and settings current models no
longer accept. No key is used and nothing leaves this machine.
"""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from fastapi.testclient import TestClient

from analyzers import AlignmentAnalyzer, ClaudeClient, ClaudeError, StrategySynthesizer
from analyzers.claude_client import MODELS, available_models
from api import routes
from main import app

KEY = 'sk-ant-test'
REFUSED_SETTINGS = {'temperature', 'top_p', 'top_k'}


def assert_closed(schema):
    """Structured output needs every object to list its fields and allow no others."""
    if schema.get('type') == 'object':
        assert schema['additionalProperties'] is False
        assert set(schema['required']) == set(schema['properties'])
        for child in schema['properties'].values():
            assert_closed(child)
    elif schema.get('type') == 'array':
        assert_closed(schema['items'])


class FakeAnthropic(ThreadingHTTPServer):
    def __init__(self):
        super().__init__(('127.0.0.1', 0), Handler)
        self.requests, self.reply, self.stop_reason = [], None, 'end_turn'
        self.models = {m['id'] for m in MODELS}
        self.broken_replies = 0


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('content-type', 'application/json')
        self.send_header('content-length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def fail(self, status, kind, message='refused'):
        self.send(status, {'type': 'error', 'error': {'type': kind, 'message': message}})

    def refused(self, model):
        # Which header carries the key depends on the library version
        given = self.headers.get('x-api-key') or (self.headers.get('authorization') or '').removeprefix('Bearer ')
        if given != KEY:
            self.fail(401, 'authentication_error')
        elif model not in self.server.models:
            self.fail(404, 'not_found_error', f'model: {model}')
        else:
            return False
        return True

    def do_GET(self):
        model = self.path.rsplit('/', 1)[-1].split('?')[0]
        if not self.refused(model):
            self.send(200, {'type': 'model', 'id': model, 'display_name': model, 'created_at': '2026-01-01T00:00:00Z'})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['content-length'])))
        self.server.requests.append(body)
        if self.refused(body['model']):
            return
        if REFUSED_SETTINGS & set(body) or body['messages'][-1]['role'] != 'user':
            return self.fail(400, 'invalid_request_error')
        if self.server.broken_replies:
            self.server.broken_replies -= 1
            return self.send(200, {
                'id': 'msg_0', 'type': 'message', 'role': 'assistant', 'model': body['model'], 'stop_sequence': None,
                'stop_reason': 'schema_enforcement_failed', 'usage': {'input_tokens': 1, 'output_tokens': 1},
                'content': [{'type': 'text', 'text': '{"goals": ['}]})
        reply = self.server.reply(body) if callable(self.server.reply) else self.server.reply
        self.send(200, {
            'id': 'msg_1', 'type': 'message', 'role': 'assistant', 'model': body['model'],
            'stop_reason': self.server.stop_reason, 'stop_sequence': None,
            'usage': {'input_tokens': 1, 'output_tokens': 1},
            # Current models may think before they answer
            'content': [{'type': 'thinking', 'thinking': '...', 'signature': 'x'},
                        {'type': 'text', 'text': reply if isinstance(reply, str) else json.dumps(reply)}],
        })


@pytest.fixture()
def server(monkeypatch):
    fake = FakeAnthropic()
    threading.Thread(target=fake.serve_forever, daemon=True).start()
    monkeypatch.setenv('ANTHROPIC_BASE_URL', f'http://127.0.0.1:{fake.server_port}')
    monkeypatch.delenv('ANTHROPIC_API_KEY', raising=False)
    monkeypatch.setenv('NO_PROXY', '127.0.0.1')
    monkeypatch.setenv('no_proxy', '127.0.0.1')
    yield fake
    fake.shutdown()
    fake.server_close()


STRATEGY_REPLY = {
    'strategyScope': 'organization', 'scopeEntity': None,
    'organizationalPurpose': {'vision': 'Safe skies', 'mission': 'Not stated in the uploaded documents', 'values': []},
    'objectives': [
        {'perspective': 'internalProcess', 'objective': 'Lost-time injury rate below 0.8', 'keyMeasures': ['0.8'], 'strategicThemes': ['Safety']},
        {'perspective': 'financial', 'objective': 'Grow revenue by 8%', 'keyMeasures': [], 'strategicThemes': []},
    ],
}
FRAMEWORK = {'strategicPerspectives': {
    'internalProcess': {'objectives': [{'id': 'P1', 'objective': 'Lost-time injury rate below 0.8', 'keyMeasures': []}]},
}}


def goal_reply(body):
    """One honest link on the first goal, and an invented one on every other goal."""
    goals = json.loads(body['messages'][0]['content'].split('<goals>')[1].split('</goals>')[0])
    yes = lambda quote: {'met': True, 'quote': quote, 'reason': ''}
    return {'goals': [{
        'goalId': g['goalId'],
        'links': [{'itemId': 'P1', 'strength': 'direct', 'strategyQuote': 'Lost-time injury rate',
                   'goalQuote': 'injuries' if i == 0 else 'keeps everybody safe', 'reason': 'Fewer injuries.'}],
        'criteria': {'specific': yes(''), 'measurable': yes('8'), 'timeBound': yes('by 2027'),
                     'outcome': yes('Cut injuries from 12 to 8')},
    } for i, g in enumerate(goals)]}


def goals_document(*goals, name='Somebody Private'):
    return {'fileName': f'{name}_goals', 'extractedText': 'x', 'employeeMetadata': {
        'employeeName': name, 'jobTitle': 'Secret Title', 'goalsWithWeights': [{'goalText': g} for g in goals]}}


class TestConnection:
    def test_good_key(self, server):
        assert ClaudeClient(api_key=KEY).check_connection()['connected'] is True
        assert server.requests == []  # the check is free: no message is sent

    def test_bad_key_and_retired_model_are_told_apart(self, server):
        """A retired model used to look like a bad key."""
        bad_key = ClaudeClient(api_key='sk-ant-wrong').check_connection()
        retired = ClaudeClient(api_key=KEY, model='claude-sonnet-4-20250514').check_connection()
        assert (bad_key['connected'], bad_key['reason']) == (False, 'bad_key')
        assert (retired['connected'], retired['reason']) == (False, 'model_unavailable')
        assert 'SGAA_MODEL' in retired['message']

    def test_no_retired_model_is_named_in_the_code(self):
        backend = Path(__file__).parent.parent / 'backend'
        source = ''.join(p.read_text() for p in backend.rglob('*.py'))
        for retired in ('claude-sonnet-4-2025', 'claude-3-5-haiku', 'claude-3'):
            assert retired not in source


class TestReading:
    def test_strategy(self, server):
        server.reply = STRATEGY_REPLY
        result = StrategySynthesizer(claude_client=ClaudeClient(api_key=KEY)).analyze(
            [{'fileName': 's', 'extractedText': 'Lost-time injury rate below 0.8. Grow revenue by 8%.'}])
        assert result['strategicPerspectives']['internalProcess']['objectives'][0]['id'] == 'P1'
        assert result['strategicPerspectives']['customer']['objectives'] == []  # nothing invented

    def test_goals_are_scored_from_checked_quotes(self, server):
        server.reply = goal_reply
        result = AlignmentAnalyzer(FRAMEWORK, claude_client=ClaudeClient(api_key=KEY)).analyze(
            goals_document('Cut injuries from 12 to 8 by 2027', 'Attend 5 meetings'))
        honest, invented = result['goals']
        assert (honest['linkStrength'], honest['alignmentScore'], honest['qualityScore']) == ('direct', 100, 100)
        # Claude claimed a direct link and full marks here. None of the quotes are in the goal.
        assert (invented['linkStrength'], invented['alignmentScore']) == ('none', 0)
        assert invented['qualityScore'] == 25
        assert any('ignored' in n for n in result['notes'])
        assert result['scoring'] == {'method': 'claude', 'model': ClaudeClient.DEFAULT_MODEL, 'rubricVersion': '2.0'}

    def test_no_name_or_job_title_is_sent(self, server):
        server.reply = goal_reply
        AlignmentAnalyzer(FRAMEWORK, claude_client=ClaudeClient(api_key=KEY)).analyze(
            goals_document('Cut injuries from 12 to 8 by 2027'))
        sent = json.dumps(server.requests)
        assert 'Cut injuries' in sent
        assert 'Somebody Private' not in sent and 'Secret Title' not in sent

    def test_requests_use_closed_schemas(self, server):
        server.reply = goal_reply
        ClaudeClient(api_key=KEY).read_goals([], [{'goalId': 'G1', 'goalText': 'Cut injuries'}])
        assert_closed(server.requests[0]['output_config']['format']['schema'])

    @pytest.mark.parametrize('reply,stop,kind', [
        ('', 'refusal', 'refusal'), ('{"goals": [', 'max_tokens', 'too_long'), ('sorry, no', 'end_turn', 'bad_response'),
    ])
    def test_unusable_answers_are_explained(self, server, reply, stop, kind):
        server.reply, server.stop_reason = reply, stop
        with pytest.raises(ClaudeError) as error:
            ClaudeClient(api_key=KEY).read_goals([], [{'goalId': 'G1', 'goalText': 'x'}])
        assert error.value.kind == kind


class TestReplyOutOfFormat:
    def test_one_bad_reply_is_asked_again(self, server):
        server.reply, server.broken_replies = goal_reply, 1
        readings = ClaudeClient(api_key=KEY).read_goals([], [{'goalId': 'G1', 'goalText': 'Cut injuries'}])
        assert len(readings) == 1 and len(server.requests) == 2

    def test_two_bad_replies_are_an_error(self, server):
        server.reply, server.broken_replies = goal_reply, 2
        with pytest.raises(ClaudeError) as error:
            ClaudeClient(api_key=KEY).read_goals([], [{'goalId': 'G1', 'goalText': 'Cut injuries'}])
        assert error.value.kind == 'bad_response'


class TestChoosingAModel:
    def test_opus_is_offered_first(self):
        with TestClient(app) as client:
            models = client.get('/api/models').json()['models']
        assert models[0]['id'] == 'claude-opus-5-6'
        assert len(models) == 2

    def test_a_newer_model_can_be_added_by_setting(self, monkeypatch):
        monkeypatch.setattr(ClaudeClient, 'DEFAULT_MODEL', 'claude-opus-9')
        assert [m['id'] for m in available_models()][0] == 'claude-opus-9'
        assert len(available_models()) == 3

    def test_a_model_not_on_offer_is_refused(self, server):
        with TestClient(app) as client:
            response = client.post('/api/test-connection', json={'apiKey': KEY, 'model': 'claude-made-up'})
        assert response.status_code == 400
        assert server.requests == []


class TestThroughTheApp:
    """The same, through the routes the screens use."""

    @pytest.fixture()
    def client(self, server):
        with TestClient(app) as client:
            client.post('/api/reset')
            routes.document_store['s'] = {
                'documentId': 's', 'documentType': 'strategy', 'fileName': 's',
                'extractedText': 'Lost-time injury rate below 0.8. Grow revenue by 8%.'}
            for name in ('A', 'B'):
                routes.document_store[name] = {
                    **goals_document('Cut injuries from 12 to 8 by 2027', name=name), 'documentId': name, 'documentType': 'goals'}
            yield client
            client.post('/api/reset')

    @pytest.mark.parametrize('model', [m['id'] for m in MODELS])
    def test_full_run_uses_the_chosen_model_throughout(self, server, client, model):
        server.reply = lambda body: goal_reply(body) if '<goals>' in str(body['messages']) else STRATEGY_REPLY
        choice = {'api_key': KEY, 'model': model}
        assert client.post('/api/test-connection', json={'apiKey': KEY, 'model': model}).json()['connected'] is True
        assert client.post('/api/analyze/strategy', json=choice).status_code == 200
        response = client.post('/api/analyze/goals', json=choice)
        assert response.status_code == 200, response.text
        analyses = response.json()['analyses']
        assert [a['overallAlignmentScore'] for a in analyses] == [100, 100]
        assert {a['scoring']['model'] for a in analyses} == {model}
        for path, reply in ((f"/api/recommendations/{analyses[0]['documentId']}", {'suggestions': []}),
                            ('/api/recommendations/portfolio', {
                                'overallHealth': '', 'narrative': '', 'keyThemes': [], 'strategicGaps': [],
                                'systemicRecommendations': [], 'priorityActions': []})):
            server.reply = reply
            assert client.post(path, json=choice).status_code == 200
        assert {r['model'] for r in server.requests} == {model}

    def test_failure_is_an_error_not_a_page_of_zeros(self, server, client):
        """A rejected key used to come back as "success" with every score at zero."""
        server.reply = STRATEGY_REPLY
        client.post('/api/analyze/strategy', json={'api_key': KEY})
        response = client.post('/api/analyze/goals', json={'api_key': 'sk-ant-wrong'})
        assert response.status_code == 502
        assert 'rejected this API key' in response.json()['detail']
        assert not routes.analysis_store


def test_line_of_sight_with_claude(server):
    """Each step between goals is put to Claude, and its quotes are checked like any other."""
    def reply(body):
        items = json.loads(body['system'][1]['text'].split('\n', 1)[1].rsplit('\n', 1)[0])
        goals = json.loads(body['messages'][0]['content'].split('\n', 1)[1].rsplit('\n', 1)[0])
        met = {'met': True, 'quote': ''}
        quotes = {'Halve': 'forklift injuries', 'Paint': 'this will surely cut injuries'}  # the second is made up
        return {'goals': [{
            'goalId': g['goalId'],
            'links': [{'itemId': i['id'], 'strength': 'direct', 'goalQuote': quotes.get(g['text'].split()[0], 'injury'),
                       'strategyQuote': 'injury', 'reason': 'Fewer injuries.'} for i in items],
            'criteria': {c: {**met, 'quote': g['text'].split()[0]} for c in ('specific', 'outcome')} | {
                'measurable': {**met, 'quote': '2027'}, 'timeBound': {**met, 'quote': '2027'}},
        } for g in goals]}

    server.reply = reply
    analyzer = AlignmentAnalyzer(FRAMEWORK, claude_client=ClaudeClient(api_key=KEY))
    people = {'Ana Boss': ('Cut the injury rate to 0.7 by June 2027', {'code': '101', 'parent': 'P1', 'role': 'Own'}),
              'Ben Good': ('Halve forklift injuries by June 2027', {'parent': '101'}),
              'Cai Vague': ('Paint the canteen by June 2027', {'parent': '101'})}
    analyses = analyzer.analyze_batch([{
        'fileName': 'x', 'extractedText': 'x', 'employeeMetadata': {
            'employeeName': name, 'manager': 'Ana Boss', 'goalsWithWeights': [{'goalText': text, 'cascade': given}]},
    } for name, (text, given) in people.items()])
    before = len(server.requests)
    cascade = analyzer.get_cascade(analyses)
    labels = {g['owner']: g['label'] for g in cascade['goals']}
    assert labels == {'Ana Boss': 'translated', 'Ben Good': 'translated', 'Cai Vague': 'drifted'}
    assert cascade['problem'] is None
    assert len(server.requests) - before == 2  # one call per set of parents, not one per goal
    sent = json.dumps(server.requests)
    assert not any(name in sent for name in people)

    server.models.clear()  # Claude stops answering: the scores stay and the page says why
    cascade = analyzer.get_cascade(analyses)
    assert cascade['problem'] and cascade['summary']['labels']['not_checked'] == 3
