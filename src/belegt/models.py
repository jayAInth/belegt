"""Shapes the model must answer in, and the shapes a finished report has."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# Model outputs --------------------------------------------------------------


class SubQuestion(Strict):
    question: str
    search_query: str


class Plan(Strict):
    sub_questions: list[SubQuestion]


class RawFinding(Strict):
    source: str = Field(description="ID der Quelle, z. B. S1")
    claim: str = Field(description="Eine Aussage auf Deutsch")
    quote: str = Field(description="Wörtliche, zusammenhängende Textstelle aus der Quelle")


class Findings(Strict):
    findings: list[RawFinding]


class DraftSentence(Strict):
    kind: Literal["fact", "assessment"]
    text: str
    evidence: list[str] = Field(description="Nur die IDs der Belege, z. B. E3")


class DraftSection(Strict):
    heading: str
    sentences: list[DraftSentence]


class Draft(Strict):
    title: str
    sections: list[DraftSection]


class Replacement(Strict):
    id: str
    kind: Literal["fact", "assessment"]
    text: str = Field(description="Neuer Satz, oder leer, wenn der Satz entfallen soll")
    evidence: list[str] = Field(description="Nur die IDs der Belege, z. B. E3")


class Revision(Strict):
    replacements: list[Replacement]


class Verdict(Strict):
    id: str
    reason: str
    supported: bool


class Review(Strict):
    verdicts: list[Verdict]


# Report ---------------------------------------------------------------------


class Citation(BaseModel):
    source: str
    quote: str
    found: bool


class Sentence(BaseModel):
    id: str
    kind: Literal["fact", "assessment"]
    text: str
    citations: list[Citation]
    problems: list[str] = []


class Section(BaseModel):
    heading: str
    sentences: list[Sentence]


class Source(BaseModel):
    id: str
    url: str
    title: str
    publisher: str
    fetched_at: str
    snapshot: str


class Approval(BaseModel):
    """The human decision that resumes a paused run."""

    model_config = ConfigDict(extra="forbid")

    approved: bool
    reviewer: str = Field(min_length=1, max_length=100)
    note: str = Field(default="", max_length=2000)
    drop: list[str] = Field(default=[], description="IDs of sentences to leave out")


class Report(BaseModel):
    run_id: str
    question: str
    title: str
    mode: str
    model: str
    created_at: str
    sections: list[Section]
    sources: list[Source]
    removed: list[Sentence] = []
    approval: Approval | None = None

    def sentences(self) -> list[Sentence]:
        return [s for section in self.sections for s in section.sentences]
