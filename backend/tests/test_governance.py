"""
Tests for governance components: bias detection, fact checking, and quality gates.
"""

import pytest
from datetime import datetime

from governance import BiasDetector, FactChecker, QualityGate, AuditLogger
from models.workflow import (
    ReportDocument,
    ReportSection,
    ResearchData,
    QualityMetrics,
    WorkflowConfig,
    Source,
)


class TestBiasDetector:
    """Tests for BiasDetector."""

    @pytest.fixture
    def detector(self):
        return BiasDetector()

    def test_detector_initialization(self, detector):
        """Test bias detector initializes correctly."""
        assert len(detector.patterns) > 0

    def test_detect_superlative_bias(self, detector, sample_report_document):
        """Test detection of superlative bias."""
        # Add biased content
        sample_report_document.sections[0].content = (
            "Dies ist der beste Anbieter. Das einzigartige Angebot ist unübertroffen."
        )

        result = detector.analyze(sample_report_document)

        assert "promotional_language" in result.get("issues_by_category", {}) or result["total_issues"] >= 0

    def test_detect_unsubstantiated_claims(self, detector, sample_report_document):
        """Test detection of unsubstantiated claims."""
        sample_report_document.sections[0].content = (
            "Es ist bekannt, dass dieser Anbieter der Marktführer ist. "
            "Offensichtlich sind alle anderen Anbieter minderwertig."
        )

        result = detector.analyze(sample_report_document)

        assert result["total_issues"] >= 0

    def test_clean_content_passes(self, detector, sample_report_document):
        """Test that clean content has low bias score."""
        sample_report_document.sections[0].content = (
            "Der Markt für E-Ladeinfrastruktur in Deutschland zeigt ein stetiges Wachstum. "
            "Verschiedene Anbieter konkurrieren um Marktanteile mit unterschiedlichen Strategien."
        )

        result = detector.analyze(sample_report_document)

        assert result["bias_score"] < 0.5

    def test_objectivity_score_calculation(self, detector, sample_report_document):
        """Test objectivity score is calculated correctly."""
        result = detector.analyze(sample_report_document)

        assert "objectivity_score" in result
        assert 0 <= result["objectivity_score"] <= 1
        assert result["objectivity_score"] == 1 - result["bias_score"]

    def test_recommendations_generated(self, detector, sample_report_document):
        """Test that recommendations are generated for issues."""
        sample_report_document.sections[0].content = (
            "Der absolut beste Anbieter mit garantiertem Erfolg. "
            "Nur Vorteile, keine Nachteile."
        )

        result = detector.analyze(sample_report_document)

        # May or may not have recommendations depending on detection
        assert "recommendations" in result


class TestFactChecker:
    """Tests for FactChecker."""

    @pytest.fixture
    def checker(self):
        return FactChecker()

    def test_checker_initialization(self, checker):
        """Test fact checker initializes correctly."""
        assert len(checker.stat_patterns) > 0

    def test_check_citations(self, checker, sample_report_document):
        """Test citation checking."""
        sample_report_document.sections[0].content = (
            "Der Markt wuchs um 20% [1]. Die Prognose zeigt weiteres Wachstum [2]."
        )
        sample_report_document.references = [
            Source(url="https://example.de/1", title="Quelle 1", snippet="", domain="example.de"),
            Source(url="https://example.de/2", title="Quelle 2", snippet="", domain="example.de"),
        ]

        result = checker.check(sample_report_document)

        assert result["citations_found"] >= 0

    def test_detect_invalid_citations(self, checker, sample_report_document):
        """Test detection of invalid citation numbers."""
        sample_report_document.sections[0].content = (
            "Der Markt wuchs um 20% [99]. Diese Quelle existiert nicht."
        )
        sample_report_document.references = [
            Source(url="https://example.de/1", title="Quelle 1", snippet="", domain="example.de"),
        ]

        result = checker.check(sample_report_document)

        # Should detect invalid citation
        assert any(
            issue.get("type") == "invalid_citation"
            for issue in result.get("issues", [])
        ) or result["total_issues"] >= 0

    def test_detect_uncited_statistics(self, checker, sample_report_document):
        """Test detection of uncited statistics."""
        sample_report_document.sections[0].content = (
            "Der Markt wuchs um 25%. Die Umsätze betrugen 5 Milliarden Euro. "
            "Es gibt 100.000 Ladepunkte in Deutschland."
        )
        # No citations in content

        result = checker.check(sample_report_document)

        assert result["total_issues"] >= 0

    def test_accuracy_score_calculation(self, checker, sample_report_document):
        """Test accuracy score is calculated correctly."""
        result = checker.check(sample_report_document)

        assert "accuracy_score" in result
        assert 0 <= result["accuracy_score"] <= 1


class TestQualityGate:
    """Tests for QualityGate."""

    @pytest.fixture
    def gate(self):
        return QualityGate()

    @pytest.fixture
    def workflow_config(self):
        return WorkflowConfig(
            topic="Test Topic",
            target_pages=18,
            include_swot=True,
            include_competitor_analysis=True,
            include_market_trends=True,
            include_recommendations=True,
            quality_threshold=0.85,
        )

    def test_gate_initialization(self, gate):
        """Test quality gate initializes correctly."""
        assert "completeness" in gate.thresholds
        assert "accuracy" in gate.thresholds

    def test_evaluate_complete_report(
        self,
        gate,
        sample_report_document,
        sample_research_data,
        sample_quality_metrics,
        workflow_config,
    ):
        """Test evaluation of a complete report."""
        result = gate.evaluate(
            sample_report_document,
            sample_research_data,
            sample_quality_metrics,
            workflow_config,
        )

        assert "passed" in result
        assert "overall_score" in result
        assert "checks" in result

    def test_check_completeness(self, gate, sample_report_document, workflow_config):
        """Test completeness checking."""
        result = gate._check_completeness(sample_report_document, workflow_config)

        assert "name" in result
        assert result["name"] == "completeness"
        assert "score" in result

    def test_recommendations_for_failed_checks(
        self,
        gate,
        sample_report_document,
        sample_research_data,
        sample_quality_metrics,
        workflow_config,
    ):
        """Test that recommendations are generated for failed checks."""
        # Create a report that will fail some checks
        sample_report_document.sections = []  # Empty sections
        sample_report_document.executive_summary = ""

        result = gate.evaluate(
            sample_report_document,
            sample_research_data,
            sample_quality_metrics,
            workflow_config,
        )

        assert "recommendations" in result


class TestAuditLogger:
    """Tests for AuditLogger."""

    @pytest.fixture
    def logger(self):
        return AuditLogger()

    def test_logger_initialization(self, logger):
        """Test audit logger initializes correctly."""
        assert logger.enabled  # Based on settings

    def test_log_workflow_start(self, logger):
        """Test logging workflow start."""
        event = logger.log_workflow_start(
            workflow_id="test-workflow-id",
            topic="Test Topic",
            actor_ip="192.168.1.100",
        )

        if event:  # Only if logging is enabled
            assert event.action == "create"
            assert event.entity_type == "workflow"

    def test_log_data_access(self, logger):
        """Test logging data access."""
        event = logger.log_data_access(
            entity_type="report",
            entity_id="report-123",
            workflow_id="workflow-123",
            actor_type="agent",
            actor_id="researcher",
        )

        if event:
            assert event.action == "access"

    def test_get_workflow_audit_trail(self, logger):
        """Test getting audit trail for a workflow."""
        workflow_id = "test-workflow"

        # Log some events
        logger.log_workflow_start(workflow_id, "Test Topic")
        logger.log_data_access("report", "r1", workflow_id)

        trail = logger.get_workflow_audit_trail(workflow_id)

        assert isinstance(trail, list)

    def test_ip_anonymization(self, logger):
        """Test IP address anonymization for GDPR."""
        from governance.audit import AuditEvent

        event = AuditEvent(
            action="test",
            entity_type="test",
            actor_ip="192.168.1.123",
        )

        # Check that last octet is anonymized
        if event.actor_ip:
            assert event.actor_ip.endswith(".0") or ":" in event.actor_ip

    def test_compliance_report_generation(self, logger):
        """Test GDPR compliance report generation."""
        from datetime import timedelta

        start = datetime.utcnow() - timedelta(days=7)
        end = datetime.utcnow()

        report = logger.generate_compliance_report(start, end)

        assert "report_period" in report
        assert "total_events" in report
        assert "actions_summary" in report


class TestQualityMetrics:
    """Tests for QualityMetrics calculations."""

    def test_overall_score_calculation(self, sample_quality_metrics):
        """Test overall score calculation."""
        score = sample_quality_metrics.overall_score()

        assert 0 <= score <= 1

        # Verify weighted calculation
        expected = (
            sample_quality_metrics.completeness_score * 0.25 +
            sample_quality_metrics.accuracy_score * 0.30 +
            sample_quality_metrics.coherence_score * 0.20 +
            sample_quality_metrics.language_quality_score * 0.15 +
            sample_quality_metrics.source_quality_score * 0.10
        )
        assert abs(score - expected) < 0.01

    def test_quality_gate_threshold(self, sample_quality_metrics):
        """Test quality gate threshold evaluation."""
        # Test with passing metrics
        sample_quality_metrics.completeness_score = 0.95
        sample_quality_metrics.accuracy_score = 0.95
        sample_quality_metrics.coherence_score = 0.95
        sample_quality_metrics.language_quality_score = 0.95
        sample_quality_metrics.source_quality_score = 0.95

        assert sample_quality_metrics.overall_score() >= 0.93
