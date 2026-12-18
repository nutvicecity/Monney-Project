"""เปลี่ยนไอเดียภาษาไทยของลูกค้าให้เป็นบทหนังสั้นและรายการช็อต (shot list).

ถ้าตั้ง DEEPSEEK_API_KEY จะให้ DeepSeek เขียนบทจริง (ต้นทุนไม่ถึงบาทต่อเรื่อง).
ถ้าไม่มีคีย์ จะใช้บทตัวอย่างจากแม่แบบ เพื่อให้ลองหน้าเว็บได้ทันที.
"""

import json
import logging
import os
import re
import urllib.error
import urllib.request

from . import pricing

log = logging.getLogger(__name__)

API = "https://api.deepseek.com/chat/completions"
SHOT_SECONDS = pricing.SHOT_SECONDS   # คลิปละ 5 วินาที ราคาต่อช็อตคงที่ คุมต้นทุนง่าย
LENGTHS = tuple(sorted({sec for p in pricing.PACKAGES.values() for sec in p["prices"]}))  # ทุกความยาวที่ขาย
STYLES = {
    "drama": "ดราม่า ซึ้ง",
    "comedy": "ตลก อบอุ่น",
    "horror": "ลึกลับ สยองขวัญ (ไม่โชว์เลือดสาด)",
    "romance": "โรแมนติก",
    "product": "โฆษณาสินค้า",
    "mv": "มิวสิกวิดีโอ",
}
ASPECTS = ("9:16", "16:9")

SYSTEM_PROMPT = """คุณคือผู้กำกับและคนเขียนบทหนังสั้นมืออาชีพ ลูกค้าคนไทยส่งไอเดียมา ให้คุณเขียนบทหนังสั้นที่สร้างด้วย AI วิดีโอได้จริง

กติกา:
- ตอบเป็น JSON อย่างเดียว ตามโครงนี้:
  {"title": "...", "logline": "เรื่องย่อ 1-2 ประโยค", "characters": [{"name": "...", "look_en": "รูปลักษณ์เป็นภาษาอังกฤษ ละเอียด ใช้ซ้ำทุกช็อต"}],
   "shots": [{"no": 1, "seconds": 5, "scene_th": "เกิดอะไรขึ้นในช็อตนี้", "camera": "มุมกล้อง/การเคลื่อนกล้อง",
              "visual_prompt_en": "prompt ภาษาอังกฤษสำหรับโมเดลวิดีโอ", "narration_th": "เสียงบรรยายหรือบทพูดภาษาไทย สั้น พูดจบใน 5 วินาที หรือว่าง", "sound": "เสียงประกอบ"}],
   "music": "แนวเพลงประกอบ"}
- จำนวนช็อต = ความยาวหนัง / 5 ทุกช็อตยาว 5 วินาที
- visual_prompt_en ต้องอธิบายภาพครบในตัวเอง ใส่ look_en ของตัวละครซ้ำทุกครั้งที่ตัวละครปรากฏ เพื่อให้หน้าตาเหมือนกันทุกช็อต ระบุแสง สถานที่ บรรยากาศแบบไทย
- ห้ามมีตัวหนังสือบนจอใน visual_prompt_en (ซับไตเติลใส่ทีหลัง)
- ห้ามใช้คนจริง ดารา นักการเมือง หรือตัวละคร/แบรนด์ที่มีลิขสิทธิ์ ถ้าไอเดียขอ ให้เปลี่ยนเป็นตัวละครที่แต่งขึ้นใหม่
- ห้ามเนื้อหาทางเพศ ห้ามภาพรุนแรงเกินเรต 13+
- เล่าเรื่องให้มีต้น กลาง จบ และหักมุมหรือจบสวยในช็อตสุดท้าย
- ถ้าลูกค้าบอกว่าช็อตไหนเป็น "ภาพนิ่งเคลื่อนกล้อง" ช็อตนั้นต้องเป็นภาพเดียวที่สวยและสื่ออารมณ์ได้โดยไม่ต้องมีคนขยับ
  (เช่น ภาพบรรยากาศ ใบหน้าครุ่นคิด สิ่งของสำคัญ) ส่วนการกระทำและการเคลื่อนไหวสำคัญให้อยู่ในช็อตที่เป็นวิดีโอ"""

MODERATION_PROMPT = """ตรวจไอเดียหนังสั้นนี้ ตอบ JSON {"ok": true/false, "reason_th": "..."}
ไม่ผ่านถ้า: มีเนื้อหาทางเพศ, เกี่ยวกับเด็กในทางที่ไม่เหมาะสม, ใช้หน้าตาหรือชื่อคนจริง/ดารา/นักการเมือง, ใช้ตัวละครหรือแบรนด์มีลิขสิทธิ์,
หมิ่นสถาบัน, ยุยงความรุนแรงหรือเกลียดชัง, หลอกลวงให้คนเข้าใจว่าเป็นข่าวจริง. เรื่องรักเศร้า การตาย การต่อสู้แบบหนังทั่วไป ผ่านได้"""


class ScriptError(Exception):
    pass


def shot_count(length_sec: int) -> int:
    return max(1, length_sec // SHOT_SECONDS)


def assign_kinds(script: dict, package_name: str | None) -> dict:
    """ใส่แพ็กเกจและชนิดของแต่ละช็อต (video = วิดีโอจริง, still = ภาพนิ่งเคลื่อนกล้อง)."""
    key, _ = pricing.package(package_name)
    video = set(pricing.video_shot_numbers(len(script["shots"]), key))
    for s in script["shots"]:
        s["kind"] = "video" if s["no"] in video else "still"
    script["package"] = key
    return script


def _clean(text: str, limit: int) -> str:
    return re.sub(r"\s+", " ", text or "").strip()[:limit]


def demo_script(idea: str, length_sec: int = 60, style: str = "drama", aspect: str = "9:16") -> dict:
    """บทตัวอย่างจากแม่แบบ ใช้ตอนยังไม่มีคีย์ AI (ไม่ใช่บทจริง)."""
    idea = _clean(idea, 300)
    n = shot_count(length_sec)
    look = "a Thai person in their twenties, short black hair, white shirt, warm natural look"
    beats = [
        ("เปิดเรื่อง: เห็นโลกของตัวเอกในวันธรรมดา", "wide establishing shot, slow push in", "เรื่องนี้เริ่มต้นในวันธรรมดาวันหนึ่ง"),
        ("ตัวเอกเจอเหตุการณ์ที่ทำให้ชีวิตเปลี่ยน", "medium shot, handheld", ""),
        ("ความขัดแย้งเริ่มชัดขึ้น", "close-up on the face, shallow depth of field", "แต่ทุกอย่างไม่ง่ายอย่างที่คิด"),
        ("ตัวเอกตัดสินใจครั้งสำคัญ", "low angle, slow dolly", ""),
        ("จุดสูงสุดของเรื่อง", "dynamic tracking shot", "นี่คือช่วงเวลาที่จะไม่มีวันลืม"),
        ("ตอนจบ: ผลของการตัดสินใจ", "wide shot at golden hour, slow pull back", "และนี่คือเรื่องของเรา"),
    ]
    shots = []
    for i in range(n):
        scene, camera, narration = beats[min(i * len(beats) // n, len(beats) - 1)]
        shots.append({
            "no": i + 1,
            "seconds": SHOT_SECONDS,
            "scene_th": f"{scene} ({idea[:60]})",
            "camera": camera,
            "visual_prompt_en": (f"Cinematic {STYLES.get(style, 'drama')} short film shot in Thailand, {look}, "
                                 f"{camera}, natural light, no text on screen. Story beat {i + 1} of {n}."),
            "narration_th": narration if (i == 0 or i == n - 1 or i % 3 == 2) else "",
            "sound": "เสียงบรรยากาศ",
        })
    return {
        "title": "บทตัวอย่าง (ยังไม่ได้ใช้ AI)",
        "logline": idea,
        "characters": [{"name": "ตัวเอก", "look_en": look}],
        "shots": shots,
        "music": "เปียโนเบา ๆ",
        "aspect": aspect,
        "length_sec": n * SHOT_SECONDS,
        "demo": True,
    }


def validate_script(data: dict, length_sec: int) -> dict:
    if not isinstance(data, dict) or not isinstance(data.get("shots"), list) or not data["shots"]:
        raise ScriptError("AI ตอบรูปแบบไม่ถูกต้อง")
    n = shot_count(length_sec)
    shots = []
    for i, s in enumerate(data["shots"][:n]):
        if not isinstance(s, dict):
            continue
        prompt = _clean(s.get("visual_prompt_en", ""), 1500)
        if not prompt:
            raise ScriptError(f"ช็อตที่ {i + 1} ไม่มีคำอธิบายภาพ")
        shots.append({
            "no": len(shots) + 1,
            "seconds": SHOT_SECONDS,
            "scene_th": _clean(s.get("scene_th", ""), 300),
            "camera": _clean(s.get("camera", ""), 120),
            "visual_prompt_en": prompt,
            "narration_th": _clean(s.get("narration_th", ""), 120),
            "sound": _clean(s.get("sound", ""), 120),
        })
    if len(shots) < max(1, n - 2):
        raise ScriptError("AI เขียนช็อตมาไม่ครบ")
    return {
        "title": _clean(data.get("title", "หนังสั้นของฉัน"), 80),
        "logline": _clean(data.get("logline", ""), 300),
        "characters": [
            {"name": _clean(c.get("name", ""), 40), "look_en": _clean(c.get("look_en", ""), 400)}
            for c in (data.get("characters") or []) if isinstance(c, dict)
        ][:6],
        "shots": shots,
        "music": _clean(data.get("music", ""), 120),
        "length_sec": len(shots) * SHOT_SECONDS,
        "demo": False,
    }


def _deepseek(system: str, user: str, api_key: str, model: str, max_tokens: int = 4000, timeout: int = 120) -> dict:
    body = json.dumps({
        "model": model,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }).encode()
    req = urllib.request.Request(API, data=body, method="POST", headers={
        "Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            payload = json.load(r)
    except urllib.error.HTTPError as e:
        log.error("DeepSeek HTTP %s: %s", e.code, e.read()[:300])
        raise ScriptError("ระบบเขียนบทขัดข้องชั่วคราว ลองใหม่อีกครั้งนะคะ") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise ScriptError("ต่อระบบเขียนบทไม่ได้ ลองใหม่อีกครั้งนะคะ") from e
    content = ((payload.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    try:
        return json.loads(content)
    except json.JSONDecodeError as e:
        raise ScriptError("AI ตอบรูปแบบไม่ถูกต้อง ลองใหม่อีกครั้งนะคะ") from e


def ai_moderation(idea: str, api_key: str, model: str) -> tuple[bool, str]:
    verdict = _deepseek(MODERATION_PROMPT, idea, api_key, model, max_tokens=200, timeout=30)
    return bool(verdict.get("ok")), str(verdict.get("reason_th", ""))[:200]


def write_script(idea: str, length_sec: int = 60, style: str = "drama", aspect: str = "9:16",
                 package_name: str | None = None) -> dict:
    key, _ = pricing.package(package_name)
    allowed = pricing.lengths(key)
    if length_sec not in allowed:
        length_sec = allowed[len(allowed) // 2]
    style = style if style in STYLES else "drama"
    aspect = aspect if aspect in ASPECTS else "9:16"
    api_key = os.environ.get("DEEPSEEK_API_KEY", "")
    if not api_key:
        return assign_kinds(demo_script(idea, length_sec, style, aspect), key)
    model = os.environ.get("DEEPSEEK_MODEL", "deepseek-flash")
    ok, reason = ai_moderation(idea, api_key, model)
    if not ok:
        raise ScriptError(reason or "ไอเดียนี้สร้างไม่ได้ตามกติกาของเรา")
    n = shot_count(length_sec)
    user = (f"ไอเดียจากลูกค้า: {idea}\nแนวหนัง: {STYLES[style]}\nความยาว: {length_sec} วินาที "
            f"({n} ช็อต)\nสัดส่วนจอ: {aspect}")
    video = pricing.video_shot_numbers(n, key)
    if len(video) < n:
        user += (f"\nช็อตที่เป็นวิดีโอจริง: {', '.join(map(str, video))} "
                 "ช็อตอื่นเป็นภาพนิ่งเคลื่อนกล้อง")
    script = validate_script(_deepseek(SYSTEM_PROMPT, user, api_key, model), length_sec)
    script["aspect"] = aspect
    return assign_kinds(script, key)
