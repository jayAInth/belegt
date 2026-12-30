"""Prompts and rules that this package and the web app in `web/` both read."""

import json
from importlib.resources import files
from typing import Any


def load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((files(__name__) / f"{name}.json").read_text("utf-8"))
    return data
