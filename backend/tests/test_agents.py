"""
Tests for agent implementations.
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime

from agents import (
    CoordinatorAgent,
    ResearcherAgent,
    AnalystAgent,
    WriterAgent,
    EditorAgent,
)
from models.workflow import (
    AgentRole,
    AgentTask,
    WorkflowState,
    WorkflowConfig,
    ResearchData,
    AnalysisResult,
    ReportDocument,
)


class TestCoordinatorAgent:
    """Tests for CoordinatorAgent."""

    @pytest.fixture
    def coordinator(self):
        return CoordinatorAgent()

    @pytest.mark.asyncio
    async def test_coordinator_initialization(self, coordinator):
        """Test coordinator agent initializes correctly."""
        assert coordinator.role == AgentRole.COORDINATOR
        assert coordinator.name == "Coordinator"
        assert coordinator.config.temperature == 0.4

    @pytest.mark.asyncio
    async def test_plan_workflow(
        self,
        coordinator,
        sample_workflow_state,
        mock_llm_client,
    ):
        """Test workflow planning."""
        with patch.object(coordinator, 'llm_client', mock_llm_client):
            mock_llm_client.generate.return_value = {
                "content": '''{"research_questions": ["Question 1"], "search_terms": {"de": ["Term1"]}, "report_sections": [{"title": "Section", "estimated_words": 500}]}''',
                "tokens_used": 100,
            }

            task = AgentTask(
                agent_role=AgentRole.COORDINATOR,
                task_type="plan_workflow",
                description="Plan workflow",
                input_data={},
            )

            result = await coordinator.execute(task, sample_workflow_state)

            assert result.success
            assert "workflow_plan" in result.output_data

    @pytest.mark.asyncio
    async def test_create_research_tasks(
        self,
        coordinator,
        sample_workflow_state,
    ):
        """Test creation of research tasks."""
        plan = {
            "search_terms": {
                "de": ["E-Ladestationen", "Elektromobilität", "Ladeinfrastruktur"],
                "en": ["EV charging", "Electric mobility"],
            }
        }

        tasks = await coordinator.create_research_tasks(sample_workflow_state, plan)

        assert len(tasks) > 0
        assert all(t.agent_role == AgentRole.RESEARCHER for t in tasks)

    @pytest.mark.asyncio
    async def test_decide_iteration_min_not_reached(
        self,
        coordinator,
        sample_workflow_state,
        mock_llm_client,
    ):
        """Test iteration decision when minimum not reached."""
        sample_workflow_state.current_iteration = 1
        sample_workflow_state.config.min_iterations = 2

        with patch.object(coordinator, 'llm_client', mock_llm_client):
            mock_llm_client.generate.return_value = {
                "content": '{"continue_iterating": true}',
                "tokens_used": 50,
            }

            task = AgentTask(
                agent_role=AgentRole.COORDINATOR,
                task_type="decide_iteration",
                description="Decide iteration",
                input_data={},
            )

            result = await coordinator.execute(task, sample_workflow_state)

            assert result.success
            assert result.output_data.get("continue_iterating") is True


class TestResearcherAgent:
    """Tests for ResearcherAgent."""

    @pytest.fixture
    def researcher(self):
        return ResearcherAgent()

    @pytest.mark.asyncio
    async def test_researcher_initialization(self, researcher):
        """Test researcher agent initializes correctly."""
        assert researcher.role == AgentRole.RESEARCHER
        assert researcher.name == "Researcher"

    @pytest.mark.asyncio
    async def test_web_search(
        self,
        researcher,
        sample_workflow_state,
        mock_llm_client,
    ):
        """Test web search task."""
        with patch.object(researcher, 'llm_client', mock_llm_client):
            mock_llm_client.generate.return_value = {
                "content": '["Erkenntnis 1", "Erkenntnis 2"]',
                "tokens_used": 100,
            }

            task = AgentTask(
                agent_role=AgentRole.RESEARCHER,
                task_type="web_search",
                description="Search web",
                input_data={
                    "query": "E-Ladestationen Deutschland",
                    "language": "de",
                    "max_results": 5,
                },
            )

            result = await researcher.execute(task, sample_workflow_state)

            assert result.success
            assert "sources" in result.output_data

    @pytest.mark.asyncio
    async def test_compile_research_data(
        self,
        researcher,
    ):
        """Test compilation of research data."""
        from models.workflow import AgentResult

        results = [
            AgentResult(
                task_id="1",
                agent_role=AgentRole.RESEARCHER,
                success=True,
                output_data={
                    "sources": [
                        {
                            "url": "https://example.de/1",
                            "title": "Test Source",
                            "snippet": "Test snippet",
                            "domain": "example.de",
                            "language": "de",
                            "relevance_score": 0.8,
                        }
                    ],
                    "key_findings": ["Finding 1"],
                    "query": "Test query",
                },
            ),
        ]

        research_data = await researcher.compile_research_data(results, "Test Topic")

        assert research_data.topic == "Test Topic"
        assert len(research_data.sources) == 1
        assert len(research_data.key_findings) == 1


class TestAnalystAgent:
    """Tests for AnalystAgent."""

    @pytest.fixture
    def analyst(self):
        return AnalystAgent()

    @pytest.mark.asyncio
    async def test_analyst_initialization(self, analyst):
        """Test analyst agent initializes correctly."""
        assert analyst.role == AgentRole.ANALYST
        assert analyst.name == "Analyst"

    @pytest.mark.asyncio
    async def test_swot_analysis(
        self,
        analyst,
        sample_workflow_state,
        sample_research_data,
        mock_llm_client,
    ):
        """Test SWOT analysis."""
        sample_workflow_state.research_data = sample_research_data

        with patch.object(analyst, 'llm_client', mock_llm_client):
            mock_llm_client.generate.return_value = {
                "content": '''{"strengths": [{"point": "Strength 1", "priority": 1}], "weaknesses": [], "opportunities": [], "threats": [], "swot_summary": "Summary"}''',
                "tokens_used": 200,
            }

            task = AgentTask(
                agent_role=AgentRole.ANALYST,
                task_type="swot_analysis",
                description="SWOT analysis",
                input_data={},
            )

            result = await analyst.execute(task, sample_workflow_state)

            assert result.success
            assert "strengths" in result.output_data or "swot_summary" in result.output_data


class TestWriterAgent:
    """Tests for WriterAgent."""

    @pytest.fixture
    def writer(self):
        return WriterAgent()

    @pytest.mark.asyncio
    async def test_writer_initialization(self, writer):
        """Test writer agent initializes correctly."""
        assert writer.role == AgentRole.WRITER
        assert writer.name == "Writer"
        assert writer.config.temperature == 0.7

    @pytest.mark.asyncio
    async def test_write_section(
        self,
        writer,
        sample_workflow_state,
        sample_research_data,
        sample_analysis_result,
        mock_llm_client,
    ):
        """Test section writing."""
        sample_workflow_state.research_data = sample_research_data
        sample_workflow_state.analysis_result = sample_analysis_result

        with patch.object(writer, 'llm_client', mock_llm_client):
            mock_llm_client.generate.return_value = {
                "content": "Dies ist der Inhalt des Abschnitts. " * 50,
                "tokens_used": 500,
            }

            task = AgentTask(
                agent_role=AgentRole.WRITER,
                task_type="write_section",
                description="Write section",
                input_data={
                    "section_title": "Marktübersicht",
                    "target_words": 400,
                },
            )

            result = await writer.execute(task, sample_workflow_state)

            assert result.success
            assert "content" in result.output_data
            assert "word_count" in result.output_data


class TestEditorAgent:
    """Tests for EditorAgent."""

    @pytest.fixture
    def editor(self):
        return EditorAgent()

    @pytest.mark.asyncio
    async def test_editor_initialization(self, editor):
        """Test editor agent initializes correctly."""
        assert editor.role == AgentRole.EDITOR
        assert editor.name == "Editor"
        assert editor.config.temperature == 0.3

    @pytest.mark.asyncio
    async def test_grammar_check(
        self,
        editor,
        sample_workflow_state,
        sample_report_document,
        mock_llm_client,
    ):
        """Test grammar checking."""
        sample_workflow_state.report_document = sample_report_document

        with patch.object(editor, 'llm_client', mock_llm_client):
            mock_llm_client.generate.return_value = {
                "content": '''{"grammar_errors": [], "spelling_errors": [], "quality_score": 0.95}''',
                "tokens_used": 150,
            }

            task = AgentTask(
                agent_role=AgentRole.EDITOR,
                task_type="grammar_check",
                description="Check grammar",
                input_data={"language": "de"},
            )

            result = await editor.execute(task, sample_workflow_state)

            assert result.success
            assert "quality_score" in result.output_data or "errors" in result.output_data


class TestAgentIntegration:
    """Integration tests for agent interactions."""

    @pytest.mark.asyncio
    async def test_full_agent_pipeline(
        self,
        sample_workflow_config,
        mock_llm_client,
    ):
        """Test full pipeline with all agents."""
        # This would test the full flow in an integration scenario
        # For unit tests, we test each agent separately

        coordinator = CoordinatorAgent()
        researcher = ResearcherAgent()
        analyst = AnalystAgent()
        writer = WriterAgent()
        editor = EditorAgent()

        # Verify all agents can be instantiated
        assert coordinator.role == AgentRole.COORDINATOR
        assert researcher.role == AgentRole.RESEARCHER
        assert analyst.role == AgentRole.ANALYST
        assert writer.role == AgentRole.WRITER
        assert editor.role == AgentRole.EDITOR
