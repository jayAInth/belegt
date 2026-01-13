"""
Researcher Agent - Gathers market research data from various sources.
Handles web search, source verification, and data extraction.
"""

import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
import structlog

from .base import BaseAgent, AgentConfig
from models.workflow import (
    AgentRole,
    AgentTask,
    AgentResult,
    WorkflowState,
    ResearchData,
    Source,
)


logger = structlog.get_logger(__name__)


RESEARCHER_SYSTEM_PROMPT = """Du bist ein spezialisierter Researcher-Agent für B2B-Marktforschung in Deutschland.
Deine Aufgabe ist es, qualitativ hochwertige Informationen zu sammeln und zu verifizieren.

Deine Fähigkeiten:
1. Web-Recherche mit strukturierten Suchanfragen
2. Quellenverifikation und Glaubwürdigkeitsbewertung
3. Datenextraktion aus verschiedenen Formaten
4. Identifikation von Wettbewerbern und Marktakteuren
5. Sammlung von Statistiken und Marktdaten

Qualitätskriterien für Quellen:
- Aktualität: Bevorzuge Quellen der letzten 2 Jahre
- Autorität: Priorisiere offizielle Quellen, Branchenverbände, etablierte Medien
- Relevanz: Fokus auf deutsche und europäische Märkte
- Objektivität: Vermeide offensichtlich voreingenommene Quellen

Ausgabeformat:
- Strukturierte Zusammenfassung der Erkenntnisse
- Quellenangaben mit URL, Titel und Relevanz-Score
- Identifizierte Schlüsselakteure und Wettbewerber
- Extrahierte Statistiken und Datenpunkte

WICHTIG: Alle Ausgaben auf Deutsch. Fakten müssen verifizierbar sein."""


class ResearcherAgent(BaseAgent):
    """
    Researcher agent responsible for gathering market research data.
    Uses search APIs and extracts relevant information from sources.
    """

    def __init__(self, search_tool=None):
        config = AgentConfig(
            role=AgentRole.RESEARCHER,
            name="Researcher",
            description="Sammelt Marktforschungsdaten aus verschiedenen Quellen",
            system_prompt=RESEARCHER_SYSTEM_PROMPT,
            temperature=0.3,  # Lower for factual research
            max_tokens=4096,
            tools=["web_search", "content_extraction"],
        )
        super().__init__(config)
        self.search_tool = search_tool

    async def execute(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> AgentResult:
        """Execute research task based on task type."""
        await self.start_execution()

        try:
            task_handlers = {
                "web_search": self._perform_web_search,
                "extract_content": self._extract_content,
                "identify_competitors": self._identify_competitors,
                "gather_statistics": self._gather_statistics,
                "verify_sources": self._verify_sources,
            }

            handler = task_handlers.get(task.task_type)
            if not handler:
                raise ValueError(f"Unknown task type: {task.task_type}")

            output_data = await handler(task, state)
            return self._create_result(task, success=True, output_data=output_data)

        except Exception as e:
            return await self._handle_task_error(task, e)

    async def _perform_web_search(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """
        Perform web search and extract relevant information.
        """
        query = task.input_data.get("query", state.config.topic)
        language = task.input_data.get("language", "de")
        max_results = task.input_data.get("max_results", 10)

        # Use search tool if available
        search_results = []
        if self.search_tool:
            search_results = await self.search_tool.search(
                query=query,
                language=language,
                max_results=max_results,
            )
        else:
            # Fallback: Generate simulated search results for testing
            search_results = self._generate_mock_results(query, language)

        # Process and score results
        sources = []
        for result in search_results:
            source = Source(
                url=result.get("url", ""),
                title=result.get("title", ""),
                snippet=result.get("snippet", ""),
                domain=self._extract_domain(result.get("url", "")),
                language=language,
                relevance_score=await self._score_relevance(result, query),
            )
            sources.append(source)

        # Extract key findings using LLM
        key_findings = await self._extract_key_findings(sources, query)

        return {
            "sources": [s.model_dump() for s in sources],
            "sources_count": len(sources),
            "key_findings": key_findings,
            "query": query,
            "language": language,
        }

    def _generate_mock_results(
        self,
        query: str,
        language: str,
    ) -> List[Dict[str, Any]]:
        """Generate mock search results for testing."""
        # This is a fallback for when no search API is configured
        base_results = [
            {
                "title": f"Marktanalyse: {query} in Deutschland 2024",
                "url": "https://example-research.de/marktanalyse",
                "snippet": f"Umfassende Analyse des Marktes für {query}. Die Branche wächst mit 15% jährlich.",
            },
            {
                "title": f"Wettbewerbslandschaft: {query}",
                "url": "https://example-consulting.de/wettbewerb",
                "snippet": f"Die wichtigsten Akteure im Bereich {query} und ihre Marktanteile.",
            },
            {
                "title": f"Trends und Entwicklungen: {query}",
                "url": "https://example-news.de/trends",
                "snippet": f"Aktuelle Trends prägen die Zukunft von {query} in Europa.",
            },
            {
                "title": f"Branchenreport {query} 2024",
                "url": "https://example-verband.de/report",
                "snippet": f"Der Branchenverband veröffentlicht aktuelle Zahlen zu {query}.",
            },
            {
                "title": f"Investitionen in {query}",
                "url": "https://example-finance.de/investments",
                "snippet": f"Venture Capital fließt verstärkt in {query}-Startups.",
            },
        ]
        return base_results

    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL."""
        try:
            parsed = urlparse(url)
            return parsed.netloc
        except Exception:
            return ""

    async def _score_relevance(
        self,
        result: Dict[str, Any],
        query: str,
    ) -> float:
        """Score the relevance of a search result."""
        title = result.get("title", "").lower()
        snippet = result.get("snippet", "").lower()
        query_terms = query.lower().split()

        # Simple keyword matching score
        title_matches = sum(1 for term in query_terms if term in title)
        snippet_matches = sum(1 for term in query_terms if term in snippet)

        # Calculate score
        total_terms = len(query_terms)
        if total_terms == 0:
            return 0.5

        title_score = title_matches / total_terms * 0.6
        snippet_score = snippet_matches / total_terms * 0.4

        return min(1.0, title_score + snippet_score)

    async def _extract_key_findings(
        self,
        sources: List[Source],
        query: str,
    ) -> List[str]:
        """Extract key findings from sources using LLM."""
        if not sources:
            return []

        sources_text = "\n".join([
            f"- {s.title}: {s.snippet}" for s in sources[:10]
        ])

        prompt = f"""Analysiere die folgenden Suchergebnisse zum Thema "{query}" und extrahiere die wichtigsten Erkenntnisse:

{sources_text}

Erstelle eine Liste von 5-10 Schlüsselerkenntnissen auf Deutsch. Jede Erkenntnis sollte:
- Konkret und faktenbasiert sein
- Für B2B-Entscheidungsträger relevant sein
- Aus den Quellen ableitbar sein

Antworte mit einer JSON-Liste:
["Erkenntnis 1", "Erkenntnis 2", ...]"""

        response = await self._generate_response(prompt)

        # Parse findings
        import json
        try:
            json_start = response.find("[")
            json_end = response.rfind("]") + 1
            if json_start >= 0 and json_end > json_start:
                findings = json.loads(response[json_start:json_end])
                return findings
        except json.JSONDecodeError:
            pass

        # Fallback: Extract bullet points
        lines = response.split("\n")
        findings = [
            line.strip("- •").strip()
            for line in lines
            if line.strip().startswith(("-", "•", "*"))
        ]
        return findings[:10]

    async def _extract_content(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Extract detailed content from a specific source."""
        url = task.input_data.get("url")
        if not url:
            return {"error": "No URL provided"}

        # In production, this would fetch and parse the page
        # For now, we simulate content extraction

        prompt = f"""Analysiere die folgende URL und erstelle eine strukturierte Zusammenfassung:

URL: {url}

Extrahiere:
1. Hauptthemen
2. Schlüsselstatistiken
3. Genannte Unternehmen
4. Zitate von Experten

Antworte im JSON-Format:
{{
    "main_topics": ["Thema1", ...],
    "statistics": [{{"metric": "...", "value": "...", "source": "..."}}],
    "companies_mentioned": ["Firma1", ...],
    "expert_quotes": [{{"quote": "...", "author": "..."}}]
}}"""

        response = await self._generate_response(prompt)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            return {
                "main_topics": [],
                "statistics": [],
                "companies_mentioned": [],
                "expert_quotes": [],
            }

    async def _identify_competitors(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Identify competitors based on research data."""
        topic = state.config.topic
        research = state.research_data

        sources_text = ""
        if research and research.sources:
            sources_text = "\n".join([
                f"- {s.title}: {s.snippet}" for s in research.sources[:15]
            ])

        prompt = f"""Basierend auf dem Thema "{topic}" und den folgenden Quellen, identifiziere die wichtigsten Wettbewerber:

QUELLEN:
{sources_text}

Fokus-Unternehmen: {', '.join(state.config.focus_companies) if state.config.focus_companies else 'Keine spezifischen'}
Geografischer Fokus: {state.config.geographic_focus}

Für jeden Wettbewerber, analysiere:
1. Unternehmensname
2. Hauptprodukte/-dienstleistungen
3. Geschätzte Marktposition
4. Stärken
5. Schwächen

Antworte im JSON-Format:
{{
    "competitors": [
        {{
            "name": "Unternehmensname",
            "products": ["Produkt1", ...],
            "market_position": "Marktführer/Herausforderer/Nischenspieler",
            "strengths": ["Stärke1", ...],
            "weaknesses": ["Schwäche1", ...]
        }}
    ],
    "market_leader": "Name des Marktführers",
    "total_competitors_identified": 5
}}"""

        response = await self._generate_response(prompt)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            return {
                "competitors": [],
                "market_leader": "Nicht identifiziert",
                "total_competitors_identified": 0,
            }

    async def _gather_statistics(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Gather statistical data from research sources."""
        topic = state.config.topic
        research = state.research_data

        sources_text = ""
        if research and research.sources:
            sources_text = "\n".join([
                f"- {s.title}: {s.snippet}" for s in research.sources[:15]
            ])

        prompt = f"""Extrahiere alle statistischen Daten zum Thema "{topic}" aus den folgenden Quellen:

{sources_text}

Sammle:
1. Marktgrößen und Umsätze
2. Wachstumsraten
3. Marktanteile
4. Investitionsvolumen
5. Kundenanzahlen
6. Andere relevante Metriken

Für jede Statistik, gib an:
- Metrik-Name
- Wert
- Jahr/Zeitraum
- Quelle

Antworte im JSON-Format:
{{
    "statistics": [
        {{
            "metric": "Marktgröße",
            "value": "5,2 Mrd. EUR",
            "period": "2024",
            "source": "Quelle",
            "confidence": "hoch/mittel/niedrig"
        }}
    ],
    "data_gaps": ["Fehlende Daten 1", ...]
}}"""

        response = await self._generate_response(prompt)

        import json
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            return json.loads(response[json_start:json_end])
        except json.JSONDecodeError:
            return {
                "statistics": [],
                "data_gaps": ["Statistische Daten konnten nicht extrahiert werden"],
            }

    async def _verify_sources(
        self,
        task: AgentTask,
        state: WorkflowState,
    ) -> Dict[str, Any]:
        """Verify the credibility of collected sources."""
        research = state.research_data
        if not research or not research.sources:
            return {"verified_count": 0, "issues": ["Keine Quellen zum Verifizieren"]}

        verified_sources = []
        issues = []

        for source in research.sources:
            verification = await self._verify_single_source(source)
            verified_sources.append({
                "url": source.url,
                "title": source.title,
                "verified": verification["credible"],
                "credibility_score": verification["score"],
                "issues": verification["issues"],
            })
            if verification["issues"]:
                issues.extend(verification["issues"])

        return {
            "verified_sources": verified_sources,
            "verified_count": sum(1 for s in verified_sources if s["verified"]),
            "total_count": len(verified_sources),
            "issues": issues,
        }

    async def _verify_single_source(self, source: Source) -> Dict[str, Any]:
        """Verify a single source for credibility."""
        # Domain authority check
        trusted_domains = [
            "bundesregierung.de", "destatis.de", "bdi.eu", "bitkom.org",
            "handelsblatt.com", "faz.net", "manager-magazin.de", "wiwo.de",
            "mckinsey.com", "deloitte.com", "pwc.de", "kpmg.de",
        ]

        issues = []
        score = 0.5  # Base score

        # Check domain
        domain = source.domain.lower()
        if any(td in domain for td in trusted_domains):
            score += 0.3
        elif domain.endswith(".de") or domain.endswith(".eu"):
            score += 0.1

        # Check for academic/government sources
        if any(ext in domain for ext in [".gov", ".edu", ".ac."]):
            score += 0.2

        # Check URL for suspicious patterns
        suspicious_patterns = ["blog", "wordpress", "tumblr", "reddit"]
        if any(pattern in source.url.lower() for pattern in suspicious_patterns):
            score -= 0.2
            issues.append(f"Potenziell unzuverlässige Quelle: {source.domain}")

        score = max(0.0, min(1.0, score))

        return {
            "credible": score >= 0.5,
            "score": score,
            "issues": issues,
        }

    async def compile_research_data(
        self,
        results: List[AgentResult],
        topic: str,
    ) -> ResearchData:
        """Compile all research results into a ResearchData object."""
        research = ResearchData(topic=topic)

        for result in results:
            if not result.success:
                continue

            data = result.output_data

            # Add sources
            for source_data in data.get("sources", []):
                source = Source(**source_data)
                research.add_source(source)

            # Add key findings
            research.key_findings.extend(data.get("key_findings", []))

            # Add competitors
            if "competitors" in data:
                research.competitors.extend(data["competitors"])

            # Add statistics
            if "statistics" in data:
                research.statistics.extend(data["statistics"])

            # Track queries
            if "query" in data:
                research.search_queries_used.append(data["query"])

        # Remove duplicates
        research.key_findings = list(set(research.key_findings))

        return research
