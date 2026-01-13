"""
FastAPI application for Multi-Agent Workflow Automator.
Provides REST API for workflow management and report generation.
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional
import structlog
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from config import settings
from .routes import router
from workflows import WorkflowOrchestrator
from governance import AuditLogger
from tools import PDFGenerator


logger = structlog.get_logger(__name__)


# Global instances
orchestrator: Optional[WorkflowOrchestrator] = None
audit_logger: Optional[AuditLogger] = None
pdf_generator: Optional[PDFGenerator] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    global orchestrator, audit_logger, pdf_generator

    logger.info("Starting Multi-Agent Workflow Automator")

    # Initialize components
    orchestrator = WorkflowOrchestrator()
    audit_logger = AuditLogger()
    pdf_generator = PDFGenerator()

    # Create output directories
    output_dir = Path(settings.pdf_output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Store in app state
    app.state.orchestrator = orchestrator
    app.state.audit_logger = audit_logger
    app.state.pdf_generator = pdf_generator

    logger.info("Application started successfully")

    yield

    # Cleanup
    logger.info("Shutting down application")
    if orchestrator:
        await orchestrator.shutdown()


# Create FastAPI app
app = FastAPI(
    title="Multi-Agent Workflow Automator",
    description="B2B Market Research Automation System for German Companies",
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": True,
            "message": exc.detail,
            "status_code": exc.status_code,
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions."""
    logger.error("Unexpected error", error=str(exc), path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "error": True,
            "message": "Ein unerwarteter Fehler ist aufgetreten.",
            "status_code": 500,
        },
    )


# Include API routes
app.include_router(router, prefix=settings.api_prefix)


# Health check endpoints
@app.get("/health")
async def health_check():
    """Basic health check."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/api/health")
async def api_health_check():
    """Detailed health check for API."""
    checks = {
        "api": True,
        "orchestrator": orchestrator is not None,
        "pdf_generator": pdf_generator is not None,
    }

    # Check LLM connectivity
    llm_connected = False
    try:
        from agents.base import LLMClient
        client = LLMClient()
        # Quick check - just see if client initializes
        llm_connected = True
        await client.close()
    except Exception:
        pass
    checks["llm"] = llm_connected

    all_healthy = all(checks.values())

    return {
        "status": "healthy" if all_healthy else "degraded",
        "version": settings.app_version,
        "environment": settings.environment,
        "checks": checks,
        "timestamp": datetime.utcnow().isoformat(),
    }


# Static files for PDF downloads
output_path = Path(settings.pdf_output_dir)
if output_path.exists():
    app.mount(
        "/api/reports/files",
        StaticFiles(directory=str(output_path)),
        name="reports",
    )


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "description": "Multi-Agent Workflow Automator für deutsche B2B-Unternehmen",
        "documentation": "/api/docs",
        "health": "/health",
        "api_prefix": settings.api_prefix,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
    )
