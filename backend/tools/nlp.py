"""
German NLP tools using spaCy and LanguageTool.
Provides text analysis, grammar checking, and language quality assessment.
"""

import asyncio
from typing import Any, Dict, List, Optional, Tuple
import structlog
import httpx

from config import settings


logger = structlog.get_logger(__name__)


class SpaCyProcessor:
    """spaCy-based German NLP processor."""

    def __init__(self):
        self.nlp = None
        self._loaded = False

    async def load(self):
        """Load the spaCy model."""
        if self._loaded:
            return

        try:
            import spacy

            # Run in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            self.nlp = await loop.run_in_executor(
                None,
                spacy.load,
                settings.spacy_model,
            )
            self._loaded = True
            logger.info(f"Loaded spaCy model: {settings.spacy_model}")
        except OSError:
            logger.warning(
                f"spaCy model {settings.spacy_model} not found. "
                "Run: python -m spacy download de_core_news_lg"
            )
            # Fall back to smaller model
            try:
                import spacy
                loop = asyncio.get_event_loop()
                self.nlp = await loop.run_in_executor(
                    None,
                    spacy.load,
                    "de_core_news_sm",
                )
                self._loaded = True
                logger.info("Loaded fallback spaCy model: de_core_news_sm")
            except OSError:
                logger.error("No German spaCy model available")

    async def analyze(self, text: str) -> Dict[str, Any]:
        """
        Analyze text using spaCy.

        Returns:
            Dict with entities, key phrases, sentences, etc.
        """
        if not self._loaded:
            await self.load()

        if not self.nlp:
            return {"error": "spaCy not available"}

        # Process in thread pool
        loop = asyncio.get_event_loop()
        doc = await loop.run_in_executor(None, self.nlp, text[:100000])

        # Extract entities
        entities = []
        for ent in doc.ents:
            entities.append({
                "text": ent.text,
                "label": ent.label_,
                "start": ent.start_char,
                "end": ent.end_char,
            })

        # Extract noun phrases (key concepts)
        noun_phrases = [chunk.text for chunk in doc.noun_chunks]

        # Sentence analysis
        sentences = [sent.text for sent in doc.sents]

        # Basic statistics
        word_count = len([token for token in doc if not token.is_punct])
        avg_sentence_length = word_count / max(1, len(sentences))

        return {
            "word_count": word_count,
            "sentence_count": len(sentences),
            "avg_sentence_length": avg_sentence_length,
            "entities": entities[:50],  # Limit to 50 entities
            "noun_phrases": noun_phrases[:30],  # Limit to 30 phrases
            "language": doc.lang_ if hasattr(doc, 'lang_') else "de",
        }

    async def extract_keywords(
        self,
        text: str,
        top_n: int = 10,
    ) -> List[Tuple[str, float]]:
        """
        Extract keywords from text.

        Returns:
            List of (keyword, score) tuples
        """
        if not self._loaded:
            await self.load()

        if not self.nlp:
            return []

        loop = asyncio.get_event_loop()
        doc = await loop.run_in_executor(None, self.nlp, text[:50000])

        # Count noun frequencies
        from collections import Counter
        nouns = [
            token.lemma_.lower()
            for token in doc
            if token.pos_ in ["NOUN", "PROPN"] and len(token.text) > 2
        ]
        noun_counts = Counter(nouns)

        # Normalize scores
        total = sum(noun_counts.values())
        keywords = [
            (word, count / total)
            for word, count in noun_counts.most_common(top_n)
        ]

        return keywords

    async def assess_readability(self, text: str) -> Dict[str, Any]:
        """
        Assess text readability for German text.

        Uses simplified Flesch-Kincaid adapted for German.
        """
        if not self._loaded:
            await self.load()

        if not self.nlp:
            return {"error": "spaCy not available"}

        loop = asyncio.get_event_loop()
        doc = await loop.run_in_executor(None, self.nlp, text[:50000])

        sentences = list(doc.sents)
        words = [token for token in doc if not token.is_punct and not token.is_space]

        if not sentences or not words:
            return {"readability_score": 0, "level": "unknown"}

        # Count syllables (simplified for German)
        def count_syllables(word: str) -> int:
            vowels = "aeiouäöüAEIOUÄÖÜ"
            count = 0
            prev_vowel = False
            for char in word:
                is_vowel = char in vowels
                if is_vowel and not prev_vowel:
                    count += 1
                prev_vowel = is_vowel
            return max(1, count)

        total_syllables = sum(count_syllables(token.text) for token in words)
        avg_sentence_length = len(words) / len(sentences)
        avg_syllables_per_word = total_syllables / len(words)

        # German Flesch Reading Ease (adapted)
        # 180 - ASL - (58.5 × ASW)
        flesch_score = 180 - avg_sentence_length - (58.5 * avg_syllables_per_word)
        flesch_score = max(0, min(100, flesch_score))

        # Determine reading level
        if flesch_score >= 80:
            level = "sehr_leicht"
        elif flesch_score >= 60:
            level = "leicht"
        elif flesch_score >= 40:
            level = "mittel"
        elif flesch_score >= 20:
            level = "schwer"
        else:
            level = "sehr_schwer"

        return {
            "readability_score": round(flesch_score, 2),
            "level": level,
            "avg_sentence_length": round(avg_sentence_length, 2),
            "avg_syllables_per_word": round(avg_syllables_per_word, 2),
            "total_words": len(words),
            "total_sentences": len(sentences),
        }


class LanguageToolChecker:
    """LanguageTool grammar and style checker."""

    def __init__(self):
        self.base_url = settings.languagetool_url
        self.client = httpx.AsyncClient(timeout=30.0)
        self._available = None

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()

    async def is_available(self) -> bool:
        """Check if LanguageTool server is available."""
        if self._available is not None:
            return self._available

        if not settings.languagetool_enabled:
            self._available = False
            return False

        try:
            response = await self.client.get(
                f"{self.base_url}/v2/languages",
                timeout=5.0,
            )
            self._available = response.status_code == 200
        except Exception:
            self._available = False

        return self._available

    async def check(
        self,
        text: str,
        language: str = "de-DE",
    ) -> Dict[str, Any]:
        """
        Check text for grammar and style issues.

        Args:
            text: Text to check
            language: Language code (de-DE, en-US)

        Returns:
            Dict with matches (errors) and statistics
        """
        if not await self.is_available():
            return {
                "available": False,
                "matches": [],
                "error_count": 0,
            }

        try:
            response = await self.client.post(
                f"{self.base_url}/v2/check",
                data={
                    "text": text[:50000],  # Limit text length
                    "language": language,
                    "enabledOnly": "false",
                },
            )
            response.raise_for_status()
            data = response.json()

            matches = []
            for match in data.get("matches", []):
                matches.append({
                    "message": match.get("message", ""),
                    "short_message": match.get("shortMessage", ""),
                    "offset": match.get("offset", 0),
                    "length": match.get("length", 0),
                    "context": match.get("context", {}).get("text", ""),
                    "rule_id": match.get("rule", {}).get("id", ""),
                    "rule_category": match.get("rule", {}).get("category", {}).get("name", ""),
                    "replacements": [
                        r.get("value", "") for r in match.get("replacements", [])[:3]
                    ],
                    "issue_type": match.get("rule", {}).get("issueType", ""),
                })

            # Categorize errors
            grammar_errors = [m for m in matches if "GRAMMAR" in m.get("rule_id", "").upper()]
            spelling_errors = [m for m in matches if "SPELL" in m.get("rule_id", "").upper()]
            style_issues = [m for m in matches if "STYLE" in m.get("rule_category", "").upper()]

            return {
                "available": True,
                "matches": matches,
                "error_count": len(matches),
                "grammar_errors": len(grammar_errors),
                "spelling_errors": len(spelling_errors),
                "style_issues": len(style_issues),
                "language": data.get("language", {}).get("detectedLanguage", {}).get("code", language),
            }

        except Exception as e:
            logger.error("LanguageTool check failed", error=str(e))
            return {
                "available": False,
                "matches": [],
                "error_count": 0,
                "error": str(e),
            }

    async def get_suggestions(
        self,
        text: str,
        language: str = "de-DE",
    ) -> List[Dict[str, Any]]:
        """Get improvement suggestions for text."""
        result = await self.check(text, language)
        return result.get("matches", [])


class GermanNLPTool:
    """
    Combined German NLP tool providing all language processing capabilities.
    GDPR compliant - all processing happens locally.
    """

    def __init__(self):
        self.spacy_processor = SpaCyProcessor()
        self.language_tool = LanguageToolChecker()
        self._initialized = False

    async def initialize(self):
        """Initialize all NLP components."""
        if self._initialized:
            return

        await self.spacy_processor.load()
        self._initialized = True

    async def close(self):
        """Close resources."""
        await self.language_tool.close()

    async def analyze_text(self, text: str) -> Dict[str, Any]:
        """
        Perform comprehensive text analysis.

        Returns:
            Dict with NLP analysis, grammar check, and readability
        """
        await self.initialize()

        # Run analyses in parallel
        spacy_task = self.spacy_processor.analyze(text)
        readability_task = self.spacy_processor.assess_readability(text)
        grammar_task = self.language_tool.check(text)

        spacy_result, readability, grammar = await asyncio.gather(
            spacy_task,
            readability_task,
            grammar_task,
        )

        return {
            "analysis": spacy_result,
            "readability": readability,
            "grammar_check": grammar,
            "overall_quality": self._calculate_quality_score(
                spacy_result, readability, grammar
            ),
        }

    def _calculate_quality_score(
        self,
        analysis: Dict,
        readability: Dict,
        grammar: Dict,
    ) -> float:
        """Calculate overall language quality score."""
        scores = []

        # Readability contribution (0-1)
        if "readability_score" in readability:
            # Optimal is around 40-60 for B2B content
            rs = readability["readability_score"]
            if 40 <= rs <= 60:
                scores.append(1.0)
            elif 30 <= rs <= 70:
                scores.append(0.8)
            else:
                scores.append(0.6)

        # Grammar contribution (0-1)
        if grammar.get("available"):
            word_count = analysis.get("word_count", 1000)
            error_rate = grammar.get("error_count", 0) / max(1, word_count / 100)
            grammar_score = max(0, 1 - (error_rate * 0.1))
            scores.append(grammar_score)

        # Sentence length contribution
        avg_len = analysis.get("avg_sentence_length", 20)
        if 15 <= avg_len <= 25:
            scores.append(1.0)
        elif 10 <= avg_len <= 30:
            scores.append(0.8)
        else:
            scores.append(0.6)

        if not scores:
            return 0.7  # Default score

        return sum(scores) / len(scores)

    async def extract_key_information(
        self,
        text: str,
    ) -> Dict[str, Any]:
        """
        Extract key information from text for report generation.
        """
        await self.initialize()

        analysis = await self.spacy_processor.analyze(text)
        keywords = await self.spacy_processor.extract_keywords(text, top_n=15)

        # Group entities by type
        entities_by_type = {}
        for entity in analysis.get("entities", []):
            ent_type = entity["label"]
            if ent_type not in entities_by_type:
                entities_by_type[ent_type] = []
            entities_by_type[ent_type].append(entity["text"])

        # Deduplicate entities
        for ent_type in entities_by_type:
            entities_by_type[ent_type] = list(set(entities_by_type[ent_type]))[:10]

        return {
            "keywords": keywords,
            "entities": entities_by_type,
            "key_phrases": analysis.get("noun_phrases", [])[:20],
            "statistics": {
                "word_count": analysis.get("word_count", 0),
                "sentence_count": analysis.get("sentence_count", 0),
            },
        }
