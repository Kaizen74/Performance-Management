"""
API routes.

Routes that do slow work are plain functions rather than async ones. FastAPI
runs those on a worker thread, so a long analysis does not freeze the server.
"""

import os
import uuid
import tempfile
from typing import List, Optional
from fastapi import APIRouter, File, UploadFile, HTTPException, Body
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

from processors import DocumentProcessor, GoalsTableProcessor
from analyzers import (
    AlignmentAnalyzer,
    BuiltInAdviser,
    BuiltInStrategyReader,
    ClaudeClient,
    ClaudeError,
    GoalRecommendationEngine,
    StrategySynthesizer,
    available_models,
)
from scoring import BuiltInChecker, strategy_items
from scoring.benchmark import build_rating_sheet, compare, read_rating_sheet, tool_ratings
from exports import ExcelExportEngine, PDFExportEngine
from exports.templates import build_template, goals_to_complete


router = APIRouter()


def _remove_file(path: str) -> None:
    """Delete a temp export file once the response has been sent."""
    try:
        os.unlink(path)
    except OSError:
        pass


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


def problem(e: Exception) -> HTTPException:
    """Turn any failure into a response with a message people can act on."""
    if isinstance(e, HTTPException):
        return e
    if isinstance(e, ClaudeError):
        return HTTPException(status_code=502, detail=str(e))
    if isinstance(e, ValueError):
        return HTTPException(status_code=400, detail=str(e))
    return HTTPException(status_code=500, detail=str(e))


class APIKeyRequest(BaseModel):
    apiKey: str
    model: Optional[str] = None


class AnalyzeRequest(BaseModel):
    apiKey: str
    strategyDocumentIds: List[str]
    goalDocumentIds: List[str]


class DocumentResponse(BaseModel):
    documentId: str
    fileName: str
    documentType: str
    wordCount: int
    pageCount: int


# In-memory storage for demo (use database in production)
document_store = {}
framework_store = {}
analysis_store = {}
recommendation_store = {}
portfolio_recommendations_store = {}
cascade_store = {}


def clear_results() -> None:
    """Forget everything worked out from an earlier strategy or goals file."""
    analysis_store.clear()
    recommendation_store.clear()
    portfolio_recommendations_store.clear()
    cascade_store.clear()


COLUMN_LABELS = {
    'employee_name': 'Employee', 'employee_id': 'Employee ID', 'job_title': 'Job title', 'department': 'Department',
    'business_unit': 'Business unit', 'group': 'Group', 'company': 'Company', 'seniority': 'Seniority',
    'grade_group': 'Grade', 'payscale': 'Pay scale', 'all_goal_text_columns': 'Goals', 'goal_weight_columns': 'Weight',
    'goal_category_columns': 'Category',
}


def describe_columns(mapping: dict) -> dict:
    """Which of the file's columns were used, for people to check."""
    used = {label: mapping.get(field) for field, label in COLUMN_LABELS.items()}
    used['Line of sight'] = [c for columns in (mapping.get('cascade') or {}).values() for c in columns]
    return {label: ', '.join(map(str, c)) if isinstance(c, list) else str(c) for label, c in used.items() if c}


@router.post("/test-connection")
def test_connection(request: APIKeyRequest):
    """Check an API key, or confirm that the built-in checker may be used."""
    if request.apiKey.strip():
        return claude_for(request.apiKey, request.model).check_connection()
    if ALLOW_BUILT_IN:
        return {"connected": True, "reason": None, "message": "Using the built-in checker."}
    return {"connected": False, "reason": "key_required", "message": "This server needs an API key."}


@router.get("/models")
def models():
    """The Claude models people can choose, and whether the built-in checker is allowed."""
    return {"models": available_models(), "builtInAllowed": ALLOW_BUILT_IN}


@router.get("/templates/{kind}")
def template(kind: str, example: bool = False):
    """A blank workbook to fill in, or the same workbook filled in with a made-up company."""
    if kind not in ('strategy', 'goals'):
        raise HTTPException(status_code=404, detail="There is a strategy template and a goals template.")
    with tempfile.NamedTemporaryFile(suffix='.xlsx', prefix='sgaa_template_', delete=False) as tmp:
        path = tmp.name
    build_template(kind, filled=example).save(path)
    return FileResponse(
        path=path, filename=f"{kind}_{'example' if example else 'template'}.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        background=BackgroundTask(_remove_file, path)
    )


@router.post("/upload/goals-table")
async def upload_goals_table(
    file: UploadFile = File(...)
):
    """
    Upload a CSV or Excel file containing employee goals from HR systems.
    The file should contain columns for employee name, goals, and optionally
    job title, department, and seniority level.
    """
    # Validate file extension
    allowed_extensions = ['.csv', '.xlsx', '.xls']
    file_ext = os.path.splitext(file.filename or '')[1].lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file_ext}. Please upload CSV or Excel (.xlsx, .xls)"
        )

    try:
        # Save to temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name

        # Process goals table
        processor = GoalsTableProcessor()
        processed_data = processor.process(tmp_path)

        # Convert to goal documents
        goal_documents = processor.to_goal_documents(processed_data)

        # Clear previous goal documents before adding new ones
        # This prevents accumulation across multiple uploads
        old_goal_ids = [
            doc_id for doc_id, doc in document_store.items()
            if doc.get('documentType') == 'goals'
        ]
        for doc_id in old_goal_ids:
            del document_store[doc_id]

        clear_results()

        # Store all employee goal documents
        for doc in goal_documents:
            document_store[doc['documentId']] = doc

        # Clean up temp file (with retry for Windows file locking)
        try:
            os.unlink(tmp_path)
        except PermissionError:
            # On Windows, file may still be locked - schedule for cleanup later
            import gc
            gc.collect()  # Force garbage collection to release file handles
            try:
                os.unlink(tmp_path)
            except PermissionError:
                pass  # File will be cleaned up by OS temp cleanup

        return {
            "success": True,
            "fileName": file.filename,
            "employeeCount": processed_data['employeeCount'],
            "totalGoals": sum(emp.get('goalCount', 0) for emp in processed_data['employees']),
            "columnMapping": describe_columns(processed_data['columnMapping']),
            "employees": [
                {
                    "documentId": doc['documentId'],
                    "employeeName": doc['employeeMetadata'].get('employeeName'),
                    "jobTitle": doc['employeeMetadata'].get('jobTitle'),
                    "department": doc['employeeMetadata'].get('department'),
                    "seniorityLevel": doc['employeeMetadata'].get('seniorityLevel'),
                    "goalCount": doc['metadata'].get('goalCount', 0)
                }
                for doc in goal_documents
            ]
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload/{document_type}")
async def upload_document(
    document_type: str,
    file: UploadFile = File(...),
    add: bool = False
):
    """
    Upload and process a document. A strategy file replaces earlier ones
    unless `add` is set, which the screen does for the second file onwards.
    """
    if document_type not in ['strategy', 'goals']:
        raise HTTPException(status_code=400, detail="Invalid document type")

    # Validate file extension
    allowed_extensions = ['.pdf', '.docx', '.pptx', '.xlsx']
    file_ext = os.path.splitext(file.filename or '')[1].lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {file_ext}")

    try:
        # Clear previous documents of same type to prevent stale data
        if document_type == 'strategy' and not add:
            # Clear old strategy documents and framework
            old_strategy_ids = [
                doc_id for doc_id, doc in document_store.items()
                if doc.get('documentType') == 'strategy'
            ]
            for doc_id in old_strategy_ids:
                del document_store[doc_id]
            # Clear old framework since we're uploading new strategy
            framework_store.clear()

        # Save to temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name

        try:
            # Process document
            processor = DocumentProcessor()
            result = processor.extract(tmp_path, document_type=document_type)
        finally:
            # Clean up temp file even when extraction fails
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

        # Update filename
        result['fileName'] = file.filename

        # Store in memory
        document_store[result['documentId']] = result

        return {
            "documentId": result['documentId'],
            "fileName": result['fileName'],
            "documentType": result['documentType'],
            "wordCount": result['metadata']['wordCount'],
            "pageCount": result['metadata'].get('pageCount', 1),
            "sections": len(result['structuredSections']),
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents")
async def list_documents():
    """List all uploaded documents."""
    return {
        "documents": [
            {
                "documentId": doc['documentId'],
                "fileName": doc['fileName'],
                "documentType": doc['documentType'],
                "wordCount": doc['metadata']['wordCount'],
                "employeeName": doc.get('employeeMetadata', {}).get('employeeName'),
            }
            for doc in document_store.values()
        ]
    }


@router.get("/documents/{document_id}")
async def get_document(document_id: str):
    """Get document details."""
    if document_id not in document_store:
        raise HTTPException(status_code=404, detail="Document not found")
    return document_store[document_id]


@router.delete("/documents/{document_id}")
async def delete_document(document_id: str):
    """Delete a document."""
    if document_id not in document_store:
        raise HTTPException(status_code=404, detail="Document not found")
    del document_store[document_id]
    return {"deleted": True}


@router.post("/analyze/strategy")
def analyze_strategy(api_key: str = Body(...), model: Optional[str] = Body(None)):
    """Read the strategy documents into a framework."""
    strategy_docs = [d for d in document_store.values() if d['documentType'] == 'strategy']
    if not strategy_docs:
        raise HTTPException(status_code=400, detail="No strategy documents uploaded")

    try:
        # Clear old framework data to prevent stale results
        framework_store.clear()
        clear_results()
        synthesizer = StrategySynthesizer(claude_client=reader_for(api_key, BuiltInStrategyReader, model))
        framework = synthesizer.analyze(strategy_docs)
        framework_store[framework['metadata']['frameworkId']] = framework
        return framework
    except Exception as e:
        raise problem(e)


@router.post("/analyze/goals")
def analyze_goals(
    api_key: str = Body(...),
    framework_id: Optional[str] = Body(None),
    model: Optional[str] = Body(None)
):
    """Analyse every uploaded goal document against the framework."""
    goal_docs = [d for d in document_store.values() if d['documentType'] == 'goals']
    if not goal_docs:
        raise HTTPException(status_code=400, detail="No goal documents uploaded")
    framework = framework_store.get(framework_id) or next(iter(framework_store.values()), None)
    if not framework:
        raise HTTPException(status_code=400, detail="No strategic framework available")
    if not strategy_items(framework):
        raise HTTPException(
            status_code=400,
            detail="No KPIs or priorities were found in the strategy, so there is nothing to compare goals with. "
                   "Upload a document that lists them, or a scorecard table."
        )

    try:
        analyzer = AlignmentAnalyzer(framework, claude_client=reader_for(api_key, BuiltInChecker, model))
        analyses = analyzer.analyze_batch(goal_docs)
        # If every document failed for the same reason (a rejected key, say), report that
        errors = {a.get('error') for a in analyses}
        if len(errors) == 1 and None not in errors:
            raise HTTPException(status_code=502, detail=errors.pop())

        # A new run replaces the last one, so nobody is counted twice
        clear_results()
        for analysis in analyses:
            if 'error' not in analysis:
                analysis_store[analysis['documentId']] = analysis
        cascade_store['latest'] = analyzer.get_cascade(analyses)
        return {
            "analyses": analyses,
            "summary": analyzer.get_portfolio_summary(analyses),
            "gapAnalysis": analyzer.get_gap_analysis(analyses),
            "cascade": cascade_store['latest'],
        }
    except Exception as e:
        raise problem(e)


def current_framework() -> dict:
    if not framework_store:
        raise HTTPException(status_code=400, detail="No strategic framework available")
    return next(iter(framework_store.values()))


# IMPORTANT: Portfolio routes must come BEFORE the {document_id} route
# to prevent FastAPI from matching "portfolio" as a document_id
@router.post("/recommendations/portfolio")
def generate_portfolio_recommendations(api_key: str = Body(...), model: Optional[str] = Body(None)):
    """Summarise what the whole group's goals cover and miss."""
    if not analysis_store:
        raise HTTPException(status_code=400, detail="No goal analyses available. Run goal analysis first.")
    try:
        engine = GoalRecommendationEngine(claude_client=reader_for(api_key, BuiltInAdviser, model))
        recommendations = engine.generate_portfolio_recommendations(current_framework(), list(analysis_store.values()))
        portfolio_recommendations_store['latest'] = recommendations
        return recommendations
    except Exception as e:
        raise problem(e)


@router.get("/recommendations/portfolio")
async def get_portfolio_recommendations():
    """Get the latest portfolio recommendations."""
    if 'latest' not in portfolio_recommendations_store:
        raise HTTPException(status_code=404, detail="No portfolio recommendations generated yet")
    return portfolio_recommendations_store['latest']


@router.post("/recommendations/{document_id}")
def generate_recommendations(document_id: str, api_key: str = Body(...), model: Optional[str] = Body(None)):
    """Suggest how to improve one person's goals."""
    if document_id not in analysis_store:
        raise HTTPException(status_code=404, detail="Analysis not found for document")
    try:
        engine = GoalRecommendationEngine(claude_client=reader_for(api_key, BuiltInAdviser, model))
        recommendations = engine.generate_recommendations(current_framework(), analysis_store[document_id])
        recommendation_store[document_id] = recommendations
        return recommendations
    except Exception as e:
        raise problem(e)


@router.get("/cascade")
def get_cascade():
    """How goals connect to each other and up to the strategy."""
    if 'latest' not in cascade_store:
        raise HTTPException(status_code=404, detail="Run a goal analysis first.")
    return cascade_store['latest']


@router.get("/cascade/workbook")
def cascade_workbook():
    """The analysed goals in the template, with IDs and likely links filled in, ready to complete and upload."""
    if 'latest' not in cascade_store:
        raise HTTPException(status_code=400, detail="Run a goal analysis first. The file is made from those goals.")
    with tempfile.NamedTemporaryFile(suffix='.xlsx', prefix='sgaa_goals_', delete=False) as tmp:
        path = tmp.name
    goals_to_complete(list(analysis_store.values()), cascade_store['latest']).save(path)
    return FileResponse(
        path=path, filename="goals_to_complete.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        background=BackgroundTask(_remove_file, path)
    )


@router.get("/benchmark/sheet")
def benchmark_sheet():
    """A blank rating sheet for an HR partner, without names or the app's answers."""
    if not tool_ratings(list(analysis_store.values())):
        raise HTTPException(status_code=400, detail="Run a goal analysis first. The sheet is made from those goals.")
    with tempfile.NamedTemporaryFile(suffix='.xlsx', prefix='sgaa_rating_', delete=False) as tmp:
        path = tmp.name
    build_rating_sheet(strategy_items(current_framework()), list(analysis_store.values())).save(path)
    return FileResponse(
        path=path, filename="goal_rating_sheet.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        background=BackgroundTask(_remove_file, path)
    )


@router.post("/benchmark/compare")
def benchmark_compare(rater_a: UploadFile = File(...), rater_b: UploadFile = File(...)):
    """Compare two finished rating sheets with each other and with the app."""
    try:
        return compare(
            read_rating_sheet(rater_a.file), read_rating_sheet(rater_b.file),
            tool_ratings(list(analysis_store.values()))
        )
    except Exception as e:
        raise problem(e)


@router.get("/framework")
async def get_framework():
    """Get the current strategic framework."""
    if not framework_store:
        raise HTTPException(status_code=404, detail="No framework available")
    return list(framework_store.values())[0]


@router.get("/analyses")
async def list_analyses():
    """List all goal analyses."""
    return {"analyses": list(analysis_store.values())}


@router.get("/analyses/{document_id}")
async def get_analysis(document_id: str):
    """Get analysis for a specific document."""
    if document_id not in analysis_store:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return analysis_store[document_id]


@router.post("/reset")
async def reset_all():
    """Reset all stored data."""
    document_store.clear()
    framework_store.clear()
    clear_results()
    return {"reset": True}


class ExportRequest(BaseModel):
    """Request body for export endpoints."""
    framework: Optional[dict] = None
    analyses: Optional[List[dict]] = None
    recommendations: Optional[dict] = None
    cascade: Optional[dict] = None


@router.post("/export/excel")
def export_excel(request: Optional[ExportRequest] = None):
    """Export all analyses to Excel workbook."""
    # Use request body data if provided, otherwise fall back to stores
    if request and request.framework and request.analyses:
        framework = request.framework
        analyses = request.analyses
        recs = request.recommendations or {}
        cascade = request.cascade
    else:
        # Fall back to stored data
        if not framework_store:
            raise HTTPException(status_code=400, detail="No strategic framework available. Please provide data in request body or complete analysis first.")
        if not analysis_store:
            raise HTTPException(status_code=400, detail="No analyses available to export. Please provide data in request body or complete analysis first.")
        framework = list(framework_store.values())[0]
        analyses = list(analysis_store.values())
        recs = recommendation_store
        cascade = cascade_store.get('latest')

    try:
        # Create temp file for export
        with tempfile.NamedTemporaryFile(
            suffix='.xlsx',
            prefix='sgaa_export_',
            delete=False
        ) as tmp:
            output_path = tmp.name

        # Generate Excel workbook
        engine = ExcelExportEngine(framework, analyses, recs, cascade)
        engine.generate_workbook(output_path)

        return FileResponse(
            path=output_path,
            filename="strategic_goal_alignment_analysis.xlsx",
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            background=BackgroundTask(_remove_file, output_path)  # Delete after response is sent
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/export/pdf")
def export_pdf(request: Optional[ExportRequest] = None):
    """Export analysis summary to PDF report."""
    # Use request body data if provided, otherwise fall back to stores
    if request and request.framework and request.analyses:
        framework = request.framework
        analyses = request.analyses
        recs = request.recommendations or {}
        cascade = request.cascade
    else:
        # Fall back to stored data
        if not framework_store:
            raise HTTPException(status_code=400, detail="No strategic framework available. Please provide data in request body or complete analysis first.")
        if not analysis_store:
            raise HTTPException(status_code=400, detail="No analyses available to export. Please provide data in request body or complete analysis first.")
        framework = list(framework_store.values())[0]
        analyses = list(analysis_store.values())
        recs = recommendation_store
        cascade = cascade_store.get('latest')

    try:
        # Create temp file for export
        with tempfile.NamedTemporaryFile(
            suffix='.pdf',
            prefix='sgaa_report_',
            delete=False
        ) as tmp:
            output_path = tmp.name

        # Generate PDF report
        engine = PDFExportEngine(framework, analyses, recs, cascade)
        engine.generate_report(output_path)

        return FileResponse(
            path=output_path,
            filename="strategic_goal_alignment_report.pdf",
            media_type="application/pdf",
            background=BackgroundTask(_remove_file, output_path)  # Delete after response is sent
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/export/status")
async def export_status():
    """Get current export status and availability."""
    has_framework = len(framework_store) > 0
    has_analyses = len(analysis_store) > 0
    has_recommendations = len(recommendation_store) > 0

    return {
        "canExport": has_framework and has_analyses,
        "frameworkAvailable": has_framework,
        "analysesCount": len(analysis_store),
        "recommendationsCount": len(recommendation_store),
        "message": "Ready to export" if (has_framework and has_analyses) else "Complete analysis before exporting"
    }
