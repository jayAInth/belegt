"""
API request and response models.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class WorkflowRequest(BaseModel):
    """Request to start a new workflow."""
    topic: str = Field(
        ...,
        min_length=10,
        max_length=500,
        description="Research topic in German or English",
        json_schema_extra={"example": "Wettbewerbsanalyse für deutsche E-Ladestationen-Anbieter"}
    )
    language: str = Field(
        default="de",
        description="Output language (de or en)"
    )
    target_pages: int = Field(
        default=18,
        ge=10,
        le=50,
        description="Target number of pages for the report"
    )
    max_iterations: int = Field(
        default=4,
        ge=1,
        le=10,
        description="Maximum number of refinement iterations"
    )
    include_swot: bool = Field(
        default=True,
        description="Include SWOT analysis"
    )
    include_competitor_analysis: bool = Field(
        default=True,
        description="Include competitor analysis section"
    )
    include_market_trends: bool = Field(
        default=True,
        description="Include market trends analysis"
    )
    include_recommendations: bool = Field(
        default=True,
        description="Include strategic recommendations"
    )
    custom_sections: List[str] = Field(
        default_factory=list,
        description="Additional custom sections to include"
    )
    focus_companies: List[str] = Field(
        default_factory=list,
        description="Specific companies to focus on"
    )
    geographic_focus: str = Field(
        default="Deutschland",
        description="Geographic focus area"
    )
    industry_vertical: Optional[str] = Field(
        default=None,
        description="Specific industry vertical"
    )
    quality_threshold: float = Field(
        default=0.93,
        ge=0.5,
        le=1.0,
        description="Quality threshold for completion"
    )


class WorkflowStatusRequest(BaseModel):
    """Request to check workflow status."""
    workflow_id: str = Field(
        ...,
        description="UUID of the workflow"
    )


class WorkflowCancelRequest(BaseModel):
    """Request to cancel a workflow."""
    workflow_id: str = Field(
        ...,
        description="UUID of the workflow to cancel"
    )
    reason: Optional[str] = Field(
        default=None,
        description="Reason for cancellation"
    )


class ReportDownloadRequest(BaseModel):
    """Request to download a report."""
    workflow_id: str
    format: str = Field(
        default="pdf",
        description="Output format (pdf, docx, html)"
    )


class FeedbackRequest(BaseModel):
    """User feedback on a generated report."""
    workflow_id: str
    rating: int = Field(ge=1, le=5)
    feedback_text: Optional[str] = None
    accuracy_issues: List[str] = Field(default_factory=list)
    missing_topics: List[str] = Field(default_factory=list)


class WorkflowResponse(BaseModel):
    """Response after starting a workflow."""
    workflow_id: str
    status: str
    message: str
    estimated_time_minutes: int = 15


class WorkflowStatusResponse(BaseModel):
    """Response with workflow status details."""
    workflow_id: str
    status: str
    current_phase: str
    current_iteration: int
    max_iterations: int
    progress_percent: int
    current_agent: Optional[str] = None
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    started_at: Optional[str] = None
    estimated_completion: Optional[str] = None


class WorkflowResultResponse(BaseModel):
    """Response with completed workflow results."""
    workflow_id: str
    success: bool
    status: str
    pdf_url: Optional[str] = None
    report_title: Optional[str] = None
    total_pages: int = 0
    total_words: int = 0
    sources_count: int = 0
    iterations_completed: int = 0
    quality_score: float = 0.0
    execution_time_seconds: float = 0.0
    error_message: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    llm_connected: bool
    database_connected: bool
    redis_connected: bool
    languagetool_connected: bool
