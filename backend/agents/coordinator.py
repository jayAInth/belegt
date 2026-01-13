"""
Coordinator Agent - Master orchestrator for the multi-agent workflow.
Manages task delegation, parallel execution, and quality gates.
"""

import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional
import structlog

from .base import BaseAgent, AgentConfig
from models.workflow import (
    AgentRole,
    AgentTask,
    AgentResult,
    WorkflowState,
    WorkflowStatus,
    QualityMetrics,
)


logger = structlog.get_logger(__name__)


COORDINATOR_SYSTEM_PROMPT = """Du bist der Koordinator-Agent für ein B2B-Marktforschungssystem.
Deine Aufgabe ist es, den gesamten Workflow zu orchestrieren und die Qualität sicherzustellen.

Deine Verantwortlichkeiten:
1. Analysiere eingehende Forschungsthemen und plane die Recherchestrategie
2. Delegiere Aufgaben an spezialisierte Agenten (Researcher, Analyst, Writer, Editor)
3. Überwache den Fortschritt und die Qualität der Ergebnisse
4. Entscheide über Iterationen basierend auf Qualitätsmetriken
5. Koordiniere parallele Ausführung wo möglich
6. Stelle GDPR-Konformität sicher

Qualitätskriterien:
- Vollständigkeit: 95% aller relevanten Aspekte abgedeckt
- Genauigkeit: 93% faktische Korrektheit
- Kohärenz: Logischer Aufbau und Argumentationsfluss
- Sprachqualität: Natives Deutsch auf B2B-Niveau

Entscheidungsregeln für Iterationen:
- Mindestens 2 Iterationen durchführen
- Maximal 4 Iterationen erlaubt
- Iteration beenden wenn Qualitätsschwelle erreicht
- Spezifisches Feedback für Verbesserungen geben"""


class CoordinatorAgent(BaseAgent):
    """
    Master coordinator agent that orchestrates the entire workflow.
    Delegates tasks to specialized agents and manages quality gates.
    """

    def __init__(self):
        config = AgentConfig(
            role=AgentRole.COORDINATOR,
            name="Coordinator",
            description="Orchestriert den B2B-Marktforschungs-Workflow",
            system_prompt=COORDINATOR_SYSTEM_PROMPT,
            temperature=0.4,  # More deterministic for coordination
            max_tokens=4096,
        )
        super().__init__(config)

    async def execute(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> AgentResult:
        """
        Execute coordination task based on task type.
        """
        await self.start_execution()

        try:
            task_handlers = {
                "plan_workflow": self._plan_workflow,
                "evaluate_quality": self._evaluate_quality,
                "decide_iteration": self._decide_iteration,
                "finalize_report": self._finalize_report,
            }

            handler = task_handlers.get(task.task_type)
            if not handler:
                raise ValueError(f"Unknown task type: {task.task_type}")

            output_data = await handler(task, state)
            return self._create_result(task, success=True, output_data=output_data)

        except Exception as e:
            return await self._handle_task_error(task, e)

    async def _plan_workflow(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """
        Plan the research workflow based on the topic.
        Returns a structured plan with tasks for each agent.
        """
        topic = state.config.topic
        config = state.config

        prompt = f"""Analysiere das folgende B2B-Forschungsthema und erstelle einen strukturierten Arbeitsplan:

THEMA: {topic}

KONFIGURATION:
- Zielseiten: {config.target_pages}
- SWOT-Analyse: {'Ja' if config.include_swot else 'Nein'}
- Wettbewerbsanalyse: {'Ja' if config.include_competitor_analysis else 'Nein'}
- Markttrends: {'Ja' if config.include_market_trends else 'Nein'}
- Empfehlungen: {'Ja' if config.include_recommendations else 'Nein'}
- Geografischer Fokus: {config.geographic_focus}
- Fokus-Unternehmen: {', '.join(config.focus_companies) if config.focus_companies else 'Keine spezifischen'}
- Branche: {config.industry_vertical or 'Nicht spezifiziert'}

Erstelle einen Plan mit:
1. Hauptrecherchefragen (mindestens 5)
2. Suchbegriffe für die Recherche (mindestens 10, auf Deutsch und Englisch)
3. Zu analysierende Aspekte
4. Berichtssektionen mit geschätzter Länge
5. Potenzielle Datenquellen

Antworte im JSON-Format:
{{
    "research_questions": ["Frage1", "Frage2", ...],
    "search_terms": {{"de": ["Begriff1", ...], "en": ["Term1", ...]}},
    "analysis_aspects": ["Aspekt1", ...],
    "report_sections": [
        {{"title": "Titel", "estimated_words": 500, "priority": 1}}
    ],
    "data_sources": ["Quelle1", ...]
}}"""

        response = await self._generate_response(prompt)

        # Parse the response
        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            plan = json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            # Fallback plan
            plan = self._create_fallback_plan(topic, config)

        return {
            "workflow_plan": plan,
            "estimated_research_tasks": len(plan.get("search_terms", {}).get("de", [])),
            "estimated_sections": len(plan.get("report_sections", [])),
        }

    def _create_fallback_plan(self, topic: str, config) -> Dict[str, Any]:
        """Create a fallback plan if LLM parsing fails."""
        return {
            "research_questions": [
                f"Was ist der aktuelle Marktstand für {topic}?",
                f"Wer sind die Hauptwettbewerber im Bereich {topic}?",
                f"Welche Trends prägen den Markt für {topic}?",
                f"Welche Chancen und Risiken gibt es im Bereich {topic}?",
                f"Welche Empfehlungen ergeben sich für {topic}?",
            ],
            "search_terms": {
                "de": [topic, f"{topic} Deutschland", f"{topic} Marktanalyse"],
                "en": [topic, f"{topic} Germany", f"{topic} market analysis"],
            },
            "analysis_aspects": [
                "Marktgröße und Wachstum",
                "Wettbewerbslandschaft",
                "Technologietrends",
                "Regulatorisches Umfeld",
                "Kundenanforderungen",
            ],
            "report_sections": [
                {"title": "Executive Summary", "estimated_words": 300, "priority": 1},
                {"title": "Marktübersicht", "estimated_words": 800, "priority": 2},
                {"title": "Wettbewerbsanalyse", "estimated_words": 1000, "priority": 3},
                {"title": "Markttrends", "estimated_words": 600, "priority": 4},
                {"title": "SWOT-Analyse", "estimated_words": 500, "priority": 5},
                {"title": "Empfehlungen", "estimated_words": 400, "priority": 6},
            ],
            "data_sources": [
                "Unternehmenswebseiten",
                "Branchenberichte",
                "Pressemitteilungen",
                "Fachpublikationen",
            ],
        }

    async def _evaluate_quality(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """
        Evaluate the quality of the current report state.
        Returns quality metrics and improvement suggestions.
        """
        report = state.report_document
        if not report:
            return {"error": "No report document to evaluate"}

        # Build content summary for evaluation
        content_summary = f"""
BERICHT: {report.title}
SEITEN: {report.total_pages}
WÖRTER: {report.total_words}
QUELLEN: {len(report.references)}

EXECUTIVE SUMMARY:
{report.executive_summary[:500]}...

SEKTIONEN:
"""
        for section in report.sections[:5]:  # First 5 sections
            content_summary += f"\n- {section.title}: {section.word_count} Wörter"

        prompt = f"""Bewerte die Qualität des folgenden B2B-Marktforschungsberichts:

{content_summary}

KONFIGURATION:
- Zielseiten: {state.config.target_pages}
- SWOT enthalten: {'Ja' if state.config.include_swot else 'Nein'}
- Wettbewerbsanalyse enthalten: {'Ja' if state.config.include_competitor_analysis else 'Nein'}

Bewerte auf einer Skala von 0.0 bis 1.0:
1. Vollständigkeit (completeness_score): Sind alle geforderten Aspekte abgedeckt?
2. Kohärenz (coherence_score): Ist der Aufbau logisch und konsistent?
3. Quellqualität (source_quality_score): Sind die Quellen relevant und zuverlässig?

Identifiziere:
- Fehlende Aspekte
- Verbesserungsvorschläge
- Potenzielle Bias-Probleme

Antworte im JSON-Format:
{{
    "completeness_score": 0.0-1.0,
    "coherence_score": 0.0-1.0,
    "source_quality_score": 0.0-1.0,
    "missing_aspects": ["Aspekt1", ...],
    "improvement_suggestions": ["Vorschlag1", ...],
    "bias_warnings": ["Warnung1", ...]
}}"""

        response = await self._generate_response(prompt)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            evaluation = json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            evaluation = {
                "completeness_score": 0.7,
                "coherence_score": 0.7,
                "source_quality_score": 0.7,
                "missing_aspects": [],
                "improvement_suggestions": ["Allgemeine Überarbeitung empfohlen"],
                "bias_warnings": [],
            }

        return evaluation

    async def _decide_iteration(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """
        Decide whether to continue iterating or finalize the report.
        """
        current_iteration = state.current_iteration
        quality = state.quality_metrics

        if not quality:
            return {
                "continue_iterating": True,
                "reason": "Keine Qualitätsmetriken verfügbar",
                "focus_areas": ["Vollständige Bewertung durchführen"],
            }

        overall_score = quality.overall_score()

        # Decision logic
        if current_iteration < state.config.min_iterations:
            continue_iterating = True
            reason = f"Mindestiterationen ({state.config.min_iterations}) noch nicht erreicht"
        elif current_iteration >= state.config.max_iterations:
            continue_iterating = False
            reason = f"Maximale Iterationen ({state.config.max_iterations}) erreicht"
        elif overall_score >= state.config.quality_threshold:
            continue_iterating = False
            reason = f"Qualitätsschwelle ({state.config.quality_threshold}) erreicht"
        else:
            continue_iterating = True
            reason = f"Qualität ({overall_score:.2f}) unter Schwelle ({state.config.quality_threshold})"

        # Determine focus areas for next iteration
        focus_areas = []
        if quality.completeness_score < 0.9:
            focus_areas.append("Vollständigkeit verbessern")
        if quality.accuracy_score < 0.9:
            focus_areas.append("Faktische Genauigkeit prüfen")
        if quality.coherence_score < 0.9:
            focus_areas.append("Kohärenz und Struktur verbessern")
        if quality.language_quality_score < 0.9:
            focus_areas.append("Sprachqualität optimieren")
        if quality.bias_warnings:
            focus_areas.append("Bias-Probleme beheben")

        return {
            "continue_iterating": continue_iterating,
            "reason": reason,
            "current_score": overall_score,
            "threshold": state.config.quality_threshold,
            "focus_areas": focus_areas,
            "iteration_number": current_iteration,
        }

    async def _finalize_report(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """
        Finalize the report for PDF generation.
        """
        report = state.report_document
        if not report:
            return {"error": "No report to finalize"}

        report.calculate_totals()

        return {
            "report_id": report.id,
            "title": report.title,
            "total_pages": report.total_pages,
            "total_words": report.total_words,
            "sections_count": len(report.sections),
            "references_count": len(report.references),
            "ready_for_pdf": True,
        }

    async def create_research_tasks(
        self,
        state: WorkflowState,
        plan: Dict[str, Any],
    ) -> List[AgentTask]:
        """
        Create research tasks based on the workflow plan.
        """
        tasks = []
        search_terms = plan.get("search_terms", {})

        # German search tasks
        for i, term in enumerate(search_terms.get("de", [])[:5]):
            tasks.append(AgentTask(
                agent_role=AgentRole.RESEARCHER,
                task_type="web_search",
                description=f"Suche nach: {term}",
                input_data={
                    "query": term,
                    "language": "de",
                    "max_results": 10,
                },
                priority=5 - min(i, 4),
            ))

        # English search tasks (lower priority)
        for i, term in enumerate(search_terms.get("en", [])[:3]):
            tasks.append(AgentTask(
                agent_role=AgentRole.RESEARCHER,
                task_type="web_search",
                description=f"Search for: {term}",
                input_data={
                    "query": term,
                    "language": "en",
                    "max_results": 5,
                },
                priority=3 - min(i, 2),
            ))

        return tasks

    async def create_analysis_tasks(
        self,
        state: WorkflowState,
    ) -> List[AgentTask]:
        """
        Create analysis tasks based on research data.
        """
        tasks = []

        if state.config.include_competitor_analysis:
            tasks.append(AgentTask(
                agent_role=AgentRole.ANALYST,
                task_type="competitor_analysis",
                description="Wettbewerbsanalyse durchführen",
                input_data={"research_data": True},
                priority=5,
            ))

        if state.config.include_market_trends:
            tasks.append(AgentTask(
                agent_role=AgentRole.ANALYST,
                task_type="trend_analysis",
                description="Markttrends analysieren",
                input_data={"research_data": True},
                priority=4,
            ))

        if state.config.include_swot:
            tasks.append(AgentTask(
                agent_role=AgentRole.ANALYST,
                task_type="swot_analysis",
                description="SWOT-Analyse erstellen",
                input_data={"research_data": True},
                priority=3,
            ))

        return tasks

    async def create_writing_tasks(
        self,
        state: WorkflowState,
        plan: Dict[str, Any],
    ) -> List[AgentTask]:
        """
        Create writing tasks based on analysis results.
        """
        tasks = []
        sections = plan.get("report_sections", [])

        for section in sections:
            tasks.append(AgentTask(
                agent_role=AgentRole.WRITER,
                task_type="write_section",
                description=f"Sektion schreiben: {section['title']}",
                input_data={
                    "section_title": section["title"],
                    "target_words": section.get("estimated_words", 500),
                },
                priority=section.get("priority", 5),
            ))

        # Executive summary task
        tasks.append(AgentTask(
            agent_role=AgentRole.WRITER,
            task_type="write_executive_summary",
            description="Executive Summary schreiben",
            input_data={"target_words": 300},
            priority=1,
        ))

        return tasks

    async def create_editing_tasks(
        self,
        state: WorkflowState,
    ) -> List[AgentTask]:
        """
        Create editing tasks for report review.
        """
        tasks = []

        tasks.append(AgentTask(
            agent_role=AgentRole.EDITOR,
            task_type="grammar_check",
            description="Grammatik- und Rechtschreibprüfung",
            input_data={"language": "de"},
            priority=5,
        ))

        tasks.append(AgentTask(
            agent_role=AgentRole.EDITOR,
            task_type="fact_check",
            description="Faktenprüfung durchführen",
            input_data={},
            priority=4,
        ))

        tasks.append(AgentTask(
            agent_role=AgentRole.EDITOR,
            task_type="consistency_check",
            description="Konsistenzprüfung",
            input_data={},
            priority=3,
        ))

        tasks.append(AgentTask(
            agent_role=AgentRole.EDITOR,
            task_type="style_review",
            description="Stilistische Überarbeitung",
            input_data={"style": "b2b_professional"},
            priority=2,
        ))

        return tasks
