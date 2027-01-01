"""
Running an analysis, either while the caller waits or in the background.

A background run carries on when the browser is closed. People already read are
kept as it goes, so a run that is stopped, fails or is cut off by a restart
picks up where it left off and nobody is paid for twice.
"""

import copy
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, Optional

from analyzers import AlignmentAnalyzer, ClaudeError, Stopped, StrategySynthesizer
from scoring import RUBRIC_VERSION, strategy_items
from store import Workspace

# How many workspaces are analysed at the same time. Others wait their turn.
POOL = ThreadPoolExecutor(max_workers=3, thread_name_prefix='analysis')
SAVE_EVERY = 10

NO_KPIS = ("No KPIs or priorities were found in the strategy, so there is nothing to compare goals with. "
           "Upload a document that lists them, or a scorecard table.")


class Run:
    """How far a background analysis has got."""

    def __init__(self, started_by: str):
        self.started_by = started_by
        self.status, self.stage, self.error = 'waiting', 'strategy', None
        self.done = self.total = 0
        self.stopping = threading.Event()

    @property
    def active(self) -> bool:
        return self.status in ('waiting', 'running')

    def stop(self) -> None:
        self.stopping.set()


def describe(workspace: Workspace) -> Dict[str, Any]:
    """What the progress screen shows."""
    run, kept = workspace.job, len(workspace.partial.get('analyses', {}))
    state = {'status': 'none', 'stage': None, 'done': 0, 'total': 0, 'error': None, 'startedBy': None}
    if run:
        state.update(status=run.status, stage=run.stage, done=run.done, total=run.total, error=run.error, startedBy=run.started_by)
    elif kept and not workspace.analyses:
        # The server restarted in the middle of a run
        state.update(status='interrupted', done=kept, total=len(workspace.documents_of('goals')))
    return {**state, 'canContinue': bool(kept) and not (run and run.active)}


def _reader_key(reader: Any) -> Dict[str, Any]:
    return {'method': getattr(reader, 'method', 'claude'), 'model': getattr(reader, 'model', None), 'rubric': RUBRIC_VERSION}


def check_ready(workspace: Workspace, need_framework: bool = False) -> None:
    if not need_framework and not workspace.documents_of('strategy'):
        raise ValueError('No strategy documents uploaded')
    if need_framework and not workspace.framework:
        raise ValueError('No strategic framework available')


def read_strategy(workspace: Workspace, reader: Any) -> Dict[str, Any]:
    """Read the strategy. It becomes current at once, so results from the one before it go."""
    framework = _framework(workspace, reader)
    workspace.clear_results()
    workspace.framework, workspace.partial = framework, {}
    workspace.save(*Workspace.EMPTY)
    return framework


def _framework(workspace: Workspace, reader: Any) -> Dict[str, Any]:
    return StrategySynthesizer(claude_client=reader).analyze(workspace.documents_of('strategy'))


def read_goals(
    workspace: Workspace, reader: Any, run: Optional[Run] = None, framework: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Check everyone's goals, reusing anyone already read by an unfinished run.

    With a new framework, the results on screen stay until the new ones are ready.
    """
    framework = framework or workspace.framework
    documents = workspace.documents_of('goals')
    if not documents:
        raise ValueError('No goal documents uploaded')
    if not strategy_items(framework):
        raise ValueError(NO_KPIS)

    key = {**_reader_key(reader), 'framework': framework['metadata']['frameworkId']}
    known = dict(workspace.partial.get('analyses', {})) if workspace.partial.get('key') == key else {}
    workspace.partial = {'key': key, 'framework': framework, 'analyses': known}
    lock = threading.Lock()

    def finished(analysis):
        with lock:
            if 'error' not in analysis:
                known[analysis['documentId']] = copy.deepcopy(analysis)  # later steps add to the original
                if run and len(known) % SAVE_EVERY == 0:
                    workspace.save('partial')
            if run:
                run.done += 1

    if run:
        run.stage, run.total, run.done = 'goals', len(documents), sum(d['documentId'] in known for d in documents)
    analyzer = AlignmentAnalyzer(framework, claude_client=reader)
    try:
        analyses = analyzer.analyze_batch(documents, known=copy.deepcopy(known), on_done=finished, stopping=run.stopping if run else None)
        # If every document failed for the same reason (a rejected key, say), report that
        errors = {a.get('error') for a in analyses}
        if len(errors) == 1 and None not in errors:
            raise ClaudeError('everyone', errors.pop()) if key['method'] != 'builtin' else ValueError(errors.pop())
        if run:
            run.stage = 'cascade'
        cascade = analyzer.get_cascade(analyses)
    finally:
        workspace.save('partial')

    # A new run replaces the last one, so nobody is counted twice
    workspace.clear_results()
    workspace.framework = framework
    workspace.analyses = {a['documentId']: a for a in analyses if 'error' not in a}
    workspace.failures = [a for a in analyses if 'error' in a]
    workspace.cascade = cascade
    present = {n['key'] for n in cascade['goals']}
    workspace.decisions = {k: d for k, d in workspace.decisions.items() if k in present}
    if not workspace.failures:
        workspace.partial = {}
    workspace.save(*Workspace.EMPTY)
    return {
        'analyses': analyses,
        'summary': analyzer.get_portfolio_summary(analyses),
        'gapAnalysis': analyzer.get_gap_analysis(analyses),
        'cascade': cascade,
    }


def _can_continue(workspace: Workspace, reader: Any) -> bool:
    """True when the kept results came from this strategy, read the same way."""
    kept = workspace.partial
    return bool(kept.get('analyses')) and \
        kept['key'] == {**_reader_key(reader), 'framework': kept['framework']['metadata']['frameworkId']}


def start(workspace: Workspace, strategy_reader: Any, goal_reader: Any, username: str) -> None:
    check_ready(workspace)
    if not workspace.documents_of('goals'):
        raise ValueError('No goal documents uploaded')
    with workspace.lock:
        workspace.require_idle()
        run = workspace.job = Run(username)
    POOL.submit(_work, workspace, strategy_reader, goal_reader, run)


def _work(workspace: Workspace, strategy_reader: Any, goal_reader: Any, run: Run) -> None:
    try:
        if run.stopping.is_set():
            raise Stopped()
        run.status = 'running'
        framework = workspace.partial['framework'] if _can_continue(workspace, goal_reader) else _framework(workspace, strategy_reader)
        read_goals(workspace, goal_reader, run, framework)
        run.status = 'done'
    except Stopped:
        run.status = 'stopped'
    except (ClaudeError, ValueError) as e:
        run.status, run.error = 'failed', str(e)
    except Exception:
        traceback.print_exc()
        run.status, run.error = 'failed', 'Something went wrong on the server. Its log has the details.'
