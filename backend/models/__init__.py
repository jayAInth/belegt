"""
Data models for Multi-Agent Workflow Automator.
"""

from .workflow import (
    WorkflowState,
    WorkflowStatus,
    WorkflowConfig,
    WorkflowResult,
    AgentTask,
    AgentResult,
    ResearchData,
    AnalysisResult,
    ReportSection,
    ReportDocument,
    QualityMetrics,
    Source,
)
from .requests import (
    WorkflowRequest,
    WorkflowStatusRequest,
)
from .database import (
    Base,
    WorkflowRecord,
    ReportRecord,
    AuditLog,
)

__all__ = [
    "WorkflowState",
    "WorkflowStatus",
    "WorkflowConfig",
    "WorkflowResult",
    "AgentTask",
    "AgentResult",
    "ResearchData",
    "AnalysisResult",
    "ReportSection",
    "ReportDocument",
    "QualityMetrics",
    "Source",
    "WorkflowRequest",
    "WorkflowStatusRequest",
    "Base",
    "WorkflowRecord",
    "ReportRecord",
    "AuditLog",
]
