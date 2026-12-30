"""What one run is allowed to use, and the log of what it did."""

import time
from typing import Any

from pydantic import BaseModel

from .config import Budget
from .llm import LLM, LLMError, Messages
from .store import Store
from .tracing import tracer


class BudgetExceeded(Exception):
    pass


class Session:
    """Passed to every node. Counts come from the event log, so they survive a restart."""

    def __init__(self, run_id: str, store: Store, llm: LLM, budget: Budget) -> None:
        self.run_id = run_id
        self.store = store
        self.llm = llm
        self.budget = budget
        self._started = time.monotonic()
        self._waiting_calls = 0

    def log(self, agent: str, step: str, summary: str, data: dict[str, Any] | None = None) -> None:
        self.store.add_event(self.run_id, agent, step, summary, data)

    def check(self) -> None:
        """Raise if the next model call would start outside the budget."""
        used = self.store.usage(self.run_id)
        if used["model_calls"] + self._waiting_calls >= self.budget.max_model_calls:
            raise BudgetExceeded(f"limit of {self.budget.max_model_calls} model calls reached")
        if used["input_tokens"] + used["output_tokens"] >= self.budget.max_tokens:
            raise BudgetExceeded(f"limit of {self.budget.max_tokens} tokens reached")
        if time.monotonic() - self._started > self.budget.max_seconds:
            raise BudgetExceeded(f"limit of {self.budget.max_seconds} seconds reached")

    async def ask[T: BaseModel](
        self, agent: str, step: str, messages: Messages, schema: type[T]
    ) -> T:
        self.check()
        self._waiting_calls += 1  # parallel branches must not all pass the same check
        try:
            with tracer.start_as_current_span(f"chat {self.llm.model}") as span:
                span.set_attribute("gen_ai.operation.name", "chat")
                span.set_attribute("gen_ai.request.model", self.llm.model)
                span.set_attribute("gen_ai.agent.name", agent)
                span.set_attribute("gen_ai.conversation.id", self.run_id)
                try:
                    reply = await self.llm.ask(messages, schema)
                except LLMError as exc:
                    self.store.add_event(
                        self.run_id,
                        agent,
                        step,
                        f"model call failed: {exc}",
                        None,
                        exc.input_tokens,
                        exc.output_tokens,
                        exc.calls,
                    )
                    raise
                span.set_attribute("gen_ai.response.model", reply.model)
                span.set_attribute("gen_ai.usage.input_tokens", reply.input_tokens)
                span.set_attribute("gen_ai.usage.output_tokens", reply.output_tokens)
            self.store.add_event(
                self.run_id,
                agent,
                step,
                f"model call: {schema.__name__}",
                {"model": reply.model},
                reply.input_tokens,
                reply.output_tokens,
                reply.calls,
            )
        finally:
            self._waiting_calls -= 1
        return reply.value
