"""
Editor Agent - Reviews and polishes report content.
Handles grammar checking, fact verification, consistency review, and style editing.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
import structlog

from .base import BaseAgent, AgentConfig
from models.workflow import (
    AgentRole,
    AgentTask,
    AgentResult,
    WorkflowState,
    QualityMetrics,
    ReportDocument,
)


logger = structlog.get_logger(__name__)


EDITOR_SYSTEM_PROMPT = """Du bist ein erfahrener Lektor für deutsche B2B-Fachpublikationen.
Deine Aufgabe ist es, Texte zu überprüfen, zu korrigieren und zu verbessern.

Deine Prüfbereiche:
1. Grammatik und Rechtschreibung
2. Stil und Ton (B2B-professionell)
3. Klarheit und Verständlichkeit
4. Faktengenauigkeit und Konsistenz
5. Struktur und logischer Fluss
6. Quellenverwendung und Zitierung

Qualitätsstandards:
- Fehlerfreie deutsche Sprache (Duden-konform)
- Formelle Sie-Form durchgehend
- Konsistente Terminologie
- Aktive, klare Formulierungen
- Angemessene Fachtermini

Bias-Prüfung:
- Unausgewogene Darstellung identifizieren
- Unbegründete Behauptungen markieren
- Fehlende Gegenargumente aufzeigen
- Übertriebene Superlative korrigieren

Ausgabeformat:
- Konkrete Korrekturen mit Begründung
- Verbesserungsvorschläge
- Qualitätsbewertung (0-100%)
- Kritische Probleme hervorheben

WICHTIG: Alle Überarbeitungen auf Deutsch. Höchste Sprachqualität erforderlich."""


class EditorAgent(BaseAgent):
    """
    Editor agent responsible for reviewing and polishing report content.
    Performs grammar checks, fact verification, and style improvements.
    """

    def __init__(self, language_tool=None):
        config = AgentConfig(
            role=AgentRole.EDITOR,
            name="Editor",
            description="Überprüft und verbessert Berichtsinhalte",
            system_prompt=EDITOR_SYSTEM_PROMPT,
            temperature=0.3,  # More precise for editing
            max_tokens=8192,
        )
        super().__init__(config)
        self.language_tool = language_tool

    async def execute(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> AgentResult:
        """Execute editing task based on task type."""
        await self.start_execution()

        try:
            task_handlers = {
                "grammar_check": self._check_grammar,
                "fact_check": self._check_facts,
                "consistency_check": self._check_consistency,
                "style_review": self._review_style,
                "bias_check": self._check_bias,
                "full_review": self._perform_full_review,
                "apply_corrections": self._apply_corrections,
            }

            handler = task_handlers.get(task.task_type)
            if not handler:
                raise ValueError(f"Unknown task type: {task.task_type}")

            output_data = await handler(task, state)
            return self._create_result(task, success=True, output_data=output_data)

        except Exception as e:
            return await self._handle_task_error(task, e)

    def _get_report_content(self, state: WorkflowState) -> str:
        """Extract full report content for review."""
        if not state.report_document:
            return ""

        report = state.report_document
        content_parts = [
            f"TITEL: {report.title}",
            f"\nEXECUTIVE SUMMARY:\n{report.executive_summary}",
        ]

        for section in report.sections:
            content_parts.append(f"\n\n## {section.title}\n{section.content}")

        return "\n".join(content_parts)

    async def _check_grammar(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Check grammar and spelling using LanguageTool and LLM."""
        content = self._get_report_content(state)
        if not content:
            return {"error": "Kein Inhalt zum Prüfen"}

        errors = []
        suggestions = []

        # Use LanguageTool if available
        if self.language_tool:
            lt_results = await self._check_with_language_tool(content)
            errors.extend(lt_results.get("errors", []))
            suggestions.extend(lt_results.get("suggestions", []))

        # LLM-based grammar check for complex issues
        prompt = f"""Prüfe den folgenden deutschen Text auf Grammatik- und Rechtschreibfehler:

{content[:5000]}

Identifiziere:
1. Grammatikfehler (Genus, Kasus, Konjugation, Syntax)
2. Rechtschreibfehler
3. Zeichensetzungsfehler
4. Stilistische Probleme (Wortwiederholungen, schwerfällige Sätze)

Für jeden Fehler, gib an:
- Fehlerart
- Originaler Text
- Korrigierter Text
- Begründung

Antworte im JSON-Format:
{{
    "grammar_errors": [
        {{
            "type": "Fehlerart",
            "original": "Originaltext",
            "corrected": "Korrektur",
            "reason": "Begründung"
        }}
    ],
    "spelling_errors": [...],
    "punctuation_errors": [...],
    "style_issues": [...],
    "error_count": 0,
    "quality_score": 0.0-1.0
}}"""

        response = await self._generate_response(prompt)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            llm_results = json.loads(response[json_start:json_end])

            errors.extend(llm_results.get("grammar_errors", []))
            errors.extend(llm_results.get("spelling_errors", []))

            return {
                "errors": errors,
                "suggestions": suggestions,
                "grammar_error_count": len(llm_results.get("grammar_errors", [])),
                "spelling_error_count": len(llm_results.get("spelling_errors", [])),
                "punctuation_error_count": len(llm_results.get("punctuation_errors", [])),
                "style_issues": llm_results.get("style_issues", []),
                "quality_score": llm_results.get("quality_score", 0.8),
            }
        except json.JSONDecodeError:
            return {
                "errors": errors,
                "suggestions": suggestions,
                "quality_score": 0.7,
            }

    async def _check_with_language_tool(self, text: str) -> Dict[str, Any]:
        """Check text with LanguageTool API."""
        # This would integrate with LanguageTool server
        # For now, return empty results
        return {"errors": [], "suggestions": []}

    async def _check_facts(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Verify factual accuracy of claims in the report."""
        content = self._get_report_content(state)
        if not content:
            return {"error": "Kein Inhalt zum Prüfen"}

        # Build reference context
        reference_context = ""
        if state.research_data:
            for stat in state.research_data.statistics[:10]:
                if isinstance(stat, dict):
                    reference_context += f"\n- {stat.get('metric', '')}: {stat.get('value', '')}"

        prompt = f"""Prüfe die faktische Genauigkeit des folgenden Berichts:

BERICHT (Auszug):
{content[:4000]}

VERFÜGBARE REFERENZDATEN:
{reference_context}

Identifiziere:
1. Unbelegte Behauptungen
2. Inkonsistente Zahlen
3. Potenziell veraltete Informationen
4. Fehlende Quellenverweise
5. Widersprüchliche Aussagen

Für jedes Problem:
- Zitat aus dem Text
- Art des Problems
- Empfohlene Korrektur/Klärung

Antworte im JSON-Format:
{{
    "fact_issues": [
        {{
            "quote": "Textstelle",
            "issue_type": "unbelegt/inkonsistent/veraltet/widersprüchlich",
            "description": "Problembeschreibung",
            "recommendation": "Empfehlung"
        }}
    ],
    "unverified_claims": ["Behauptung1", ...],
    "missing_citations": ["Stelle1", ...],
    "accuracy_score": 0.0-1.0,
    "critical_issues_count": 0
}}"""

        response = await self._generate_response(prompt)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            return {
                "fact_issues": [],
                "accuracy_score": 0.7,
                "critical_issues_count": 0,
            }

    async def _check_consistency(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Check for consistency across the report."""
        content = self._get_report_content(state)
        if not content:
            return {"error": "Kein Inhalt zum Prüfen"}

        prompt = f"""Prüfe die Konsistenz des folgenden Berichts:

{content[:5000]}

Prüfe auf:
1. Terminologische Konsistenz (gleiche Begriffe für gleiche Konzepte)
2. Zahlen-Konsistenz (gleiche Statistiken in verschiedenen Abschnitten)
3. Ton-Konsistenz (durchgehend B2B-professionell)
4. Format-Konsistenz (Datum, Zahlen, Abkürzungen)
5. Struktur-Konsistenz (Überschriftenhierarchie)
6. Logische Konsistenz (keine Widersprüche)

Für jede Inkonsistenz:
- Wo im Text
- Art der Inkonsistenz
- Korrekturempfehlung

Antworte im JSON-Format:
{{
    "terminology_issues": [
        {{"term1": "Begriff A", "term2": "Begriff B", "recommendation": "Vereinheitlichen zu..."}}
    ],
    "number_inconsistencies": [...],
    "tone_issues": [...],
    "format_issues": [...],
    "logical_contradictions": [...],
    "consistency_score": 0.0-1.0
}}"""

        response = await self._generate_response(prompt)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            return {
                "terminology_issues": [],
                "consistency_score": 0.8,
            }

    async def _review_style(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Review and improve writing style."""
        content = self._get_report_content(state)
        if not content:
            return {"error": "Kein Inhalt zum Prüfen"}

        style_guide = task.input_data.get("style", "b2b_professional")

        prompt = f"""Überprüfe den Schreibstil des folgenden B2B-Berichts:

{content[:4000]}

STIL-RICHTLINIEN: {style_guide}

Prüfe auf:
1. Angemessener B2B-Ton (professionell, nicht übertrieben formell)
2. Aktive vs. passive Formulierungen
3. Satzlänge und -komplexität
4. Absatzstruktur
5. Verwendung von Fachbegriffen
6. Lesbarkeit für Führungskräfte

Für jeden Verbesserungsvorschlag:
- Originale Stelle
- Vorgeschlagene Änderung
- Begründung

Antworte im JSON-Format:
{{
    "style_issues": [
        {{
            "original": "Originaltext",
            "suggestion": "Verbesserter Text",
            "reason": "Begründung",
            "priority": "hoch/mittel/niedrig"
        }}
    ],
    "overall_tone": "Beschreibung des Tons",
    "readability_score": 0.0-1.0,
    "improvements_summary": "Zusammenfassung der wichtigsten Verbesserungen"
}}"""

        response = await self._generate_response(prompt)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            return {
                "style_issues": [],
                "readability_score": 0.75,
            }

    async def _check_bias(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Check for bias and ensure balanced presentation."""
        content = self._get_report_content(state)
        if not content:
            return {"error": "Kein Inhalt zum Prüfen"}

        prompt = f"""Prüfe den folgenden Bericht auf Voreingenommenheit und einseitige Darstellung:

{content[:4000]}

Identifiziere:
1. Einseitige Darstellung von Wettbewerbern
2. Unbegründet positive/negative Bewertungen
3. Fehlende Gegenperspektiven
4. Übertriebene Superlative ("der beste", "einzigartig")
5. Versteckte Annahmen
6. Selektive Datenverwendung

Für jedes Bias-Problem:
- Textstelle
- Art des Bias
- Korrekturempfehlung

Antworte im JSON-Format:
{{
    "bias_issues": [
        {{
            "quote": "Textstelle",
            "bias_type": "Art des Bias",
            "severity": "hoch/mittel/niedrig",
            "recommendation": "Empfehlung für ausgewogenere Darstellung"
        }}
    ],
    "balanced_sections": ["Abschnitt1", ...],
    "needs_improvement": ["Abschnitt2", ...],
    "objectivity_score": 0.0-1.0
}}"""

        response = await self._generate_response(prompt)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            return {
                "bias_issues": [],
                "objectivity_score": 0.8,
            }

    async def _perform_full_review(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Perform comprehensive review of the report."""
        # Run all checks
        grammar_result = await self._check_grammar(task, state)
        fact_result = await self._check_facts(task, state)
        consistency_result = await self._check_consistency(task, state)
        style_result = await self._review_style(task, state)
        bias_result = await self._check_bias(task, state)

        # Calculate overall scores
        quality_metrics = QualityMetrics(
            language_quality_score=grammar_result.get("quality_score", 0.7),
            accuracy_score=fact_result.get("accuracy_score", 0.7),
            coherence_score=consistency_result.get("consistency_score", 0.8),
            grammar_errors=grammar_result.get("grammar_error_count", 0),
            spelling_errors=grammar_result.get("spelling_error_count", 0),
            fact_check_issues=[
                issue.get("description", str(issue))
                for issue in fact_result.get("fact_issues", [])
            ],
            bias_warnings=[
                issue.get("recommendation", str(issue))
                for issue in bias_result.get("bias_issues", [])
            ],
            improvement_suggestions=[
                issue.get("suggestion", str(issue))
                for issue in style_result.get("style_issues", [])[:10]
            ],
        )

        return {
            "grammar": grammar_result,
            "facts": fact_result,
            "consistency": consistency_result,
            "style": style_result,
            "bias": bias_result,
            "quality_metrics": quality_metrics.model_dump(),
            "overall_score": quality_metrics.overall_score(),
        }

    async def _apply_corrections(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Apply corrections to the report content."""
        corrections = task.input_data.get("corrections", [])
        section_title = task.input_data.get("section_title")

        if not corrections:
            return {"changes_made": 0}

        # Find the section to correct
        report = state.report_document
        if not report:
            return {"error": "Kein Bericht zum Korrigieren"}

        section_content = None
        for section in report.sections:
            if section.title == section_title:
                section_content = section.content
                break

        if not section_content:
            return {"error": f"Abschnitt '{section_title}' nicht gefunden"}

        # Apply corrections using LLM
        corrections_text = "\n".join([
            f"- Original: {c.get('original', '')} -> Korrektur: {c.get('corrected', '')}"
            for c in corrections[:20]
        ])

        prompt = f"""Wende die folgenden Korrekturen auf den Text an:

ORIGINALTEXT:
{section_content}

KORREKTUREN:
{corrections_text}

Gib den vollständig korrigierten Text zurück. Behalte die Formatierung bei."""

        corrected_content = await self._generate_response(prompt)

        return {
            "section_title": section_title,
            "corrected_content": corrected_content,
            "changes_made": len(corrections),
        }

    async def compile_quality_metrics(
        self,
        results: List[AgentResult],
        state: WorkflowState,
    ) -> QualityMetrics:
        """Compile editing results into QualityMetrics."""
        metrics = QualityMetrics(iteration_number=state.current_iteration)

        for result in results:
            if not result.success:
                continue

            data = result.output_data

            # Grammar scores
            if "quality_score" in data:
                metrics.language_quality_score = max(
                    metrics.language_quality_score,
                    data["quality_score"]
                )
            if "grammar_error_count" in data:
                metrics.grammar_errors += data["grammar_error_count"]
            if "spelling_error_count" in data:
                metrics.spelling_errors += data["spelling_error_count"]

            # Fact check scores
            if "accuracy_score" in data:
                metrics.accuracy_score = max(
                    metrics.accuracy_score,
                    data["accuracy_score"]
                )
            if "fact_issues" in data:
                for issue in data["fact_issues"]:
                    if isinstance(issue, dict):
                        metrics.fact_check_issues.append(
                            issue.get("description", str(issue))
                        )

            # Consistency scores
            if "consistency_score" in data:
                metrics.coherence_score = max(
                    metrics.coherence_score,
                    data["consistency_score"]
                )

            # Bias warnings
            if "bias_issues" in data:
                for issue in data["bias_issues"]:
                    if isinstance(issue, dict):
                        metrics.bias_warnings.append(
                            issue.get("recommendation", str(issue))
                        )

            # Style improvements
            if "style_issues" in data:
                for issue in data["style_issues"][:10]:
                    if isinstance(issue, dict):
                        metrics.improvement_suggestions.append(
                            issue.get("suggestion", str(issue))
                        )

            # Overall quality metrics from full review
            if "quality_metrics" in data:
                qm = data["quality_metrics"]
                metrics.language_quality_score = qm.get("language_quality_score", metrics.language_quality_score)
                metrics.accuracy_score = qm.get("accuracy_score", metrics.accuracy_score)
                metrics.coherence_score = qm.get("coherence_score", metrics.coherence_score)

        # Calculate completeness based on report structure
        if state.report_document:
            report = state.report_document
            expected_sections = 6  # Minimum expected sections
            actual_sections = len(report.sections)
            has_summary = len(report.executive_summary) > 100
            has_references = len(report.references) > 0

            completeness = 0.0
            completeness += min(1.0, actual_sections / expected_sections) * 0.6
            completeness += 0.2 if has_summary else 0.0
            completeness += 0.1 if has_references else 0.0
            completeness += 0.1 if report.total_words > 3000 else 0.05

            metrics.completeness_score = min(1.0, completeness)

        # Calculate source quality
        if state.research_data:
            sources = state.research_data.sources
            if sources:
                avg_relevance = sum(s.relevance_score for s in sources) / len(sources)
                verified_ratio = sum(1 for s in sources if s.verified) / len(sources)
                metrics.source_quality_score = (avg_relevance + verified_ratio) / 2

        # Determine if quality gate passed
        threshold = state.config.quality_threshold
        overall = metrics.overall_score()
        metrics.passed_quality_gate = (
            overall >= threshold and
            metrics.completeness_score >= 0.85 and
            len(metrics.fact_check_issues) < 5
        )

        return metrics
