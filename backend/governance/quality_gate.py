"""
Quality Gate for workflow governance.
Determines if reports meet quality standards before finalization.
"""

from typing import Any, Dict, List, Optional
import structlog

from models.workflow import (
    ReportDocument,
    ResearchData,
    QualityMetrics,
    WorkflowConfig,
)
from .bias_detector import BiasDetector
from .fact_checker import FactChecker


logger = structlog.get_logger(__name__)


class QualityGate:
    """
    Quality gate that determines if a report meets standards.
    Combines multiple quality checks into a single decision.
    """

    def __init__(self):
        self.bias_detector = BiasDetector()
        self.fact_checker = FactChecker()

        # Default thresholds
        self.thresholds = {
            "completeness": 0.85,
            "accuracy": 0.85,
            "objectivity": 0.70,
            "language_quality": 0.80,
            "source_quality": 0.70,
            "min_sources": 5,
            "min_sections": 4,
            "min_words": 3000,
            "max_critical_issues": 0,
        }

    def evaluate(
        self,
        report: ReportDocument,
        research_data: Optional[ResearchData],
        quality_metrics: QualityMetrics,
        config: WorkflowConfig,
    ) -> Dict[str, Any]:
        """
        Evaluate if a report passes the quality gate.

        Args:
            report: The report to evaluate
            research_data: Research data for cross-referencing
            quality_metrics: Current quality metrics
            config: Workflow configuration

        Returns:
            Dict with evaluation results and decision
        """
        checks = []

        # 1. Completeness check
        completeness = self._check_completeness(report, config)
        checks.append(completeness)

        # 2. Bias check
        bias_result = self.bias_detector.analyze(report)
        checks.append({
            "name": "objectivity",
            "passed": bias_result["passed"],
            "score": bias_result["objectivity_score"],
            "threshold": self.thresholds["objectivity"],
            "details": f"{bias_result['total_issues']} Bias-Probleme gefunden",
        })

        # 3. Fact check
        fact_result = self.fact_checker.check(report, research_data)
        checks.append({
            "name": "accuracy",
            "passed": fact_result["passed"],
            "score": fact_result["accuracy_score"],
            "threshold": self.thresholds["accuracy"],
            "details": f"{fact_result['total_issues']} Faktenprobleme gefunden",
        })

        # 4. Language quality check
        language_passed = quality_metrics.language_quality_score >= self.thresholds["language_quality"]
        checks.append({
            "name": "language_quality",
            "passed": language_passed,
            "score": quality_metrics.language_quality_score,
            "threshold": self.thresholds["language_quality"],
            "details": f"{quality_metrics.grammar_errors} Grammatikfehler, "
                      f"{quality_metrics.spelling_errors} Rechtschreibfehler",
        })

        # 5. Source quality check
        source_quality = self._check_source_quality(report, research_data)
        checks.append(source_quality)

        # 6. Structure check
        structure = self._check_structure(report, config)
        checks.append(structure)

        # Calculate overall result
        all_passed = all(c["passed"] for c in checks)
        overall_score = sum(c["score"] for c in checks) / len(checks)

        # Check against configured threshold
        meets_threshold = overall_score >= config.quality_threshold

        # Determine blocking issues
        blocking_issues = [
            c for c in checks
            if not c["passed"] and c["name"] in ["accuracy", "completeness"]
        ]

        return {
            "passed": all_passed and meets_threshold and len(blocking_issues) == 0,
            "overall_score": overall_score,
            "threshold": config.quality_threshold,
            "checks": checks,
            "blocking_issues": [b["name"] for b in blocking_issues],
            "recommendations": self._generate_recommendations(checks),
            "ready_for_pdf": all_passed and meets_threshold,
        }

    def _check_completeness(
        self,
        report: ReportDocument,
        config: WorkflowConfig,
    ) -> Dict[str, Any]:
        """Check report completeness."""
        issues = []
        score = 1.0

        # Check word count
        target_words = config.target_pages * 400  # ~400 words per page
        word_ratio = report.total_words / target_words

        if word_ratio < 0.7:
            issues.append(f"Nur {report.total_words} von {target_words} Zielwörtern")
            score -= 0.2

        # Check section count
        if len(report.sections) < self.thresholds["min_sections"]:
            issues.append(f"Nur {len(report.sections)} Abschnitte (min. {self.thresholds['min_sections']})")
            score -= 0.15

        # Check for required sections based on config
        section_titles = [s.title.lower() for s in report.sections]

        if config.include_swot:
            if not any("swot" in t for t in section_titles):
                issues.append("SWOT-Analyse fehlt")
                score -= 0.1

        if config.include_competitor_analysis:
            if not any("wettbewerb" in t or "konkurrenz" in t for t in section_titles):
                issues.append("Wettbewerbsanalyse fehlt")
                score -= 0.1

        if config.include_market_trends:
            if not any("trend" in t or "entwicklung" in t for t in section_titles):
                issues.append("Markttrends fehlen")
                score -= 0.1

        if config.include_recommendations:
            if not any("empfehlung" in t or "fazit" in t for t in section_titles):
                issues.append("Empfehlungen fehlen")
                score -= 0.1

        # Check executive summary
        if len(report.executive_summary) < 200:
            issues.append("Executive Summary zu kurz")
            score -= 0.1

        score = max(0.0, score)

        return {
            "name": "completeness",
            "passed": score >= self.thresholds["completeness"],
            "score": score,
            "threshold": self.thresholds["completeness"],
            "details": "; ".join(issues) if issues else "Alle Elemente vorhanden",
        }

    def _check_source_quality(
        self,
        report: ReportDocument,
        research_data: Optional[ResearchData],
    ) -> Dict[str, Any]:
        """Check source quality and quantity."""
        issues = []
        score = 1.0

        # Check source count
        source_count = len(report.references)
        if source_count < self.thresholds["min_sources"]:
            issues.append(f"Nur {source_count} Quellen (min. {self.thresholds['min_sources']})")
            score -= 0.3

        # Check German source ratio if research data available
        if research_data:
            german_ratio = research_data.german_sources_count / max(1, research_data.total_sources_count)
            if german_ratio < 0.3:
                issues.append(f"Nur {german_ratio*100:.0f}% deutsche Quellen")
                score -= 0.1

        # Check source diversity (different domains)
        if report.references:
            domains = set(s.domain for s in report.references)
            if len(domains) < 3:
                issues.append("Geringe Quellenvielfalt")
                score -= 0.1

        score = max(0.0, score)

        return {
            "name": "source_quality",
            "passed": score >= self.thresholds["source_quality"],
            "score": score,
            "threshold": self.thresholds["source_quality"],
            "details": "; ".join(issues) if issues else f"{source_count} qualitative Quellen",
        }

    def _check_structure(
        self,
        report: ReportDocument,
        config: WorkflowConfig,
    ) -> Dict[str, Any]:
        """Check report structure and organization."""
        issues = []
        score = 1.0

        # Check for logical ordering
        expected_order = ["einleitung", "markt", "wettbewerb", "trend", "swot", "empfehlung", "fazit"]
        section_titles = [s.title.lower() for s in report.sections]

        # Simple order check
        last_idx = -1
        for expected in expected_order:
            for i, title in enumerate(section_titles):
                if expected in title:
                    if i < last_idx:
                        issues.append("Abschnittsreihenfolge suboptimal")
                        score -= 0.05
                    last_idx = i
                    break

        # Check for very short sections
        for section in report.sections:
            if section.word_count < 100:
                issues.append(f"Abschnitt '{section.title}' sehr kurz ({section.word_count} Wörter)")
                score -= 0.05

        # Check for balanced section lengths
        if report.sections:
            lengths = [s.word_count for s in report.sections]
            avg_length = sum(lengths) / len(lengths)
            variance = sum((l - avg_length) ** 2 for l in lengths) / len(lengths)

            if variance > avg_length * 2:
                issues.append("Ungleichmäßige Abschnittslängen")
                score -= 0.1

        score = max(0.0, score)

        return {
            "name": "structure",
            "passed": score >= 0.7,
            "score": score,
            "threshold": 0.7,
            "details": "; ".join(issues) if issues else "Struktur gut aufgebaut",
        }

    def _generate_recommendations(
        self,
        checks: List[Dict[str, Any]],
    ) -> List[str]:
        """Generate improvement recommendations."""
        recommendations = []

        for check in checks:
            if not check["passed"]:
                if check["name"] == "completeness":
                    recommendations.append(
                        "Ergänzen Sie fehlende Abschnitte und erhöhen Sie den Textumfang."
                    )
                elif check["name"] == "objectivity":
                    recommendations.append(
                        "Überarbeiten Sie voreingenommene Formulierungen und fügen Sie Gegenperspektiven hinzu."
                    )
                elif check["name"] == "accuracy":
                    recommendations.append(
                        "Prüfen Sie unbelegte Behauptungen und ergänzen Sie Quellenverweise."
                    )
                elif check["name"] == "language_quality":
                    recommendations.append(
                        "Korrigieren Sie Grammatik- und Rechtschreibfehler."
                    )
                elif check["name"] == "source_quality":
                    recommendations.append(
                        "Fügen Sie zusätzliche qualitativ hochwertige Quellen hinzu."
                    )
                elif check["name"] == "structure":
                    recommendations.append(
                        "Verbessern Sie die Struktur und gleichen Sie die Abschnittslängen an."
                    )

        return recommendations


class QualityGateDecision:
    """Represents a quality gate decision."""

    def __init__(
        self,
        passed: bool,
        score: float,
        checks: List[Dict[str, Any]],
        recommendations: List[str],
    ):
        self.passed = passed
        self.score = score
        self.checks = checks
        self.recommendations = recommendations

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "passed": self.passed,
            "score": self.score,
            "checks": self.checks,
            "recommendations": self.recommendations,
        }
