"""Pick the parts of a page that matter for a question, without embeddings.

Overlap of character 4-grams, weighted by rarity. This finds German compounds that word
matching misses ("Ladepunkte" in "Schnellladepunkte").
"""

import math
import re
from collections import Counter


def split_passages(text: str, size: int = 700) -> list[str]:
    parts: list[str] = []
    current = ""
    for block in re.split(r"\n+", text):
        pieces = re.split(r"(?<=[.!?]) (?=[A-ZÄÖÜ])", block) if len(block) > size else [block]
        for piece in pieces:
            if current and len(current) + len(piece) > size:
                parts.append(current)
                current = ""
            current = f"{current}\n{piece}" if current else piece
    if current:
        parts.append(current)
    return parts


def _grams(text: str) -> set[str]:
    words = re.findall(r"\w{4,}", text.lower())
    return {word[i : i + 4] for word in words for i in range(len(word) - 3)}


def select(query: str, pages: dict[str, str], max_chars: int) -> dict[str, str]:
    """Best passages per page within `max_chars` overall, in page order.

    The first passage of each page is always kept: it carries the date and the topic.
    """
    chunks = [
        (key, i, p) for key, text in pages.items() for i, p in enumerate(split_passages(text))
    ]
    grams = [_grams(p) for _, _, p in chunks]
    frequency = Counter(g for gs in grams for g in gs)
    wanted = _grams(query)

    def score(index: int) -> float:
        if chunks[index][1] == 0:
            return math.inf
        return sum(math.log(1 + len(chunks) / frequency[g]) for g in wanted & grams[index])

    chosen: set[int] = set()
    used = 0
    for index in sorted(range(len(chunks)), key=lambda i: (-score(i), i)):
        length = len(chunks[index][2])
        if used + length <= max_chars:
            chosen.add(index)
            used += length
    result: dict[str, str] = {}
    last: dict[str, int] = {}
    for index in sorted(chosen):
        key, position, passage = chunks[index]
        if key not in result:
            result[key] = passage
        else:
            gap = "\n" if position == last[key] + 1 else "\n[Auslassung]\n"
            result[key] += gap + passage
        last[key] = position
    return result
