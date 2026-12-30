import pytest

from belegt.models import Citation, Sentence
from belegt.quotes import check_sentence, find_quote, missing_numbers, numbers

PAGE = "Im Jahr 2026 nutzten 37 % der Unternehmen „künstliche\u00a0Intelligenz“ – mehr als zuvor."


@pytest.mark.parametrize(
    "quote",
    [
        "nutzten 37 % der Unternehmen „künstliche Intelligenz“",
        'nutzten 37 % der Unternehmen "künstliche Intelligenz" - mehr',
        "  NUTZTEN 37\u202f%  der\nUnternehmen ",
        "nutzten 37 % der Unternehmen „ku\u0308nstliche",  # decomposed umlaut
    ],
)
def test_typography_does_not_matter(quote: str) -> None:
    assert find_quote(quote, PAGE)


@pytest.mark.parametrize(
    "quote",
    [
        "nutzten 38 % der Unternehmen künstliche Intelligenz",
        "nutzten 37 % [...] mehr als zuvor.",
        "7 % der Unternehmen „künstliche",  # starts inside "37"
        "37 % der",  # too short to prove anything
        "",
        "nutzten 37 % aller Unternehmen",
    ],
)
def test_changed_or_tiny_quotes_are_rejected(quote: str) -> None:
    assert find_quote(quote, PAGE) is None


def test_returns_the_wording_of_the_page() -> None:
    found = find_quote('unternehmen "künstliche intelligenz" - mehr', PAGE)
    assert found == "Unternehmen „künstliche Intelligenz“ – mehr"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("58 900 Gebäude, 1.234,5 GW und 73,60 %", {"58900", "1234.5", "73.6"}),
        ("CO2 und NIS-2 nach § 14a", {"14"}),
        ("am 31. Oktober 2026", {"31", "10", "2026"}),
        ("am 31.10.2026", {"31", "10", "2026"}),
        ("keine Zahl", set()),
    ],
)
def test_numbers(text: str, expected: set[str]) -> None:
    assert numbers(text) == expected


def test_figures_must_be_in_the_quote_and_years_on_the_page() -> None:
    page = "Bericht 2026. Der Anteil lag bei 37 %. An anderer Stelle stehen 15 %."
    assert missing_numbers("2026 waren es 37 %.", ["Anteil lag bei 37 %"], [page]) == []
    # 15 is on the page, but not in the quote that is meant to prove it.
    assert missing_numbers("Es waren 15 %.", ["Anteil lag bei 37 %"], [page]) == ["15"]
    assert missing_numbers("2024 waren es 37 %.", ["Anteil lag bei 37 %"], [page]) == ["2024"]


def test_number_words_in_the_quote_count() -> None:
    assert missing_numbers("Nach 3 Monaten", ["innerhalb von drei Monaten"], [""]) == []


def _sentence(kind: str, text: str, quote: str | None) -> Sentence:
    citations = [Citation(source="S1", quote=quote, found=True)] if quote else []
    return Sentence.model_validate({"id": "A1", "kind": kind, "text": text, "citations": citations})


def test_invented_growth_figure_is_caught() -> None:
    """The first version of this project printed "15% jährlich" when it had no search tool."""
    sentence = _sentence(
        "fact", "Die Branche wächst mit 15 % jährlich.", "Die Branche wächst mit 15 %"
    )
    checked = check_sentence(sentence, {"S1": PAGE})
    assert not checked.citations[0].found
    assert "quote not found on S1" in checked.problems


def test_fact_without_citation_and_assessment_with_number_fail() -> None:
    assert check_sentence(_sentence("fact", "Der Markt wächst.", None), {}).problems == [
        "no citation"
    ]
    assessment = _sentence("assessment", "Das dürfte 40 % mehr Umsatz bringen.", None)
    assert check_sentence(assessment, {}).problems == ["assessment contains a number"]


def test_assessment_may_name_a_year() -> None:
    assert (
        check_sentence(_sentence("assessment", "Ab 2027 lohnt sich das.", None), {}).problems == []
    )


def test_unknown_source_is_not_found() -> None:
    checked = check_sentence(_sentence("fact", "Ein Satz.", "nutzten 37 % der Unternehmen"), {})
    assert checked.problems == ["quote not found on S1"]
