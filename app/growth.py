"""Customer growth: friend referrals, partner codes, "where did you hear about us",
and reminders before a trial or subscription runs out."""

import logging
import re

from .config import Settings
from .db import Database
from .line_api import LineClient
from .niches import SELLER, Niche

log = logging.getLogger(__name__)

AGENT_RATE_THB = 99     # a sales agent earns this per paid 30 days from every customer in their referral chain, at any depth
REFERRAL_BONUS_DAYS = 7  # for the new customer when they enter a code, and for the friend who invited them

# "โค้ด ABC123", "code: ABC123", "รหัส abc123" anywhere in a message (e.g. a pasted invite)
CODE_PATTERN = re.compile(r"(?:โค้ด|โค๊ด|code|รหัส)\s*[:：]?\s*([A-Za-z0-9]{4,12})\b", re.I)

SOURCES = [  # (button label, stored value)
    ("TikTok", "tiktok"), ("Facebook", "facebook"), ("Instagram", "instagram"),
    ("YouTube", "youtube"), ("เพื่อนแนะนำ", "friend"), ("อื่น ๆ", "other"),
]
SOURCE_PREFIX = "มาจาก "
SOURCE_QUICK = [(label, SOURCE_PREFIX + label) for label, _ in SOURCES]
SOURCE_BY_LABEL = {label: value for label, value in SOURCES}
SOURCE_LABEL = {value: label for label, value in SOURCES} | {"partner": "พาร์ทเนอร์", "unknown": "ไม่ได้ตอบ"}

PAY_QUICK = [("สมัครเลย", "สมัคร"), ("ดูสถานะ", "สถานะ")]


def invite_text(code: str, line_id: str) -> str:
    return (
        f"🎁 ชวนเพื่อนแม่ค้า ได้ใช้ฟรีเพิ่มทั้งคู่!\n\n"
        f"โค้ดของคุณ: {code}\n\n"
        f"• เพื่อนได้ทดลองฟรีเพิ่ม {REFERRAL_BONUS_DAYS} วัน ทันทีที่ใส่โค้ด\n"
        f"• คุณได้ใช้ฟรีเพิ่ม {REFERRAL_BONUS_DAYS} วัน เมื่อเพื่อนสมัครสมาชิก\n\n"
        "ก๊อปข้อความด้านล่างส่งให้เพื่อนได้เลย 👇"
    )


def share_text(code: str, line_id: str, niche: Niche = SELLER) -> str:
    return (
        f"{niche.share_pitch}\n"
        f"เพิ่มเพื่อน LINE {line_id} แล้วพิมพ์ โค้ด {code} รับทดลองฟรีเพิ่ม {REFERRAL_BONUS_DAYS} วัน\n"
        f"https://line.me/R/ti/p/{line_id}"
    )


def code_result_text(result: str, trial_days: int) -> str:
    return {
        "ok_friend": f"🎉 ใช้โค้ดสำเร็จ! ได้ทดลองฟรีเพิ่ม {REFERRAL_BONUS_DAYS} วัน ลองส่งรูปหรือพิมพ์สินค้ามาได้เลยค่ะ",
        "ok_partner": f"🎉 ใช้โค้ดสำเร็จ! ได้ทดลองฟรีเพิ่ม {REFERRAL_BONUS_DAYS} วัน ลองส่งรูปหรือพิมพ์สินค้ามาได้เลยค่ะ",
        "not_found": "ไม่พบโค้ดนี้ค่ะ ลองเช็กตัวอักษรอีกครั้งนะคะ (ตัวอักษรภาษาอังกฤษและตัวเลข)",
        "own": "ใช้โค้ดของตัวเองไม่ได้นะคะ 😊 ส่งโค้ดนี้ให้เพื่อนแทนค่ะ",
        "already": "บัญชีนี้ใช้โค้ดไปแล้วค่ะ (ใช้ได้ครั้งเดียว)",
        "not_new": "โค้ดใช้ได้เฉพาะลูกค้าใหม่ที่ยังไม่เคยสมัครสมาชิกค่ะ",
    }[result]


async def reward_referrer(db: Database, line: LineClient, settings: Settings, user_id: str) -> None:
    """Call after any successful payment: the first one of a referred customer earns the
    friend who invited them free days."""
    referrer = db.claim_referral_reward(user_id)
    if not referrer:
        return
    end = db.extend_access(referrer, REFERRAL_BONUS_DAYS, settings.trial_days)
    await line.push(referrer, f"🎁 เพื่อนที่คุณชวนสมัครสมาชิกแล้ว! ได้ใช้ฟรีเพิ่ม {REFERRAL_BONUS_DAYS} วัน "
                              f"ใช้งานได้ถึง {end.astimezone():%d/%m/%Y} ขอบคุณที่แนะนำค่ะ 🙏")


async def send_reminders(db: Database, line: LineClient, settings: Settings) -> int:
    """Push trial-ending, trial-ended and renewal reminders. Returns how many were sent.
    Each is a push message, which counts toward the LINE OA monthly message quota."""
    price = settings.monthly_price_thb
    sent = 0
    for user_id, stage, end in db.due_trial_reminders():
        if stage == 1:
            text = (f"⏰ ช่วงทดลองใช้ฟรีจะหมดวันที่ {end.astimezone():%d/%m/%Y} แล้วนะคะ\n\n"
                    f"สมัครสมาชิกเพียง {price} บาท/เดือน (ตกวันละไม่ถึง {price // 30 + 1} บาท)\n"
                    f"{settings.profile.unlimited_line}\n\n"
                    "💡 หรือชวนเพื่อนแม่ค้ามาใช้ พิมพ์ \"ชวนเพื่อน\" รับฟรีเพิ่ม 7 วัน")
        else:
            text = ("ช่วงทดลองใช้ฟรีหมดแล้วค่ะ 🙏 ขอบคุณที่ลองใช้นะคะ\n\n"
                    f"สมัครวันนี้ {price} บาท/เดือน ใช้ต่อได้ทันที จ่ายผ่าน QR PromptPay เปิดสิทธิ์อัตโนมัติ")
        if await line.push(user_id, text, quick=PAY_QUICK):
            db.mark_trial_reminded(user_id, stage)
            sent += 1
    for user_id, end in db.due_renewal_reminders():
        text = (f"🔔 สมาชิกของคุณจะหมดวันที่ {end.astimezone():%d/%m/%Y} ค่ะ\n"
                f"ต่ออายุ {price} บาท ได้ต่อจากวันหมดเดิมเลย ไม่เสียวันค่ะ")
        if await line.push(user_id, text, quick=[("ต่ออายุ", "สมัคร")]):
            db.mark_renewal_reminded(user_id)
            sent += 1
    if sent:
        log.info("Sent %d reminders", sent)
    return sent
