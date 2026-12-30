"""Settings from environment variables and per-run budgets."""

import os
from dataclasses import asdict, dataclass
from pathlib import Path


class ConfigError(Exception):
    """A setting is missing or invalid. The message is shown to the user as is."""


@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    api_key: str
    model: str
    max_concurrency: int = 2

    @classmethod
    def from_env(cls) -> "LLMConfig":
        values = {k: os.environ.get(k, "").strip() for k in ("LLM_BASE_URL", "LLM_MODEL")}
        missing = [k for k, v in values.items() if not v]
        if missing:
            raise ConfigError(
                f"Live mode needs {' and '.join(missing)} (and LLM_API_KEY if your endpoint "
                "requires one). See .env.example, or run `belegt demo`, which needs no key."
            )
        return cls(
            base_url=values["LLM_BASE_URL"].rstrip("/"),
            api_key=os.environ.get("LLM_API_KEY", "").strip(),
            model=values["LLM_MODEL"],
            max_concurrency=int(os.environ.get("LLM_MAX_CONCURRENCY", "2")),
        )


@dataclass(frozen=True)
class Budget:
    """Hard limits for one run. Reaching one stops the run; it can be resumed with more."""

    max_model_calls: int = 14
    max_tokens: int = 200_000
    max_pages: int = 8
    max_seconds: int = 900

    def as_dict(self) -> dict[str, int]:
        return asdict(self)


def home() -> Path:
    path = Path(os.environ.get("BELEGT_HOME", ".belegt"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def user_agent() -> str:
    return os.environ.get("BELEGT_USER_AGENT", "").strip() or "belegt-research/0.1"
