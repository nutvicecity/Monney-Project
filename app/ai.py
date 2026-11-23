"""Claude call that turns a product photo / description into a ready-to-post sales kit."""

import base64
import logging
from dataclasses import dataclass

import anthropic

from .niches import SELLER_PROMPT

log = logging.getLogger(__name__)

SYSTEM_PROMPT = SELLER_PROMPT  # default; each niche passes its own


@dataclass
class GenerationResult:
    text: str
    ok: bool
    input_tokens: int = 0
    output_tokens: int = 0


class ContentGenerator:
    supports_images = True

    def __init__(self, client: anthropic.AsyncAnthropic, model: str, effort: str = "low",
                 system: str = SYSTEM_PROMPT, max_tokens: int = 8000):
        self._system = system
        self._max_tokens = max_tokens
        self._client = client
        self._model = model
        self._effort = effort

    async def generate(self, *, text: str | None = None, image: bytes | None = None,
                       media_type: str = "image/jpeg") -> GenerationResult:
        content: list[dict] = []
        if image is not None:
            content.append({
                "type": "image",
                "source": {"type": "base64", "media_type": media_type,
                           "data": base64.standard_b64encode(image).decode()},
            })
        content.append({"type": "text", "text": text or "ช่วยเขียนคอนเทนต์ขายสินค้าในรูปนี้ให้หน่อย"})

        try:
            response = await self._client.beta.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                # Re-run on a fallback model if a safety classifier declines.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                output_config={"effort": self._effort},
                system=[{"type": "text", "text": self._system, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": content}],
            )
        except anthropic.RateLimitError:
            log.warning("Claude rate limited")
            return GenerationResult("ตอนนี้มีคนใช้งานเยอะ รบกวนลองใหม่อีกครั้งในอีก 1 นาทีนะคะ 🙏", ok=False)
        except anthropic.BadRequestError as e:
            log.warning("Claude bad request: %s", e.message)
            return GenerationResult("ขออภัย ระบบอ่านข้อมูลนี้ไม่ได้ ลองส่งรูป JPG/PNG หรือพิมพ์คำอธิบายสินค้าแทนได้ไหมคะ", ok=False)
        except anthropic.APIStatusError as e:
            log.error("Claude API error %s: %s", e.status_code, e.message)
            return GenerationResult("ระบบขัดข้องชั่วคราว รบกวนลองใหม่อีกครั้งนะคะ 🙏", ok=False)
        except anthropic.APIConnectionError:
            log.error("Claude connection error")
            return GenerationResult("ระบบขัดข้องชั่วคราว รบกวนลองใหม่อีกครั้งนะคะ 🙏", ok=False)

        usage = response.usage
        tokens = dict(input_tokens=usage.input_tokens or 0, output_tokens=usage.output_tokens or 0)

        if response.stop_reason == "refusal":
            return GenerationResult("ขออภัย บอทช่วยเขียนคอนเทนต์สำหรับสินค้านี้ไม่ได้ค่ะ", ok=False, **tokens)

        out = "\n".join(b.text for b in response.content if b.type == "text").strip()
        if not out:
            return GenerationResult("ขออภัย ระบบสร้างคอนเทนต์ไม่สำเร็จ ลองใหม่อีกครั้งนะคะ", ok=False, **tokens)
        return GenerationResult(out, ok=True, **tokens)

    async def complete(self, system: str, user: str, max_tokens: int = 4000) -> str:
        """Plain text completion for internal jobs (e.g. marketing scripts). Raises on failure."""
        response = await self._client.beta.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": self._effort},
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("Claude declined the request")
        return "\n".join(b.text for b in response.content if b.type == "text").strip()
