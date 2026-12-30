import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from belegt.config import ConfigError, LLMConfig
from belegt.llm import ChatClient, LLMError, RecordedLLM, ReplyCache
from belegt.models import Plan

GOOD = '{"sub_questions": []}'
ASK: list[dict[str, str]] = [{"role": "user", "content": "x"}]


def client(answers: list[Any], cache: ReplyCache | None = None) -> tuple[ChatClient, list[Any]]:
    seen: list[Any] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        answer = answers.pop(0)
        if isinstance(answer, int):
            return httpx.Response(answer, text="problem")
        body = {
            "model": "m-1",
            "choices": [{"message": {"content": answer}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 3},
        }
        return httpx.Response(200, json=body)

    config = LLMConfig("http://llm.example/v1", "k", "m")
    return ChatClient(config, cache, httpx.MockTransport(handle), retry_wait=0), seen


async def test_structured_answer_and_cache(tmp_path: Path) -> None:
    llm, seen = client([GOOD], ReplyCache(tmp_path))
    first = await llm.ask(ASK, Plan)
    assert (first.input_tokens, first.output_tokens, first.model) == (7, 3, "m-1")
    assert seen[0]["response_format"]["json_schema"]["name"] == "Plan"
    assert await llm.ask(ASK, Plan) == first
    assert len(seen) == 1


async def test_wrong_shape_gets_one_more_try_and_counts_both() -> None:
    llm, seen = client(["{}", GOOD])
    reply = await llm.ask(ASK, Plan)
    assert (reply.calls, reply.input_tokens) == (2, 14)
    assert "does not match" in seen[1]["messages"][-1]["content"]


async def test_wrong_shape_twice_is_an_error_and_is_not_cached(tmp_path: Path) -> None:
    llm, _ = client(["{}", "nonsense"], ReplyCache(tmp_path))
    with pytest.raises(LLMError) as caught:
        await llm.ask(ASK, Plan)
    assert (caught.value.calls, caught.value.input_tokens) == (2, 14)
    assert not list(tmp_path.iterdir())


async def test_retries_busy_but_not_bad_key() -> None:
    llm, seen = client([429, 503, GOOD])
    assert (await llm.ask(ASK, Plan)).calls == 1
    assert len(seen) == 3
    llm, seen = client([401])
    with pytest.raises(LLMError, match="401"):
        await llm.ask(ASK, Plan)
    assert len(seen) == 1


def test_missing_settings_are_named(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ConfigError, match="LLM_BASE_URL and LLM_MODEL"):
        LLMConfig.from_env()
    monkeypatch.setenv("LLM_BASE_URL", "http://x/v1/")
    monkeypatch.setenv("LLM_MODEL", "m")
    assert LLMConfig.from_env().base_url == "http://x/v1"


async def test_demo_never_invents_an_answer(tmp_path: Path) -> None:
    with pytest.raises(LLMError, match="no recorded answer"):
        await RecordedLLM(tmp_path, "m").ask(ASK, Plan)
