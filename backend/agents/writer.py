"""
Writer Agent - Creates professional B2B report content in German.
Generates structured sections with proper citations and B2B tone.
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
    ReportDocument,
    ReportSection,
    Source,
)


logger = structlog.get_logger(__name__)


WRITER_SYSTEM_PROMPT = """Du bist ein professioneller B2B-Autor für deutsche Marktforschungsberichte.
Deine Aufgabe ist es, hochwertige, informative Inhalte für Entscheidungsträger zu erstellen.

Schreibstil:
- Professionell und sachlich
- Formelle Anrede (Sie-Form)
- Klare, präzise Formulierungen
- Aktive Sprache bevorzugen
- Fachterminologie angemessen verwenden

Strukturanforderungen:
- Klare Überschriften und Unterüberschriften
- Logischer Aufbau mit rotem Faden
- Absätze von 3-5 Sätzen
- Aufzählungen für Listen und Fakten
- Quellenverweise im Text [1], [2], etc.

Inhaltliche Qualität:
- Datenbasierte Aussagen
- Ausgewogene Darstellung
- Handlungsorientierte Empfehlungen
- Praxisrelevante Beispiele
- Deutsche Marktrealitäten berücksichtigen

Format-Konventionen:
- Datum: TT.MM.JJJJ
- Zahlen: 1.000,00 € (deutsche Formatierung)
- Prozent: 15,5 %
- Abkürzungen: Beim ersten Auftreten ausschreiben

WICHTIG: Alle Texte auf Deutsch. Native Sprachqualität erforderlich."""


class WriterAgent(BaseAgent):
    """
    Writer agent responsible for creating professional B2B report content.
    Generates sections, executive summary, and manages citations.
    """

    def __init__(self):
        config = AgentConfig(
            role=AgentRole.WRITER,
            name="Writer",
            description="Erstellt professionelle B2B-Berichtsinhalte",
            system_prompt=WRITER_SYSTEM_PROMPT,
            temperature=0.7,  # More creative for writing
            max_tokens=8192,
        )
        super().__init__(config)

    async def execute(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> AgentResult:
        """Execute writing task based on task type."""
        await self.start_execution()

        try:
            task_handlers = {
                "write_section": self._write_section,
                "write_executive_summary": self._write_executive_summary,
                "write_introduction": self._write_introduction,
                "write_conclusion": self._write_conclusion,
                "write_recommendations": self._write_recommendations,
                "revise_section": self._revise_section,
                "write_full_report": self._write_full_report,
            }

            handler = task_handlers.get(task.task_type)
            if not handler:
                raise ValueError(f"Unknown task type: {task.task_type}")

            output_data = await handler(task, state)
            return self._create_result(task, success=True, output_data=output_data)

        except Exception as e:
            return await self._handle_task_error(task, e)

    def _build_analysis_context(self, state: WorkflowState) -> str:
        """Build context string from analysis results."""
        parts = [f"THEMA: {state.config.topic}"]

        if state.research_data:
            rd = state.research_data
            if rd.key_findings:
                parts.append("\nSCHLÜSSELERKENNTNISSE:")
                for finding in rd.key_findings[:10]:
                    parts.append(f"- {finding}")

            if rd.statistics:
                parts.append("\nSTATISTIKEN:")
                for stat in rd.statistics[:8]:
                    if isinstance(stat, dict):
                        parts.append(f"- {stat.get('metric', '')}: {stat.get('value', '')}")

        if state.analysis_result:
            ar = state.analysis_result
            if ar.market_overview:
                parts.append(f"\nMARKTÜBERSICHT:\n{ar.market_overview[:500]}...")

            if ar.key_trends:
                parts.append("\nHAUPTTRENDS:")
                for trend in ar.key_trends[:5]:
                    parts.append(f"- {trend}")

            if ar.swot_analysis:
                parts.append("\nSWOT-ANALYSE:")
                for key, values in ar.swot_analysis.items():
                    if values:
                        parts.append(f"  {key.upper()}: {', '.join(values[:3])}")

            if ar.recommendations:
                parts.append("\nEMPFEHLUNGEN:")
                for rec in ar.recommendations[:5]:
                    parts.append(f"- {rec}")

        return "\n".join(parts)

    def _build_sources_context(self, state: WorkflowState) -> str:
        """Build sources list for citations."""
        if not state.research_data or not state.research_data.sources:
            return ""

        sources = state.research_data.sources[:20]
        source_list = ["VERFÜGBARE QUELLEN:"]
        for i, source in enumerate(sources, 1):
            source_list.append(f"[{i}] {source.title} - {source.domain}")

        return "\n".join(source_list)

    async def _write_section(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Write a single report section."""
        section_title = task.input_data.get("section_title", "Abschnitt")
        target_words = task.input_data.get("target_words", 500)

        context = self._build_analysis_context(state)
        sources = self._build_sources_context(state)

        prompt = f"""Schreibe den Abschnitt "{section_title}" für einen B2B-Marktforschungsbericht.

KONTEXT:
{context}

{sources}

ANFORDERUNGEN:
- Zielumfang: ca. {target_words} Wörter
- Professioneller B2B-Stil
- Quellenverweise mit [1], [2], etc. einfügen
- Klare Unterüberschriften verwenden
- Faktenbasiert mit Daten aus dem Kontext

STRUKTUR:
1. Einleitender Absatz
2. Hauptinhalt mit Unterabschnitten
3. Zusammenfassung/Überleitung

Schreibe den vollständigen Abschnitt:"""

        content = await self._generate_response(prompt, max_tokens=target_words * 3)

        # Count words
        word_count = len(content.split())

        # Extract cited sources
        import re
        citations = re.findall(r'\[(\d+)\]', content)
        unique_citations = list(set(citations))

        return {
            "section_title": section_title,
            "content": content,
            "word_count": word_count,
            "citations": unique_citations,
            "target_words": target_words,
            "achieved_ratio": word_count / target_words if target_words > 0 else 0,
        }

    async def _write_executive_summary(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Write the executive summary."""
        target_words = task.input_data.get("target_words", 300)
        context = self._build_analysis_context(state)

        prompt = f"""Schreibe eine Executive Summary für den B2B-Marktforschungsbericht.

THEMA: {state.config.topic}

KONTEXT:
{context}

ANFORDERUNGEN:
- Zielumfang: ca. {target_words} Wörter
- Kernaussagen in 3-5 Absätzen
- Wichtigste Erkenntnisse zuerst
- Handlungsempfehlungen am Ende
- Für C-Level und Entscheider geschrieben

STRUKTUR:
1. Marktüberblick (1-2 Sätze)
2. Schlüsselerkenntnisse (2-3 Punkte)
3. Wettbewerbssituation (1-2 Sätze)
4. Hauptchancen und -risiken
5. Zentrale Empfehlungen

Schreibe die Executive Summary:"""

        content = await self._generate_response(prompt, max_tokens=target_words * 2)

        return {
            "section_title": "Executive Summary",
            "content": content,
            "word_count": len(content.split()),
        }

    async def _write_introduction(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Write the report introduction."""
        target_words = task.input_data.get("target_words", 400)

        prompt = f"""Schreibe eine Einleitung für den B2B-Marktforschungsbericht.

THEMA: {state.config.topic}
GEOGRAFISCHER FOKUS: {state.config.geographic_focus}
BRANCHE: {state.config.industry_vertical or 'Branchenübergreifend'}

ANFORDERUNGEN:
- Zielumfang: ca. {target_words} Wörter
- Kontext und Relevanz des Themas
- Zielsetzung der Analyse
- Methodik kurz erläutern
- Aufbau des Berichts skizzieren

Schreibe die Einleitung:"""

        content = await self._generate_response(prompt, max_tokens=target_words * 2)

        return {
            "section_title": "Einleitung",
            "content": content,
            "word_count": len(content.split()),
        }

    async def _write_conclusion(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Write the report conclusion."""
        target_words = task.input_data.get("target_words", 400)
        context = self._build_analysis_context(state)

        prompt = f"""Schreibe den Schlussabschnitt für den B2B-Marktforschungsbericht.

THEMA: {state.config.topic}

KONTEXT:
{context}

ANFORDERUNGEN:
- Zielumfang: ca. {target_words} Wörter
- Zusammenfassung der Haupterkenntnisse
- Strategische Implikationen
- Ausblick und Zukunftsperspektiven
- Abschließende Empfehlung

Schreibe den Schluss:"""

        content = await self._generate_response(prompt, max_tokens=target_words * 2)

        return {
            "section_title": "Fazit und Ausblick",
            "content": content,
            "word_count": len(content.split()),
        }

    async def _write_recommendations(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Write strategic recommendations section."""
        target_words = task.input_data.get("target_words", 500)
        context = self._build_analysis_context(state)

        prompt = f"""Schreibe den Empfehlungsabschnitt für den B2B-Marktforschungsbericht.

THEMA: {state.config.topic}

KONTEXT:
{context}

ANFORDERUNGEN:
- Zielumfang: ca. {target_words} Wörter
- Konkrete, umsetzbare Empfehlungen
- Priorisierung nach Wichtigkeit
- Zeitliche Staffelung (kurz-, mittel-, langfristig)
- Ressourcen- und Risikobewertung

FORMAT:
- Nummerierte Empfehlungen
- Für jede Empfehlung: Was, Warum, Wie, Wann
- Kritische Erfolgsfaktoren
- Nächste Schritte

Schreibe die Empfehlungen:"""

        content = await self._generate_response(prompt, max_tokens=target_words * 2)

        return {
            "section_title": "Strategische Empfehlungen",
            "content": content,
            "word_count": len(content.split()),
        }

    async def _revise_section(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Revise an existing section based on feedback."""
        section_title = task.input_data.get("section_title")
        original_content = task.input_data.get("content", "")
        feedback = task.input_data.get("feedback", [])
        focus_areas = task.input_data.get("focus_areas", [])

        prompt = f"""Überarbeite den folgenden Berichtsabschnitt basierend auf dem Feedback:

ABSCHNITT: {section_title}

ORIGINALER TEXT:
{original_content}

FEEDBACK:
{chr(10).join(f'- {f}' for f in feedback)}

FOKUSGEBIETE FÜR VERBESSERUNG:
{chr(10).join(f'- {f}' for f in focus_areas)}

ANFORDERUNGEN:
- Behebe alle genannten Probleme
- Behalte gute Elemente bei
- Verbessere Klarheit und Struktur
- Stelle Faktenkonsistenz sicher
- Optimiere B2B-Sprachstil

Schreibe den überarbeiteten Abschnitt:"""

        content = await self._generate_response(prompt, max_tokens=len(original_content.split()) * 3)

        return {
            "section_title": section_title,
            "content": content,
            "word_count": len(content.split()),
            "revision": True,
            "feedback_addressed": feedback,
        }

    async def _write_full_report(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Write a complete report draft."""
        sections_to_write = task.input_data.get("sections", [
            {"title": "Einleitung", "words": 400},
            {"title": "Marktübersicht", "words": 800},
            {"title": "Wettbewerbsanalyse", "words": 1000},
            {"title": "Markttrends", "words": 600},
            {"title": "SWOT-Analyse", "words": 500},
            {"title": "Strategische Empfehlungen", "words": 600},
            {"title": "Fazit und Ausblick", "words": 400},
        ])

        written_sections = []

        for section_config in sections_to_write:
            section_task = AgentTask(
                agent_role=AgentRole.WRITER,
                task_type="write_section",
                description=f"Schreibe: {section_config['title']}",
                input_data={
                    "section_title": section_config["title"],
                    "target_words": section_config["words"],
                }
            )
            result = await self._write_section(section_task, state)
            written_sections.append(result)

        # Write executive summary
        exec_task = AgentTask(
            agent_role=AgentRole.WRITER,
            task_type="write_executive_summary",
            description="Executive Summary schreiben",
            input_data={"target_words": 300}
        )
        executive_summary = await self._write_executive_summary(exec_task, state)

        total_words = sum(s["word_count"] for s in written_sections)
        total_words += executive_summary["word_count"]

        return {
            "executive_summary": executive_summary,
            "sections": written_sections,
            "total_words": total_words,
            "sections_count": len(written_sections),
        }

    async def compile_report_document(
        self,
        results: List[AgentResult],
        state: WorkflowState,
    ) -> ReportDocument:
        """Compile writing results into a ReportDocument."""
        topic = state.config.topic

        # Generate title
        title = await self._generate_report_title(topic)

        report = ReportDocument(
            title=title,
            subtitle=f"Marktforschungsbericht - {state.config.geographic_focus}",
            language="de",
        )

        section_order = 0
        for result in results:
            if not result.success:
                continue

            data = result.output_data

            # Handle executive summary
            if "executive_summary" in data:
                exec_data = data["executive_summary"]
                report.executive_summary = exec_data.get("content", "")

            # Handle individual sections
            if "content" in data and "section_title" in data:
                section = ReportSection(
                    title=data["section_title"],
                    content=data["content"],
                    order=section_order,
                    word_count=data.get("word_count", len(data["content"].split())),
                    sources_cited=data.get("citations", []),
                )
                report.sections.append(section)
                section_order += 1

            # Handle full report with multiple sections
            if "sections" in data:
                for section_data in data["sections"]:
                    section = ReportSection(
                        title=section_data["section_title"],
                        content=section_data["content"],
                        order=section_order,
                        word_count=section_data.get("word_count", 0),
                        sources_cited=section_data.get("citations", []),
                    )
                    report.sections.append(section)
                    section_order += 1

        # Add references from research
        if state.research_data and state.research_data.sources:
            report.references = state.research_data.sources[:30]

        # Calculate totals
        report.calculate_totals()

        return report

    async def _generate_report_title(self, topic: str) -> str:
        """Generate a professional report title."""
        prompt = f"""Erstelle einen professionellen Titel für einen B2B-Marktforschungsbericht zum Thema:

"{topic}"

Anforderungen:
- Klar und prägnant (max. 10 Wörter)
- Professioneller B2B-Stil
- Auf Deutsch

Antworte NUR mit dem Titel, ohne Anführungszeichen:"""

        title = await self._generate_response(prompt, max_tokens=50)
        return title.strip().strip('"').strip("'")
