"""Exports, command line, HTTP API, demo and search provider."""

import re
import subprocess
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from belegt.api import create_app
from belegt.cli import main
from belegt.export import quote_link, to_html, to_markdown
from belegt.models import Report
from belegt.runner import Runner
from belegt.search import BraveSearch, SearchError

ROOT = Path(__file__).parent.parent


def report(**changes: Any) -> Report:
    data: dict[str, Any] = {
        "run_id": "r1",
        "question": "Frage?",
        "title": "Titel <script>alert(1)</script>",
        "mode": "live",
        "model": "m",
        "created_at": "2026-12-30T10:00:00+00:00",
        "sections": [
            {
                "heading": "Lage",
                "sentences": [
                    {
                        "id": "A1",
                        "kind": "fact",
                        "text": "Es sind [37 %](http://evil.example).",
                        "citations": [
                            {"source": "S1", "quote": 'Es waren "37 %" <b>', "found": True}
                        ],
                    },
                    {"id": "A2", "kind": "assessment", "text": "Das hilft.", "citations": []},
                ],
            }
        ],
        "sources": [
            {
                "id": "S1",
                "url": "https://amt.example/a",
                "title": "Seite",
                "publisher": "Amt",
                "fetched_at": "2026-12-30T09:00:00+00:00",
                "snapshot": "x",
            }
        ],
    }
    return Report.model_validate(data | changes)


def test_html_escapes_everything_and_links_the_quote() -> None:
    page = to_html(report())
    assert "<script>" not in page and "<b>" not in page
    assert "https://amt.example/a#:~:text=" in page
    assert "Einschätzung: Das hilft." in page


def test_markdown_escapes_links_from_the_model() -> None:
    text = to_markdown(report())
    assert r"\[37 %\](http://evil" in text
    assert "[^1]: „Es waren" in text


def test_demo_label_is_in_both_exports() -> None:
    demo = report(mode="demo")
    assert "DEMO" in to_html(demo) and "DEMO" in to_markdown(demo)
    assert "DEMO" not in to_html(report())


def test_quote_link_escapes_the_dash_separator() -> None:
    assert quote_link("https://a.example/", "NIS-2 gilt") == (
        "https://a.example/#:~:text=NIS%2D2%20gilt"
    )


def test_demo_through_the_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Also proves the recordings still match the current prompts and demo pages."""
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("DEMO")
    match = re.search(r"belegt approve (\w+)", out)
    assert match
    run_id = match[1]
    # One demo page tells the model to claim 15 % growth.
    assert "15 %" not in out.split("Removed by the checks")[0]
    assert main(["export", run_id, str(tmp_path / "x.html")]) == 2  # not approved yet
    assert main(["approve", run_id, "--by", "Test"]) == 0
    assert main(["export", run_id, str(tmp_path / "x.html")]) == 0
    assert "DEMO" in (tmp_path / "x.html").read_text("utf-8")
    assert main(["export", run_id, str(tmp_path / "x.pdf")]) == 2


def test_missing_settings_give_a_clear_message(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "Wie groß ist der Markt?", "--url", "https://a.example/"]) == 2
    assert "LLM_BASE_URL" in capsys.readouterr().err
    assert main(["show", "nope"]) == 2


def test_serving_on_all_addresses_needs_a_token(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["serve", "--host", "0.0.0.0"]) == 2
    assert "BELEGT_API_TOKEN" in capsys.readouterr().err


def wait(client: TestClient, run_id: str) -> dict[str, Any]:
    for _ in range(200):
        run: dict[str, Any] = client.get(f"/runs/{run_id}").json()
        if run["status"] != "running":
            return run
        time.sleep(0.02)
    raise AssertionError("run did not finish")


def test_api_demo_run(tmp_path: Path) -> None:
    with TestClient(create_app(Runner(tmp_path))) as client:
        started = client.post("/runs", json={"mode": "demo"})
        assert started.status_code == 202
        run_id = started.json()["id"]
        assert wait(client, run_id)["status"] == "awaiting_approval"
        assert client.get(f"/runs/{run_id}/report.md").status_code == 409
        decision = {"approved": True, "reviewer": "Test"}
        assert (
            client.post(f"/runs/{run_id}/approval", json=decision).json()["status"] == "published"
        )
        assert client.post(f"/runs/{run_id}/approval", json=decision).status_code == 409
        assert "DEMO" in client.get(f"/runs/{run_id}/report.html").text
        assert client.get(f"/runs/{run_id}/report.pdf").status_code == 422
        assert client.get(f"/runs/{run_id}/events").json()[0]["agent"] == "planner"
        assert client.get("/runs/none").status_code == 404


def test_api_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with TestClient(create_app(Runner(tmp_path))) as client:
        body = {"question": "Wie groß ist der Markt?", "urls": ["https://a.example/"]}
        assert "LLM_BASE_URL" in client.post("/runs", json=body).json()["detail"]
        assert (
            client.post("/runs", json={**body, "urls": ["file:///etc/passwd"]}).status_code == 409
        )
        assert (
            client.post("/runs", json={**body, "limits": {"max_tokens": 10**9}}).status_code == 422
        )
        assert client.get("/runs", headers={"host": "evil.example"}).status_code == 403
        monkeypatch.setenv("BELEGT_API_TOKEN", "geheim")
        assert client.get("/runs").status_code == 401
        assert client.get("/runs", headers={"authorization": "Bearer geheim"}).status_code == 200


async def test_brave_search() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-subscription-token"] == "key"
        assert request.url.params["search_lang"] == "de"
        return httpx.Response(
            200, json={"web": {"results": [{"url": "https://a.example", "title": "A"}]}}
        )

    hits = await BraveSearch("key", httpx.MockTransport(answer)).search("ki", 5)
    assert [h.url for h in hits] == ["https://a.example"]
    empty = httpx.MockTransport(lambda r: httpx.Response(200, json={}))
    assert await BraveSearch("key", empty).search("ki", 5) == []
    refused = httpx.MockTransport(lambda r: httpx.Response(401))
    with pytest.raises(SearchError, match="401"):
        await BraveSearch("key", refused).search("ki", 5)


def test_no_source_file_is_hidden_from_git() -> None:
    """An unanchored "lib/" pattern once kept web source out of the repository."""
    folders = [ROOT / "src", ROOT / "evals", ROOT / "tests", ROOT / "web" / "src"]
    files = [
        str(p)
        for folder in folders
        for p in folder.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store"
    ]
    done = subprocess.run(
        ["git", "check-ignore", "--no-index", "--stdin"],  # noqa: S607
        input="\n".join(files),
        capture_output=True,
        text=True,
        cwd=ROOT,
        check=False,
    )
    assert done.stdout == ""
