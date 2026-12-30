"""Builds messages from `shared/prompts.json`, which the web app reads as well.

Page text only ever appears inside <quelle> blocks in user messages.
"""

import re

from .llm import Messages
from .shared import load

_DATA = load("prompts")
_SLOT = re.compile(r"\{(\w+)\}")


def _fill(template: str, values: dict[str, str]) -> str:
    """One pass, so braces inside a value are never read as a slot."""
    return _SLOT.sub(lambda m: values[m[1]], template)


def _messages(name: str, **values: str) -> Messages:
    prompt = _DATA["prompts"][name]
    return [
        {"role": "system", "content": _fill(prompt["system"], _DATA["rules"])},
        {"role": "user", "content": _fill(prompt["user"], values)},
    ]


def source_block(source_id: str, title: str, url: str, text: str) -> str:
    """Wrap page text so that it cannot close its own block or open another one."""

    head = f"{defuse(title)} | {defuse(url)}".replace("\n", " ")
    return f'<quelle id="{source_id}">\n{head}\n{defuse(text)}\n</quelle>'


def defuse(text: str) -> str:
    return re.sub(r"<(?=\s*/?\s*(?:quelle|frage))", "‹", text, flags=re.IGNORECASE)


def plan(question: str) -> Messages:
    return _messages("plan", question=question)


def extract(question: str, sub_question: str, blocks: list[str]) -> Messages:
    return _messages(
        "extract", question=question, sub_question=sub_question, sources="\n\n".join(blocks)
    )


def write(question: str, evidence: list[str]) -> Messages:
    return _messages("write", question=question, evidence="\n".join(evidence))


def review(items: list[str]) -> Messages:
    return _messages("review", items="\n\n".join(items))


def revise(question: str, failed: list[str], evidence: list[str]) -> Messages:
    return _messages(
        "revise", question=question, failed="\n".join(failed), evidence="\n".join(evidence)
    )


def single_agent(question: str, blocks: list[str]) -> Messages:
    return _messages("single_agent", question=question, sources="\n\n".join(blocks))
