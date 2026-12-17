"""Daily marketing clips: AI writes a short demo script, we render a 9:16 video and send it
(plus a ready-to-paste post caption) to the admin in LINE, ready to post on TikTok / Reels.

Posting to TikTok automatically needs TikTok's Content Posting API approval, so the last
step (upload) stays manual: open the clip in LINE, save it, post it with the caption.
"""

import json
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import media
from .niches import SELLER, Niche

log = logging.getLogger(__name__)

BANGKOK = timezone(timedelta(hours=7))  # Thailand has no daylight saving time

def _extract_json(text: str) -> dict:
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fenced:
        text = fenced.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        text = text[start:end + 1] if start >= 0 and end > start else text
    data = json.loads(text)
    for key in ("product", "hook", "pain", "title", "caption", "post_caption", "hashtags"):
        if key not in data:
            raise ValueError(f"missing {key}")
    if isinstance(data["caption"], str):
        data["caption"] = [ln for ln in data["caption"].split("\n") if ln.strip()]
    return data


# A different opening style each day, so clips differ in shape and not only in product.
ANGLES = [
    "เปิดด้วยคำถามที่คนอยากรู้คำตอบ",
    "เปิดด้วยตัวเลข (ราคา เวลา หรือจำนวน) ที่สะดุดตา",
    "เปิดด้วยปัญหาที่เจอบ่อยในชีวิตจริง",
    "เปิดด้วยเคล็ดลับที่น้อยคนรู้",
    "เปิดด้วยเสียงบ่นของลูกค้าหรือแม่ค้า",
    "เปิดด้วยการเปรียบเทียบก่อน-หลังใช้บอท",
    "เปิดด้วยเรื่องเล่าสั้น ๆ 1 ประโยค",
]


class MarketingStudio:
    def __init__(self, generator, media_dir: Path, public_base_url: str, line_id: str, trial_days: int,
                 niche: Niche = SELLER):
        self.niche = niche
        self.gen = generator
        self.dir = media_dir
        self.base_url = public_base_url.rstrip("/")
        self.line_id = line_id
        self.trial_days = trial_days

    def _recent(self, key: str, n: int = 30) -> list[str]:
        files = sorted(self.dir.glob("*.json"))[-n:]
        out = []
        for f in files:
            try:
                out.append(json.loads(f.read_text())[key])
            except (OSError, ValueError, KeyError):
                pass
        return out

    def _recent_products(self, n: int = 30) -> list[str]:
        return self._recent("product", n)

    def made_today(self) -> bool:
        today = datetime.now(BANGKOK).strftime("%Y%m%d")
        return any(self.dir.glob(f"{today}-*.json"))

    async def write_script(self) -> dict:
        now = datetime.now(BANGKOK)
        cats = self.niche.marketing_categories
        category = cats[now.toordinal() % len(cats)]
        angle = ANGLES[now.toordinal() % len(ANGLES)]
        recent = "\n".join(f"- {p}" for p in self._recent_products()) or "- (ยังไม่มี)"
        hooks = "\n".join(f"- {h}" for h in self._recent("hook", 14)) or "- (ยังไม่มี)"
        system = (self.niche.marketing_prompt.replace("{brand}", self.niche.brand)
                  .replace("{line_id}", self.line_id).replace("{trial_days}", str(self.trial_days)))
        user = (f"{self.niche.marketing_category_label}: {category}\n"
                f"สไตล์การเปิดคลิปวันนี้: {angle}\n"
                f"สินค้า/ตัวอย่างที่เคยใช้แล้ว ห้ามซ้ำหรือคล้าย:\n{recent}\n"
                f"ประโยคเปิด (hook) ที่เคยใช้แล้ว ห้ามซ้ำหรือคล้าย:\n{hooks}")
        last_error: Exception | None = None
        for attempt in range(3):  # models occasionally return empty/broken JSON; try again
            try:
                # Thinking models can spend a small budget on reasoning and return nothing: give room.
                reply = await self.gen.complete(system, user, max_tokens=4000 + 2000 * attempt)
                if not reply.strip():
                    raise ValueError("AI ตอบกลับว่างเปล่า")
                return _extract_json(reply)
            except (ValueError, RuntimeError) as e:  # JSONDecodeError is a ValueError
                last_error = e
                log.warning("Marketing script attempt %d failed: %s", attempt + 1, e)
        raise RuntimeError(f"Could not get a usable script: {last_error}")

    async def make_clip(self) -> dict:
        """Write a script, render the clip and preview, and save everything under media_dir."""
        script = await self.write_script()
        lid = self.line_id
        cap = [str(c) for c in script["caption"]][:4]
        n = self.niche
        frames = [
            (media.scene_hook(script["hook"], script["pain"], lid, n), 3.0),
            (media.scene_input(script["product"], lid, n), 3.0),
            (media.scene_output(script["title"], cap, 2, lid, n), 2.5),
            (media.scene_output(script["title"], cap, len(cap), lid, n), 3.5),
            (media.scene_cta(lid, self.trial_days, n), 3.5),
        ]
        name = f"{datetime.now(BANGKOK):%Y%m%d}-{secrets.token_urlsafe(9)}"
        self.dir.mkdir(parents=True, exist_ok=True)
        await media.encode_video(frames, self.dir / f"{name}.mp4")
        frames[0][0].convert("RGB").resize((540, 960)).save(self.dir / f"{name}.jpg", quality=85)
        script["file"] = name
        (self.dir / f"{name}.json").write_text(json.dumps(script, ensure_ascii=False, indent=2))
        return script

    def post_text(self, script: dict) -> str:
        tags = " ".join(t if t.startswith("#") else f"#{t}" for t in script.get("hashtags", []))
        return (
            "🎬 คลิปการตลาดวันนี้พร้อมแล้ว\n"
            "วิธีโพสต์: กดค้างที่วิดีโอ → บันทึก → อัปโหลดลง TikTok / Reels แล้วก๊อปข้อความด้านล่างไปวาง\n"
            "(ใส่เพลงที่กำลังฮิตในแอปตอนโพสต์ จะช่วยให้คนเห็นมากขึ้น)\n"
            "────────────\n"
            f"{script['post_caption']}\n\n{tags}"
        )

    def urls(self, script: dict) -> tuple[str, str]:
        name = script["file"]
        return f"{self.base_url}/media/{name}.mp4", f"{self.base_url}/media/{name}.jpg"
