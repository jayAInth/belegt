"""Start, resume and decide runs. Used by both the CLI and the API."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any, Literal

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import Command

from .config import Budget, ConfigError, LLMConfig, home
from .demo import DEMO_QUESTION, DEMO_URLS, demo_parts
from .fetch import PageFetcher, WebFetcher
from .graph import build_graph
from .llm import LLM, ChatClient, LLMError, ReplyCache
from .models import Approval
from .netguard import BlockedAddress, check_url
from .search import SearchProvider, provider_from_env
from .session import BudgetExceeded, Session
from .store import Store
from .tracing import tracer

Mode = Literal["live", "demo"]

STOP_TEXT = {
    "no_search_results": "The search returned no pages. No report was written.",
    "no_readable_pages": "None of the pages could be opened. No report was written.",
    "no_evidence": "The pages contain nothing that answers the question. No report was written.",
    "too_few_verified_facts": "Too few statements survived the checks. No report was written.",
    "rejected": "The report was rejected and not published.",
}


class RunError(Exception):
    """The request does not fit the state of the run. The message is shown to the user."""


class Runner:
    def __init__(
        self,
        folder: Path | None = None,
        *,
        llm: LLM | None = None,
        fetcher: PageFetcher | None = None,
        search: SearchProvider | None = None,
    ) -> None:
        self.folder = folder or home()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.store = Store(self.folder / "belegt.db")
        self._llm = llm
        self._fetcher = fetcher
        self._search = search or provider_from_env()

    def close(self) -> None:
        self.store.close()

    @asynccontextmanager
    async def _parts(self, mode: Mode) -> AsyncIterator[tuple[LLM, PageFetcher]]:
        if mode == "demo":
            yield demo_parts(self.store)
            return
        client = web = None
        llm, fetcher = self._llm, self._fetcher
        if llm is None:
            llm = client = ChatClient(LLMConfig.from_env(), ReplyCache(self.folder / "replies"))
        if fetcher is None:
            fetcher = web = WebFetcher(self.store)
        try:
            yield llm, fetcher
        finally:
            if client:
                await client.aclose()
            if web:
                await web.aclose()

    def create(
        self, question: str, urls: list[str], budget: Budget | None = None, mode: Mode = "live"
    ) -> str:
        """Validate the input and register the run. Nothing is fetched yet."""
        question = question.strip()
        if mode == "demo":
            question, urls = DEMO_QUESTION, DEMO_URLS
        elif not 10 <= len(question) <= 500:
            raise RunError("The question must have between 10 and 500 characters.")
        elif not urls and self._search is None:
            raise ConfigError(
                "No pages to research: pass addresses with --url, or set BRAVE_API_KEY for search."
            )
        for url in urls:
            try:
                check_url(url)
            except BlockedAddress as exc:
                raise RunError(str(exc)) from exc
        if mode == "live" and self._llm is None:
            LLMConfig.from_env()
        run_id = uuid.uuid4().hex[:12]
        data = {"urls": urls, "budget": (budget or Budget()).as_dict()}
        self.store.create_run(run_id, question, mode, data)
        return run_id

    def get(self, run_id: str) -> dict[str, Any]:
        run = self.store.get_run(run_id)
        if run is None:
            raise RunError(f"There is no run {run_id}.")
        return run

    async def execute(self, run_id: str) -> dict[str, Any]:
        """Run until the approval pause, or until the run stops."""
        run = self.get(run_id)
        return await self._drive(run, {"question": run["question"], "urls": run["input"]["urls"]})

    async def resume(self, run_id: str, budget: dict[str, int] | None = None) -> dict[str, Any]:
        """Continue a run that crashed, failed or reached its budget, from its checkpoint."""
        run = self.get(run_id)
        if run["status"] not in ("running", "failed", "paused"):
            raise RunError(f"Run {run_id} is {run['status']} and cannot be resumed.")
        if budget:
            run["input"]["budget"].update(budget)
        self.store.update_run(run_id, "running")
        return await self._drive(run, None)

    async def decide(self, run_id: str, approval: Approval) -> dict[str, Any]:
        run = self.get(run_id)
        if run["status"] != "awaiting_approval":
            raise RunError(f"Run {run_id} is {run['status']}, not waiting for approval.")
        ids = {s["id"] for sec in run["report"]["sections"] for s in sec["sentences"]}
        if unknown := set(approval.drop) - ids:
            raise RunError(f"Unknown sentence IDs: {', '.join(sorted(unknown))}")
        if approval.approved and ids == set(approval.drop):
            raise RunError("Every sentence is dropped. Reject the report instead.")
        self.store.update_run(run_id, "running")  # a second decision now fails the check above
        return await self._drive(run, Command(resume=approval.model_dump()))

    async def _drive(self, run: dict[str, Any], graph_input: Any) -> dict[str, Any]:
        run_id, mode = run["id"], run["mode"]
        config = {"configurable": {"thread_id": run_id}, "recursion_limit": 40}
        try:
            async with (
                self._parts(mode) as (llm, fetcher),
                AsyncSqliteSaver.from_conn_string(str(self.folder / "checkpoints.db")) as saver,
            ):
                session = Session(run_id, self.store, llm, Budget(**run["input"]["budget"]))
                graph = build_graph(session, fetcher, self._search, saver, mode)
                if graph_input is None:
                    snapshot = await graph.aget_state(config)
                    if not snapshot.values:  # stopped before the first checkpoint
                        graph_input = {"question": run["question"], "urls": run["input"]["urls"]}
                with tracer.start_as_current_span("invoke_agent belegt") as span:
                    span.set_attribute("gen_ai.operation.name", "invoke_agent")
                    span.set_attribute("gen_ai.agent.name", "belegt")
                    span.set_attribute("gen_ai.conversation.id", run_id)
                    result = await graph.ainvoke(
                        graph_input, config, version="v2", durability="sync"
                    )
        except BudgetExceeded as exc:
            self.store.add_event(run_id, "budget", "stop", str(exc))
            self.store.update_run(run_id, "paused", f"Budget: {exc}. Resume with a higher limit.")
        except (LLMError, ConfigError) as exc:
            self.store.update_run(run_id, "failed", str(exc))
        except Exception as exc:
            self.store.update_run(run_id, "failed", f"{type(exc).__name__}: {exc}")
            raise
        else:
            if result.interrupts:
                self.store.update_run(
                    run_id, "awaiting_approval", None, dict(result.interrupts[0].value)
                )
            elif reason := result.value.get("stop_reason"):
                status = "rejected" if reason == "rejected" else "stopped"
                self.store.update_run(run_id, status, STOP_TEXT[reason])
            else:
                self.store.update_run(run_id, "published", None, result.value["report"])
        return self.get(run_id)


def with_limits(budget: Budget, **changes: int | None) -> Budget:
    return replace(budget, **{k: v for k, v in changes.items() if v is not None})
