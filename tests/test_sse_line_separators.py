import asyncio
from unittest.mock import patch

import httpx

from freefall.providers import _http
from freefall.providers.base import Message
from freefall.providers.openai_compatible import OpenAICompatibleProvider
from freefall.providers.openai_responses import OpenAIResponses

LS = chr(0x2028)  # line separator
PS = chr(0x2029)  # paragraph separator


def _client(monkeypatch, chunks: list[bytes]):
    transport = httpx.MockTransport(lambda _: httpx.Response(200, content=b"".join(chunks)))
    client = httpx.AsyncClient(transport=transport)
    monkeypatch.setattr(_http, "client", lambda base_url: client)
    return client


def collect(monkeypatch, chunks: list[bytes]) -> list[str]:
    async def stream():
        _client(monkeypatch, chunks)
        provider = OpenAICompatibleProvider("test", None, "https://example.invalid")
        return [s async for s in provider.stream([Message("user", "hello")])]

    return asyncio.run(stream())


def collect_responses(monkeypatch, chunks: list[bytes]) -> list[str]:
    async def stream():
        client = _client(monkeypatch, chunks)
        with patch("httpx.AsyncClient", return_value=client):
            provider = OpenAIResponses(api_key="test")
            return [s async for s in provider.stream([Message("user", "hello")])]

    return asyncio.run(stream())


def test_json_string_with_raw_line_separator_survives_one_event(monkeypatch):
    # A raw U+2028 inside a JSON string is not an SSE line ending; the event
    # must arrive whole instead of being split (and dropped) at the separator.
    body = (
        'data: {"choices": [{"delta": {"content": "caf%safter"}}]}' % LS
        + "\n"
        + 'data: {"choices": [{"delta": {"content": "ok"}}]}\n'
        + "data: [DONE]\n"
    ).encode("utf-8")
    assert collect(monkeypatch, [body]) == ["caf" + LS + "after", "ok"]


def test_line_separator_and_paragraph_separator_both_survive(monkeypatch):
    body = ('data: {"choices": [{"delta": {"content": "a%sb%sc"}}]}' % (LS, PS) + "\n" + "data: [DONE]\n").encode(
        "utf-8"
    )
    assert collect(monkeypatch, [body]) == ["a" + LS + "b" + PS + "c"]


def test_cr_and_lf_across_chunk_boundaries_stay_field_separators(monkeypatch):
    # A CRLF split across transport chunks must still end the event, and the
    # next event stays intact.
    assert collect(
        monkeypatch,
        [
            b'data: {"choices": [{"delta": {"content": "x"}}]}\r',
            b"\ndata: [DONE]\r\n",
        ],
    ) == ["x"]


def test_responses_delta_with_raw_line_separator_arrives_whole(monkeypatch):
    body = (
        'data: {"type": "response.output_text.delta", "delta": "caf%safter"}' % LS
        + "\n"
        + 'data: {"type": "response.completed", "response": {}}\n'
    ).encode("utf-8")
    assert collect_responses(monkeypatch, [body]) == ["caf" + LS + "after"]
