"""
Bias Detection for market research reports.
Identifies potential biases in content to ensure balanced, objective reporting.
"""

import re
from typing import Any, Dict, List, Optional, Tuple
import structlog

from models.workflow import ReportDocument, ReportSection


logger = structlog.get_logger(__name__)


class BiasPattern:
    """Represents a bias detection pattern."""

    def __init__(
        self,
        name: str,
        patterns: List[str],
        category: str,
        severity: str,
        description: str,
    ):
        self.name = name
        self.patterns = [re.compile(p, re.IGNORECASE) for p in patterns]
        self.category = category
        self.severity = severity  # high, medium, low
        self.description = description

    def find_matches(self, text: str) -> List[Dict[str, Any]]:
        """Find all matches in text."""
        matches = []
        for pattern in self.patterns:
            for match in pattern.finditer(text):
                matches.append({
                    "pattern_name": self.name,
                    "matched_text": match.group(),
                    "position": match.start(),
                    "category": self.category,
                    "severity": self.severity,
                    "description": self.description,
                })
        return matches


class BiasDetector:
    """
    Detects potential bias in market research content.
    Covers multiple bias types relevant to B2B reports.
    """

    def __init__(self):
        self.patterns = self._initialize_patterns()

    def _initialize_patterns(self) -> List[BiasPattern]:
        """Initialize bias detection patterns for German text."""
        patterns = [
            # Superlative bias
            BiasPattern(
                name="superlative_bias",
                patterns=[
                    r'\b(der|die|das)\s+beste[rns]?\b',
                    r'\beinzigartiger?\b',
                    r'\bunvergleichlich\b',
                    r'\bunübertroffen\b',
                    r'\bweltbeste[rns]?\b',
                    r'\bmarktführend\b',
                    r'\b(absolut|völlig)\s+(überlegen|dominierend)\b',
                ],
                category="promotional_language",
                severity="medium",
                description="Übertriebene Superlative können auf voreingenommene Darstellung hinweisen.",
            ),

            # Unsubstantiated claims
            BiasPattern(
                name="unsubstantiated_claims",
                patterns=[
                    r'\b(es ist bekannt|bekanntlich|offensichtlich|zweifellos)\b',
                    r'\b(jeder weiß|allgemein bekannt)\b',
                    r'\b(ohne Zweifel|unbestreitbar|unwiderlegbar)\b',
                    r'\b(garantiert|sicher|gewiss)\s+(erfolgreich|profitabel)\b',
                ],
                category="unverified_claims",
                severity="high",
                description="Unbelegte Behauptungen sollten mit Quellen gestützt werden.",
            ),

            # Competitor disparagement
            BiasPattern(
                name="competitor_disparagement",
                patterns=[
                    r'\b(veraltet|rückständig|überholt)\b',
                    r'\b(minderwertig|unterlegen|schwach)\b',
                    r'\b(scheitern|versagen|fehlschlagen)\s+(wird|werden)\b',
                    r'\b(nicht konkurrenzfähig|abgehängt)\b',
                ],
                category="negative_framing",
                severity="medium",
                description="Negative Bewertung von Wettbewerbern ohne ausreichende Belege.",
            ),

            # One-sided presentation
            BiasPattern(
                name="one_sided_view",
                patterns=[
                    r'\bnur\s+(Vorteile|positiv|erfolgreich)\b',
                    r'\bkeine\s+(Nachteile|Risiken|Probleme)\b',
                    r'\bperfekt\s+(geeignet|passend)\b',
                    r'\brisikofrei\b',
                ],
                category="incomplete_analysis",
                severity="high",
                description="Einseitige Darstellung ohne Betrachtung von Gegenpositionen.",
            ),

            # Speculation as fact
            BiasPattern(
                name="speculation_as_fact",
                patterns=[
                    r'\bwird\s+sicher\s+(wachsen|steigen|fallen)\b',
                    r'\bist\s+garantiert\b',
                    r'\bzweifellos\s+werden\b',
                    r'\bwird\s+unweigerlich\b',
                ],
                category="speculation",
                severity="medium",
                description="Spekulationen als Fakten dargestellt.",
            ),

            # Missing alternative perspectives
            BiasPattern(
                name="absolute_statements",
                patterns=[
                    r'\bimmer\s+(erfolgreich|überlegen|besser)\b',
                    r'\bniemals\s+(versagen|scheitern|problematisch)\b',
                    r'\bausnahmslos\b',
                    r'\bin\s+jedem\s+Fall\b',
                ],
                category="overgeneralization",
                severity="low",
                description="Absolute Aussagen ohne Berücksichtigung von Ausnahmen.",
            ),

            # Emotional language
            BiasPattern(
                name="emotional_language",
                patterns=[
                    r'\b(revolutionär|bahnbrechend|sensationell)\b',
                    r'\b(dramatisch|spektakulär|phenomenal)\b',
                    r'\b(beängstigend|erschreckend|alarmierend)\b',
                    r'\b(fantastisch|unglaublich|erstaunlich)\b',
                ],
                category="emotional_appeal",
                severity="low",
                description="Emotionale Sprache statt sachlicher Analyse.",
            ),

            # Cherry-picking data
            BiasPattern(
                name="selective_data",
                patterns=[
                    r'\bausgewählte\s+(Studien|Daten|Beispiele)\b',
                    r'\beinige\s+Experten\s+(behaupten|sagen)\b',
                    r'\bbestimmte\s+Quellen\b',
                ],
                category="selective_reporting",
                severity="medium",
                description="Mögliche selektive Verwendung von Daten.",
            ),
        ]

        return patterns

    def analyze(
        self,
        report: ReportDocument,
    ) -> Dict[str, Any]:
        """
        Analyze a report for potential biases.

        Args:
            report: The report document to analyze

        Returns:
            Dict with bias analysis results
        """
        all_issues = []

        # Analyze executive summary
        if report.executive_summary:
            issues = self._analyze_text(report.executive_summary, "Executive Summary")
            all_issues.extend(issues)

        # Analyze each section
        for section in report.sections:
            issues = self._analyze_section(section)
            all_issues.extend(issues)

        # Calculate bias score
        bias_score = self._calculate_bias_score(all_issues, report)

        # Group issues by category
        issues_by_category = {}
        for issue in all_issues:
            category = issue["category"]
            if category not in issues_by_category:
                issues_by_category[category] = []
            issues_by_category[category].append(issue)

        # Generate recommendations
        recommendations = self._generate_recommendations(issues_by_category)

        return {
            "bias_score": bias_score,
            "objectivity_score": 1 - bias_score,
            "total_issues": len(all_issues),
            "high_severity_issues": sum(1 for i in all_issues if i["severity"] == "high"),
            "medium_severity_issues": sum(1 for i in all_issues if i["severity"] == "medium"),
            "low_severity_issues": sum(1 for i in all_issues if i["severity"] == "low"),
            "issues_by_category": issues_by_category,
            "recommendations": recommendations,
            "passed": bias_score < 0.3,  # Pass if bias score under 30%
        }

    def _analyze_text(
        self,
        text: str,
        location: str,
    ) -> List[Dict[str, Any]]:
        """Analyze a text segment for bias."""
        issues = []

        for pattern in self.patterns:
            matches = pattern.find_matches(text)
            for match in matches:
                match["location"] = location
                issues.append(match)

        return issues

    def _analyze_section(
        self,
        section: ReportSection,
    ) -> List[Dict[str, Any]]:
        """Analyze a report section for bias."""
        issues = self._analyze_text(section.content, section.title)

        # Recursively analyze subsections
        for subsection in section.subsections:
            issues.extend(self._analyze_section(subsection))

        return issues

    def _calculate_bias_score(
        self,
        issues: List[Dict[str, Any]],
        report: ReportDocument,
    ) -> float:
        """Calculate overall bias score (0-1, lower is better)."""
        if not issues:
            return 0.0

        # Weight by severity
        severity_weights = {"high": 3, "medium": 2, "low": 1}
        weighted_issues = sum(
            severity_weights.get(i["severity"], 1) for i in issues
        )

        # Normalize by content length
        word_count = max(report.total_words, 1000)
        normalized_score = weighted_issues / (word_count / 500)

        return min(1.0, normalized_score)

    def _generate_recommendations(
        self,
        issues_by_category: Dict[str, List],
    ) -> List[str]:
        """Generate recommendations based on found issues."""
        recommendations = []

        if "promotional_language" in issues_by_category:
            recommendations.append(
                "Ersetzen Sie Superlative durch faktenbasierte Vergleiche mit Quellen."
            )

        if "unverified_claims" in issues_by_category:
            recommendations.append(
                "Belegen Sie allgemeine Behauptungen mit konkreten Quellen und Daten."
            )

        if "negative_framing" in issues_by_category:
            recommendations.append(
                "Vermeiden Sie pauschale negative Bewertungen von Wettbewerbern. "
                "Nutzen Sie stattdessen objektive Vergleichskriterien."
            )

        if "incomplete_analysis" in issues_by_category:
            recommendations.append(
                "Ergänzen Sie die Analyse um potenzielle Risiken und Herausforderungen."
            )

        if "speculation" in issues_by_category:
            recommendations.append(
                "Kennzeichnen Sie Prognosen als solche und geben Sie Unsicherheitsspannen an."
            )

        if "emotional_appeal" in issues_by_category:
            recommendations.append(
                "Ersetzen Sie emotionale Sprache durch sachliche Beschreibungen."
            )

        return recommendations


class BalanceChecker:
    """Checks for balanced representation in competitive analysis."""

    def check_competitor_balance(
        self,
        report: ReportDocument,
    ) -> Dict[str, Any]:
        """
        Check if competitors are represented in a balanced way.
        """
        # Extract competitor mentions
        competitor_mentions = {}
        positive_terms = ["Stärke", "Vorteil", "führend", "innovativ", "erfolgreich"]
        negative_terms = ["Schwäche", "Nachteil", "zurück", "veraltet", "Problem"]

        full_text = report.executive_summary + " ".join(
            s.content for s in report.sections
        )

        # Simple sentiment analysis per competitor
        # In production, this would use NLP for entity extraction
        lines = full_text.split('\n')

        balance_score = 0.7  # Default balanced
        warnings = []

        # Check for presence of SWOT-like analysis
        has_strengths = "Stärke" in full_text or "Vorteile" in full_text
        has_weaknesses = "Schwäche" in full_text or "Nachteile" in full_text
        has_opportunities = "Chance" in full_text or "Möglichkeit" in full_text
        has_threats = "Risiko" in full_text or "Bedrohung" in full_text

        if has_strengths and not has_weaknesses:
            warnings.append("Schwächen werden nicht ausreichend behandelt.")
            balance_score -= 0.1

        if has_opportunities and not has_threats:
            warnings.append("Risiken werden nicht ausreichend behandelt.")
            balance_score -= 0.1

        return {
            "balance_score": max(0.0, balance_score),
            "has_balanced_swot": all([
                has_strengths, has_weaknesses, has_opportunities, has_threats
            ]),
            "warnings": warnings,
        }
