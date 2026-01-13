"""
Workflow and agent data models for the Multi-Agent Workflow Automator.
Defines the state machine structures and data types used throughout the system.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field, field_validator
import uuid


class WorkflowStatus(str, Enum):
    """Status states for workflow execution."""
    PENDING = "pending"
    INITIALIZING = "initializing"
    RESEARCHING = "researching"
    ANALYZING = "analyzing"
    WRITING = "writing"
    EDITING = "editing"
    ITERATING = "iterating"
    QUALITY_CHECK = "quality_check"
    GENERATING_PDF = "generating_pdf"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentRole(str, Enum):
    """Roles for specialized agents in the workflow."""
    COORDINATOR = "coordinator"
    RESEARCHER = "researcher"
    ANALYST = "analyst"
    WRITER = "writer"
    EDITOR = "editor"


class Source(BaseModel):
    """A research source with metadata."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    url: str
    title: str
    snippet: str
    domain: str
    retrieved_at: datetime = Field(default_factory=datetime.utcnow)
    relevance_score: float = Field(ge=0.0, le=1.0, default=0.5)
    language: str = "de"
    content: Optional[str] = None
    verified: bool = False

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class ResearchData(BaseModel):
    """Data collected during research phase."""
    topic: str
    sources: List[Source] = Field(default_factory=list)
    key_findings: List[str] = Field(default_factory=list)
    competitors: List[Dict[str, Any]] = Field(default_factory=list)
    market_data: Dict[str, Any] = Field(default_factory=dict)
    statistics: List[Dict[str, Any]] = Field(default_factory=list)
    quotes: List[Dict[str, str]] = Field(default_factory=list)
    german_sources_count: int = 0
    total_sources_count: int = 0
    search_queries_used: List[str] = Field(default_factory=list)

    def add_source(self, source: Source):
        """Add a source and update counts."""
        self.sources.append(source)
        self.total_sources_count = len(self.sources)
        if source.language == "de":
            self.german_sources_count += 1


class AnalysisResult(BaseModel):
    """Results from the analysis phase."""
    market_overview: str = ""
    competitive_landscape: str = ""
    key_trends: List[str] = Field(default_factory=list)
    swot_analysis: Dict[str, List[str]] = Field(
        default_factory=lambda: {
            "strengths": [],
            "weaknesses": [],
            "opportunities": [],
            "threats": []
        }
    )
    market_segments: List[Dict[str, Any]] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    risk_factors: List[str] = Field(default_factory=list)
    data_visualizations: List[Dict[str, Any]] = Field(default_factory=list)
    confidence_scores: Dict[str, float] = Field(default_factory=dict)


class ReportSection(BaseModel):
    """A section of the final report."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    content: str
    order: int
    word_count: int = 0
    sources_cited: List[str] = Field(default_factory=list)
    subsections: List["ReportSection"] = Field(default_factory=list)
    language_checked: bool = False
    fact_checked: bool = False

    @field_validator("word_count", mode="before")
    @classmethod
    def calculate_word_count(cls, v, info):
        if v == 0 and "content" in info.data:
            return len(info.data["content"].split())
        return v


class ReportDocument(BaseModel):
    """Complete report document structure."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    subtitle: Optional[str] = None
    executive_summary: str = ""
    sections: List[ReportSection] = Field(default_factory=list)
    appendices: List[ReportSection] = Field(default_factory=list)
    references: List[Source] = Field(default_factory=list)
    glossary: Dict[str, str] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    version: int = 1
    language: str = "de"
    total_pages: int = 0
    total_words: int = 0

    def calculate_totals(self):
        """Calculate total word count and estimated pages."""
        self.total_words = len(self.executive_summary.split())
        for section in self.sections:
            self.total_words += section.word_count
            for subsection in section.subsections:
                self.total_words += subsection.word_count
        # Estimate pages (approx 400 words per page with formatting)
        self.total_pages = max(1, self.total_words // 400)


class QualityMetrics(BaseModel):
    """Quality metrics for workflow evaluation."""
    completeness_score: float = Field(ge=0.0, le=1.0, default=0.0)
    accuracy_score: float = Field(ge=0.0, le=1.0, default=0.0)
    coherence_score: float = Field(ge=0.0, le=1.0, default=0.0)
    language_quality_score: float = Field(ge=0.0, le=1.0, default=0.0)
    source_quality_score: float = Field(ge=0.0, le=1.0, default=0.0)
    grammar_errors: int = 0
    spelling_errors: int = 0
    fact_check_issues: List[str] = Field(default_factory=list)
    bias_warnings: List[str] = Field(default_factory=list)
    improvement_suggestions: List[str] = Field(default_factory=list)
    iteration_number: int = 0
    passed_quality_gate: bool = False

    def overall_score(self) -> float:
        """Calculate weighted overall quality score."""
        weights = {
            "completeness": 0.25,
            "accuracy": 0.30,
            "coherence": 0.20,
            "language": 0.15,
            "sources": 0.10
        }
        return (
            self.completeness_score * weights["completeness"] +
            self.accuracy_score * weights["accuracy"] +
            self.coherence_score * weights["coherence"] +
            self.language_quality_score * weights["language"] +
            self.source_quality_score * weights["sources"]
        )


class AgentTask(BaseModel):
    """A task assigned to an agent."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    agent_role: AgentRole
    task_type: str
    description: str
    input_data: Dict[str, Any] = Field(default_factory=dict)
    dependencies: List[str] = Field(default_factory=list)
    priority: int = Field(ge=1, le=10, default=5)
    timeout_seconds: int = 300
    retry_count: int = 0
    max_retries: int = 3
    created_at: datetime = Field(default_factory=datetime.utcnow)


class AgentResult(BaseModel):
    """Result from an agent's task execution."""
    task_id: str
    agent_role: AgentRole
    success: bool
    output_data: Dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None
    execution_time_seconds: float = 0.0
    tokens_used: int = 0
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None

    def mark_complete(self):
        """Mark task as complete with timestamp."""
        self.completed_at = datetime.utcnow()
        if self.started_at:
            self.execution_time_seconds = (
                self.completed_at - self.started_at
            ).total_seconds()


class WorkflowConfig(BaseModel):
    """Configuration for a workflow run."""
    topic: str
    language: str = "de"
    target_pages: int = Field(ge=10, le=50, default=18)
    max_iterations: int = Field(ge=1, le=10, default=4)
    min_iterations: int = Field(ge=1, le=5, default=2)
    parallel_execution: bool = True
    include_swot: bool = True
    include_competitor_analysis: bool = True
    include_market_trends: bool = True
    include_recommendations: bool = True
    custom_sections: List[str] = Field(default_factory=list)
    focus_companies: List[str] = Field(default_factory=list)
    geographic_focus: str = "Deutschland"
    industry_vertical: Optional[str] = None
    output_format: str = "pdf"  # pdf, docx, html
    quality_threshold: float = Field(ge=0.5, le=1.0, default=0.93)


class WorkflowState(BaseModel):
    """
    Complete state for a workflow execution.
    This is the main state object passed through the LangGraph state machine.
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    config: WorkflowConfig
    status: WorkflowStatus = WorkflowStatus.PENDING
    current_iteration: int = 0

    # Agent task tracking
    pending_tasks: List[AgentTask] = Field(default_factory=list)
    active_tasks: List[AgentTask] = Field(default_factory=list)
    completed_tasks: List[AgentResult] = Field(default_factory=list)

    # Phase outputs
    research_data: Optional[ResearchData] = None
    analysis_result: Optional[AnalysisResult] = None
    report_document: Optional[ReportDocument] = None
    quality_metrics: Optional[QualityMetrics] = None

    # Execution metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # Error tracking
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)

    # Output
    pdf_path: Optional[str] = None

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}

    def update_status(self, new_status: WorkflowStatus):
        """Update workflow status with timestamp."""
        self.status = new_status
        self.updated_at = datetime.utcnow()
        if new_status == WorkflowStatus.COMPLETED:
            self.completed_at = datetime.utcnow()

    def add_error(self, error: str):
        """Add an error message."""
        self.errors.append(f"[{datetime.utcnow().isoformat()}] {error}")

    def should_continue_iterating(self) -> bool:
        """Check if more iterations are needed."""
        if self.current_iteration < self.config.min_iterations:
            return True
        if self.current_iteration >= self.config.max_iterations:
            return False
        if self.quality_metrics and self.quality_metrics.passed_quality_gate:
            return False
        return True


class WorkflowResult(BaseModel):
    """Final result of a workflow execution."""
    workflow_id: str
    success: bool
    status: WorkflowStatus
    pdf_path: Optional[str] = None
    report_title: Optional[str] = None
    total_pages: int = 0
    total_words: int = 0
    quality_metrics: Optional[QualityMetrics] = None
    sources_count: int = 0
    iterations_completed: int = 0
    total_execution_time_seconds: float = 0.0
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
