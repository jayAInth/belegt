"""Client for any OpenAI-compatible chat endpoint, with structured output and a disk cache."""

import asyncio
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import httpx
from pydantic import BaseModel, ValidationError

from .config import LLMConfig

Messages = list[dict[str, str]]


class LLMError(Exception):
    """The endpoint failed. Carries what was already spent, so the budget stays correct."""

    def __init__(
        self, message: str, input_tokens: int = 0, output_tokens: int = 0, calls: int = 1
    ) -> None:
        super().__init__(message)
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.calls = calls


@dataclass(frozen=True)
class Reply[T: BaseModel]:
    value: T
    input_tokens: int
    output_tokens: int
    calls: int
    model: str


class LLM(Protocol):
    model: str

    async def ask[T: BaseModel](self, messages: Messages, schema: type[T]) -> Reply[T]: ...


def cache_key(model: str, messages: Messages, schema: dict[str, Any]) -> str:
    payload = json.dumps([model, messages, schema], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()


class ReplyCache:
    """One JSON file per answer. `read_only` serves the recordings used by the demo."""

    def __init__(self, folder: Path, read_only: bool = False) -> None:
        self.folder = folder
        self.read_only = read_only

    def get(self, key: str) -> dict[str, Any] | None:
        path = self.folder / f"{key}.json"
        if not path.exists():
            return None
        data: dict[str, Any] = json.loads(path.read_text("utf-8"))
        return data

    def put(self, key: str, value: dict[str, Any]) -> None:
        if not self.read_only:
            self.folder.mkdir(parents=True, exist_ok=True)
            text = json.dumps(value, ensure_ascii=False, indent=1)
            (self.folder / f"{key}.json").write_text(text, "utf-8")


class ChatClient:
    def __init__(
        self,
        config: LLMConfig,
        cache: ReplyCache | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        retry_wait: float = 2.0,
    ) -> None:
        self.model = config.model
        self._config = config
        self._cache = cache
        self._retry_wait = retry_wait
        self._slots = asyncio.Semaphore(config.max_concurrency)
        headers = {"Authorization": f"Bearer {config.api_key}"} if config.api_key else {}
        self._http = httpx.AsyncClient(
            base_url=config.base_url, headers=headers, timeout=300, transport=transport
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def ask[T: BaseModel](self, messages: Messages, schema: type[T]) -> Reply[T]:
        """Ask for JSON in the given shape. An answer in the wrong shape gets one more try."""
        tokens_in = tokens_out = 0
        for attempt in (1, 2):
            data = await self._complete(messages, schema)
            tokens_in += data["input_tokens"]
            tokens_out += data["output_tokens"]
            try:
                value = schema.model_validate_json(data["content"])
                if self._cache:  # only usable answers are kept
                    self._cache.put(self._key(messages, schema), data)
                return Reply(value, tokens_in, tokens_out, attempt, data["model"])
            except ValidationError as exc:
                error = str(exc)[:500]
            messages = [
                *messages,
                {"role": "assistant", "content": data["content"] or "(empty)"},
                {"role": "user", "content": f"The JSON does not match the schema: {error}"},
            ]
        raise LLMError(
            f"the model did not return valid {schema.__name__} JSON twice in a row",
            tokens_in,
            tokens_out,
            2,
        )

    async def _complete(self, messages: Messages, schema: type[BaseModel]) -> dict[str, Any]:
        if self._cache and (hit := self._cache.get(self._key(messages, schema))):
            return hit
        body = {
            "model": self.model,
            "messages": messages,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "schema": schema.model_json_schema(),
                    "strict": True,
                },
            },
        }
        async with self._slots:
            response = await self._post(body)
        try:
            data = response.json()
            usage = data.get("usage") or {}
            result = {
                "model": data.get("model") or self.model,
                "content": data["choices"][0]["message"]["content"] or "",
                "input_tokens": int(usage.get("prompt_tokens", 0)),
                "output_tokens": int(usage.get("completion_tokens", 0)),
            }
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError("the endpoint sent an answer in an unknown format") from exc
        return result

    def _key(self, messages: Messages, schema: type[BaseModel]) -> str:
        return cache_key(self.model, messages, schema.model_json_schema())

    async def _post(self, body: dict[str, Any]) -> httpx.Response:
        for attempt in range(3):
            try:
                response = await self._http.post("/chat/completions", json=body)
            except httpx.HTTPError as exc:
                if attempt == 2:
                    raise LLMError(f"cannot reach the endpoint: {type(exc).__name__}") from exc
            else:
                if response.status_code == 200:
                    return response
                if attempt == 2 or response.status_code not in (408, 429, 500, 502, 503, 529):
                    raise LLMError(
                        f"the endpoint answered HTTP {response.status_code}: {response.text[:200]}"
                    )
            await asyncio.sleep(self._retry_wait * 2**attempt)
        raise AssertionError("unreachable")


class RecordedLLM:
    """Answers only from recordings. Used by the demo; it never makes anything up."""

    def __init__(self, folder: Path, model: str) -> None:
        self.model = model
        self._cache = ReplyCache(folder, read_only=True)

    async def ask[T: BaseModel](self, messages: Messages, schema: type[T]) -> Reply[T]:
        data = self._cache.get(cache_key(self.model, messages, schema.model_json_schema()))
        if data is None:
            raise LLMError(
                "the demo has no recorded answer for this step (a prompt or a demo page changed); "
                "record it again with `python evals/record_demo.py`"
            )
        return Reply(
            schema.model_validate_json(data["content"]),
            data["input_tokens"],
            data["output_tokens"],
            1,
            data["model"],
        )
