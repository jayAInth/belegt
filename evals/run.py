"""Run both systems on the evaluation topics and save the results.

    python evals/run.py [topic-id ...]

Both read the same page snapshots with the same model. The single agent gets one call and
as many characters of page text as the graph's three researchers get together.
"""

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from belegt import prompts
from belegt.config import Budget, LLMConfig
from belegt.fetch import FetchLimits, WebFetcher
from belegt.graph import EXTRACT_CHARS
from belegt.llm import ChatClient, ReplyCache
from belegt.models import (
    Approval,
    Citation,
    DraftSentence,
    Report,
    Section,
    Sentence,
    Source,
    Strict,
)
from belegt.passages import select
from belegt.quotes import check_sentence
from belegt.runner import Runner
from belegt.session import Session
from belegt.store import now

HERE = Path(__file__).parent
RESULTS = HERE / "results"
WORK = Path(".belegt/eval")
APPROVER = "Auswertungsskript (automatisch, keine menschliche Prüfung)"


class DirectCitation(Strict):
    source: str
    quote: str


class DirectSentence(DraftSentence):
    evidence: list[DirectCitation]  # type: ignore[assignment]


class DirectSection(Strict):
    heading: str
    sentences: list[DirectSentence]


class DirectReport(Strict):
    title: str
    sections: list[DirectSection]


def save(topic: str, system: str, runner: Runner, run_id: str, report: dict[str, Any]) -> None:
    folder = RESULTS / topic
    folder.mkdir(parents=True, exist_ok=True)
    data = {
        "system": system,
        "topic": topic,
        "run_date": now()[:10],
        "usage": runner.store.usage(run_id),
        "report": report,
        # Order and tokens are kept; clock times are not, because answers may come from cache.
        "events": [{k: v for k, v in e.items() if k != "at"} for e in runner.store.events(run_id)],
    }
    text = json.dumps(data, ensure_ascii=False, indent=1)
    (folder / f"{system}.json").write_text(text + "\n", "utf-8")


async def run_graph(runner: Runner, topic: dict[str, Any]) -> dict[str, Any]:
    run = await runner.execute(runner.create(topic["question"], topic["urls"]))
    if run["status"] == "awaiting_approval":
        run = await runner.decide(run["id"], Approval(approved=True, reviewer=APPROVER))
    if run["status"] != "published":
        raise SystemExit(f"{topic['id']}: {run['status']}: {run['reason']}")
    save(topic["id"], "graph", runner, run["id"], run["report"])
    report: dict[str, Any] = run["report"]
    return report


async def run_single(
    runner: Runner, llm: ChatClient, web: WebFetcher, topic: dict[str, Any]
) -> None:
    run_id = runner.create(topic["question"], topic["urls"])
    session = Session(run_id, runner.store, llm, Budget())
    sources, texts = [], {}
    for number, url in enumerate(topic["urls"], 1):
        snap = await web.fetch(url)
        sources.append(
            Source(
                id=f"S{number}",
                url=snap.final_url,
                title=snap.title,
                publisher=snap.publisher,
                fetched_at=snap.fetched_at,
                snapshot=snap.id,
            )
        )
        texts[f"S{number}"] = snap.text
        session.log("agent", "open_page", f"opened: {snap.title}", {"url": snap.final_url})
    chosen = select(topic["question"], texts, 3 * EXTRACT_CHARS)
    blocks = [
        prompts.source_block(s.id, s.title, s.url, chosen[s.id]) for s in sources if s.id in chosen
    ]
    messages = prompts.single_agent(topic["question"], blocks)
    answer = await session.ask("agent", "report", messages, DirectReport)
    sections, number = [], 0
    for part in answer.sections:
        sentences = []
        for item in part.sentences:
            number += 1
            citations = [
                Citation(source=c.source, quote=c.quote, found=False) for c in item.evidence
            ]
            sentence = Sentence(
                id=f"A{number}", kind=item.kind, text=item.text, citations=citations
            )
            sentences.append(check_sentence(sentence, texts))
        sections.append(Section(heading=part.heading, sentences=sentences))
    session.log("agent", "report", f"{number} sentences written")
    report = Report(
        run_id=run_id,
        question=topic["question"],
        title=answer.title,
        mode="live",
        model=llm.model,
        created_at=now(),
        sections=sections,
        sources=sources,
    )
    runner.store.update_run(run_id, "published", None, report.model_dump())
    save(topic["id"], "single", runner, run_id, report.model_dump())


async def main(wanted: list[str]) -> None:
    topics = json.loads((HERE / "topics.json").read_text("utf-8"))
    WORK.mkdir(parents=True, exist_ok=True)
    llm = ChatClient(LLMConfig.from_env(), ReplyCache(WORK / "replies"))
    runner = Runner(WORK, llm=llm)
    # One of the sites asks for 180 seconds between requests; the snapshots are then reused.
    limits = FetchLimits(max_crawl_delay=180, snapshot_max_age=14 * 24 * 3600)
    web = WebFetcher(runner.store, limits)
    runner._fetcher = web
    for topic in topics:
        if wanted and topic["id"] not in wanted:
            continue
        await run_graph(runner, topic)
        await run_single(runner, llm, web, topic)
        print(topic["id"], "done", flush=True)
    await web.aclose()
    await llm.aclose()
    runner.close()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
