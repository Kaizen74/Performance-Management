"""
API routes for one workspace's strategy, goals and results.

Every route needs a signed-in person: `editor` also checks that they may edit
the workspace they name, and hands over that workspace (see access.py).

Routes are plain functions rather than async ones. FastAPI runs those on a
worker thread, so one person's large file does not freeze the server for others.
"""

import gc
import os
import tempfile
from typing import Callable, Optional

from fastapi import APIRouter, Body, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

from processors import DocumentProcessor, GoalsTableProcessor
from analyzers import (
    BuiltInAdviser,
    BuiltInStrategyReader,
    ClaudeClient,
    ClaudeError,
    GoalRecommendationEngine,
    available_models,
)
from scoring import BuiltInChecker, strategy_items
from scoring.benchmark import build_rating_sheet, compare, read_rating_sheet, tool_ratings
from exports import ExcelExportEngine, PDFExportEngine
from exports.notes import read_by
from exports.templates import build_template, goals_to_complete
from review import same_as_saved, snapshot
from store import Busy, Workspace
from . import runs
from .access import Access, active, editing, editor


router = APIRouter()


def _remove_file(path: str) -> None:
    """Delete a temporary file. Windows refuses while anything still holds it open, so let go and try again."""
    for _ in range(2):
        try:
            os.unlink(path)
            return
        except FileNotFoundError:
            return
        except OSError:
            gc.collect()


# Whether people without an API key may use the built-in checker.
# With a key, Claude is always used.
ALLOW_BUILT_IN = os.environ.get('USE_MOCK', 'true').lower() == 'true'


def claude_for(api_key: str, model: Optional[str]) -> ClaudeClient:
    """Claude with the chosen model, which must be one the Setup screen offers."""
    if model and model not in {m['id'] for m in available_models()}:
        raise HTTPException(status_code=400, detail=f"{model} is not one of the models this app offers.")
    return ClaudeClient(api_key=api_key.strip(), model=model)


def reader_for(api_key: str, built_in, model: Optional[str] = None):
    """Claude when a key is given, otherwise the built-in equivalent."""
    if api_key and api_key.strip():
        return claude_for(api_key, model)
    if ALLOW_BUILT_IN:
        return built_in()
    raise HTTPException(status_code=400, detail="An API key is required.")


def send_file(write: Callable[[str], None], name: str) -> FileResponse:
    """Write a temporary file, send it, and delete it once it has gone."""
    suffix = os.path.splitext(name)[1]
    with tempfile.NamedTemporaryFile(suffix=suffix, prefix='sgaa_', delete=False) as tmp:
        path = tmp.name
    try:
        write(path)
    except Exception:
        _remove_file(path)
        raise
    return FileResponse(
        path=path, filename=name, background=BackgroundTask(_remove_file, path),
        media_type='application/pdf' if suffix == '.pdf'
        else 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )


def read_upload(file: UploadFile, kinds: tuple, read: Callable[[str], dict]) -> dict:
    """Check the file type and hand a temporary copy to whatever reads it."""
    extension = os.path.splitext(file.filename or '')[1].lower()
    if extension not in kinds:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {extension}. Use {', '.join(kinds)}.")
    with tempfile.NamedTemporaryFile(delete=False, prefix='sgaa_', suffix=extension) as tmp:
        tmp.write(file.file.read())
        path = tmp.name
    try:
        return read(path)
    finally:
        _remove_file(path)


def problem(e: Exception) -> HTTPException:
    """Turn any failure into a response with a message people can act on."""
    if isinstance(e, HTTPException):
        return e
    if isinstance(e, ClaudeError):
        return HTTPException(status_code=502, detail=str(e))
    if isinstance(e, Busy):
        return HTTPException(status_code=409, detail=str(e))
    if isinstance(e, ValueError):
        return HTTPException(status_code=400, detail=str(e))
    return HTTPException(status_code=500, detail=str(e))


class APIKeyRequest(BaseModel):
    apiKey: str
    model: Optional[str] = None


COLUMN_LABELS = {
    'employee_name': 'Employee', 'employee_id': 'Employee ID', 'job_title': 'Job title', 'department': 'Department',
    'business_unit': 'Business unit', 'group': 'Group', 'company': 'Company', 'seniority': 'Seniority',
    'grade_group': 'Grade', 'payscale': 'Pay scale', 'all_goal_text_columns': 'Goals', 'goal_weight_columns': 'Weight', 'measure': 'Target',
    'goal_category_columns': 'Category',
}


def describe_columns(mapping: dict) -> dict:
    """Which of the file's columns were used, for people to check."""
    used = {label: mapping.get(field) for field, label in COLUMN_LABELS.items()}
    used['Line of sight'] = [c for columns in (mapping.get('cascade') or {}).values() for c in columns]
    return {label: ', '.join(map(str, c)) if isinstance(c, list) else str(c) for label, c in used.items() if c}


@router.post("/test-connection", dependencies=[Depends(active)])
def test_connection(request: APIKeyRequest):
    """Check an API key, or confirm that the built-in checker may be used."""
    if request.apiKey.strip():
        return claude_for(request.apiKey, request.model).check_connection()
    if ALLOW_BUILT_IN:
        return {"connected": True, "reason": None, "message": "Using the built-in checker."}
    return {"connected": False, "reason": "key_required", "message": "This server needs an API key."}


@router.get("/models", dependencies=[Depends(active)])
def models():
    """The Claude models people can choose, and whether the built-in checker is allowed."""
    return {"models": available_models(), "builtInAllowed": ALLOW_BUILT_IN}


@router.get("/templates/{kind}", dependencies=[Depends(active)])
def template(kind: str, example: bool = False):
    """A blank workbook to fill in, or the same workbook filled in with a made-up company."""
    if kind not in ('strategy', 'goals'):
        raise HTTPException(status_code=404, detail="There is a strategy template and a goals template.")
    return send_file(build_template(kind, filled=example).save, f"{kind}_{'example' if example else 'template'}.xlsx")


@router.post("/upload/goals-table")
def upload_goals_table(file: UploadFile = File(...), access: Access = Depends(editing)):
    """Upload a CSV or Excel file of goals. It replaces the previous one."""
    ws = access.workspace
    processor = GoalsTableProcessor()
    try:
        ws.require_idle()
        data = read_upload(file, ('.csv', '.xlsx', '.xls'), processor.process)
        documents = processor.to_goal_documents(data)
        with ws.lock:
            ws.require_idle()
            # What managers agreed must not vanish because nobody saved a check first
            kept = bool(ws.decisions and ws.analyses and not same_as_saved(ws))
            if kept:
                ws.checks = [*ws.checks, snapshot(ws, 'Saved before a new goals file', access.username)]
            ws.replace_documents('goals', documents)
            ws.clear_results()
            ws.partial, ws.decisions, ws.cards = {}, {}, {}
            ws.save(*Workspace.EMPTY)
    except Exception as e:
        raise problem(e)
    return {
        "success": True,
        "fileName": file.filename,
        "previousSaved": kept,
        "notes": data['notes'],
        "employeeCount": data['employeeCount'],
        "totalGoals": sum(emp.get('goalCount', 0) for emp in data['employees']),
        "columnMapping": describe_columns(data['columnMapping']),
        "employees": [
            {
                "documentId": doc['documentId'],
                "goalCount": doc['metadata'].get('goalCount', 0),
                **{key: doc['employeeMetadata'].get(key) for key in ('employeeName', 'jobTitle', 'department', 'seniorityLevel')},
            }
            for doc in documents
        ],
    }


@router.post("/upload/strategy")
def upload_strategy(file: UploadFile = File(...), add: bool = False, ws: Workspace = Depends(editor)):
    """Upload a strategy document. It replaces earlier ones unless `add` is set, which the screen does from the second file on."""
    try:
        ws.require_idle()
        document = read_upload(
            file, ('.pdf', '.docx', '.pptx', '.xlsx'),
            lambda path: DocumentProcessor().extract(path, document_type='strategy'))
        document['fileName'] = file.filename
        with ws.lock:
            ws.require_idle()
            ws.replace_documents('strategy', [*(ws.documents_of('strategy') if add else []), document])
            ws.partial = {}
            ws.save('documents', 'partial')
    except Exception as e:
        raise problem(e)
    return {
        "documentId": document['documentId'],
        "fileName": document['fileName'],
        "documentType": 'strategy',
        "wordCount": document['metadata']['wordCount'],
        "pageCount": document['metadata'].get('pageCount', 1),
        "sections": len(document['structuredSections']),
    }


@router.delete("/documents/{document_id}")
def delete_document(document_id: str, ws: Workspace = Depends(editor)):
    """Remove an uploaded document."""
    try:
        ws.require_idle()
    except Busy as e:
        raise problem(e)
    if document_id not in ws.documents:
        raise HTTPException(status_code=404, detail="Document not found")
    ws.documents = {k: d for k, d in ws.documents.items() if k != document_id}
    ws.partial = {}
    ws.save('documents', 'partial')
    return {"deleted": True}


@router.post("/analyze")
def start_analysis(api_key: str = Body(...), model: Optional[str] = Body(None), access: Access = Depends(editing)):
    """Read the strategy and check everyone's goals in the background. Picks up an unfinished run if there is one."""
    ws = access.workspace
    try:
        runs.start(ws, reader_for(api_key, BuiltInStrategyReader, model), reader_for(api_key, BuiltInChecker, model), access.username)
    except Exception as e:
        raise problem(e)
    return runs.describe(ws)


@router.get("/analyze")
def analysis_progress(ws: Workspace = Depends(editor)):
    """How far the background run has got."""
    return runs.describe(ws)


@router.delete("/analyze")
def stop_analysis(ws: Workspace = Depends(editor)):
    """Stop the background run. Anyone already read is kept."""
    if ws.job:
        ws.job.stop()
    return runs.describe(ws)


@router.post("/analyze/strategy")
def analyze_strategy(api_key: str = Body(...), model: Optional[str] = Body(None), ws: Workspace = Depends(editor)):
    """Read the strategy documents and wait for the framework."""
    try:
        ws.require_idle()
        runs.check_ready(ws)
        return runs.read_strategy(ws, reader_for(api_key, BuiltInStrategyReader, model))
    except Exception as e:
        raise problem(e)


@router.post("/analyze/goals")
def analyze_goals(api_key: str = Body(...), model: Optional[str] = Body(None), ws: Workspace = Depends(editor)):
    """Check everyone's goals against the framework and wait for the results."""
    try:
        ws.require_idle()
        runs.check_ready(ws, need_framework=True)
        return runs.read_goals(ws, reader_for(api_key, BuiltInChecker, model))
    except Exception as e:
        raise problem(e)


@router.get("/workspace")
def open_workspace(ws: Workspace = Depends(editor)):
    """Everything the screens need to carry on where someone left off."""
    return {
        "strategyDocuments": [
            {"documentId": d['documentId'], "fileName": d['fileName'], "documentType": 'strategy',
             "metadata": {"pageCount": d['metadata'].get('pageCount', 1), "wordCount": d['metadata']['wordCount']}}
            for d in ws.documents_of('strategy')
        ],
        "goalDocuments": [{"documentId": d['documentId'], "fileName": d['fileName'], "documentType": 'goals'}
                          for d in ws.documents_of('goals')],
        "framework": ws.framework or None,
        "readBy": read_by(list(ws.analyses.values())),
        "analyses": [*ws.analyses.values(), *ws.failures],
        "cascade": ws.cascade or None,
        "coaching": ws.coaching,
        "benchmark": ws.benchmark or None,
        "run": runs.describe(ws),
    }


def analysed(ws: Workspace, message: str = "Run a goal analysis first.") -> list:
    """Everyone's results, or an error if there are none."""
    if not ws.analyses or not ws.framework:
        raise HTTPException(status_code=400, detail=message)
    return list(ws.analyses.values())


@router.post("/recommendations/portfolio")
def generate_portfolio_recommendations(
    api_key: str = Body(...), model: Optional[str] = Body(None), ws: Workspace = Depends(editor)
):
    """Summarise what the whole group's goals cover and miss."""
    analyses = analysed(ws)
    try:
        engine = GoalRecommendationEngine(claude_client=reader_for(api_key, BuiltInAdviser, model))
        ws.portfolio = engine.generate_portfolio_recommendations(ws.framework, analyses)
        ws.save('portfolio')
        return ws.portfolio
    except Exception as e:
        raise problem(e)


@router.post("/coaching/{document_id}")
def coach(document_id: str, api_key: str = Body(...), model: Optional[str] = Body(None), ws: Workspace = Depends(editor)):
    """Questions to help one person improve their own goals."""
    if document_id not in ws.analyses:
        raise HTTPException(status_code=404, detail="Analysis not found for document")
    try:
        engine = GoalRecommendationEngine(claude_client=reader_for(api_key, BuiltInAdviser, model))
        result = engine.generate_coaching(ws.framework, ws.analyses[document_id])
        with ws.lock:
            ws.coaching = {**ws.coaching, document_id: result}
            ws.save('coaching')
        return result
    except Exception as e:
        raise problem(e)


@router.get("/cascade")
def get_cascade(ws: Workspace = Depends(editor)):
    """How goals connect to each other and up to the strategy."""
    if not ws.cascade:
        raise HTTPException(status_code=404, detail="Run a goal analysis first.")
    return ws.cascade


@router.get("/cascade/workbook")
def cascade_workbook(ws: Workspace = Depends(editor)):
    """The analysed goals in the template, with IDs and likely links filled in, ready to complete and upload."""
    analyses = analysed(ws, "Run a goal analysis first. The file is made from those goals.")
    return send_file(goals_to_complete(analyses, ws.cascade).save, 'goals_to_complete.xlsx')


@router.get("/benchmark/sheet")
def benchmark_sheet(ws: Workspace = Depends(editor)):
    """A blank rating sheet for an HR partner, without names or the app's answers."""
    analyses = list(ws.analyses.values())
    if not tool_ratings(analyses):
        raise HTTPException(status_code=400, detail="Run a goal analysis first. The sheet is made from those goals.")
    return send_file(build_rating_sheet(strategy_items(ws.framework), analyses).save, 'goal_rating_sheet.xlsx')


@router.post("/benchmark/compare")
def benchmark_compare(rater_a: UploadFile = File(...), rater_b: UploadFile = File(...), ws: Workspace = Depends(editor)):
    """Compare two finished rating sheets with each other and with the app."""
    try:
        ws.benchmark = compare(
            read_rating_sheet(rater_a.file), read_rating_sheet(rater_b.file),
            tool_ratings(list(ws.analyses.values()))
        )
        ws.save('benchmark')
        return ws.benchmark
    except Exception as e:
        raise problem(e)


@router.post("/reset")
def reset_all(ws: Workspace = Depends(editor)):
    """Empty this workspace, saved checks included."""
    try:
        ws.require_idle()
    except Busy as e:
        raise problem(e)
    ws.clear()
    ws.save(*Workspace.EMPTY)
    return {"reset": True}


@router.post("/export/excel")
def export_excel(ws: Workspace = Depends(editor)):
    """Everyone's results as an Excel workbook."""
    analyses = analysed(ws)
    engine = ExcelExportEngine(ws.framework, analyses, ws.coaching, ws.cascade)
    return send_file(engine.generate_workbook, 'strategic_goal_alignment_analysis.xlsx')


@router.post("/export/pdf")
def export_pdf(ws: Workspace = Depends(editor)):
    """A summary of the results as a PDF report."""
    analyses = analysed(ws)
    engine = PDFExportEngine(ws.framework, analyses, ws.coaching, ws.cascade)
    return send_file(engine.generate_report, 'strategic_goal_alignment_report.pdf')
