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


# ---- DeepSeek ------------------------------------------------------------
from app.ai import GenerationResult  # noqa: E402
from app.deepseek import NO_IMAGE_TEXT, DeepSeekGenerator, RoutingGenerator  # noqa: E402


def deepseek(captured, status=200, body=None):
    def handler(request: httpx2.Request):
        captured.append((request, json.loads(request.content)))
        return httpx2.Response(status, json=body or {})
    return DeepSeekGenerator("sk-test", http=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)))


def test_deepseek_request_and_parse():
    captured = []
    gen = deepseek(captured, body={
        "choices": [{"message": {"role": "assistant", "content": " 📌 ชื่อสินค้า "}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 30, "completion_tokens": 60},
    })
    result = asyncio.run(gen.generate(text="ครีมกันแดด"))
    req, body = captured[0]
    assert str(req.url) == "https://api.deepseek.com/chat/completions"
    assert req.headers["authorization"] == "Bearer sk-test"
    assert body["model"] == "deepseek-chat"
    assert body["messages"][0]["role"] == "system" and body["messages"][1]["content"] == "ครีมกันแดด"
    assert result.ok and result.text == "📌 ชื่อสินค้า" and (result.input_tokens, result.output_tokens) == (30, 60)


def test_deepseek_errors_are_friendly():
    assert not asyncio.run(deepseek([], status=402).generate(text="x")).ok
    assert not asyncio.run(deepseek([], status=500).generate(text="x")).ok


class Stub:
    def __init__(self, name):
        self.name, self.calls = name, []

    async def generate(self, **kw):
        self.calls.append(kw)
        return GenerationResult(self.name, ok=True)


def test_routing_sends_images_to_claude_and_text_to_deepseek():
    text_gen, image_gen = Stub("deepseek"), Stub("claude")
    router = RoutingGenerator(text_gen, image_gen)
    assert asyncio.run(router.generate(text="hi")).text == "deepseek"
    assert asyncio.run(router.generate(image=b"x", media_type="image/png")).text == "claude"
    assert router.supports_images


def test_routing_without_image_model():
    router = RoutingGenerator(Stub("deepseek"))
    assert not router.supports_images
    assert asyncio.run(router.generate(image=b"x")).text == NO_IMAGE_TEXT
