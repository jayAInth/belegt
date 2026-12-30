from typing import Any

import httpcore
import httpx
import pytest

from belegt.netguard import BlockedAddress, GuardedBackend, check_url, guarded_client, is_public


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1", "10.0.0.5", "172.16.0.1", "192.168.1.1", "169.254.169.254", "100.64.0.1",
        "0.0.0.0", "224.0.0.1", "::1", "::", "fe80::1", "fe80::1%en0", "fd00::1",
        "::ffff:127.0.0.1", "::ffff:169.254.169.254", "64:ff9b::7f00:1", "2002:7f00:1::",
    ],
)  # fmt: skip
def test_non_public_addresses(address: str) -> None:
    assert not is_public(address)


def test_public_addresses() -> None:
    assert is_public("93.184.215.14")
    assert is_public("2606:4700::1111")


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd", "ftp://example.org/", "http://", "http://user:pw@example.org/",
        "http://example.org:6379/", "http://example.org:99999/", "gopher://example.org",
    ],
)  # fmt: skip
def test_refused_urls(url: str) -> None:
    with pytest.raises(BlockedAddress):
        check_url(url)


class RecordingBackend(httpcore.AsyncMockBackend):
    def __init__(self) -> None:
        super().__init__([b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok"])
        self.connected: list[str] = []

    async def connect_tcp(self, host: str, *args: Any, **kwargs: Any) -> Any:
        self.connected.append(host)
        return await super().connect_tcp(host, *args, **kwargs)


def _resolver(*answers: list[str]) -> Any:
    queue = list(answers)

    async def resolve(host: str, port: int) -> list[str]:
        return queue.pop(0) if len(queue) > 1 else queue[0]

    return resolve


async def test_connects_to_the_checked_address() -> None:
    inner = RecordingBackend()
    client = guarded_client(GuardedBackend(_resolver(["93.184.215.14"], ["127.0.0.1"]), inner))
    response = await client.get("http://example.org/")
    assert response.text == "ok"
    # The address that was checked is the one used; a second lookup would have said 127.0.0.1.
    assert inner.connected == ["93.184.215.14"]


@pytest.mark.parametrize("answers", [["127.0.0.1"], ["93.184.215.14", "10.0.0.1"]])
async def test_private_answer_blocks_the_host(answers: list[str]) -> None:
    inner = RecordingBackend()
    client = guarded_client(GuardedBackend(_resolver(answers), inner))
    with pytest.raises(BlockedAddress):
        await client.get("http://intern.example.org/")
    assert inner.connected == []


@pytest.mark.parametrize("host", ["localhost", "2130706433", "0x7f.1", "[::1]", "127.1"])
async def test_spellings_of_localhost(host: str) -> None:
    """Real resolver: whatever form the system accepts, the resulting address is checked."""
    async with guarded_client() as client:
        with pytest.raises((BlockedAddress, httpx.ConnectError, httpx.InvalidURL)):
            await client.get(f"http://{host}/")


async def test_proxy_variables_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    inner = RecordingBackend()
    client = guarded_client(GuardedBackend(_resolver(["93.184.215.14"]), inner))
    assert (await client.get("http://example.org/")).status_code == 200
