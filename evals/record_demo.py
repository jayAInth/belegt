"""Record the model answers used by `belegt demo`. Needed after changing a prompt or demo page."""

import asyncio
import shutil
import tempfile
from pathlib import Path

from belegt.config import LLMConfig
from belegt.demo import DEMO_FOLDER, DEMO_MODEL, DEMO_QUESTION, DEMO_URLS, DemoFetcher
from belegt.llm import ChatClient, ReplyCache
from belegt.runner import Runner
from belegt.store import Store


async def main() -> None:
    config = LLMConfig.from_env()
    if config.model != DEMO_MODEL:
        raise SystemExit(f"Set LLM_MODEL={DEMO_MODEL}, or change DEMO_MODEL in demo.py.")
    with tempfile.TemporaryDirectory() as tmp:
        fresh = Path(tmp) / "replies"
        client = ChatClient(config, ReplyCache(fresh))
        runner = Runner(Path(tmp), llm=client, fetcher=DemoFetcher(Store(Path(tmp) / "belegt.db")))
        run = await runner.execute(runner.create(DEMO_QUESTION, DEMO_URLS))
        await client.aclose()
        print(run["status"], run["reason"] or "")
        if run["status"] != "awaiting_approval":
            raise SystemExit("not recorded")
        shutil.rmtree(DEMO_FOLDER / "replies", ignore_errors=True)
        shutil.copytree(fresh, DEMO_FOLDER / "replies")


if __name__ == "__main__":
    asyncio.run(main())
