"""Shared fakes. The fake model is scripted per test; it is never used to claim quality."""

from collections.abc import Callable
from typing import Any

import pytest

from belegt.fetch import FetchProblem
from belegt.llm import Reply
from belegt.store import Store

PAGE = (
    "Nutzung im Jahr 2026. Im Jahr 2026 nutzten 37 % der Unternehmen künstliche Intelligenz. "
    "Bei großen Unternehmen waren es 73 %, bei kleinen 33 %. "
    "Als Hindernis nannten 65 % der Unternehmen fehlendes Wissen."
)
Q1 = "Im Jahr 2026 nutzten 37 % der Unternehmen künstliche Intelligenz."
Q2 = "Bei großen Unternehmen waren es 73 %, bei kleinen 33 %."
Q3 = "Als Hindernis nannten 65 % der Unternehmen fehlendes Wissen."


class FakeLLM:
    """Answers each schema from a script: a dict, a list of dicts (in turn) or a function."""

    model = "fake"

    def __init__(self, **script: Any) -> None:
        self.script = script
        self.asked: list[tuple[str, list[dict[str, str]]]] = []

    async def ask(self, messages: list[dict[str, str]], schema: Any) -> Any:
        self.asked.append((schema.__name__, messages))
        answer = self.script[schema.__name__]
        if isinstance(answer, list):
            answer = answer.pop(0)
        if callable(answer):
            answer = answer(messages)
        if isinstance(answer, Exception):
            raise answer
        return Reply(schema.model_validate(answer), 100, 10, 1, self.model)


class FakeFetcher:
    def __init__(self, store: Store, pages: dict[str, str]) -> None:
        self.store = store
        self.pages = pages
        self.opened: list[str] = []

    async def fetch(self, url: str) -> Any:
        self.opened.append(url)
        if url not in self.pages:
            raise FetchProblem("http_error", f"HTTP 404: {url}")
        return self.store.save_snapshot(url, url, "Seite", "Amt", "text/html", self.pages[url])


def fact(text: str, *evidence: str) -> dict[str, Any]:
    return {"kind": "fact", "text": text, "evidence": list(evidence)}


def draft(*sentences: dict[str, Any]) -> dict[str, Any]:
    return {"title": "Bericht", "sections": [{"heading": "Lage", "sentences": list(sentences)}]}


def accept_all(messages: list[dict[str, str]]) -> dict[str, Any]:
    ids = [
        line.split()[1] for line in messages[-1]["content"].splitlines() if line.startswith("ID:")
    ]
    return {"verdicts": [{"id": i, "reason": "ok", "supported": True} for i in ids]}


def good_script(**changes: Any) -> dict[str, Any]:
    script: dict[str, Any] = {
        "Plan": {"sub_questions": [{"question": "Wie viele?", "search_query": "ki nutzung"}]},
        "Findings": {
            "findings": [{"source": "S1", "claim": "Aussage", "quote": q} for q in (Q1, Q2, Q3)]
        },
        "Draft": draft(
            fact("2026 nutzten 37 % der Unternehmen KI.", "E1"),
            fact("Bei großen Unternehmen waren es 73 %.", "E2"),
            fact("65 % nannten fehlendes Wissen als Hindernis.", "E3"),
        ),
        "Review": accept_all,
    }
    return script | changes


@pytest.fixture
def make_llm() -> Callable[..., FakeLLM]:
    return lambda **changes: FakeLLM(**good_script(**changes))


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "BRAVE_API_KEY", "BELEGT_API_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("BELEGT_HOME", str(tmp_path / "home"))
