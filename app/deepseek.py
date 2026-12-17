"""DeepSeek text generator, plus a router that sends images to a vision-capable model.

DeepSeek's chat API is OpenAI-compatible. Image input is opt-in (DEEPSEEK_VISION=true)
and sent in the OpenAI format (image_url with a base64 data URL). When DeepSeek can't
handle a photo, the router falls back to Claude if an Anthropic key is configured,
otherwise the bot asks for a text description.
"""

import base64
import logging

import httpx2 as httpx

from .ai import SYSTEM_PROMPT, GenerationResult

log = logging.getLogger(__name__)

API = "https://api.deepseek.com/chat/completions"
BUSY = "ระบบขัดข้องชั่วคราว รบกวนลองใหม่อีกครั้งนะคะ 🙏"


class DeepSeekGenerator:
    def __init__(self, api_key: str, model: str = "deepseek-flash", http: httpx.AsyncClient | None = None,
                 vision: bool = False, vision_model: str | None = None,
                 system: str = SYSTEM_PROMPT, max_tokens: int = 4000):
        self._system = system
        self._max_tokens = max_tokens
        self._http = http or httpx.AsyncClient(timeout=120.0)
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._model = model
        self.supports_images = vision
        self._vision_model = vision_model or model

    async def generate(self, *, text: str | None = None, image: bytes | None = None,
                       media_type: str = "image/jpeg") -> GenerationResult:
        if image is not None:
            if not self.supports_images:
                return GenerationResult(NO_IMAGE_TEXT, ok=False)
            data_url = f"data:{media_type};base64,{base64.standard_b64encode(image).decode()}"
            user_content = [
                {"type": "image_url", "image_url": {"url": data_url}},
                {"type": "text", "text": text or "ช่วยเขียนคอนเทนต์ขายสินค้าในรูปนี้ให้หน่อย"},
            ]
            model = self._vision_model
        else:
            user_content, model = text or "", self._model
        try:
            r = await self._http.post(API, headers=self._headers, json={
                "model": model,
                "max_tokens": self._max_tokens,
                "messages": [
                    {"role": "system", "content": self._system},
                    {"role": "user", "content": user_content},
                ],
            })
        except httpx.HTTPError:
            log.exception("DeepSeek connection error")
            return GenerationResult(BUSY, ok=False)

        if image is not None and r.status_code in (400, 422):
            # Most likely this model doesn't accept images.
            log.error("DeepSeek rejected an image (HTTP %s): %s", r.status_code, r.text[:500])
            return GenerationResult(NO_IMAGE_TEXT, ok=False)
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


    async def complete(self, system: str, user: str, max_tokens: int = 4000) -> str:
        """Plain text completion for internal jobs (e.g. marketing scripts). Raises on failure."""
        r = await self._http.post(API, headers=self._headers, json={
            "model": self._model,
            "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        })
        if r.status_code != 200:
            raise RuntimeError(f"DeepSeek HTTP {r.status_code}: {r.text[:300]}")
        choice = (r.json().get("choices") or [{}])[0]
        text = ((choice.get("message") or {}).get("content") or "").strip()
        if not text:
            raise RuntimeError(f"DeepSeek returned empty text (finish_reason={choice.get('finish_reason')})")
        return text


NO_IMAGE_TEXT = (
    "ตอนนี้บอทยังอ่านรูปไม่ได้ค่ะ 🙏\n"
    "รบกวนพิมพ์รายละเอียดสินค้าแทน เช่น ชื่อสินค้า ราคา ขนาด และจุดเด่น"
)


class RoutingGenerator:
    """Text -> primary. Images -> primary if it reads images, else (or if it fails) -> fallback."""

    def __init__(self, primary, fallback=None):
        self.primary = primary
        self.fallback = fallback
        self.supports_images = getattr(primary, "supports_images", False) or fallback is not None

    async def generate(self, *, text: str | None = None, image: bytes | None = None,
                       media_type: str = "image/jpeg") -> GenerationResult:
        if image is None:
            return await self.primary.generate(text=text)
        if getattr(self.primary, "supports_images", False):
            result = await self.primary.generate(text=text, image=image, media_type=media_type)
            if result.ok or self.fallback is None:
                return result
            log.warning("Primary model failed on an image; falling back")
        if self.fallback is None:
            return GenerationResult(NO_IMAGE_TEXT, ok=False)
        return await self.fallback.generate(text=text, image=image, media_type=media_type)

    async def complete(self, system: str, user: str, max_tokens: int = 4000) -> str:
        return await self.primary.complete(system, user, max_tokens)
