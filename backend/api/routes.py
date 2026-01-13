"""
API routes for Multi-Agent Workflow Automator.
Provides endpoints for workflow management, status, and report retrieval.
"""

from datetime import datetime
from pathlib import Path
from typing import List, Optional
import structlog
from fastapi import APIRouter, HTTPException, Request, BackgroundTasks, Query
from fastapi.responses import FileResponse, StreamingResponse
import json

from config import settings
from models.workflow import WorkflowConfig, WorkflowStatus
from models.requests import (
    WorkflowRequest,
    WorkflowResponse,
    WorkflowStatusResponse,
    WorkflowResultResponse,
    WorkflowCancelRequest,
    FeedbackRequest,
    HealthResponse,
)


logger = structlog.get_logger(__name__)

router = APIRouter(tags=["workflows"])


def get_orchestrator(request: Request):
    """Get orchestrator from app state."""
    return request.app.state.orchestrator


def get_audit_logger(request: Request):
    """Get audit logger from app state."""
    return request.app.state.audit_logger


def get_pdf_generator(request: Request):
    """Get PDF generator from app state."""
    return request.app.state.pdf_generator


# ============================================================================
# Workflow Endpoints
# ============================================================================

@router.post("/workflows", response_model=WorkflowResponse)
async def create_workflow(
    workflow_request: WorkflowRequest,
    request: Request,
    background_tasks: BackgroundTasks,
):
    """
    Create and start a new workflow.

    Starts the multi-agent workflow for market research on the given topic.
    The workflow runs asynchronously and can be monitored via the status endpoint.
    """
    orchestrator = get_orchestrator(request)
    audit_logger = get_audit_logger(request)

    if not orchestrator:
        raise HTTPException(status_code=503, detail="Service nicht verfügbar")

    # Create workflow config
    config = WorkflowConfig(
        topic=workflow_request.topic,
        language=workflow_request.language,
        target_pages=workflow_request.target_pages,
        max_iterations=workflow_request.max_iterations,
        include_swot=workflow_request.include_swot,
        include_competitor_analysis=workflow_request.include_competitor_analysis,
        include_market_trends=workflow_request.include_market_trends,
        include_recommendations=workflow_request.include_recommendations,
        custom_sections=workflow_request.custom_sections,
        focus_companies=workflow_request.focus_companies,
        geographic_focus=workflow_request.geographic_focus,
        industry_vertical=workflow_request.industry_vertical,
        quality_threshold=workflow_request.quality_threshold,
    )

    try:
        # Start workflow
        workflow_id = await orchestrator.start_workflow(config)

        # Log audit event
        client_ip = request.client.host if request.client else None
        audit_logger.log_workflow_start(
            workflow_id=workflow_id,
            topic=config.topic,
            actor_ip=client_ip,
        )

        # Estimate time based on complexity
        estimated_minutes = 10 + (config.target_pages // 5) * 2

        logger.info(
            "Workflow created",
            workflow_id=workflow_id,
            topic=config.topic,
        )

        return WorkflowResponse(
            workflow_id=workflow_id,
            status="started",
            message="Workflow erfolgreich gestartet. Nutzen Sie die Status-API zur Überwachung.",
            estimated_time_minutes=estimated_minutes,
        )

    except Exception as e:
        logger.error("Failed to create workflow", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Workflow konnte nicht gestartet werden: {str(e)}",
        )


@router.get("/workflows/{workflow_id}", response_model=WorkflowStatusResponse)
async def get_workflow_status(
    workflow_id: str,
    request: Request,
):
    """
    Get the current status of a workflow.

    Returns detailed information about workflow progress, current phase,
    and any errors or warnings.
    """
    orchestrator = get_orchestrator(request)

    if not orchestrator:
        raise HTTPException(status_code=503, detail="Service nicht verfügbar")

    status = await orchestrator.get_workflow_status(workflow_id)

    if not status:
        raise HTTPException(
            status_code=404,
            detail=f"Workflow {workflow_id} nicht gefunden",
        )

    return WorkflowStatusResponse(**status)


@router.get("/workflows/{workflow_id}/result", response_model=WorkflowResultResponse)
async def get_workflow_result(
    workflow_id: str,
    request: Request,
):
    """
    Get the result of a completed workflow.

    Returns the final report metadata, quality scores, and PDF download URL.
    Only available for completed workflows.
    """
    orchestrator = get_orchestrator(request)

    if not orchestrator:
        raise HTTPException(status_code=503, detail="Service nicht verfügbar")

    result = await orchestrator.get_workflow_result(workflow_id)

    if not result:
        # Check if workflow exists
        status = await orchestrator.get_workflow_status(workflow_id)
        if not status:
            raise HTTPException(
                status_code=404,
                detail=f"Workflow {workflow_id} nicht gefunden",
            )
        raise HTTPException(
            status_code=400,
            detail=f"Workflow noch nicht abgeschlossen. Status: {status.get('status')}",
        )

    # Build response
    pdf_url = None
    if result.pdf_path:
        pdf_url = f"/api/v1/workflows/{workflow_id}/download"

    return WorkflowResultResponse(
        workflow_id=workflow_id,
        success=result.success,
        status=result.status.value,
        pdf_url=pdf_url,
        report_title=result.report_title,
        total_pages=result.total_pages,
        total_words=result.total_words,
        sources_count=result.sources_count,
        iterations_completed=result.iterations_completed,
        quality_score=result.quality_metrics.overall_score() if result.quality_metrics else 0.0,
        execution_time_seconds=result.total_execution_time_seconds,
        error_message=result.error_message,
    )


@router.get("/workflows/{workflow_id}/download")
async def download_report(
    workflow_id: str,
    request: Request,
    format: str = Query(default="pdf", description="Output format (pdf, html)"),
):
    """
    Download the generated report.

    Returns the PDF file for completed workflows.
    """
    orchestrator = get_orchestrator(request)
    audit_logger = get_audit_logger(request)
    pdf_generator = get_pdf_generator(request)

    if not orchestrator:
        raise HTTPException(status_code=503, detail="Service nicht verfügbar")

    # Get workflow state
    state = await orchestrator.get_workflow_state(workflow_id)

    if not state:
        raise HTTPException(
            status_code=404,
            detail=f"Workflow {workflow_id} nicht gefunden",
        )

    if state.get("status") != WorkflowStatus.COMPLETED.value:
        raise HTTPException(
            status_code=400,
            detail="Bericht noch nicht fertig. Workflow nicht abgeschlossen.",
        )

    # Generate PDF if not already done
    pdf_path = state.get("pdf_path")

    if not pdf_path or not Path(pdf_path).exists():
        # Generate PDF from state
        pdf_path = pdf_generator.generate_from_state(state)
        if not pdf_path:
            raise HTTPException(
                status_code=500,
                detail="PDF konnte nicht generiert werden",
            )

    # Log download
    client_ip = request.client.host if request.client else None
    audit_logger.log_pdf_download(
        workflow_id=workflow_id,
        pdf_path=pdf_path,
        actor_ip=client_ip,
    )

    # Return file
    return FileResponse(
        path=pdf_path,
        filename=f"marktforschungsbericht_{workflow_id}.pdf",
        media_type="application/pdf",
    )


@router.post("/workflows/{workflow_id}/cancel")
async def cancel_workflow(
    workflow_id: str,
    cancel_request: WorkflowCancelRequest,
    request: Request,
):
    """
    Cancel a running workflow.

    Stops the workflow execution and marks it as cancelled.
    """
    orchestrator = get_orchestrator(request)

    if not orchestrator:
        raise HTTPException(status_code=503, detail="Service nicht verfügbar")

    cancelled = await orchestrator.cancel_workflow(
        workflow_id,
        reason=cancel_request.reason,
    )

    if not cancelled:
        raise HTTPException(
            status_code=404,
            detail=f"Workflow {workflow_id} nicht gefunden",
        )

    return {
        "workflow_id": workflow_id,
        "status": "cancelled",
        "message": "Workflow erfolgreich abgebrochen",
    }


@router.get("/workflows")
async def list_workflows(
    request: Request,
    status: Optional[str] = Query(default=None, description="Filter by status"),
    limit: int = Query(default=20, ge=1, le=100),
):
    """
    List all active workflows.

    Returns a list of workflows with their current status.
    """
    orchestrator = get_orchestrator(request)

    if not orchestrator:
        raise HTTPException(status_code=503, detail="Service nicht verfügbar")

    workflows = await orchestrator.list_active_workflows()

    # Filter by status if provided
    if status:
        workflows = [w for w in workflows if w.get("status") == status]

    # Apply limit
    workflows = workflows[:limit]

    return {
        "workflows": workflows,
        "total": len(workflows),
    }


# ============================================================================
# Feedback Endpoints
# ============================================================================

@router.post("/workflows/{workflow_id}/feedback")
async def submit_feedback(
    workflow_id: str,
    feedback: FeedbackRequest,
    request: Request,
):
    """
    Submit feedback for a generated report.

    Used for continuous improvement of the system.
    """
    audit_logger = get_audit_logger(request)

    # Log feedback
    audit_logger.log(
        action="feedback",
        entity_type="workflow",
        entity_id=workflow_id,
        workflow_id=workflow_id,
        metadata={
            "rating": feedback.rating,
            "accuracy_issues": feedback.accuracy_issues,
            "missing_topics": feedback.missing_topics,
        },
        description=feedback.feedback_text,
    )

    return {
        "message": "Feedback erfolgreich übermittelt. Vielen Dank!",
        "workflow_id": workflow_id,
    }


# ============================================================================
# Audit Endpoints
# ============================================================================

@router.get("/audit/{workflow_id}")
async def get_audit_trail(
    workflow_id: str,
    request: Request,
):
    """
    Get the audit trail for a workflow.

    Returns all logged events for GDPR compliance.
    """
    audit_logger = get_audit_logger(request)

    events = audit_logger.get_workflow_audit_trail(workflow_id)

    return {
        "workflow_id": workflow_id,
        "events": events,
        "total": len(events),
    }


# ============================================================================
# Streaming Status Endpoint
# ============================================================================

@router.get("/workflows/{workflow_id}/stream")
async def stream_workflow_status(
    workflow_id: str,
    request: Request,
):
    """
    Stream workflow status updates via Server-Sent Events.

    Provides real-time updates on workflow progress.
    """
    orchestrator = get_orchestrator(request)

    if not orchestrator:
        raise HTTPException(status_code=503, detail="Service nicht verfügbar")

    async def event_generator():
        last_status = None
        while True:
            status = await orchestrator.get_workflow_status(workflow_id)

            if not status:
                yield f"data: {json.dumps({'error': 'Workflow nicht gefunden'})}\n\n"
                break

            # Only send if status changed
            current_status = json.dumps(status, default=str)
            if current_status != last_status:
                yield f"data: {current_status}\n\n"
                last_status = current_status

            # Check if workflow is complete
            if status.get("status") in [
                WorkflowStatus.COMPLETED.value,
                WorkflowStatus.FAILED.value,
                WorkflowStatus.CANCELLED.value,
            ]:
                break

            await asyncio.sleep(2)  # Poll every 2 seconds

    import asyncio
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


# ============================================================================
# Utility Endpoints
# ============================================================================

@router.get("/topics/suggestions")
async def get_topic_suggestions(
    industry: Optional[str] = Query(default=None, description="Industry vertical"),
):
    """
    Get topic suggestions for market research.

    Provides example topics based on industry.
    """
    suggestions = {
        "default": [
            "Wettbewerbsanalyse für deutsche E-Ladestationen-Anbieter",
            "Marktanalyse: B2B SaaS Lösungen in der DACH-Region",
            "Digitalisierung im deutschen Mittelstand 2024",
            "Nachhaltige Lieferketten in der Automobilindustrie",
            "Künstliche Intelligenz im Finanzsektor Deutschland",
        ],
        "automotive": [
            "Elektromobilität im deutschen Flottenmarkt",
            "Autonomes Fahren: Marktchancen für Zulieferer",
            "Nachhaltige Materialien in der Fahrzeugproduktion",
        ],
        "energy": [
            "Erneuerbare Energien im B2B-Segment",
            "Energieeffizienz-Lösungen für Industrieunternehmen",
            "Smart Grid Technologien im deutschen Markt",
        ],
        "finance": [
            "Open Banking in Deutschland",
            "RegTech-Lösungen für Finanzdienstleister",
            "Nachhaltige Investments im B2B-Bereich",
        ],
        "technology": [
            "Cloud Computing im deutschen Mittelstand",
            "Cybersecurity für Industrieunternehmen",
            "IoT-Plattformen für die Fertigungsindustrie",
        ],
    }

    if industry and industry.lower() in suggestions:
        return {"suggestions": suggestions[industry.lower()]}

    return {"suggestions": suggestions["default"]}


@router.get("/languages")
async def get_supported_languages():
    """Get list of supported languages."""
    return {
        "languages": [
            {"code": "de", "name": "Deutsch", "default": True},
            {"code": "en", "name": "English", "default": False},
        ]
    }
