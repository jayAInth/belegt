"""Checks that need no model: is the quote on the page, are the numbers in the quote?"""

import re
import unicodedata

from .models import Sentence

MIN_QUOTE_CHARS = 20
MAX_QUOTE_CHARS = 400

_FOLD = str.maketrans(
    {
        "„": '"', "“": '"', "”": '"', "«": '"', "»": '"', "‟": '"',
        "‚": "'", "‘": "'", "’": "'", "´": "'", "`": "'",
        "–": "-", "—": "-", "‐": "-", "‑": "-", "−": "-",
        "\u00ad": None, "\u200b": None, "\ufeff": None,
    }
)  # fmt: skip


def _normalise(text: str) -> tuple[str, list[int]]:
    """Fold typography, case and whitespace. Returns the text and, per output character,
    the index of the input character it came from."""
    out: list[str] = []
    positions: list[int] = []
    for index, char in enumerate(text):
        for piece in unicodedata.normalize("NFKC", char).translate(_FOLD).casefold():
            if piece.isspace():
                if out and out[-1] != " ":
                    out.append(" ")
                    positions.append(index)
            else:
                out.append(piece)
                positions.append(index)
    return "".join(out), positions


def find_quote(quote: str, page: str) -> str | None:
    """Return the page's own wording of the quote, or None if it is not there.

    Only typography, letter case and whitespace may differ. Shortened quotes ("...") and
    paraphrases do not count, and very short fragments prove nothing.
    """
    needle = _normalise(unicodedata.normalize("NFC", quote))[0].strip().strip('"').strip()
    if not MIN_QUOTE_CHARS <= len(needle) <= MAX_QUOTE_CHARS:
        return None
    page = unicodedata.normalize("NFC", page)
    haystack, positions = _normalise(page)
    start = haystack.find(needle)
    if start < 0:
        return None
    end = start + len(needle)
    # The match must not begin or end inside a number: "5 %" is not a quote from "15 %".
    if start and haystack[start - 1].isdigit() and needle[0].isdigit():
        return None
    if end < len(haystack) and haystack[end].isdigit() and needle[-1].isdigit():
        return None
    return " ".join(page[positions[start] : positions[end - 1] + 1].split())


def surroundings(quote: str, page: str, before: int = 700, after: int = 300) -> str:
    """The page text around a confirmed quote: names the group, period or table column."""
    flat = " ".join(page.split())
    start = flat.find(quote)
    if start < 0:
        return quote
    return flat[max(0, start - before) : start + len(quote) + after]


_WORDS = {
    "zwei": "2", "drei": "3", "vier": "4", "fünf": "5", "sechs": "6", "sieben": "7",
    "acht": "8", "neun": "9", "zehn": "10", "elf": "11", "zwölf": "12",
}  # fmt: skip
_NUMBER = re.compile(
    r"(?<![A-Za-zÄÖÜäöüß\d])(?<![A-Za-z]-)"  # not in CO2 or NIS-2
    r"(?:\d{1,3}(?:[. ]\d{3})+(?:,\d+)?(?!\d)"  # 1.234.567 or 58 900
    r"|\d+(?:[.,]\d+)?)"
)
_MONTHS = {
    "januar": 1, "februar": 2, "märz": 3, "april": 4, "mai": 5, "juni": 6, "juli": 7,
    "august": 8, "september": 9, "oktober": 10, "november": 11, "dezember": 12,
}  # fmt: skip
_NAMED_DATE = re.compile(r"(\d{1,2})\. ?(" + "|".join(_MONTHS) + r")\b", re.IGNORECASE)
_NUMERIC_DATE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(?=(?:19|20)\d\d\b)")
_YEAR = re.compile(r"(19|20)\d\d")


def _canonical(raw: str) -> str:
    if re.fullmatch(r"\d{1,3}(?:[. ]\d{3})+(?:,\d+)?", raw):
        raw = raw.replace(".", "").replace(" ", "")
    raw = raw.replace(",", ".")
    if "." in raw:
        raw = raw.rstrip("0").rstrip(".")
    return raw.lstrip("0") or "0"


def numbers(text: str) -> set[str]:
    """Numbers in German notation, in one canonical form.

    Digits inside names (CO2, NIS-2) are skipped. "31. Oktober" and "31.10.2026" agree.
    """
    text = unicodedata.normalize("NFKC", text)
    text = _NAMED_DATE.sub(lambda m: f"{m[1]} / {_MONTHS[m[2].lower()]} / ", text)
    text = _NUMERIC_DATE.sub(r"\1 / \2 / ", text)
    return {_canonical(m.group()) for m in _NUMBER.finditer(text)}


def missing_numbers(sentence: str, quotes: list[str], pages: list[str]) -> list[str]:
    """Numbers in the sentence that its evidence does not contain.

    Figures must be in a cited quote. Years may be anywhere on the cited page, because
    pages usually state the reference year once, in the heading.
    """
    in_quotes: set[str] = set()
    for quote in quotes:
        in_quotes |= numbers(quote)
        in_quotes |= {n for word, n in _WORDS.items() if re.search(rf"\b{word}\b", quote.lower())}
    on_pages: set[str] = set()
    missing = []
    for number in sorted(numbers(sentence) - in_quotes):
        if _YEAR.fullmatch(number):
            on_pages = on_pages or set().union(*(numbers(p) for p in pages))
            if number in on_pages:
                continue
        missing.append(number)
    return missing


def check_sentence(sentence: Sentence, pages: dict[str, str]) -> Sentence:
    """Return the sentence with `found` set on each citation and all code-level problems."""
    problems: list[str] = []
    citations = []
    for citation in sentence.citations:
        match = find_quote(citation.quote, pages.get(citation.source, ""))
        citations.append(
            citation.model_copy(update={"quote": match or citation.quote, "found": bool(match)})
        )
        if not match:
            problems.append(f"quote not found on {citation.source}")
    if sentence.kind == "fact":
        if not citations:
            problems.append("no citation")
        good = [c for c in citations if c.found]
        for number in missing_numbers(
            sentence.text, [c.quote for c in good], [pages[c.source] for c in good]
        ):
            problems.append(f"number {number} is not in the cited quote")
    elif any(not _YEAR.fullmatch(n) for n in numbers(sentence.text)):
        problems.append("assessment contains a number")
    return sentence.model_copy(update={"citations": citations, "problems": problems})
