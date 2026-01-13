"""
SQLAlchemy database models for persistence and audit logging.
GDPR compliant with data retention and audit capabilities.
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    DateTime,
    Text,
    JSON,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import relationship, DeclarativeBase
from sqlalchemy.dialects.postgresql import UUID
import uuid


class Base(DeclarativeBase):
    """Base class for all database models."""
    pass


class WorkflowRecord(Base):
    """
    Persistent record of workflow executions.
    Supports GDPR data retention policies.
    """
    __tablename__ = "workflows"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    topic = Column(String(500), nullable=False, index=True)
    language = Column(String(10), default="de")
    status = Column(String(50), nullable=False, index=True)

    # Configuration
    config = Column(JSON, nullable=False)
    target_pages = Column(Integer, default=18)
    max_iterations = Column(Integer, default=4)
    quality_threshold = Column(Float, default=0.93)

    # Results
    total_pages = Column(Integer, default=0)
    total_words = Column(Integer, default=0)
    sources_count = Column(Integer, default=0)
    iterations_completed = Column(Integer, default=0)
    quality_score = Column(Float, default=0.0)

    # State data (JSON blobs)
    research_data = Column(JSON, nullable=True)
    analysis_result = Column(JSON, nullable=True)
    report_content = Column(JSON, nullable=True)
    quality_metrics = Column(JSON, nullable=True)

    # Output
    pdf_path = Column(String(500), nullable=True)
    pdf_size_bytes = Column(Integer, nullable=True)

    # Execution metadata
    execution_time_seconds = Column(Float, default=0.0)
    tokens_used = Column(Integer, default=0)
    errors = Column(JSON, default=list)
    warnings = Column(JSON, default=list)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # GDPR compliance
    data_retention_until = Column(DateTime, nullable=True)
    anonymized = Column(Boolean, default=False)
    deletion_requested = Column(Boolean, default=False)
    deletion_requested_at = Column(DateTime, nullable=True)

    # Relationships
    reports = relationship("ReportRecord", back_populates="workflow", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="workflow", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_workflows_status_created", "status", "created_at"),
        Index("ix_workflows_retention", "data_retention_until"),
    )


class ReportRecord(Base):
    """
    Record of generated reports.
    Stores report metadata and version history.
    """
    __tablename__ = "reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id"), nullable=False, index=True)

    # Report metadata
    title = Column(String(500), nullable=False)
    subtitle = Column(String(500), nullable=True)
    version = Column(Integer, default=1)
    iteration = Column(Integer, nullable=False)

    # Content
    executive_summary = Column(Text, nullable=True)
    sections = Column(JSON, nullable=False)
    references = Column(JSON, default=list)
    glossary = Column(JSON, default=dict)

    # Metrics
    total_pages = Column(Integer, default=0)
    total_words = Column(Integer, default=0)
    language_errors = Column(Integer, default=0)
    fact_check_issues = Column(Integer, default=0)

    # Quality scores
    completeness_score = Column(Float, default=0.0)
    accuracy_score = Column(Float, default=0.0)
    coherence_score = Column(Float, default=0.0)
    language_quality_score = Column(Float, default=0.0)

    # Output
    pdf_path = Column(String(500), nullable=True)
    html_path = Column(String(500), nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    workflow = relationship("WorkflowRecord", back_populates="reports")

    __table_args__ = (
        Index("ix_reports_workflow_version", "workflow_id", "version"),
    )


class AuditLog(Base):
    """
    GDPR compliant audit logging.
    Tracks all data access and modifications.
    """
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id"), nullable=True, index=True)

    # Action details
    action = Column(String(100), nullable=False, index=True)
    entity_type = Column(String(100), nullable=False)
    entity_id = Column(String(100), nullable=True)

    # Actor information (anonymized if required)
    actor_type = Column(String(50), nullable=False)  # user, system, agent
    actor_id = Column(String(100), nullable=True)
    actor_ip = Column(String(50), nullable=True)  # Anonymized for GDPR

    # Details
    description = Column(Text, nullable=True)
    old_value = Column(JSON, nullable=True)
    new_value = Column(JSON, nullable=True)
    extra_data = Column(JSON, default=dict)

    # Status
    success = Column(Boolean, default=True)
    error_message = Column(Text, nullable=True)

    # Timestamp
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    workflow = relationship("WorkflowRecord", back_populates="audit_logs")

    __table_args__ = (
        Index("ix_audit_logs_action_created", "action", "created_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
    )


class AgentExecutionLog(Base):
    """
    Log of individual agent executions for debugging and optimization.
    """
    __tablename__ = "agent_execution_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id"), nullable=False, index=True)

    # Agent details
    agent_role = Column(String(50), nullable=False, index=True)
    task_type = Column(String(100), nullable=False)
    task_id = Column(String(100), nullable=True)
    iteration = Column(Integer, default=1)

    # Execution details
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)
    tokens_input = Column(Integer, default=0)
    tokens_output = Column(Integer, default=0)

    # Performance
    execution_time_seconds = Column(Float, default=0.0)
    retry_count = Column(Integer, default=0)

    # Status
    success = Column(Boolean, default=True)
    error_message = Column(Text, nullable=True)

    # Timestamps
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("ix_agent_logs_workflow_agent", "workflow_id", "agent_role"),
    )


class SearchCacheEntry(Base):
    """
    Cache for search results to reduce API calls.
    """
    __tablename__ = "search_cache"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_hash = Column(String(64), nullable=False, unique=True, index=True)
    query_text = Column(String(500), nullable=False)

    # Results
    results = Column(JSON, nullable=False)
    result_count = Column(Integer, default=0)

    # Metadata
    search_provider = Column(String(50), nullable=False)
    language = Column(String(10), default="de")

    # Cache management
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
    hit_count = Column(Integer, default=0)

    __table_args__ = (
        Index("ix_search_cache_expires", "expires_at"),
    )
