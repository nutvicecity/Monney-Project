"""ตรวจพรอมต์ของลูกค้าก่อนเสียเงินสร้างอะไร.

ชั้นที่ 1 (ไฟล์นี้): คำต้องห้ามแบบเร็ว ฟรี ทำงานแม้ไม่มีคีย์ AI.
ชั้นที่ 2: ให้ AI ตรวจซ้ำ (ดู script_writer.MODERATION_PROMPT) เพราะคำต้องห้ามจับคำเลี่ยงไม่ได้.
ชั้นที่ 3: ตัวกรองของผู้ให้บริการวิดีโอเอง (เปิดไว้เสมอ).
"""

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

RULES_FILE = Path(__file__).parent / "static" / "moderation_rules.json"
MAX_IDEA_CHARS = 1500


@dataclass
class ModerationResult:
    ok: bool
    reasons: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").lower()
    # คำไทยมักถูกเว้นวรรคหรือใส่จุดเพื่อเลี่ยง เช่น "โ ป๊" "เปลือ.ย"
    return re.sub(r"[\s\.\-_*·•|/\\]+", "", text)


def _load_rules(path: Path = RULES_FILE) -> list[dict]:
    rules = json.loads(path.read_text(encoding="utf-8"))["categories"]
    for r in rules:
        if "any_of" in r:
            r["_any"] = [_normalize(w) for w in r["any_of"]]
        if "all_of" in r:
            r["_all"] = [[_normalize(w) for w in group] for group in r["all_of"]]
    return rules


RULES = _load_rules()


def check_prompt(text: str, max_chars: int = MAX_IDEA_CHARS) -> ModerationResult:
    if not text or not text.strip():
        return ModerationResult(False, ["กรุณาพิมพ์ไอเดียหนังก่อน"], ["empty"])
    if len(text) > max_chars:
        return ModerationResult(False, [f"ไอเดียยาวเกิน {max_chars} ตัวอักษร ช่วยย่อให้สั้นลงหน่อย"], ["too_long"])
    norm = _normalize(text)
    reasons, cats = [], []
    for rule in RULES:
        hit = False
        if "_all" in rule:
            hit = all(any(w in norm for w in group) for group in rule["_all"])
        elif "_any" in rule:
            hit = any(w in norm for w in rule["_any"])
        if hit:
            cats.append(rule["id"])
            reasons.append(rule["message"])
    if "minor_sexual" in cats and "sexual" in cats:
        i = cats.index("sexual")
        del cats[i], reasons[i]
    return ModerationResult(not cats, reasons, cats)
