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

log = logging.getLogger(__name__)

BANGKOK = timezone(timedelta(hours=7))  # Thailand has no daylight saving time

CATEGORIES = [
    "เสื้อผ้าแฟชั่นผู้หญิง", "เสื้อผ้าผู้ชาย", "กระเป๋า", "รองเท้า", "เครื่องประดับ", "สกินแคร์ (ไม่อ้างผลการรักษา)",
    "เครื่องสำอาง", "ของใช้ในบ้าน", "ของตกแต่งห้อง", "อุปกรณ์ครัว", "ขนม/ของกินแห้ง", "เครื่องดื่ม",
    "ของเล่นเด็ก", "ของใช้สัตว์เลี้ยง", "อุปกรณ์มือถือ", "อุปกรณ์ออกกำลังกาย", "เครื่องเขียน", "ต้นไม้/อุปกรณ์ทำสวน",
    "ของฝาก/สินค้าโอทอป", "อุปกรณ์รถยนต์",
]

SCRIPT_SYSTEM = """คุณคือนักการตลาดคอนเทนต์สั้นบน TikTok สำหรับบริการ "แคปชันขายดี AI"
(บอท LINE ที่ช่วยแม่ค้าออนไลน์เขียนชื่อสินค้า SEO แคปชันขาย สคริปต์คลิป และแฮชแท็ก จากรูปหรือข้อความสินค้า)
ให้คิดคลิปเดโม 15 วินาที 1 คลิป ที่โชว์ว่าแม่ค้าพิมพ์สินค้าสั้น ๆ แล้วได้คอนเทนต์ขายกลับมา

ตอบเป็น JSON อย่างเดียว ไม่มีข้อความอื่น ตามรูปแบบนี้:
{
  "product": "ข้อความที่แม่ค้าพิมพ์ส่งบอท สั้น ๆ แบบคนจริงพิมพ์ ไม่เกิน 70 ตัวอักษร มีราคา",
  "hook": "ประโยคเปิดคลิปที่หยุดนิ้วแม่ค้าได้ ไม่เกิน 40 ตัวอักษร เว้นวรรคระหว่างวลี",
  "pain": "ปัญหาที่แม่ค้าเจอ ไม่เกิน 60 ตัวอักษร เว้นวรรคระหว่างวลี",
  "title": "ชื่อสินค้า SEO ที่บอทเขียนให้ ไม่เกิน 90 ตัวอักษร ห้ามมีราคา",
  "caption": ["แคปชันขายบรรทัดที่ 1", "บรรทัดที่ 2", "บรรทัดที่ 3", "บรรทัดที่ 4 ชวนกดสั่ง"],
  "post_caption": "แคปชันสำหรับโพสต์คลิปนี้บน TikTok ไม่เกิน 250 ตัวอักษร ชวนเพิ่มเพื่อน LINE {line_id} ทดลองฟรี {trial_days} วัน",
  "hashtags": ["#แม่ค้าออนไลน์", "... รวม 6-8 แท็ก"]
}

กฎ:
- ภาษาไทยเป็นกันเอง เหมือนแม่ค้าคุยกัน ไม่ใช้ศัพท์การตลาดยาก ๆ
- แต่ละบรรทัดของ caption ไม่เกิน 60 ตัวอักษร
- ห้ามอ้างสรรพคุณเกินจริงหรือผลทางการแพทย์ ห้ามสัญญาว่าขายดีแน่นอนหรือรวยแน่นอน
- ห้ามใช้ชื่อแบรนด์จริงของคนอื่น"""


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


class MarketingStudio:
    def __init__(self, generator, media_dir: Path, public_base_url: str, line_id: str, trial_days: int):
        self.gen = generator
        self.dir = media_dir
        self.base_url = public_base_url.rstrip("/")
        self.line_id = line_id
        self.trial_days = trial_days

    def _recent_products(self, n: int = 14) -> list[str]:
        files = sorted(self.dir.glob("*.json"))[-n:]
        out = []
        for f in files:
            try:
                out.append(json.loads(f.read_text())["product"])
            except (OSError, ValueError, KeyError):
                pass
        return out

    def made_today(self) -> bool:
        today = datetime.now(BANGKOK).strftime("%Y%m%d")
        return any(self.dir.glob(f"{today}-*.json"))

    async def write_script(self) -> dict:
        now = datetime.now(BANGKOK)
        category = CATEGORIES[(now.toordinal() + len(self._recent_products())) % len(CATEGORIES)]
        recent = "\n".join(f"- {p}" for p in self._recent_products()) or "- (ยังไม่มี)"
        system = SCRIPT_SYSTEM.replace("{line_id}", self.line_id).replace("{trial_days}", str(self.trial_days))
        user = f"หมวดสินค้าวันนี้: {category}\nสินค้าที่เคยใช้แล้ว ห้ามซ้ำ:\n{recent}"
        last_error: Exception | None = None
        for _ in range(2):  # models occasionally return broken JSON; try once more
            try:
                return _extract_json(await self.gen.complete(system, user, max_tokens=2000))
            except (ValueError, json.JSONDecodeError) as e:
                last_error = e
        raise RuntimeError(f"Could not get a usable script: {last_error}")

    async def make_clip(self) -> dict:
        """Write a script, render the clip and preview, and save everything under media_dir."""
        script = await self.write_script()
        lid = self.line_id
        cap = [str(c) for c in script["caption"]][:4]
        frames = [
            (media.scene_hook(script["hook"], script["pain"], lid), 3.0),
            (media.scene_input(script["product"], lid), 3.0),
            (media.scene_output(script["title"], cap, 2, lid), 2.5),
            (media.scene_output(script["title"], cap, len(cap), lid), 3.5),
            (media.scene_cta(lid, self.trial_days), 3.5),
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
