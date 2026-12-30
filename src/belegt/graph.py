"""The research graph.

plan -> search -> open_page (parallel) -> collect -> extract (parallel) -> write
     -> verify -> [revise -> verify] -> approve (human) -> publish

Four steps call a model: plan, extract, write/revise and the review inside verify. The rest
is plain code. A run without usable pages, evidence or verified sentences ends early with a
reason and no report.
"""

import operator
import re
from collections.abc import Awaitable, Callable
from typing import Annotated, Any, Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt

from . import prompts
from .fetch import FetchProblem, PageFetcher
from .models import (
    Approval,
    Citation,
    Draft,
    DraftSentence,
    Findings,
    Plan,
    Report,
    Review,
    Revision,
    Section,
    Sentence,
    Source,
)
from .passages import select
from .quotes import check_sentence, find_quote, surroundings
from .search import SearchError, SearchProvider
from .session import Session
from .shared import load
from .store import now

MAX_SUB_QUESTIONS = 4
_RULES = load("rules")
EXTRACT_CHARS: int = _RULES["extract_chars"]
MIN_VERIFIED_FACTS: int = _RULES["min_verified_facts"]
MAX_REVISIONS: int = _RULES["max_revisions"]


class Evidence(TypedDict):
    source: str  # source ID
    claim: str
    quote: str


class State(TypedDict, total=False):
    # input
    question: str
    urls: list[str]
    # progress
    sub_questions: list[dict[str, str]]
    candidates: list[str]
    opened: Annotated[list[dict[str, str]], operator.add]
    sources: list[dict[str, str]]
    findings: Annotated[list[Evidence], operator.add]
    evidence: dict[str, Evidence]
    title: str
    sections: list[dict[str, Any]]
    reviewed: list[str]  # sentence IDs the reviewer has already accepted
    revisions: int
    removed: list[dict[str, Any]]
    approval: dict[str, Any]
    report: dict[str, Any]
    stop_reason: str


class PageTask(TypedDict):
    url: str


class ExtractTask(TypedDict):
    question: str
    sub_question: str
    sources: list[dict[str, str]]


Node = Callable[[Any], Awaitable[dict[str, Any]]]


def _sections(state: State) -> list[Section]:
    return [Section.model_validate(s) for s in state["sections"]]


def _dump(sections: list[Section]) -> list[dict[str, Any]]:
    return [s.model_dump() for s in sections]


def build_graph(
    session: Session,
    fetcher: PageFetcher,
    search_provider: SearchProvider | None,
    checkpointer: BaseCheckpointSaver[Any],
    mode: Literal["live", "demo"],
) -> Any:
    store = session.store

    def pages(state: State) -> dict[str, str]:
        return {s["id"]: store.snapshot(s["snapshot"]).text for s in state["sources"]}

    def cite(sentence_id: str, draft: DraftSentence, evidence: dict[str, Evidence]) -> Sentence:
        """Turn evidence IDs into citations. The writer never supplies quotes or links."""
        # Models sometimes return 'E3: "the quote"' although only the ID is asked for.
        ids = [m[0] for e in draft.evidence if (m := re.match(r"E\d+", e.strip(" [")))]
        known = [evidence[e] for e in dict.fromkeys(ids) if e in evidence]
        return Sentence(
            id=sentence_id,
            kind=draft.kind,
            text=draft.text.strip(),
            citations=[Citation(source=e["source"], quote=e["quote"], found=False) for e in known],
        )

    # nodes ----------------------------------------------------------------

    async def plan(state: State) -> dict[str, Any]:
        result = await session.ask("planner", "plan", prompts.plan(state["question"]), Plan)
        subs = [s.model_dump() for s in result.sub_questions[:MAX_SUB_QUESTIONS]]
        session.log(
            "planner",
            "plan",
            f"{len(subs)} sub-questions",
            {"questions": [s["question"] for s in subs]},
        )
        return {"sub_questions": subs}

    async def search(state: State) -> dict[str, Any]:
        """Collect page addresses: the user's own first, then search results in turn."""
        urls = list(dict.fromkeys(state.get("urls") or []))
        if not urls and search_provider:
            results = []
            for sub in state["sub_questions"]:
                try:
                    hits = await search_provider.search(sub["search_query"], 5)
                except SearchError as exc:
                    session.log("search", "search", str(exc), {"query": sub["search_query"]})
                    continue
                results.append([h.url for h in hits])
                session.log(
                    "search", "search", f"{len(hits)} results", {"query": sub["search_query"]}
                )
            ranks = range(max(map(len, results), default=0))
            urls = list(dict.fromkeys(r[i] for i in ranks for r in results if i < len(r)))
        kept = urls[: session.budget.max_pages]
        if len(urls) > len(kept):
            session.log("search", "search", f"page limit: {len(urls) - len(kept)} pages not opened")
        if not kept:
            session.log("search", "stop", "no pages to open")
            return {"candidates": [], "stop_reason": "no_search_results"}
        return {"candidates": kept}

    async def open_page(task: PageTask) -> dict[str, Any]:
        try:
            snap = await fetcher.fetch(task["url"])
        except FetchProblem as exc:
            session.log(
                "reader",
                "open_page",
                f"not used: {exc}",
                {"url": task["url"], "reason": exc.reason},
            )
            return {}
        session.log(
            "reader",
            "open_page",
            f"opened: {snap.title}",
            {"url": snap.final_url, "characters": len(snap.text)},
        )
        return {"opened": [{"url": task["url"], "snapshot": snap.id}]}

    async def collect(state: State) -> dict[str, Any]:
        """Number the opened pages in the order they were requested."""
        order = {url: i for i, url in enumerate(state["candidates"])}
        opened = sorted(state.get("opened") or [], key=lambda o: order[o["url"]])
        ids = list(dict.fromkeys(o["snapshot"] for o in opened))
        if not ids:
            session.log("reader", "stop", "no page could be opened")
            return {"sources": [], "stop_reason": "no_readable_pages"}
        sources = []
        for number, snapshot_id in enumerate(ids, 1):
            snap = store.snapshot(snapshot_id)
            sources.append(
                Source(
                    id=f"S{number}",
                    url=snap.final_url,
                    title=snap.title,
                    publisher=snap.publisher,
                    fetched_at=snap.fetched_at,
                    snapshot=snap.id,
                ).model_dump()
            )
        return {"sources": sources}

    async def extract(task: ExtractTask) -> dict[str, Any]:
        texts = {s["id"]: store.snapshot(s["snapshot"]).text for s in task["sources"]}
        chosen = select(f"{task['question']} {task['sub_question']}", texts, EXTRACT_CHARS)
        blocks = [
            prompts.source_block(s["id"], s["title"], s["url"], chosen[s["id"]])
            for s in task["sources"]
            if s["id"] in chosen
        ]
        result = await session.ask(
            "researcher",
            "extract",
            prompts.extract(task["question"], task["sub_question"], blocks),
            Findings,
        )
        good: list[Evidence] = []
        for finding in result.findings:
            quote = find_quote(finding.quote, texts.get(finding.source, ""))
            if quote:
                good.append({"source": finding.source, "claim": finding.claim, "quote": quote})
        rejected = len(result.findings) - len(good)
        session.log(
            "researcher",
            "extract",
            f"{len(good)} quotes confirmed on the page, {rejected} rejected",
            {"sub_question": task["sub_question"], "confirmed": len(good), "rejected": rejected},
        )
        return {"findings": good}

    async def write(state: State) -> dict[str, Any]:
        unique = {(f["source"], f["quote"]): f for f in state.get("findings") or []}
        evidence = {f"E{i}": f for i, f in enumerate(unique.values(), 1)}
        if not evidence:
            session.log("writer", "stop", "the pages contain no evidence for the question")
            return {"evidence": {}, "sections": [], "stop_reason": "no_evidence"}
        draft = await session.ask(
            "writer", "write", prompts.write(state["question"], _evidence_lines(evidence)), Draft
        )
        sections, number = [], 0
        for part in draft.sections:
            sentences = []
            for item in part.sentences:
                number += 1
                sentences.append(cite(f"A{number}", item, evidence))
            sections.append(Section(heading=part.heading, sentences=sentences))
        session.log(
            "writer", "write", f"{number} sentences from {len(evidence)} pieces of evidence"
        )
        return {
            "evidence": evidence,
            "title": draft.title,
            "sections": _dump(sections),
            "reviewed": [],
            "revisions": 0,
        }

    async def verify(state: State) -> dict[str, Any]:
        """Code checks first; the reviewer model only sees sentences that pass them."""
        texts = pages(state)
        titles = {s["id"]: s["title"] for s in state["sources"]}
        accepted = set(state["reviewed"])
        sections = _sections(state)
        for section in sections:
            section.sentences = [check_sentence(s, texts) for s in section.sentences]
        todo = [
            s for sec in sections for s in sec.sentences if not s.problems and s.id not in accepted
        ]
        by_code = sum(bool(s.problems) for sec in sections for s in sec.sentences)
        if todo:
            items = [_review_item(s, titles, texts) for s in todo]
            result = await session.ask("reviewer", "verify", prompts.review(items), Review)
            verdicts = {v.id: v for v in result.verdicts}
            for sentence in todo:
                verdict = verdicts.get(sentence.id)
                if verdict and verdict.supported:
                    accepted.add(sentence.id)
                else:
                    reason = verdict.reason if verdict else "no verdict"
                    sentence.problems.append(f"reviewer: {reason}")
        failed = [s for sec in sections for s in sec.sentences if s.problems]
        session.log(
            "reviewer",
            "verify",
            f"{len(accepted)} sentences passed, {len(failed)} failed",
            {
                "failed_code_checks": by_code,
                "failed_review": len(failed) - by_code,
                "failed": [{"text": s.text, "problems": s.problems} for s in failed],
            },
        )
        return {"sections": _dump(sections), "reviewed": sorted(accepted)}

    async def revise(state: State) -> dict[str, Any]:
        sections = _sections(state)
        failed = [s for sec in sections for s in sec.sentences if s.problems]
        result = await session.ask(
            "writer",
            "revise",
            prompts.revise(
                state["question"],
                [f"{s.id}: {s.text} (Grund: {'; '.join(s.problems)})" for s in failed],
                _evidence_lines(state["evidence"]),
            ),
            Revision,
        )
        failed_ids = {s.id for s in failed}
        new = {
            r.id: cite(
                r.id,
                DraftSentence(kind=r.kind, text=r.text, evidence=r.evidence),
                state["evidence"],
            )
            for r in result.replacements
            if r.id in failed_ids and r.text.strip()
        }
        for section in sections:
            section.sentences = [new.get(s.id, s) for s in section.sentences]
        session.log("writer", "revise", f"{len(new)} of {len(failed)} failed sentences rewritten")
        return {"sections": _dump(sections), "revisions": state["revisions"] + 1}

    async def settle(state: State) -> dict[str, Any]:
        """Take out what still fails, then decide whether anything is left to publish."""
        removed: list[Sentence] = []
        sections = _sections(state)
        for section in sections:
            removed += [s for s in section.sentences if s.problems]
            section.sentences = [s for s in section.sentences if not s.problems]
        sections = [s for s in sections if s.sentences]
        facts = sum(s.kind == "fact" for sec in sections for s in sec.sentences)
        update = {"sections": _dump(sections), "removed": [s.model_dump() for s in removed]}
        if facts < MIN_VERIFIED_FACTS:
            session.log("reviewer", "stop", f"only {facts} verified facts, too few for a report")
            return {**update, "stop_reason": "too_few_verified_facts"}
        session.log(
            "reviewer",
            "settle",
            f"sentences removed: {len(removed)}, facts left: {facts}",
        )
        return update

    async def approve(state: State) -> dict[str, Any]:
        """Pause until a person decides. Nothing before interrupt() may have side effects."""
        decision: Approval = interrupt(
            {
                "title": state["title"],
                "sections": state["sections"],
                "sources": state["sources"],
                "removed": state["removed"],
            },
            response_schema=Approval,
        )
        verb = "approved" if decision.approved else "rejected"
        session.log(
            "approval", "approve", f"{verb} by {decision.reviewer}", {"dropped": decision.drop}
        )
        if not decision.approved:
            return {"approval": decision.model_dump(), "stop_reason": "rejected"}
        return {"approval": decision.model_dump()}

    async def publish(state: State) -> dict[str, Any]:
        approval = Approval.model_validate(state["approval"])
        sections = _sections(state)
        for section in sections:
            section.sentences = [s for s in section.sentences if s.id not in approval.drop]
        sections = [s for s in sections if s.sentences]
        used = {c.source for sec in sections for s in sec.sentences for c in s.citations}
        report = Report(
            run_id=session.run_id,
            question=state["question"],
            title=state["title"],
            mode=mode,
            model=session.llm.model,
            created_at=now(),
            sections=sections,
            sources=[Source.model_validate(s) for s in state["sources"] if s["id"] in used],
            removed=[Sentence.model_validate(s) for s in state["removed"]],
            approval=approval,
        )
        session.log("publisher", "publish", f"report with {len(report.sentences())} sentences")
        return {"report": report.model_dump()}

    # edges ----------------------------------------------------------------

    def to_pages(state: State) -> list[Send] | str:
        if state.get("stop_reason"):
            return END
        return [Send("open_page", PageTask(url=u)) for u in state["candidates"]]

    def to_extract(state: State) -> list[Send] | str:
        if state.get("stop_reason"):
            return END
        return [
            Send(
                "extract",
                ExtractTask(
                    question=state["question"],
                    sub_question=s["question"],
                    sources=state["sources"],
                ),
            )
            for s in state["sub_questions"]
        ]

    def after_verify(state: State) -> str:
        failed = any(s["problems"] for sec in state["sections"] for s in sec["sentences"])
        return "revise" if failed and state["revisions"] < MAX_REVISIONS else "settle"

    def unless_stopped(target: str) -> Callable[[State], str]:
        return lambda state: END if state.get("stop_reason") else target

    graph = StateGraph(State)
    nodes: dict[str, Node] = {
        "plan": plan,
        "search": search,
        "open_page": open_page,
        "collect": collect,
        "extract": extract,
        "write": write,
        "verify": verify,
        "revise": revise,
        "settle": settle,
        "approve": approve,
        "publish": publish,
    }
    for name, node in nodes.items():
        graph.add_node(name, node)  # type: ignore[call-overload]
    graph.add_edge(START, "plan")
    graph.add_edge("plan", "search")
    graph.add_conditional_edges("search", to_pages, ["open_page", END])
    graph.add_edge("open_page", "collect")
    graph.add_conditional_edges("collect", to_extract, ["extract", END])
    graph.add_edge("extract", "write")
    graph.add_conditional_edges("write", unless_stopped("verify"), ["verify", END])
    graph.add_conditional_edges("verify", after_verify, ["revise", "settle"])
    graph.add_edge("revise", "verify")
    graph.add_conditional_edges("settle", unless_stopped("approve"), ["approve", END])
    graph.add_conditional_edges("approve", unless_stopped("publish"), ["publish", END])
    graph.add_edge("publish", END)
    return graph.compile(checkpointer=checkpointer)


def _evidence_lines(evidence: dict[str, Evidence]) -> list[str]:
    return [
        f'{key} [{e["source"]}] {e["claim"]} | Zitat: "{e["quote"]}"' for key, e in evidence.items()
    ]


def _review_item(sentence: Sentence, titles: dict[str, str], texts: dict[str, str]) -> str:
    """All quotes first and numbered: a sentence may rest on several of them together."""
    lines = [f"ID: {sentence.id} ({sentence.kind})", f"Satz: {sentence.text}"]
    for number, c in enumerate(sentence.citations, 1):
        lines.append(f'Zitat {number} aus „{titles[c.source]}“: "{c.quote}"')
    for number, c in enumerate(sentence.citations, 1):
        context = prompts.defuse(surroundings(c.quote, texts[c.source]))
        lines.append(f"Umgebung von Zitat {number}: {context}")
    return "\n".join(lines)
