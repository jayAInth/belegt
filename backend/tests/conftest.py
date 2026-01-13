"""
Pytest configuration and fixtures for testing.
"""

import asyncio
import pytest
from typing import AsyncGenerator, Generator
from unittest.mock import MagicMock, AsyncMock, patch
from datetime import datetime
import uuid

from fastapi.testclient import TestClient
from httpx import AsyncClient

from api.main import app
from models.workflow import (
    WorkflowConfig,
    WorkflowState,
    WorkflowStatus,
    ResearchData,
    AnalysisResult,
    ReportDocument,
    ReportSection,
    QualityMetrics,
    Source,
    AgentTask,
    AgentRole,
)
from workflows import WorkflowOrchestrator


# Configure asyncio for pytest
@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def test_client() -> Generator[TestClient, None, None]:
    """Create a test client for the FastAPI app."""
    with TestClient(app) as client:
        yield client


@pytest.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """Create an async test client for the FastAPI app."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client


@pytest.fixture
def mock_llm_client():
    """Mock LLM client for testing without API calls."""
    mock = AsyncMock()
    mock.generate.return_value = {
        "content": "Test response content",
        "tokens_used": 100,
        "model": "test-model",
    }
    return mock


@pytest.fixture
def sample_workflow_config() -> WorkflowConfig:
    """Create a sample workflow configuration."""
    return WorkflowConfig(
        topic="Wettbewerbsanalyse für deutsche E-Ladestationen-Anbieter",
        language="de",
        target_pages=18,
        max_iterations=4,
        min_iterations=2,
        parallel_execution=True,
        include_swot=True,
        include_competitor_analysis=True,
        include_market_trends=True,
        include_recommendations=True,
        geographic_focus="Deutschland",
        quality_threshold=0.93,
    )


@pytest.fixture
def sample_workflow_state(sample_workflow_config: WorkflowConfig) -> WorkflowState:
    """Create a sample workflow state."""
    return WorkflowState(
        id=str(uuid.uuid4()),
        config=sample_workflow_config,
        status=WorkflowStatus.PENDING,
        current_iteration=0,
    )


@pytest.fixture
def sample_research_data() -> ResearchData:
    """Create sample research data."""
    return ResearchData(
        topic="E-Ladestationen in Deutschland",
        sources=[
            Source(
                url="https://example.de/article1",
                title="E-Mobilität in Deutschland 2024",
                snippet="Der deutsche E-Ladesäulenmarkt wächst weiter.",
                domain="example.de",
                language="de",
                relevance_score=0.85,
            ),
            Source(
                url="https://example.de/article2",
                title="Wettbewerb im Lademarkt",
                snippet="Die wichtigsten Anbieter im Überblick.",
                domain="example.de",
                language="de",
                relevance_score=0.80,
            ),
        ],
        key_findings=[
            "Der Markt wächst jährlich um 20%",
            "Es gibt über 100.000 öffentliche Ladepunkte",
            "Die Top 5 Anbieter kontrollieren 60% des Marktes",
        ],
        competitors=[
            {"name": "EnBW", "market_share": "15%"},
            {"name": "IONITY", "market_share": "10%"},
        ],
        statistics=[
            {"metric": "Ladepunkte", "value": "100.000", "period": "2024"},
            {"metric": "Marktwachstum", "value": "20%", "period": "2024"},
        ],
        german_sources_count=2,
        total_sources_count=2,
    )


@pytest.fixture
def sample_analysis_result() -> AnalysisResult:
    """Create sample analysis result."""
    return AnalysisResult(
        market_overview="Der deutsche E-Ladesäulenmarkt ist ein dynamisch wachsender Sektor.",
        competitive_landscape="Der Markt wird von wenigen großen Anbietern dominiert.",
        key_trends=["Schnellladen", "Grüne Energie", "Urbane Mobilität"],
        swot_analysis={
            "strengths": ["Starke staatliche Förderung", "Wachsende E-Fahrzeugflotte"],
            "weaknesses": ["Hohe Investitionskosten", "Netzinfrastruktur"],
            "opportunities": ["EU-Regulierung", "Flottenelektrifizierung"],
            "threats": ["Wettbewerb", "Technologiewandel"],
        },
        recommendations=["Fokus auf Schnellladeinfrastruktur", "Partnerschaften entwickeln"],
        risk_factors=["Regulatorische Unsicherheit", "Technologierisiken"],
    )


@pytest.fixture
def sample_report_document() -> ReportDocument:
    """Create a sample report document."""
    return ReportDocument(
        title="Marktanalyse: E-Ladeinfrastruktur in Deutschland",
        subtitle="Wettbewerbsanalyse und strategische Empfehlungen",
        executive_summary="Diese Analyse untersucht den deutschen E-Ladesäulenmarkt. " * 10,
        sections=[
            ReportSection(
                title="Einleitung",
                content="Der Markt für E-Ladeinfrastruktur in Deutschland entwickelt sich rasant. " * 20,
                order=0,
                word_count=200,
            ),
            ReportSection(
                title="Marktübersicht",
                content="Der aktuelle Markt umfasst über 100.000 öffentliche Ladepunkte. " * 30,
                order=1,
                word_count=300,
            ),
            ReportSection(
                title="Wettbewerbsanalyse",
                content="Die wichtigsten Wettbewerber im deutschen Markt sind. " * 40,
                order=2,
                word_count=400,
            ),
            ReportSection(
                title="SWOT-Analyse",
                content="Die Stärken und Schwächen des Marktes werden hier analysiert. " * 25,
                order=3,
                word_count=250,
            ),
            ReportSection(
                title="Empfehlungen",
                content="Basierend auf der Analyse empfehlen wir folgende Strategien. " * 30,
                order=4,
                word_count=300,
            ),
            ReportSection(
                title="Fazit",
                content="Zusammenfassend lässt sich sagen, dass der Markt großes Potenzial bietet. " * 20,
                order=5,
                word_count=200,
            ),
        ],
        references=[
            Source(
                url="https://example.de/source1",
                title="Quelle 1",
                snippet="Beschreibung",
                domain="example.de",
            ),
        ],
        language="de",
    )


@pytest.fixture
def sample_quality_metrics() -> QualityMetrics:
    """Create sample quality metrics."""
    return QualityMetrics(
        completeness_score=0.92,
        accuracy_score=0.88,
        coherence_score=0.90,
        language_quality_score=0.95,
        source_quality_score=0.85,
        grammar_errors=3,
        spelling_errors=1,
        iteration_number=2,
        passed_quality_gate=False,
    )


@pytest.fixture
def sample_agent_task() -> AgentTask:
    """Create a sample agent task."""
    return AgentTask(
        agent_role=AgentRole.RESEARCHER,
        task_type="web_search",
        description="Suche nach E-Ladestationen in Deutschland",
        input_data={
            "query": "E-Ladestationen Deutschland Markt",
            "language": "de",
            "max_results": 10,
        },
        priority=5,
    )


@pytest.fixture
def mock_orchestrator():
    """Create a mock orchestrator for testing."""
    mock = MagicMock(spec=WorkflowOrchestrator)
    mock.start_workflow = AsyncMock(return_value=str(uuid.uuid4()))
    mock.get_workflow_status = AsyncMock(return_value={
        "workflow_id": str(uuid.uuid4()),
        "status": "researching",
        "current_phase": "Recherche",
        "current_iteration": 1,
        "max_iterations": 4,
        "progress_percent": 25,
        "errors": [],
        "warnings": [],
    })
    return mock
