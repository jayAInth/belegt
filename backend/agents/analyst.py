"""
Analyst Agent - Analyzes and synthesizes research data.
Performs market analysis, competitive positioning, and trend identification.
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
    AnalysisResult,
)


logger = structlog.get_logger(__name__)


ANALYST_SYSTEM_PROMPT = """Du bist ein erfahrener Marktanalyst für deutsche B2B-Unternehmen.
Deine Aufgabe ist es, Forschungsdaten zu analysieren und strategische Einsichten zu generieren.

Deine Analysefähigkeiten:
1. Marktübersichtsanalyse - Größe, Wachstum, Segmente
2. Wettbewerbsanalyse - Positionierung, Stärken, Schwächen
3. Trendidentifikation - Technologie, Markt, Regulierung
4. SWOT-Analyse - Strategische Bewertung
5. Risikoanalyse - Bedrohungen und Chancen
6. Empfehlungsentwicklung - Handlungsoptionen

Analysestandards:
- Datenbasierte Schlussfolgerungen
- Klare Unterscheidung zwischen Fakten und Interpretationen
- Quantifizierung wo möglich
- Berücksichtigung des deutschen Marktumfelds
- GDPR- und regulatorische Aspekte einbeziehen

Ausgabeformat:
- Strukturierte Analyse mit klaren Überschriften
- Visualisierungsvorschläge (Charts, Matrizen)
- Konfidenz-Scores für Einschätzungen
- Quellenverweise für Fakten

WICHTIG: Alle Ausgaben auf Deutsch. Objektive, unvoreingenommene Analyse."""


class AnalystAgent(BaseAgent):
    """
    Analyst agent responsible for analyzing research data.
    Generates insights, performs SWOT analysis, and identifies trends.
    """

    def __init__(self):
        config = AgentConfig(
            role=AgentRole.ANALYST,
            name="Analyst",
            description="Analysiert Marktdaten und erstellt strategische Einsichten",
            system_prompt=ANALYST_SYSTEM_PROMPT,
            temperature=0.5,
            max_tokens=6144,
        )
        super().__init__(config)

    async def execute(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> AgentResult:
        """Execute analysis task based on task type."""
        await self.start_execution()

        try:
            task_handlers = {
                "market_overview": self._analyze_market_overview,
                "competitor_analysis": self._analyze_competitors,
                "trend_analysis": self._analyze_trends,
                "swot_analysis": self._perform_swot_analysis,
                "risk_analysis": self._analyze_risks,
                "generate_recommendations": self._generate_recommendations,
                "full_analysis": self._perform_full_analysis,
            }

            handler = task_handlers.get(task.task_type)
            if not handler:
                raise ValueError(f"Unknown task type: {task.task_type}")

            output_data = await handler(task, state)
            return self._create_result(task, success=True, output_data=output_data)

        except Exception as e:
            return await self._handle_task_error(task, e)

    def _build_research_context(self, state: WorkflowState) -> str:
        """Build context string from research data."""
        research = state.research_data
        if not research:
            return "Keine Forschungsdaten verfügbar."

        context_parts = [
            f"THEMA: {research.topic}",
            f"\nQUELLEN: {research.total_sources_count} gefunden ({research.german_sources_count} auf Deutsch)",
        ]

        if research.key_findings:
            context_parts.append("\nSCHLÜSSELERKENNTNISSE:")
            for finding in research.key_findings[:10]:
                context_parts.append(f"- {finding}")

        if research.competitors:
            context_parts.append("\nIDENTIFIZIERTE WETTBEWERBER:")
            for comp in research.competitors[:5]:
                if isinstance(comp, dict):
                    context_parts.append(f"- {comp.get('name', 'Unbekannt')}")

        if research.statistics:
            context_parts.append("\nSTATISTIKEN:")
            for stat in research.statistics[:10]:
                if isinstance(stat, dict):
                    context_parts.append(
                        f"- {stat.get('metric', '')}: {stat.get('value', '')} ({stat.get('period', '')})"
                    )

        return "\n".join(context_parts)

    async def _analyze_market_overview(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Analyze market overview based on research data."""
        context = self._build_research_context(state)
        topic = state.config.topic

        prompt = f"""Erstelle eine umfassende Marktübersicht basierend auf den Forschungsdaten:

{context}

GEOGRAFISCHER FOKUS: {state.config.geographic_focus}
BRANCHE: {state.config.industry_vertical or 'Nicht spezifiziert'}

Analysiere:
1. Marktgröße und -volumen
2. Historisches Wachstum (letzte 3-5 Jahre)
3. Prognostiziertes Wachstum (nächste 3-5 Jahre)
4. Wichtigste Marktsegmente
5. Regionale Verteilung in Deutschland
6. Wichtigste Marktreiber
7. Eintrittsbarrieren

Antworte im JSON-Format:
{{
    "market_size": "Geschätzte Marktgröße in EUR",
    "growth_rate": "Jährliche Wachstumsrate in %",
    "key_segments": [
        {{"name": "Segment", "share": "% Anteil", "growth": "Wachstum"}}
    ],
    "market_drivers": ["Treiber1", "Treiber2"],
    "entry_barriers": ["Barriere1", "Barriere2"],
    "regional_distribution": {{"region": "Anteil"}},
    "overview_text": "Zusammenfassender Text (300-500 Wörter)",
    "confidence_level": "hoch/mittel/niedrig"
}}"""

        response = await self._generate_response(prompt, context=context)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            return {
                "market_size": "Nicht quantifizierbar",
                "growth_rate": "Daten nicht verfügbar",
                "key_segments": [],
                "market_drivers": [],
                "entry_barriers": [],
                "overview_text": response,
                "confidence_level": "niedrig",
            }

    async def _analyze_competitors(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Perform detailed competitor analysis."""
        context = self._build_research_context(state)
        focus_companies = state.config.focus_companies

        prompt = f"""Erstelle eine detaillierte Wettbewerbsanalyse basierend auf den Forschungsdaten:

{context}

FOKUS-UNTERNEHMEN: {', '.join(focus_companies) if focus_companies else 'Alle relevanten Wettbewerber'}

Analysiere für jeden Hauptwettbewerber:
1. Marktposition und -anteil
2. Produktportfolio
3. Preispositionierung
4. Vertriebskanäle
5. Technologische Stärken
6. Kundengruppen
7. Geografische Präsenz
8. Aktuelle Strategie

Erstelle außerdem:
- Wettbewerbsmatrix
- Positionierungskarte
- Vergleichstabelle

Antworte im JSON-Format:
{{
    "competitors": [
        {{
            "name": "Unternehmensname",
            "market_share": "% Anteil",
            "positioning": "Premium/Mittel/Budget",
            "strengths": ["Stärke1", "Stärke2"],
            "weaknesses": ["Schwäche1", "Schwäche2"],
            "products": ["Produkt1", "Produkt2"],
            "target_customers": ["Kundengruppe1"],
            "strategy": "Kurze Strategiebeschreibung"
        }}
    ],
    "market_leader": "Name des Marktführers",
    "competitive_dynamics": "Beschreibung der Wettbewerbsdynamik",
    "positioning_map": {{
        "x_axis": "Dimension1 (z.B. Preis)",
        "y_axis": "Dimension2 (z.B. Qualität)",
        "positions": [{{"company": "Name", "x": 0-10, "y": 0-10}}]
    }},
    "competitive_landscape_text": "Zusammenfassender Text (400-600 Wörter)"
}}"""

        response = await self._generate_response(prompt, context=context)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            return {
                "competitors": [],
                "market_leader": "Nicht identifiziert",
                "competitive_dynamics": response,
                "competitive_landscape_text": response,
            }

    async def _analyze_trends(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Identify and analyze market trends."""
        context = self._build_research_context(state)

        prompt = f"""Identifiziere und analysiere die wichtigsten Markttrends:

{context}

Kategorisiere Trends nach:
1. Technologietrends
2. Markttrends
3. Regulatorische Trends
4. Kundenverhaltenstrends
5. Nachhaltigkeitstrends

Für jeden Trend:
- Beschreibung
- Zeitlicher Horizont (kurzfristig/mittelfristig/langfristig)
- Auswirkung auf den Markt (hoch/mittel/niedrig)
- Gewinner und Verlierer
- Handlungsempfehlungen

Antworte im JSON-Format:
{{
    "technology_trends": [
        {{
            "name": "Trendname",
            "description": "Beschreibung",
            "timeline": "kurzfristig/mittelfristig/langfristig",
            "impact": "hoch/mittel/niedrig",
            "implications": ["Implikation1"]
        }}
    ],
    "market_trends": [...],
    "regulatory_trends": [...],
    "customer_trends": [...],
    "sustainability_trends": [...],
    "key_trends_summary": "Zusammenfassung (300-400 Wörter)",
    "trend_outlook": "Ausblick für die nächsten 3-5 Jahre"
}}"""

        response = await self._generate_response(prompt, context=context)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            return {
                "technology_trends": [],
                "market_trends": [],
                "regulatory_trends": [],
                "customer_trends": [],
                "sustainability_trends": [],
                "key_trends_summary": response,
            }

    async def _perform_swot_analysis(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Perform comprehensive SWOT analysis."""
        context = self._build_research_context(state)
        topic = state.config.topic

        prompt = f"""Erstelle eine umfassende SWOT-Analyse für den Markt "{topic}":

{context}

Analysiere aus der Perspektive eines deutschen B2B-Unternehmens, das in diesen Markt eintreten oder expandieren möchte.

Für jeden SWOT-Bereich:
- 5-8 spezifische Punkte
- Kurze Erläuterung für jeden Punkt
- Priorisierung nach Wichtigkeit

Antworte im JSON-Format:
{{
    "strengths": [
        {{
            "point": "Stärke",
            "description": "Erläuterung",
            "priority": 1-5
        }}
    ],
    "weaknesses": [
        {{
            "point": "Schwäche",
            "description": "Erläuterung",
            "priority": 1-5
        }}
    ],
    "opportunities": [
        {{
            "point": "Chance",
            "description": "Erläuterung",
            "priority": 1-5
        }}
    ],
    "threats": [
        {{
            "point": "Risiko",
            "description": "Erläuterung",
            "priority": 1-5
        }}
    ],
    "swot_summary": "Zusammenfassende Bewertung (200-300 Wörter)",
    "strategic_implications": ["Implikation1", "Implikation2"]
}}"""

        response = await self._generate_response(prompt, context=context)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            data = json.loads(response[json_start:json_end])

            # Convert to simple format for AnalysisResult
            swot = {
                "strengths": [s["point"] for s in data.get("strengths", [])],
                "weaknesses": [w["point"] for w in data.get("weaknesses", [])],
                "opportunities": [o["point"] for o in data.get("opportunities", [])],
                "threats": [t["point"] for t in data.get("threats", [])],
            }
            data["swot_simple"] = swot
            return data
        except json.JSONDecodeError:
            return {
                "strengths": [],
                "weaknesses": [],
                "opportunities": [],
                "threats": [],
                "swot_summary": response,
            }

    async def _analyze_risks(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Analyze market risks and challenges."""
        context = self._build_research_context(state)

        prompt = f"""Analysiere die wichtigsten Risiken und Herausforderungen:

{context}

Kategorisiere Risiken nach:
1. Marktrisiken
2. Technologierisiken
3. Regulatorische Risiken
4. Wettbewerbsrisiken
5. Operationelle Risiken

Für jedes Risiko:
- Beschreibung
- Eintrittswahrscheinlichkeit (hoch/mittel/niedrig)
- Potenzielle Auswirkung (hoch/mittel/niedrig)
- Mitigationsstrategien

Antworte im JSON-Format:
{{
    "risks": [
        {{
            "category": "Kategorie",
            "name": "Risikoname",
            "description": "Beschreibung",
            "probability": "hoch/mittel/niedrig",
            "impact": "hoch/mittel/niedrig",
            "mitigation": ["Strategie1", "Strategie2"]
        }}
    ],
    "risk_matrix": {{
        "high_priority": ["Risiko1"],
        "medium_priority": ["Risiko2"],
        "low_priority": ["Risiko3"]
    }},
    "risk_summary": "Zusammenfassung (200-300 Wörter)"
}}"""

        response = await self._generate_response(prompt, context=context)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            return {
                "risks": [],
                "risk_summary": response,
            }

    async def _generate_recommendations(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Generate strategic recommendations."""
        context = self._build_research_context(state)

        # Include previous analysis if available
        analysis_context = ""
        if state.analysis_result:
            ar = state.analysis_result
            if ar.key_trends:
                analysis_context += f"\nHAUPTTRENDS: {', '.join(ar.key_trends[:5])}"
            if ar.recommendations:
                analysis_context += f"\nBISHERIGE EMPFEHLUNGEN: {', '.join(ar.recommendations[:3])}"

        prompt = f"""Erstelle strategische Handlungsempfehlungen basierend auf der Analyse:

{context}
{analysis_context}

Entwickle Empfehlungen für:
1. Kurzfristige Maßnahmen (0-6 Monate)
2. Mittelfristige Maßnahmen (6-18 Monate)
3. Langfristige Maßnahmen (18+ Monate)

Für jede Empfehlung:
- Klare Handlungsanweisung
- Erwarteter Nutzen
- Erforderliche Ressourcen
- Priorität

Antworte im JSON-Format:
{{
    "short_term": [
        {{
            "action": "Maßnahme",
            "benefit": "Erwarteter Nutzen",
            "resources": "Benötigte Ressourcen",
            "priority": 1-5
        }}
    ],
    "medium_term": [...],
    "long_term": [...],
    "quick_wins": ["Schnell umsetzbare Maßnahme1"],
    "strategic_priorities": ["Priorität1", "Priorität2"],
    "recommendations_summary": "Zusammenfassung (300-400 Wörter)"
}}"""

        response = await self._generate_response(prompt, context=context)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            return {
                "short_term": [],
                "medium_term": [],
                "long_term": [],
                "recommendations_summary": response,
            }

    async def _perform_full_analysis(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Perform complete market analysis."""
        # Run all analysis types
        market_overview = await self._analyze_market_overview(task, state)
        competitor_analysis = await self._analyze_competitors(task, state)
        trend_analysis = await self._analyze_trends(task, state)
        swot_analysis = await self._perform_swot_analysis(task, state)
        risk_analysis = await self._analyze_risks(task, state)
        recommendations = await self._generate_recommendations(task, state)

        return {
            "market_overview": market_overview,
            "competitor_analysis": competitor_analysis,
            "trend_analysis": trend_analysis,
            "swot_analysis": swot_analysis,
            "risk_analysis": risk_analysis,
            "recommendations": recommendations,
            "analysis_complete": True,
        }

    async def compile_analysis_result(
        self,
        results: List[AgentResult],
    ) -> AnalysisResult:
        """Compile analysis results into an AnalysisResult object."""
        analysis = AnalysisResult()

        for result in results:
            if not result.success:
                continue

            data = result.output_data

            # Market overview
            if "overview_text" in data:
                analysis.market_overview = data["overview_text"]

            # Competitive landscape
            if "competitive_landscape_text" in data:
                analysis.competitive_landscape = data["competitive_landscape_text"]

            # Trends
            if "key_trends_summary" in data:
                all_trends = []
                for trend_type in ["technology_trends", "market_trends", "regulatory_trends"]:
                    for trend in data.get(trend_type, []):
                        if isinstance(trend, dict):
                            all_trends.append(trend.get("name", ""))
                        else:
                            all_trends.append(str(trend))
                analysis.key_trends = all_trends[:10]

            # SWOT
            if "swot_simple" in data:
                analysis.swot_analysis = data["swot_simple"]
            elif all(k in data for k in ["strengths", "weaknesses", "opportunities", "threats"]):
                analysis.swot_analysis = {
                    "strengths": [s.get("point", s) if isinstance(s, dict) else s for s in data.get("strengths", [])],
                    "weaknesses": [w.get("point", w) if isinstance(w, dict) else w for w in data.get("weaknesses", [])],
                    "opportunities": [o.get("point", o) if isinstance(o, dict) else o for o in data.get("opportunities", [])],
                    "threats": [t.get("point", t) if isinstance(t, dict) else t for t in data.get("threats", [])],
                }

            # Risks
            if "risks" in data:
                analysis.risk_factors = [
                    r.get("name", str(r)) if isinstance(r, dict) else str(r)
                    for r in data["risks"][:10]
                ]

            # Recommendations
            if "strategic_priorities" in data:
                analysis.recommendations = data["strategic_priorities"]
            elif "short_term" in data:
                all_recs = []
                for term in ["short_term", "medium_term", "long_term"]:
                    for rec in data.get(term, [])[:3]:
                        if isinstance(rec, dict):
                            all_recs.append(rec.get("action", ""))
                        else:
                            all_recs.append(str(rec))
                analysis.recommendations = all_recs

        return analysis
