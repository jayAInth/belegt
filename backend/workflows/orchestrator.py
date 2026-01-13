"""
Workflow Orchestrator - High-level API for managing workflow execution.
Provides methods to start, monitor, and control workflows.
"""

import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid
import structlog

from models.workflow import (
    WorkflowState,
    WorkflowStatus,
    WorkflowConfig,
    WorkflowResult,
    QualityMetrics,
)
from .state_machine import WorkflowGraph, GraphState
from config import settings


logger = structlog.get_logger(__name__)


class WorkflowOrchestrator:
    """
    High-level orchestrator for managing workflow execution.
    Provides a clean API for starting, monitoring, and controlling workflows.
    """

    def __init__(self):
        self.active_workflows: Dict[str, Dict[str, Any]] = {}
        self.workflow_graph = WorkflowGraph()
        self.compiled_graph = self.workflow_graph.compile()

    async def start_workflow(
        self,
        config: WorkflowConfig,
        workflow_id: Optional[str] = None,
    ) -> str:
        """
        Start a new workflow with the given configuration.

        Args:
            config: Workflow configuration
            workflow_id: Optional workflow ID (generated if not provided)

        Returns:
            Workflow ID
        """
        if workflow_id is None:
            workflow_id = str(uuid.uuid4())

        logger.info(
            "Starting workflow",
            workflow_id=workflow_id,
            topic=config.topic,
        )

        # Create initial state
        initial_state: GraphState = {
            "workflow_id": workflow_id,
            "config": config.model_dump(),
            "status": WorkflowStatus.PENDING.value,
            "current_iteration": 0,
            "workflow_plan": None,
            "research_data": None,
            "analysis_result": None,
            "report_document": None,
            "quality_metrics": None,
            "completed_tasks": [],
            "errors": [],
            "warnings": [],
            "pdf_path": None,
            "started_at": None,
            "updated_at": datetime.utcnow().isoformat(),
        }

        # Store workflow tracking info
        self.active_workflows[workflow_id] = {
            "state": initial_state,
            "task": None,
            "started_at": datetime.utcnow(),
        }

        # Start workflow execution in background
        task = asyncio.create_task(
            self._execute_workflow(workflow_id, initial_state)
        )
        self.active_workflows[workflow_id]["task"] = task

        return workflow_id

    async def _execute_workflow(
        self,
        workflow_id: str,
        initial_state: GraphState,
    ) -> Dict[str, Any]:
        """Execute the workflow graph."""
        try:
            # Configure thread for checkpointing
            thread_config = {"configurable": {"thread_id": workflow_id}}

            # Run the graph
            final_state = None
            async for state in self.compiled_graph.astream(
                initial_state,
                thread_config,
            ):
                # Update tracking state
                if workflow_id in self.active_workflows:
                    for node_name, node_state in state.items():
                        if isinstance(node_state, dict):
                            self.active_workflows[workflow_id]["state"].update(node_state)
                            final_state = self.active_workflows[workflow_id]["state"]

                logger.debug("Workflow state update", workflow_id=workflow_id, state=state)

            return final_state or initial_state

        except Exception as e:
            logger.error(
                "Workflow execution failed",
                workflow_id=workflow_id,
                error=str(e),
            )
            if workflow_id in self.active_workflows:
                self.active_workflows[workflow_id]["state"]["status"] = WorkflowStatus.FAILED.value
                self.active_workflows[workflow_id]["state"]["errors"].append(str(e))

            raise

    async def get_workflow_status(
        self,
        workflow_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Get the current status of a workflow.

        Args:
            workflow_id: Workflow ID

        Returns:
            Workflow status dict or None if not found
        """
        if workflow_id not in self.active_workflows:
            return None

        workflow_info = self.active_workflows[workflow_id]
        state = workflow_info["state"]

        # Calculate progress
        status = state.get("status", WorkflowStatus.PENDING.value)
        progress = self._calculate_progress(status, state)

        return {
            "workflow_id": workflow_id,
            "status": status,
            "current_phase": self._get_phase_name(status),
            "current_iteration": state.get("current_iteration", 0),
            "max_iterations": state.get("config", {}).get("max_iterations", 4),
            "progress_percent": progress,
            "errors": state.get("errors", []),
            "warnings": state.get("warnings", []),
            "started_at": state.get("started_at"),
            "updated_at": state.get("updated_at"),
            "quality_score": self._get_quality_score(state),
        }

    def _calculate_progress(self, status: str, state: Dict[str, Any]) -> int:
        """Calculate workflow progress percentage."""
        phase_progress = {
            WorkflowStatus.PENDING.value: 0,
            WorkflowStatus.INITIALIZING.value: 5,
            WorkflowStatus.RESEARCHING.value: 20,
            WorkflowStatus.ANALYZING.value: 40,
            WorkflowStatus.WRITING.value: 60,
            WorkflowStatus.EDITING.value: 75,
            WorkflowStatus.QUALITY_CHECK.value: 85,
            WorkflowStatus.ITERATING.value: 70,
            WorkflowStatus.GENERATING_PDF.value: 95,
            WorkflowStatus.COMPLETED.value: 100,
            WorkflowStatus.FAILED.value: 0,
            WorkflowStatus.CANCELLED.value: 0,
        }

        base_progress = phase_progress.get(status, 0)

        # Adjust for iterations
        current_iteration = state.get("current_iteration", 0)
        max_iterations = state.get("config", {}).get("max_iterations", 4)

        if status == WorkflowStatus.ITERATING.value:
            iteration_progress = (current_iteration / max_iterations) * 15
            return min(90, int(base_progress + iteration_progress))

        return base_progress

    def _get_phase_name(self, status: str) -> str:
        """Get human-readable phase name."""
        phase_names = {
            WorkflowStatus.PENDING.value: "Warten",
            WorkflowStatus.INITIALIZING.value: "Initialisierung",
            WorkflowStatus.RESEARCHING.value: "Recherche",
            WorkflowStatus.ANALYZING.value: "Analyse",
            WorkflowStatus.WRITING.value: "Schreiben",
            WorkflowStatus.EDITING.value: "Lektorat",
            WorkflowStatus.QUALITY_CHECK.value: "Qualitätsprüfung",
            WorkflowStatus.ITERATING.value: "Überarbeitung",
            WorkflowStatus.GENERATING_PDF.value: "PDF-Erstellung",
            WorkflowStatus.COMPLETED.value: "Abgeschlossen",
            WorkflowStatus.FAILED.value: "Fehlgeschlagen",
            WorkflowStatus.CANCELLED.value: "Abgebrochen",
        }
        return phase_names.get(status, status)

    def _get_quality_score(self, state: Dict[str, Any]) -> float:
        """Get current quality score from state."""
        quality = state.get("quality_metrics", {})
        if not quality:
            return 0.0

        return (
            quality.get("completeness_score", 0) * 0.25 +
            quality.get("accuracy_score", 0) * 0.30 +
            quality.get("coherence_score", 0) * 0.20 +
            quality.get("language_quality_score", 0) * 0.15 +
            quality.get("source_quality_score", 0) * 0.10
        )

    async def get_workflow_result(
        self,
        workflow_id: str,
    ) -> Optional[WorkflowResult]:
        """
        Get the final result of a completed workflow.

        Args:
            workflow_id: Workflow ID

        Returns:
            WorkflowResult or None if not found/completed
        """
        if workflow_id not in self.active_workflows:
            return None

        state = self.active_workflows[workflow_id]["state"]
        status = state.get("status")

        if status not in [WorkflowStatus.COMPLETED.value, WorkflowStatus.FAILED.value]:
            return None

        # Build result
        quality_metrics = None
        if state.get("quality_metrics"):
            quality_metrics = QualityMetrics(**state["quality_metrics"])

        report = state.get("report_document", {})

        started_at = state.get("started_at")
        if started_at:
            started_at = datetime.fromisoformat(started_at)
            execution_time = (datetime.utcnow() - started_at).total_seconds()
        else:
            execution_time = 0.0

        return WorkflowResult(
            workflow_id=workflow_id,
            success=status == WorkflowStatus.COMPLETED.value,
            status=WorkflowStatus(status),
            pdf_path=state.get("pdf_path"),
            report_title=report.get("title"),
            total_pages=report.get("total_pages", 0),
            total_words=report.get("total_words", 0),
            quality_metrics=quality_metrics,
            sources_count=len(state.get("research_data", {}).get("sources", [])),
            iterations_completed=state.get("current_iteration", 0),
            total_execution_time_seconds=execution_time,
            error_message=state["errors"][-1] if state.get("errors") else None,
        )

    async def cancel_workflow(
        self,
        workflow_id: str,
        reason: Optional[str] = None,
    ) -> bool:
        """
        Cancel a running workflow.

        Args:
            workflow_id: Workflow ID
            reason: Optional cancellation reason

        Returns:
            True if cancelled, False if not found
        """
        if workflow_id not in self.active_workflows:
            return False

        workflow_info = self.active_workflows[workflow_id]

        # Cancel the task
        task = workflow_info.get("task")
        if task and not task.done():
            task.cancel()

        # Update state
        workflow_info["state"]["status"] = WorkflowStatus.CANCELLED.value
        if reason:
            workflow_info["state"]["warnings"].append(f"Cancelled: {reason}")

        logger.info(
            "Workflow cancelled",
            workflow_id=workflow_id,
            reason=reason,
        )

        return True

    async def get_workflow_state(
        self,
        workflow_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Get the full internal state of a workflow."""
        if workflow_id not in self.active_workflows:
            return None

        return self.active_workflows[workflow_id]["state"]

    async def list_active_workflows(self) -> List[Dict[str, Any]]:
        """List all active workflows."""
        workflows = []
        for workflow_id, info in self.active_workflows.items():
            state = info["state"]
            workflows.append({
                "workflow_id": workflow_id,
                "status": state.get("status"),
                "topic": state.get("config", {}).get("topic"),
                "started_at": info.get("started_at"),
                "progress": self._calculate_progress(
                    state.get("status", ""),
                    state,
                ),
            })
        return workflows

    async def cleanup_completed(self, max_age_hours: int = 24) -> int:
        """
        Clean up completed workflows older than max_age_hours.

        Args:
            max_age_hours: Maximum age in hours

        Returns:
            Number of workflows cleaned up
        """
        cutoff = datetime.utcnow()
        to_remove = []

        for workflow_id, info in self.active_workflows.items():
            state = info["state"]
            status = state.get("status")

            # Only clean up completed/failed/cancelled workflows
            if status not in [
                WorkflowStatus.COMPLETED.value,
                WorkflowStatus.FAILED.value,
                WorkflowStatus.CANCELLED.value,
            ]:
                continue

            started_at = info.get("started_at")
            if started_at:
                age_hours = (cutoff - started_at).total_seconds() / 3600
                if age_hours > max_age_hours:
                    to_remove.append(workflow_id)

        for workflow_id in to_remove:
            del self.active_workflows[workflow_id]

        logger.info(f"Cleaned up {len(to_remove)} old workflows")
        return len(to_remove)

    async def shutdown(self):
        """Gracefully shutdown the orchestrator."""
        logger.info("Shutting down orchestrator")

        # Cancel all running workflows
        for workflow_id, info in self.active_workflows.items():
            task = info.get("task")
            if task and not task.done():
                task.cancel()

        # Close agent resources
        await self.workflow_graph.coordinator.close()
        await self.workflow_graph.researcher.close()
        await self.workflow_graph.analyst.close()
        await self.workflow_graph.writer.close()
        await self.workflow_graph.editor.close()
