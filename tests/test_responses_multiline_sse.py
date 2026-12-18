"""A Responses event split across several `data:` lines is one JSON object.

SSE lets a sender break a field across consecutive `data:` lines of the same
event; the joined lines are the payload. The chat-completions adapters share
`sse_json()`, which joins them; the `/responses` loop parsed each line alone,
so a split event died as "not valid JSON" mid-command.
"""

from __future__ import annotations

from unittest import IsolatedAsyncioTestCase

import httpx

from freefall.providers.base import Message, ProviderError
from freefall.providers.openai_responses import OpenAIResponses
from test_openai_adapters import mock_http


class ResponsesMultiLineSseTest(IsolatedAsyncioTestCase):
    async def test_a_split_event_is_joined_and_parsed(self):
        class Stream(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield b'data: {"type":"response.output_text.delta",\n'
                yield b'data: "delta":"one"}\n'
                yield b"\n"
                yield b'data: {"type":"response.completed","response":{"usage":{"input_tokens":2,"output_tokens":1}}}\n\n'

        def handle(request):
            return httpx.Response(200, stream=Stream())

        with mock_http(handle):
            stream = OpenAIResponses(api_key="test").stream([Message("user", "Hi")])
            self.assertEqual([x async for x in stream], ["one"])

    async def test_single_line_events_still_parse_as_before(self):
        class Stream(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield b'data: {"type":"response.output_text.delta","delta":"one"}\n\n'
                yield b'data: {"type":"response.completed","response":{}}\n\n'

        def handle(request):
            return httpx.Response(200, stream=Stream())

        with mock_http(handle):
            stream = OpenAIResponses(api_key="test").stream([Message("user", "Hi")])
            self.assertEqual([x async for x in stream], ["one"])

    async def test_a_broken_event_is_still_named_as_invalid_json(self):
        class Stream(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield b'data: {"type":"response.output_text.delta"\n'
                yield b"data: and this is not json at all\n"
                yield b"\n"

        def handle(request):
            return httpx.Response(200, stream=Stream())

        with mock_http(handle):
            stream = OpenAIResponses(api_key="test").stream([Message("user", "Hi")])
            with self.assertRaisesRegex(Exception, "not valid JSON"):
                await anext(stream)

    async def test_a_split_event_cut_off_at_end_of_stream_is_not_silent(self):
        class Stream(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield b'data: {"type":"response.output_text.delta","delta":"one"}\n\n'
                yield b'data: {"type":"response.output_text.delta","delta":"cli'
                yield b"\n"

        def handle(request):
            return httpx.Response(200, stream=Stream())

        with mock_http(handle):
            stream = OpenAIResponses(api_key="test").stream([Message("user", "Hi")])
            self.assertEqual(await anext(stream), "one")
            with self.assertRaisesRegex(ProviderError, "ended prematurely"):
                await anext(stream)
