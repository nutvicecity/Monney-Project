"""DeepSeek text generator, plus a router that sends images to a vision-capable model.

DeepSeek's chat API is OpenAI-compatible and text-only, so photos go to Claude
when an Anthropic key is configured; otherwise the bot asks for a text description.
"""

import logging

import httpx2 as httpx

from .ai import SYSTEM_PROMPT, GenerationResult

log = logging.getLogger(__name__)

API = "https://api.deepseek.com/chat/completions"
BUSY = "ระบบขัดข้องชั่วคราว รบกวนลองใหม่อีกครั้งนะคะ 🙏"


class DeepSeekGenerator:
    supports_images = False

    def __init__(self, api_key: str, model: str = "deepseek-chat", http: httpx.AsyncClient | None = None):
        self._http = http or httpx.AsyncClient(timeout=120.0)
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._model = model

    async def generate(self, *, text: str | None = None, image: bytes | None = None,
                       media_type: str = "image/jpeg") -> GenerationResult:
        if image is not None:
            return GenerationResult(NO_IMAGE_TEXT, ok=False)
        try:
            r = await self._http.post(API, headers=self._headers, json={
                "model": self._model,
                "max_tokens": 4000,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": text or ""},
                ],
            })
        except httpx.HTTPError:
            log.exception("DeepSeek connection error")
            return GenerationResult(BUSY, ok=False)

        if r.status_code == 429:
            return GenerationResult("ตอนนี้มีคนใช้งานเยอะ รบกวนลองใหม่อีกครั้งในอีก 1 นาทีนะคะ 🙏", ok=False)
        if r.status_code == 402:
            log.error("DeepSeek account has insufficient balance")
            return GenerationResult(BUSY, ok=False)
        if r.status_code != 200:
            log.error("DeepSeek HTTP %s: %s", r.status_code, r.text[:500])
            return GenerationResult(BUSY, ok=False)

        body = r.json()
        usage = body.get("usage") or {}
        tokens = dict(input_tokens=usage.get("prompt_tokens", 0), output_tokens=usage.get("completion_tokens", 0))
        choice = (body.get("choices") or [{}])[0]
        out = ((choice.get("message") or {}).get("content") or "").strip()
        if choice.get("finish_reason") == "content_filter" or not out:
            return GenerationResult("ขออภัย ระบบสร้างคอนเทนต์ไม่สำเร็จ ลองใหม่อีกครั้งนะคะ", ok=False, **tokens)
        return GenerationResult(out, ok=True, **tokens)


NO_IMAGE_TEXT = (
    "ตอนนี้บอทยังอ่านรูปไม่ได้ค่ะ 🙏\n"
    "รบกวนพิมพ์รายละเอียดสินค้าแทน เช่น ชื่อสินค้า ราคา ขนาด และจุดเด่น"
)


class RoutingGenerator:
    """Text -> text_gen; images -> image_gen (or a polite 'please type it' reply)."""

    def __init__(self, text_gen, image_gen=None):
        self.text_gen = text_gen
        self.image_gen = image_gen
        self.supports_images = image_gen is not None

    async def generate(self, *, text: str | None = None, image: bytes | None = None,
                       media_type: str = "image/jpeg") -> GenerationResult:
        if image is not None:
            if self.image_gen is None:
                return GenerationResult(NO_IMAGE_TEXT, ok=False)
            return await self.image_gen.generate(text=text, image=image, media_type=media_type)
        return await self.text_gen.generate(text=text)
