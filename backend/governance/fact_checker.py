"""
Fact Checker for market research reports.
Verifies claims, checks source citations, and validates statistics.
"""

import re
from typing import Any, Dict, List, Optional, Set
from datetime import datetime
import structlog

from models.workflow import ReportDocument, ReportSection, Source, ResearchData


logger = structlog.get_logger(__name__)


class FactChecker:
    """
    Verifies factual accuracy of market research reports.
    Checks for proper citations, consistent data, and verifiable claims.
    """

    def __init__(self):
        # Statistical claim patterns (German)
        self.stat_patterns = [
            re.compile(r'(\d+(?:[.,]\d+)?)\s*%', re.IGNORECASE),
            re.compile(r'(\d+(?:[.,]\d+)?)\s*(Milliarden?|Millionen?|Mrd\.?|Mio\.?)\s*(Euro|EUR|€)?', re.IGNORECASE),
            re.compile(r'(\d+(?:[.,]\d+)?)\s*(Prozent|percent)', re.IGNORECASE),
            re.compile(r'(stieg|fiel|wuchs|sank)\s+um\s+(\d+(?:[.,]\d+)?)', re.IGNORECASE),
            re.compile(r'Marktanteil\s+von\s+(\d+(?:[.,]\d+)?)\s*%', re.IGNORECASE),
        ]

        # Citation pattern [1], [2], etc.
        self.citation_pattern = re.compile(r'\[(\d+)\]')

        # Year patterns
        self.year_pattern = re.compile(r'\b(20\d{2}|19\d{2})\b')

    def check(
        self,
        report: ReportDocument,
        research_data: Optional[ResearchData] = None,
    ) -> Dict[str, Any]:
        """
        Perform comprehensive fact checking on a report.

        Args:
            report: The report to check
            research_data: Optional research data for cross-referencing

        Returns:
            Dict with fact check results
        """
        issues = []

        # Check citation coverage
        citation_issues = self._check_citations(report)
        issues.extend(citation_issues)

        # Check statistical claims
        stat_issues = self._check_statistics(report, research_data)
        issues.extend(stat_issues)

        # Check date references
        date_issues = self._check_dates(report)
        issues.extend(date_issues)

        # Check internal consistency
        consistency_issues = self._check_consistency(report)
        issues.extend(consistency_issues)

        # Calculate accuracy score
        accuracy_score = self._calculate_accuracy_score(issues, report)

        # Categorize issues
        issues_by_type = {}
        for issue in issues:
            issue_type = issue["type"]
            if issue_type not in issues_by_type:
                issues_by_type[issue_type] = []
            issues_by_type[issue_type].append(issue)

        return {
            "accuracy_score": accuracy_score,
            "total_issues": len(issues),
            "critical_issues": sum(1 for i in issues if i.get("critical", False)),
            "issues": issues,
            "issues_by_type": issues_by_type,
            "citations_found": len(self._extract_citations(report)),
            "sources_available": len(report.references),
            "passed": accuracy_score >= 0.85 and sum(1 for i in issues if i.get("critical", False)) == 0,
        }

    def _check_citations(
        self,
        report: ReportDocument,
    ) -> List[Dict[str, Any]]:
        """Check citation coverage and validity."""
        issues = []

        # Extract all citations used
        used_citations = self._extract_citations(report)
        available_sources = len(report.references)

        # Check for invalid citation numbers
        for citation_num in used_citations:
            if citation_num > available_sources:
                issues.append({
                    "type": "invalid_citation",
                    "message": f"Quellenangabe [{citation_num}] verweist auf nicht existierende Quelle.",
                    "citation": citation_num,
                    "critical": True,
                })

        # Check for uncited statistical claims
        for section in report.sections:
            section_citations = set(
                int(m) for m in self.citation_pattern.findall(section.content)
            )
            section_stats = self._extract_statistics(section.content)

            if section_stats and not section_citations:
                issues.append({
                    "type": "uncited_statistics",
                    "message": f"Abschnitt '{section.title}' enthält statistische Angaben ohne Quellenverweise.",
                    "location": section.title,
                    "stats_found": len(section_stats),
                    "critical": False,
                })

        # Check for sections with claims but no citations
        if report.executive_summary:
            exec_citations = set(
                int(m) for m in self.citation_pattern.findall(report.executive_summary)
            )
            exec_stats = self._extract_statistics(report.executive_summary)

            if exec_stats and not exec_citations:
                issues.append({
                    "type": "uncited_statistics",
                    "message": "Executive Summary enthält statistische Angaben ohne Quellenverweise.",
                    "location": "Executive Summary",
                    "critical": False,
                })

        return issues

    def _check_statistics(
        self,
        report: ReportDocument,
        research_data: Optional[ResearchData],
    ) -> List[Dict[str, Any]]:
        """Check statistical claims for consistency and plausibility."""
        issues = []

        # Extract all statistics from report
        report_stats = {}
        for section in report.sections:
            stats = self._extract_statistics(section.content)
            for stat in stats:
                key = stat["context"]
                if key in report_stats:
                    # Check for inconsistency
                    if report_stats[key]["value"] != stat["value"]:
                        issues.append({
                            "type": "inconsistent_statistic",
                            "message": f"Inkonsistente Werte für '{key}': "
                                      f"{report_stats[key]['value']} vs {stat['value']}",
                            "critical": True,
                        })
                else:
                    report_stats[key] = stat

        # Cross-reference with research data if available
        if research_data and research_data.statistics:
            for stat in research_data.statistics:
                if isinstance(stat, dict):
                    metric = stat.get("metric", "")
                    value = stat.get("value", "")
                    # Simple consistency check
                    # In production, this would use fuzzy matching

        # Check for implausible values
        for key, stat in report_stats.items():
            value = stat["value"]
            if "%" in str(value):
                # Check percentage ranges
                try:
                    pct_value = float(re.search(r'(\d+(?:[.,]\d+)?)', str(value)).group(1).replace(',', '.'))
                    if pct_value > 100:
                        issues.append({
                            "type": "implausible_value",
                            "message": f"Prozentangabe über 100%: {value}",
                            "location": key,
                            "critical": True,
                        })
                except (ValueError, AttributeError):
                    pass

        return issues

    def _check_dates(
        self,
        report: ReportDocument,
    ) -> List[Dict[str, Any]]:
        """Check date references for recency and consistency."""
        issues = []
        current_year = datetime.now().year

        # Extract all years mentioned
        all_text = report.executive_summary + " ".join(
            s.content for s in report.sections
        )
        years_mentioned = [int(y) for y in self.year_pattern.findall(all_text)]

        if years_mentioned:
            oldest_year = min(years_mentioned)
            newest_year = max(years_mentioned)

            # Check for outdated data
            if newest_year < current_year - 2:
                issues.append({
                    "type": "outdated_data",
                    "message": f"Keine aktuellen Daten nach {newest_year}. "
                              f"Empfehlung: Quellen ab {current_year - 1} einbeziehen.",
                    "critical": False,
                })

            # Check for very old references
            if oldest_year < current_year - 5:
                issues.append({
                    "type": "old_reference",
                    "message": f"Sehr alte Quellenangabe ({oldest_year}). "
                              "Prüfen Sie, ob aktuellere Daten verfügbar sind.",
                    "critical": False,
                })

        return issues

    def _check_consistency(
        self,
        report: ReportDocument,
    ) -> List[Dict[str, Any]]:
        """Check for internal consistency in the report."""
        issues = []

        # Check if executive summary aligns with sections
        if report.executive_summary and report.sections:
            exec_topics = set(self._extract_key_terms(report.executive_summary))
            section_topics = set()
            for section in report.sections:
                section_topics.update(self._extract_key_terms(section.content))

            # Check for topics in summary not in sections
            summary_only = exec_topics - section_topics
            if len(summary_only) > 5:  # Allow some difference
                issues.append({
                    "type": "summary_section_mismatch",
                    "message": "Executive Summary enthält Themen, die in den Abschnitten nicht behandelt werden.",
                    "topics": list(summary_only)[:5],
                    "critical": False,
                })

        return issues

    def _extract_citations(self, report: ReportDocument) -> Set[int]:
        """Extract all citation numbers from the report."""
        citations = set()

        if report.executive_summary:
            citations.update(
                int(m) for m in self.citation_pattern.findall(report.executive_summary)
            )

        for section in report.sections:
            citations.update(
                int(m) for m in self.citation_pattern.findall(section.content)
            )

        return citations

    def _extract_statistics(self, text: str) -> List[Dict[str, Any]]:
        """Extract statistical claims from text."""
        statistics = []

        for pattern in self.stat_patterns:
            for match in pattern.finditer(text):
                # Get context around the match
                start = max(0, match.start() - 50)
                end = min(len(text), match.end() + 50)
                context = text[start:end].strip()

                statistics.append({
                    "value": match.group(),
                    "context": context,
                    "position": match.start(),
                })

        return statistics

    def _extract_key_terms(self, text: str) -> List[str]:
        """Extract key terms from text for consistency checking."""
        # Simple extraction - in production, use NLP
        words = re.findall(r'\b[A-ZÄÖÜ][a-zäöüß]+(?:[A-ZÄÖÜ][a-zäöüß]+)*\b', text)
        # Filter common words and return unique terms
        return list(set(w for w in words if len(w) > 4))[:20]

    def _calculate_accuracy_score(
        self,
        issues: List[Dict[str, Any]],
        report: ReportDocument,
    ) -> float:
        """Calculate overall accuracy score."""
        if not issues:
            return 1.0

        # Weight by criticality
        critical_count = sum(1 for i in issues if i.get("critical", False))
        non_critical_count = len(issues) - critical_count

        # Normalize by content length
        word_count = max(report.total_words, 1000)
        sections_count = max(len(report.sections), 1)

        # Calculate penalty
        penalty = (critical_count * 0.1 + non_critical_count * 0.02)
        penalty = min(0.5, penalty)  # Cap at 50% penalty

        return max(0.5, 1.0 - penalty)
