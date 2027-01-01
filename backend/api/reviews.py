"""
Routes for managers and for the quarterly check.

A manager reaches only their own team. An editor reaches every team.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field

from analyzers.recommendation_engine import check_wording
from exports.templates import goals_to_complete
from review import (
    decided_goals, default_card, latest_earlier, movement, same_as_saved, same_person, snapshot, team, teams,
)
from scoring import BuiltInChecker
from store import Workspace
from .access import Access, editing, editor, member
from .routes import analysed, problem, reader_for, send_file

router = APIRouter()
NO_RESULTS = 'There are no results in this workspace yet.'


def _own_team(access: Access, manager: Optional[str]) -> str:
    """Which manager's team this is. A manager cannot name another."""
    if access.role == 'manager':
        if manager is not None and not same_person(manager, access.manager):
            raise HTTPException(status_code=403, detail='You can open only your own team.')
        return access.manager
    return manager or ''


def _own_goal(access: Access, document_id: str, goal_id: str) -> Dict[str, Any]:
    """The goal, if it exists and this person may see it."""
    analysed(access.workspace, NO_RESULTS)
    node = next((n for n in access.workspace.cascade['goals'] if n['documentId'] == document_id and n['goalId'] == goal_id), None)
    if not node or (access.role == 'manager' and not same_person(node['manager'], access.manager)):
        raise HTTPException(status_code=404, detail='That goal is not in your team.')
    return node


@router.get('/teams')
def list_teams(access: Access = Depends(member)):
    """The teams this person may open, and how far their reviews have got."""
    analysed(access.workspace, NO_RESULTS)
    found = teams(access.workspace)
    if access.role == 'manager':
        found = [t for t in found if same_person(t['manager'], access.manager)]
    return {'teams': found}


@router.get('/team')
def open_team(manager: Optional[str] = None, access: Access = Depends(member)):
    """One team's goals, the questions to ask, and what was agreed."""
    analysed(access.workspace, NO_RESULTS)
    return team(access.workspace, _own_team(access, manager))


class Decision(BaseModel):
    documentId: str
    goalId: str
    choice: Optional[str] = Field(None, pattern='^(keep|change|drop)$')
    note: str = Field('', max_length=1000)
    wording: str = Field('', max_length=1000)


@router.put('/team/decision')
def decide(decision: Decision, access: Access = Depends(member)):
    """Record what was agreed about a goal. With no choice, the record is removed."""
    node = _own_goal(access, decision.documentId, decision.goalId)
    ws = access.workspace
    with ws.lock:
        others = {k: d for k, d in ws.decisions.items() if k != node['key']}
        record = {
            'choice': decision.choice, 'note': decision.note.strip(),
            'wording': ' '.join(decision.wording.split()) if decision.choice == 'change' else '',
            'by': access.username, 'at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        } if decision.choice else None
        ws.decisions = {**others, node['key']: record} if record else others
        ws.save('decisions')
    return {'decision': record}


@router.post('/team/wording')
def try_wording(
    documentId: str = Body(...), goalId: str = Body(...), text: str = Body(..., min_length=3, max_length=1000),
    api_key: str = Body(''), model: Optional[str] = Body(None), access: Access = Depends(member)
):
    """Check someone's own wording by the same rules as the goals in the file. Nothing is saved."""
    _own_goal(access, documentId, goalId)
    goal = next(g for g in access.workspace.analyses[documentId]['goals'] if g['goalId'] == goalId)
    try:
        reader = reader_for(api_key, BuiltInChecker, model)
        return {
            'before': goal,
            'after': check_wording(reader, access.workspace.framework, goal, text),
            'readBy': getattr(reader, 'method', 'claude'),
        }
    except Exception as e:
        raise problem(e)


class CardGoal(BaseModel):
    text: str = Field(..., min_length=1, max_length=300)
    why: str = Field('', max_length=300)
    protect: str = Field('', max_length=300)


class Card(BaseModel):
    title: str = Field(..., min_length=1, max_length=80)
    goals: List[CardGoal] = Field(..., min_length=1, max_length=3)


@router.get('/team/card')
def open_card(manager: Optional[str] = None, access: Access = Depends(member)):
    """The team's goal card, or a first draft from the supervisor's own goals."""
    analysed(access.workspace, NO_RESULTS)
    name = _own_team(access, manager)
    saved = access.workspace.cards.get(name.lower())
    return {'card': saved or default_card(access.workspace, name), 'saved': bool(saved)}


@router.put('/team/card')
def save_card(card: Card, manager: Optional[str] = None, access: Access = Depends(member)):
    analysed(access.workspace, NO_RESULTS)
    name = _own_team(access, manager)
    with access.workspace.lock:
        access.workspace.cards = {**access.workspace.cards, name.lower(): card.model_dump()}
        access.workspace.save('cards')
    return {'card': card.model_dump(), 'saved': True}


def _checks(ws: Workspace) -> Dict[str, Any]:
    return {
        'checks': [{**{k: c[k] for k in ('id', 'name', 'savedAt', 'savedBy', 'readBy')}, 'goals': len(c['goals'])} for c in ws.checks],
        'saved': bool(ws.analyses) and same_as_saved(ws),
    }


@router.get('/checks')
def list_checks(ws: Workspace = Depends(editor)):
    return _checks(ws)


@router.post('/checks')
def save_check(name: str = Body(..., embed=True, min_length=1, max_length=80), access: Access = Depends(editing)):
    """Keep today's goals, labels and decisions to compare with next time."""
    ws = access.workspace
    analysed(ws, NO_RESULTS)
    with ws.lock:
        ws.checks = [*ws.checks, snapshot(ws, name.strip(), access.username)]
        ws.save('checks')
    return _checks(ws)


@router.delete('/checks/{check_id}')
def delete_check(check_id: str, ws: Workspace = Depends(editor)):
    with ws.lock:
        ws.checks = [c for c in ws.checks if c['id'] != check_id]
        ws.save('checks')
    return _checks(ws)


@router.get('/movement')
def show_movement(check: Optional[str] = None, ws: Workspace = Depends(editor)):
    """What changed since a saved check. Without one, the last check made from a different goals file."""
    analysed(ws, NO_RESULTS)
    found = next((c for c in ws.checks if c['id'] == check), None) if check else latest_earlier(ws)
    if not found:
        raise HTTPException(status_code=404, detail='There is no earlier check to compare with yet.')
    return movement(ws, found)


@router.get('/goals/next')
def next_goals(ws: Workspace = Depends(editor)):
    """The goals with every decision carried out, in the template, to update for the next check."""
    analysed(ws, NO_RESULTS)
    return send_file(goals_to_complete(decided_goals(ws), ws.cascade).save, 'goals_for_next_check.xlsx')
