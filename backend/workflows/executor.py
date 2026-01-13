"""
Workflow Executor - Manages task execution with retry logic and parallel processing.
Provides robust execution environment for agent tasks.
"""

import asyncio
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, TypeVar
import structlog
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from models.workflow import (
    AgentTask,
    AgentResult,
    AgentRole,
    WorkflowState,
)
from agents import (
    BaseAgent,
    CoordinatorAgent,
    ResearcherAgent,
    AnalystAgent,
    WriterAgent,
    EditorAgent,
)
from config import settings


logger = structlog.get_logger(__name__)

T = TypeVar("T")


class ExecutionError(Exception):
    """Custom exception for execution errors."""
    pass


class TaskTimeoutError(ExecutionError):
    """Task execution timeout."""
    pass


class WorkflowExecutor:
    """
    Manages task execution with robust error handling.
    Supports parallel and sequential execution modes.
    """

    def __init__(self):
        self.agents: Dict[AgentRole, BaseAgent] = {}
        self._initialize_agents()
        self.execution_stats: Dict[str, Any] = {
            "tasks_executed": 0,
            "tasks_succeeded": 0,
            "tasks_failed": 0,
            "total_tokens": 0,
            "total_time": 0.0,
        }

    def _initialize_agents(self):
        """Initialize all agent instances."""
        self.agents = {
            AgentRole.COORDINATOR: CoordinatorAgent(),
            AgentRole.RESEARCHER: ResearcherAgent(),
            AgentRole.ANALYST: AnalystAgent(),
            AgentRole.WRITER: WriterAgent(),
            AgentRole.EDITOR: EditorAgent(),
        }

    def get_agent(self, role: AgentRole) -> BaseAgent:
        """Get agent by role."""
        if role not in self.agents:
            raise ValueError(f"Unknown agent role: {role}")
        return self.agents[role]

    async def execute_task(
        self,
        task: AgentTask,
        state: WorkflowState,
        timeout: Optional[int] = None,
    ) -> AgentResult:
        """
        Execute a single task with retry logic.

        Args:
            task: Task to execute
            state: Current workflow state
            timeout: Optional timeout in seconds

        Returns:
            AgentResult from task execution
        """
        timeout = timeout or task.timeout_seconds or settings.agent_timeout
        agent = self.get_agent(task.agent_role)

        logger.info(
            "Executing task",
            task_id=task.id,
            task_type=task.task_type,
            agent=task.agent_role.value,
        )

        start_time = datetime.utcnow()
        self.execution_stats["tasks_executed"] += 1

        try:
            # Execute with timeout
            result = await asyncio.wait_for(
                self._execute_with_retry(agent, task, state),
                timeout=timeout,
            )

            execution_time = (datetime.utcnow() - start_time).total_seconds()

            if result.success:
                self.execution_stats["tasks_succeeded"] += 1
            else:
                self.execution_stats["tasks_failed"] += 1

            self.execution_stats["total_tokens"] += result.tokens_used
            self.execution_stats["total_time"] += execution_time

            logger.info(
                "Task completed",
                task_id=task.id,
                success=result.success,
                execution_time=execution_time,
            )

            return result

        except asyncio.TimeoutError:
            self.execution_stats["tasks_failed"] += 1
            logger.error("Task timeout", task_id=task.id, timeout=timeout)

            return AgentResult(
                task_id=task.id,
                agent_role=task.agent_role,
                success=False,
                error_message=f"Task timed out after {timeout} seconds",
            )

        except Exception as e:
            self.execution_stats["tasks_failed"] += 1
            logger.error("Task execution error", task_id=task.id, error=str(e))

            return AgentResult(
                task_id=task.id,
                agent_role=task.agent_role,
                success=False,
                error_message=str(e),
            )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((ConnectionError, TimeoutError)),
    )
    async def _execute_with_retry(
        self,
        agent: BaseAgent,
        task: AgentTask,
        state: WorkflowState,
    ) -> AgentResult:
        """Execute task with automatic retry on transient errors."""
        return await agent.execute(task, state)

    async def execute_tasks_sequential(
        self,
        tasks: List[AgentTask],
        state: WorkflowState,
    ) -> List[AgentResult]:
        """
        Execute tasks sequentially in order.

        Args:
            tasks: List of tasks to execute
            state: Current workflow state

        Returns:
            List of AgentResults
        """
        results = []
        for task in tasks:
            result = await self.execute_task(task, state)
            results.append(result)

            # Stop on critical failure if task has dependencies
            if not result.success and task.dependencies:
                logger.warning(
                    "Stopping sequential execution due to failure",
                    task_id=task.id,
                )
                break

        return results

    async def execute_tasks_parallel(
        self,
        tasks: List[AgentTask],
        state: WorkflowState,
        max_concurrent: int = 5,
    ) -> List[AgentResult]:
        """
        Execute tasks in parallel with concurrency limit.

        Args:
            tasks: List of tasks to execute
            state: Current workflow state
            max_concurrent: Maximum concurrent tasks

        Returns:
            List of AgentResults
        """
        semaphore = asyncio.Semaphore(max_concurrent)

        async def execute_with_semaphore(task: AgentTask) -> AgentResult:
            async with semaphore:
                return await self.execute_task(task, state)

        results = await asyncio.gather(
            *[execute_with_semaphore(task) for task in tasks],
            return_exceptions=True,
        )

        # Convert exceptions to failed results
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                processed_results.append(AgentResult(
                    task_id=tasks[i].id,
                    agent_role=tasks[i].agent_role,
                    success=False,
                    error_message=str(result),
                ))
            else:
                processed_results.append(result)

        return processed_results

    async def execute_tasks_with_dependencies(
        self,
        tasks: List[AgentTask],
        state: WorkflowState,
    ) -> List[AgentResult]:
        """
        Execute tasks respecting their dependencies.
        Tasks without dependencies run in parallel.

        Args:
            tasks: List of tasks with optional dependencies
            state: Current workflow state

        Returns:
            List of AgentResults
        """
        results: Dict[str, AgentResult] = {}
        remaining = list(tasks)

        while remaining:
            # Find tasks with satisfied dependencies
            ready = []
            still_waiting = []

            for task in remaining:
                if not task.dependencies:
                    ready.append(task)
                elif all(dep in results for dep in task.dependencies):
                    # Check if dependencies succeeded
                    deps_ok = all(
                        results[dep].success for dep in task.dependencies
                    )
                    if deps_ok:
                        ready.append(task)
                    else:
                        # Skip task if dependency failed
                        results[task.id] = AgentResult(
                            task_id=task.id,
                            agent_role=task.agent_role,
                            success=False,
                            error_message="Dependency failed",
                        )
                else:
                    still_waiting.append(task)

            if not ready:
                # Deadlock detection
                logger.error("Dependency deadlock detected")
                for task in still_waiting:
                    results[task.id] = AgentResult(
                        task_id=task.id,
                        agent_role=task.agent_role,
                        success=False,
                        error_message="Dependency deadlock",
                    )
                break

            # Execute ready tasks in parallel
            batch_results = await self.execute_tasks_parallel(ready, state)
            for result in batch_results:
                results[result.task_id] = result

            remaining = still_waiting

        return list(results.values())

    async def execute_phase(
        self,
        phase_name: str,
        tasks: List[AgentTask],
        state: WorkflowState,
        parallel: bool = True,
    ) -> List[AgentResult]:
        """
        Execute all tasks for a workflow phase.

        Args:
            phase_name: Name of the phase for logging
            tasks: Tasks to execute
            state: Current workflow state
            parallel: Whether to run tasks in parallel

        Returns:
            List of AgentResults
        """
        logger.info(
            "Starting phase",
            phase=phase_name,
            task_count=len(tasks),
            parallel=parallel,
        )

        start_time = datetime.utcnow()

        if parallel and settings.parallel_agents:
            results = await self.execute_tasks_parallel(tasks, state)
        else:
            results = await self.execute_tasks_sequential(tasks, state)

        execution_time = (datetime.utcnow() - start_time).total_seconds()

        successful = sum(1 for r in results if r.success)
        logger.info(
            "Phase completed",
            phase=phase_name,
            successful=successful,
            total=len(results),
            execution_time=execution_time,
        )

        return results

    def get_execution_stats(self) -> Dict[str, Any]:
        """Get execution statistics."""
        return {
            **self.execution_stats,
            "success_rate": (
                self.execution_stats["tasks_succeeded"] /
                max(1, self.execution_stats["tasks_executed"])
            ),
            "avg_time_per_task": (
                self.execution_stats["total_time"] /
                max(1, self.execution_stats["tasks_executed"])
            ),
        }

    async def shutdown(self):
        """Shutdown and cleanup."""
        for agent in self.agents.values():
            await agent.close()
