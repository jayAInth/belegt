"""The same cases run against the TypeScript port in `web/tests/shared.test.ts`."""

import json
from pathlib import Path
from typing import Any

import pytest

from belegt.models import Citation, Sentence
from belegt.netguard import BlockedAddress, check_url, is_public
from belegt.passages import select
from belegt.prompts import _fill
from belegt.quotes import check_sentence, find_quote, missing_numbers, numbers


def cases(name: str) -> Any:
    return json.loads((Path(__file__).parent / "shared" / f"{name}.json").read_text("utf-8"))


QUOTES = cases("quotes")


@pytest.mark.parametrize("case", QUOTES["cases"], ids=lambda c: c["why"])
def test_quotes(case: dict[str, Any]) -> None:
    assert find_quote(case["quote"], QUOTES["page"]) == case["found"]


@pytest.mark.parametrize("case", cases("numbers"), ids=lambda c: c["text"])
def test_numbers(case: dict[str, Any]) -> None:
    assert sorted(numbers(case["text"])) == case["numbers"]


@pytest.mark.parametrize("case", cases("missing_numbers"), ids=lambda c: c["why"])
def test_missing_numbers(case: dict[str, Any]) -> None:
    assert missing_numbers(case["sentence"], case["quotes"], [case["page"]]) == case["missing"]


@pytest.mark.parametrize("case", cases("sentences"), ids=lambda c: c["why"])
def test_sentences(case: dict[str, Any]) -> None:
    citations = [Citation(source="S1", quote=q, found=False) for q in case["quotes"]]
    sentence = Sentence(id="A1", kind=case["kind"], text=case["text"], citations=citations)
    assert check_sentence(sentence, {"S1": QUOTES["page"]}).problems == case["problems"]


def test_addresses() -> None:
    data = cases("addresses")
    assert [a for a in data["private"] if is_public(a)] == []
    assert [a for a in data["public"] if not is_public(a)] == []
    for url in data["refused_urls"]:
        with pytest.raises(BlockedAddress):
            check_url(url)


def test_passages() -> None:
    c = cases("passages")
    filler = "\n".join(
        c["filler"].replace("{i}", str(i)) * c["repeat"] for i in range(c["sections"])
    )
    page = f"{c['head']}\n{filler}\n{c['needle']}\n{filler}"
    chosen = select(c["query"], {"S1": page}, c["max_chars"])["S1"]
    assert chosen == c["chosen"]


def test_braces_in_a_question_are_not_a_slot() -> None:
    assert _fill("{a} {b}", {"a": "{b}", "b": "x"}) == "{b} x"
