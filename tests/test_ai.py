import asyncio
import json

import anthropic
import httpx2

from app.ai import ContentGenerator


def make_client(captured, response):
    def handler(request: httpx2.Request):
        captured.append((request, json.loads(request.content)))
        return httpx2.Response(200, json=response)
    return anthropic.AsyncAnthropic(
        api_key="test",
        http_client=anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler)),
    )


def message(content, stop_reason="end_turn"):
    return {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "content": content, "stop_reason": stop_reason, "stop_sequence": None,
            "usage": {"input_tokens": 50, "output_tokens": 80}}


def test_request_shape_and_text_extraction():
    captured = []
    client = make_client(captured, message([
        {"type": "thinking", "thinking": "", "signature": "s"},
        {"type": "text", "text": "📌 ชื่อสินค้า"},
    ]))
    gen = ContentGenerator(client, "claude-opus-5-5", "low")
    result = asyncio.run(gen.generate(image=b"abc", media_type="image/png", text=None))
    req, body = captured[0]
    assert "server-side-fallback-2026-07-01" in req.headers["anthropic-beta"]
    assert body["model"] == "claude-opus-5-5"
    assert body["fallbacks"] == "default"
    assert body["output_config"] == {"effort": "low"}
    assert body["messages"][0]["content"][0]["source"]["media_type"] == "image/png"
    assert result.ok and result.text == "📌 ชื่อสินค้า"
    assert (result.input_tokens, result.output_tokens) == (50, 80)


def test_refusal_is_not_ok():
    client = make_client([], message([], stop_reason="refusal"))
    result = asyncio.run(ContentGenerator(client, "claude-opus-5-5").generate(text="x"))
    assert not result.ok
