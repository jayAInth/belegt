"""
LangGraph-based state machine for workflow orchestration.
Defines the workflow graph with nodes, edges, and conditional routing.
"""

import asyncio
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, TypedDict, Annotated
from operator import add
import structlog

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from models.workflow import (
    WorkflowState,
    WorkflowStatus,
    WorkflowConfig,
    AgentTask,
    AgentResult,
    ResearchData,
    AnalysisResult,
    ReportDocument,
    QualityMetrics,
    AgentRole,
)
from agents import (
    CoordinatorAgent,
    ResearcherAgent,
    AnalystAgent,
    WriterAgent,
    EditorAgent,
)
from config import settings


logger = structlog.get_logger(__name__)


class GraphState(TypedDict):
    """
    State structure for the LangGraph workflow.
    This is passed between nodes during execution.
    """
    workflow_id: str
    config: Dict[str, Any]
    status: str
    current_iteration: int

    # Phase data
    workflow_plan: Optional[Dict[str, Any]]
    research_data: Optional[Dict[str, Any]]
    analysis_result: Optional[Dict[str, Any]]
    report_document: Optional[Dict[str, Any]]
    quality_metrics: Optional[Dict[str, Any]]

    # Task tracking
    completed_tasks: Annotated[List[Dict[str, Any]], add]
    errors: Annotated[List[str], add]
    warnings: Annotated[List[str], add]

    # Output
    pdf_path: Optional[str]

    # Metadata
    started_at: Optional[str]
    updated_at: str


class WorkflowGraph:
    """
    Main workflow graph using LangGraph.
    Orchestrates the multi-agent workflow through defined phases.
    """

    def __init__(self):
        self.coordinator = CoordinatorAgent()
        self.researcher = ResearcherAgent()
        self.analyst = AnalystAgent()
        self.writer = WriterAgent()
        self.editor = EditorAgent()

        self.graph = self._build_graph()
        self.memory = MemorySaver()

    def _build_graph(self) -> StateGraph:
        """Build the workflow state graph."""
        # Create the graph with our state schema
        workflow = StateGraph(GraphState)

        # Add nodes for each phase
        workflow.add_node("initialize", self._initialize_node)
        workflow.add_node("plan", self._plan_node)
        workflow.add_node("research", self._research_node)
        workflow.add_node("analyze", self._analyze_node)
        workflow.add_node("write", self._write_node)
        workflow.add_node("edit", self._edit_node)
        workflow.add_node("quality_check", self._quality_check_node)
        workflow.add_node("generate_pdf", self._generate_pdf_node)
        workflow.add_node("finalize", self._finalize_node)

        # Set entry point
        workflow.set_entry_point("initialize")

        # Add edges
        workflow.add_edge("initialize", "plan")
        workflow.add_edge("plan", "research")
        workflow.add_edge("research", "analyze")
        workflow.add_edge("analyze", "write")
        workflow.add_edge("write", "edit")
        workflow.add_edge("edit", "quality_check")

        # Conditional edge after quality check
        workflow.add_conditional_edges(
            "quality_check",
            self._should_iterate,
            {
                "iterate": "write",  # Go back to writing for improvements
                "finalize": "generate_pdf",  # Proceed to PDF generation
            }
        )

        workflow.add_edge("generate_pdf", "finalize")
        workflow.add_edge("finalize", END)

        return workflow

    def compile(self):
        """Compile the graph for execution."""
        return self.graph.compile(checkpointer=self.memory)

    async def _initialize_node(self, state: GraphState) -> Dict[str, Any]:
        """Initialize the workflow."""
        logger.info("Initializing workflow", workflow_id=state["workflow_id"])

        return {
            "status": WorkflowStatus.INITIALIZING.value,
            "started_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
            "current_iteration": 0,
        }

    async def _plan_node(self, state: GraphState) -> Dict[str, Any]:
        """Planning phase - Coordinator creates workflow plan."""
        logger.info("Planning workflow", workflow_id=state["workflow_id"])

        # Convert config to WorkflowConfig
        config = WorkflowConfig(**state["config"])

        # Create workflow state for coordinator
        workflow_state = WorkflowState(
            id=state["workflow_id"],
            config=config,
        )

        # Create planning task
        task = AgentTask(
            agent_role=AgentRole.COORDINATOR,
            task_type="plan_workflow",
            description="Workflow-Planung erstellen",
            input_data={},
        )

        # Execute planning
        result = await self.coordinator.execute(task, workflow_state)

        if result.success:
            return {
                "status": WorkflowStatus.RESEARCHING.value,
                "workflow_plan": result.output_data.get("workflow_plan", {}),
                "updated_at": datetime.utcnow().isoformat(),
                "completed_tasks": [result.model_dump()],
            }
        else:
            return {
                "errors": [f"Planning failed: {result.error_message}"],
                "updated_at": datetime.utcnow().isoformat(),
            }

    async def _research_node(self, state: GraphState) -> Dict[str, Any]:
        """Research phase - Researcher gathers market data."""
        logger.info("Researching", workflow_id=state["workflow_id"])

        config = WorkflowConfig(**state["config"])
        workflow_state = WorkflowState(
            id=state["workflow_id"],
            config=config,
        )

        plan = state.get("workflow_plan", {})

        # Create research tasks based on plan
        tasks = await self.coordinator.create_research_tasks(workflow_state, plan)

        # Execute research tasks (can be parallelized)
        results = []
        if settings.parallel_agents:
            # Parallel execution
            coroutines = [
                self.researcher.execute(task, workflow_state)
                for task in tasks[:5]  # Limit parallel tasks
            ]
            results = await asyncio.gather(*coroutines, return_exceptions=True)
            results = [r for r in results if isinstance(r, AgentResult)]
        else:
            # Sequential execution
            for task in tasks[:5]:
                result = await self.researcher.execute(task, workflow_state)
                results.append(result)

        # Compile research data
        research_data = await self.researcher.compile_research_data(
            results, config.topic
        )

        return {
            "status": WorkflowStatus.ANALYZING.value,
            "research_data": research_data.model_dump(),
            "updated_at": datetime.utcnow().isoformat(),
            "completed_tasks": [r.model_dump() for r in results if r.success],
        }

    async def _analyze_node(self, state: GraphState) -> Dict[str, Any]:
        """Analysis phase - Analyst processes research data."""
        logger.info("Analyzing", workflow_id=state["workflow_id"])

        config = WorkflowConfig(**state["config"])

        # Reconstruct research data
        research_data = None
        if state.get("research_data"):
            research_data = ResearchData(**state["research_data"])

        workflow_state = WorkflowState(
            id=state["workflow_id"],
            config=config,
            research_data=research_data,
        )

        # Create analysis tasks
        tasks = await self.coordinator.create_analysis_tasks(workflow_state)

        # Execute analysis tasks
        results = []
        if settings.parallel_agents and len(tasks) > 1:
            coroutines = [
                self.analyst.execute(task, workflow_state)
                for task in tasks
            ]
            results = await asyncio.gather(*coroutines, return_exceptions=True)
            results = [r for r in results if isinstance(r, AgentResult)]
        else:
            for task in tasks:
                result = await self.analyst.execute(task, workflow_state)
                results.append(result)

        # Compile analysis results
        analysis_result = await self.analyst.compile_analysis_result(results)

        return {
            "status": WorkflowStatus.WRITING.value,
            "analysis_result": analysis_result.model_dump(),
            "updated_at": datetime.utcnow().isoformat(),
            "completed_tasks": [r.model_dump() for r in results if r.success],
        }

    async def _write_node(self, state: GraphState) -> Dict[str, Any]:
        """Writing phase - Writer creates report content."""
        logger.info("Writing", workflow_id=state["workflow_id"])

        config = WorkflowConfig(**state["config"])

        # Reconstruct state objects
        research_data = None
        if state.get("research_data"):
            research_data = ResearchData(**state["research_data"])

        analysis_result = None
        if state.get("analysis_result"):
            analysis_result = AnalysisResult(**state["analysis_result"])

        workflow_state = WorkflowState(
            id=state["workflow_id"],
            config=config,
            research_data=research_data,
            analysis_result=analysis_result,
            current_iteration=state.get("current_iteration", 0),
        )

        plan = state.get("workflow_plan", {})

        # Check if this is a revision iteration
        current_iteration = state.get("current_iteration", 0)
        is_revision = current_iteration > 0 and state.get("report_document")

        if is_revision:
            # Revise existing content based on quality feedback
            quality = state.get("quality_metrics", {})
            focus_areas = quality.get("improvement_suggestions", [])

            # Create revision tasks
            tasks = []
            report_data = state["report_document"]
            for section in report_data.get("sections", []):
                if section.get("word_count", 0) < 200:  # Focus on short sections
                    task = AgentTask(
                        agent_role=AgentRole.WRITER,
                        task_type="revise_section",
                        description=f"Überarbeiten: {section['title']}",
                        input_data={
                            "section_title": section["title"],
                            "content": section["content"],
                            "feedback": quality.get("fact_check_issues", [])[:3],
                            "focus_areas": focus_areas[:3],
                        },
                    )
                    tasks.append(task)
        else:
            # Create initial writing tasks
            tasks = await self.coordinator.create_writing_tasks(workflow_state, plan)

        # Execute writing tasks
        results = []
        for task in tasks:
            result = await self.writer.execute(task, workflow_state)
            results.append(result)

        # Compile report document
        if is_revision and state.get("report_document"):
            # Update existing document
            report = ReportDocument(**state["report_document"])
            for result in results:
                if result.success and "content" in result.output_data:
                    # Find and update section
                    section_title = result.output_data.get("section_title")
                    for section in report.sections:
                        if section.title == section_title:
                            section.content = result.output_data["content"]
                            section.word_count = result.output_data.get("word_count", 0)
                            break
            report.version += 1
        else:
            report = await self.writer.compile_report_document(results, workflow_state)

        report.calculate_totals()

        return {
            "status": WorkflowStatus.EDITING.value,
            "report_document": report.model_dump(),
            "updated_at": datetime.utcnow().isoformat(),
            "completed_tasks": [r.model_dump() for r in results if r.success],
        }

    async def _edit_node(self, state: GraphState) -> Dict[str, Any]:
        """Editing phase - Editor reviews and polishes content."""
        logger.info("Editing", workflow_id=state["workflow_id"])

        config = WorkflowConfig(**state["config"])

        # Reconstruct report document
        report_document = None
        if state.get("report_document"):
            report_document = ReportDocument(**state["report_document"])

        research_data = None
        if state.get("research_data"):
            research_data = ResearchData(**state["research_data"])

        workflow_state = WorkflowState(
            id=state["workflow_id"],
            config=config,
            research_data=research_data,
            report_document=report_document,
            current_iteration=state.get("current_iteration", 0),
        )

        # Create editing tasks
        tasks = await self.coordinator.create_editing_tasks(workflow_state)

        # Execute editing tasks
        results = []
        for task in tasks:
            result = await self.editor.execute(task, workflow_state)
            results.append(result)

        # Compile quality metrics
        quality_metrics = await self.editor.compile_quality_metrics(
            results, workflow_state
        )

        return {
            "status": WorkflowStatus.QUALITY_CHECK.value,
            "quality_metrics": quality_metrics.model_dump(),
            "updated_at": datetime.utcnow().isoformat(),
            "completed_tasks": [r.model_dump() for r in results if r.success],
        }

    async def _quality_check_node(self, state: GraphState) -> Dict[str, Any]:
        """Quality check phase - Coordinator evaluates and decides."""
        logger.info("Quality check", workflow_id=state["workflow_id"])

        config = WorkflowConfig(**state["config"])

        # Reconstruct state
        quality_metrics = None
        if state.get("quality_metrics"):
            quality_metrics = QualityMetrics(**state["quality_metrics"])

        report_document = None
        if state.get("report_document"):
            report_document = ReportDocument(**state["report_document"])

        workflow_state = WorkflowState(
            id=state["workflow_id"],
            config=config,
            report_document=report_document,
            quality_metrics=quality_metrics,
            current_iteration=state.get("current_iteration", 0),
        )

        # Evaluate quality
        eval_task = AgentTask(
            agent_role=AgentRole.COORDINATOR,
            task_type="evaluate_quality",
            description="Qualitätsbewertung durchführen",
            input_data={},
        )
        eval_result = await self.coordinator.execute(eval_task, workflow_state)

        # Update quality metrics with evaluation
        if eval_result.success:
            eval_data = eval_result.output_data
            if quality_metrics:
                quality_metrics.completeness_score = eval_data.get(
                    "completeness_score", quality_metrics.completeness_score
                )
                quality_metrics.coherence_score = eval_data.get(
                    "coherence_score", quality_metrics.coherence_score
                )
                quality_metrics.source_quality_score = eval_data.get(
                    "source_quality_score", quality_metrics.source_quality_score
                )

        # Decide on iteration
        decide_task = AgentTask(
            agent_role=AgentRole.COORDINATOR,
            task_type="decide_iteration",
            description="Iterationsentscheidung treffen",
            input_data={},
        )

        # Update state for decision
        workflow_state.quality_metrics = quality_metrics
        decide_result = await self.coordinator.execute(decide_task, workflow_state)

        return {
            "status": WorkflowStatus.ITERATING.value,
            "quality_metrics": quality_metrics.model_dump() if quality_metrics else None,
            "updated_at": datetime.utcnow().isoformat(),
            "completed_tasks": [eval_result.model_dump(), decide_result.model_dump()],
        }

    def _should_iterate(self, state: GraphState) -> Literal["iterate", "finalize"]:
        """Determine if another iteration is needed."""
        current_iteration = state.get("current_iteration", 0)
        config = state.get("config", {})
        quality = state.get("quality_metrics", {})

        min_iterations = config.get("min_iterations", 2)
        max_iterations = config.get("max_iterations", 4)
        threshold = config.get("quality_threshold", 0.93)

        # Calculate overall score
        overall_score = (
            quality.get("completeness_score", 0) * 0.25 +
            quality.get("accuracy_score", 0) * 0.30 +
            quality.get("coherence_score", 0) * 0.20 +
            quality.get("language_quality_score", 0) * 0.15 +
            quality.get("source_quality_score", 0) * 0.10
        )

        logger.info(
            "Iteration decision",
            current=current_iteration,
            min=min_iterations,
            max=max_iterations,
            score=overall_score,
            threshold=threshold,
        )

        if current_iteration < min_iterations:
            return "iterate"
        if current_iteration >= max_iterations:
            return "finalize"
        if overall_score >= threshold:
            return "finalize"

        return "iterate"

    async def _generate_pdf_node(self, state: GraphState) -> Dict[str, Any]:
        """Generate PDF from the report."""
        logger.info("Generating PDF", workflow_id=state["workflow_id"])

        # PDF generation will be handled by the PDFGenerator tool
        # For now, we just mark the path where it will be saved
        from config import settings

        pdf_filename = f"report_{state['workflow_id']}.pdf"
        pdf_path = f"{settings.pdf_output_dir}/{pdf_filename}"

        return {
            "status": WorkflowStatus.GENERATING_PDF.value,
            "pdf_path": pdf_path,
            "updated_at": datetime.utcnow().isoformat(),
        }

    async def _finalize_node(self, state: GraphState) -> Dict[str, Any]:
        """Finalize the workflow."""
        logger.info("Finalizing workflow", workflow_id=state["workflow_id"])

        return {
            "status": WorkflowStatus.COMPLETED.value,
            "updated_at": datetime.utcnow().isoformat(),
        }


def create_workflow_graph() -> WorkflowGraph:
    """Factory function to create a workflow graph."""
    return WorkflowGraph()
