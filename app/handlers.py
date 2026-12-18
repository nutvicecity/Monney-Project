"""Turns LINE webhook events into bot behaviour."""

import io
import logging
import re

from .ai import ContentGenerator
from .config import Settings
from .db import Database
from .deepseek import NO_IMAGE_TEXT
from .line_api import LineClient
from . import growth
from .marketing import MarketingStudio
from . import media
from .payments import PaymentService

log = logging.getLogger(__name__)

# Fair-use caps per day so one user can't run up the API bill.
DAILY_LIMIT = {"trial": 10, "paid": 60}

HELP_COMMANDS = {"ช่วยเหลือ", "help", "วิธีใช้", "เมนู"}
STATUS_COMMANDS = {"สถานะ", "status"}
# A code from an order paid on the website, e.g. "PAY7K3QX9M" (see Database.complete_web_charge).
WEB_CODE_PATTERN = re.compile(r"(?<![A-Za-z0-9])(PAY[A-HJ-NP-Z2-9]{7})(?![A-Za-z0-9])", re.I)
PAY_COMMANDS = {"สมัคร", "ชำระเงิน", "จ่ายเงิน", "ต่ออายุ", "pay"}
MYID_COMMANDS = {"ไอดีฉัน", "myid"}
INVITE_COMMANDS = {"ชวนเพื่อน", "แนะนำเพื่อน", "invite"}
# Admin-only (ADMIN_LINE_USER_ID)
ADMIN_CLIP = {"คลิป", "คลิปใหม่", "clip"}
ADMIN_MENU = {"ตั้งเมนู", "setmenu"}
ADMIN_REPORT = {"รายงาน", "report"}
ADMIN_HELP = {"แอดมิน", "admin"}
ADMIN_PARTNERS = {"พาร์ทเนอร์", "partners"}
ADMIN_AGENTS = {"ตัวแทน", "agents"}
ADMIN_REMIND = {"เตือน", "remind"}
ADMIN_GRANT = {"เปิดสิทธิ์", "grant"}
ADMIN_CASH = {"รับเงินสด", "cash"}
USER_ID = re.compile(r"U[0-9a-f]{32}")


_LOOSE_HASHTAG = re.compile(r"(?<![\w#])#[ \t]+(?=[^\s#\d])")


def fix_hashtags(text: str) -> str:
    """'# คอนโด' -> '#คอนโด': models sometimes put a space after #, which breaks the tag.
    Leaves '#️⃣' (keycap emoji), '# 1' and Markdown-like headings at line start alone."""
    return "\n".join(_LOOSE_HASHTAG.sub("#", line) if not line.lstrip().startswith("# ") else line
                     for line in text.split("\n"))


class BotHandler:
    def __init__(self, settings: Settings, db: Database, line: LineClient, generator: ContentGenerator,
                 payments: PaymentService | None = None, studio: MarketingStudio | None = None):
        self.s = settings
        self.db = db
        self.line = line
        self.gen = generator
        self.payments = payments  # None -> manual PromptPay + slip checking
        self.studio = studio      # None -> marketing clips disabled

    # ---- canned messages ----------------------------------------------
    def help_text(self) -> str:
        n = self.s.profile
        how = n.photo_hint if getattr(self.gen, "supports_images", True) else n.text_hint
        return (
            f"สวัสดีค่ะ 👋 {n.intro}\n\n"
            f"{how}\n"
            "แล้วรับได้ทันที:\n" + "\n".join(n.deliverables) + "\n\n"
            "คำสั่ง:\n"
            "• สถานะ — ดูวันหมดอายุ\n"
            "• สมัคร — วิธีชำระเงิน\n"
            f"• ชวนเพื่อน — รับโค้ด ใช้ฟรีเพิ่ม {growth.REFERRAL_BONUS_DAYS} วัน\n"
            "• ช่วยเหลือ — ดูเมนูนี้"
        )

    def welcome_text(self) -> str:
        n = self.s.profile
        how = n.photo_hint if getattr(self.gen, "supports_images", True) else n.text_hint
        return (
            f"🎉 ยินดีต้อนรับสู่ {n.brand} ค่ะ! ทดลองใช้ฟรี {self.s.trial_days} วัน เริ่มแล้ว\n\n"
            f"วิธีใช้ง่ายมาก: {how}\n"
            f"แล้วรอไม่ถึง 1 นาที จะได้ครบ {len(n.deliverables)} อย่าง\n"
            + "\n".join(n.deliverables) + "\n\n"
            f"ลองเลย เช่น พิมพ์ว่า\n\"{n.example}\"\n\n"
            f"มีโค้ดจากเพื่อน? พิมพ์ \"โค้ด\" ตามด้วยรหัส รับทดลองฟรีเพิ่ม {growth.REFERRAL_BONUS_DAYS} วัน\n\n"
            "ขอถามนิดนึง รู้จักเราจากช่องทางไหนคะ? 👇"
        )

    def pay_text(self) -> str:
        if self.payments:
            return (
                f"💳 แพ็กเกจรายเดือน {self.s.monthly_price_thb} บาท / 30 วัน\n"
                "พิมพ์ \"สมัคร\" เพื่อรับ QR PromptPay แล้วสแกนจ่ายได้เลย ระบบเปิดสิทธิ์ให้อัตโนมัติค่ะ"
            )
        return (
            f"💳 แพ็กเกจรายเดือน {self.s.monthly_price_thb} บาท / 30 วัน\n\n"
            f"โอนผ่าน PromptPay: {self.s.promptpay_id or '[ยังไม่ได้ตั้งค่า]'}\n"
            "แล้วส่งรูปสลิปในแชทนี้ได้เลย ระบบจะเปิดสิทธิ์ให้ภายใน 24 ชม. ค่ะ"
        )

    def status_text(self, user_id: str) -> str:
        status, end = self.db.access_status(user_id, self.s.trial_days)
        date = end.astimezone().strftime("%d/%m/%Y") if end else "-"
        used = self.db.count_generations_today(user_id)
        if status == "paid":
            return f"✅ สมาชิกรายเดือน ใช้ได้ถึง {date}\nวันนี้ใช้ไป {used}/{DAILY_LIMIT['paid']} ครั้ง"
        if status == "trial":
            return f"🆓 ช่วงทดลองใช้ ถึง {date}\nวันนี้ใช้ไป {used}/{DAILY_LIMIT['trial']} ครั้ง"
        return f"⏰ สิทธิ์หมดแล้วเมื่อ {date}\n\n" + self.pay_text()

    # ---- event dispatch -------------------------------------------------
    async def handle_event(self, event: dict) -> None:
        user_id = (event.get("source") or {}).get("userId")
        if not user_id:
            return  # group/room events without a user are ignored
        reply_token = event.get("replyToken")
        etype = event.get("type")

        if etype == "follow":
            self.db.get_or_create_user(user_id, self.s.trial_days)
            await self.line.send(user_id, reply_token, self.welcome_text(), quick=growth.SOURCE_QUICK)
            return
        if etype != "message":
            return

        message = event.get("message") or {}
        mtype = message.get("type")

        if mtype == "text":
            text = (message.get("text") or "").strip()
            key = text.lower()
            if key in HELP_COMMANDS:
                await self.line.send(user_id, reply_token, self.help_text())
                return
            if key in STATUS_COMMANDS:
                await self.line.send(user_id, reply_token, self.status_text(user_id))
                return
            if text.startswith(growth.SOURCE_PREFIX) and text[len(growth.SOURCE_PREFIX):] in growth.SOURCE_BY_LABEL:
                source = growth.SOURCE_BY_LABEL[text[len(growth.SOURCE_PREFIX):]]
                self.db.set_source(user_id, source, self.s.trial_days)
                extra = ("\nถ้าเพื่อนให้โค้ดมา พิมพ์ \"โค้ด\" ตามด้วยรหัสได้เลยนะคะ" if source == "friend" else "")
                await self.line.send(user_id, reply_token,
                                     "ขอบคุณค่ะ 🙏 ลองส่งรูป หรือพิมพ์รายละเอียดมาได้เลย" + extra)
                return
            if key in INVITE_COMMANDS:
                code = self.db.referral_code(user_id, self.s.trial_days)
                await self.line.send_messages(user_id, reply_token, [
                    {"type": "text", "text": growth.invite_text(code, self.s.line_bot_id)},
                    {"type": "text", "text": growth.share_text(code, self.s.line_bot_id, self.s.profile)},
                ])
                return
            w = WEB_CODE_PATTERN.search(text)
            if w and self.payments:
                self.db.get_or_create_user(user_id, self.s.trial_days)
                await self.line.send(user_id, reply_token, await self.payments.redeem(user_id, w.group(1)))
                return
            m = growth.CODE_PATTERN.search(text)
            if m:
                result, _ = self.db.apply_code(user_id, m.group(1), growth.REFERRAL_BONUS_DAYS, self.s.trial_days)
                await self.line.send(user_id, reply_token, growth.code_result_text(result, self.s.trial_days))
                return
            if key in MYID_COMMANDS:
                await self.line.send(user_id, reply_token, f"ไอดี LINE ของคุณ:\n{user_id}")
                return
            if self.s.admin_line_user_id and user_id == self.s.admin_line_user_id:
                if await self._admin_command(user_id, reply_token, key, text):
                    return
            if key in PAY_COMMANDS:
                self.db.get_or_create_user(user_id, self.s.trial_days)
                if self.payments:
                    await self.line.send_messages(user_id, reply_token, await self.payments.checkout(user_id))
                else:
                    await self.line.send(user_id, reply_token, self.pay_text())
                return
            await self._generate(user_id, reply_token, text=text)
            return

        if mtype == "image":
            status, _ = self.db.access_status(user_id, self.s.trial_days)
            if status == "expired" and self.payments:
                await self.line.send(user_id, reply_token, "⏰ สิทธิ์การใช้งานหมดแล้วค่ะ\n\n" + self.pay_text())
                return
            if status == "expired":
                # An expired user sending a picture is almost always a payment slip.
                self.db.add_slip(user_id, message.get("id", ""))
                await self.line.send(
                    user_id, reply_token,
                    "🧾 ได้รับสลิปแล้วค่ะ ระบบจะตรวจสอบและเปิดสิทธิ์ให้ภายใน 24 ชม. ขอบคุณค่ะ 🙏",
                )
                return
            await self._generate(user_id, reply_token, image_message_id=message.get("id"))
            return

        await self.line.send(user_id, reply_token, "ตอนนี้บอทรองรับรูปภาพและข้อความเท่านั้นค่ะ\n\n" + self.help_text())

    # ---- admin --------------------------------------------------------
    def admin_help(self) -> str:
        return (
            "🛠 คำสั่งแอดมิน\n"
            "• รายงาน — สมาชิก รายได้ และการใช้งานเดือนนี้\n"
            "• คลิป — สร้างคลิปการตลาดใหม่ทันที (ใช้เวลา 1-2 นาที)\n"
            "• ตั้งเมนู — ติดตั้ง/อัปเดตเมนูด้านล่างแชท\n"
            "• พาร์ทเนอร์ — ยอดและค่าคอมมิชชันเดือนนี้\n"
            "• พาร์ทเนอร์ เพิ่ม KRUPLOY 30 ครูพลอย — เพิ่มพาร์ทเนอร์ (โค้ด, %คอม, ชื่อ)\n"
            "• ตัวแทน เพิ่ม KRUPLOY ครูพลอย — เพิ่มตัวแทนขาย รับ 99 บาท/คน/เดือน ทั้งสายที่ชวนต่อ\n"
            "• ตัวแทน จ่าย KRUPLOY 500 — บันทึกว่าโอนให้ตัวแทนแล้ว\n"
            "• ตัวแทน รีเซ็ต KRUPLOY — ออกรหัสผ่านใหม่สำหรับหน้า /partner ของตัวแทน\n"
            "• เปิดสิทธิ์ Uxxxx 3 — ให้ทีมงานใช้ฟรี 3 เดือน (ไม่ใส่เลข = 12 เดือน ไม่นับเป็นรายได้) ให้ทีมงานพิมพ์ ไอดีฉัน เพื่อขอ ID\n"
            "• รับเงินสด Uxxxx 1 — ลูกค้าจ่ายเงินสด/โอนตรง 1 เดือน นับเป็นรายได้และค่าคอมตัวแทนตามปกติ\n"
            "• เตือน — ส่งข้อความเตือนหมดอายุตอนนี้ (ปกติส่งเองทุกวัน 10:00)\n"
            f"คลิปอัตโนมัติ: {'ทุกวัน ' + str(self.s.marketing_hour).zfill(2) + ':00 น.' if self.s.marketing_daily else 'ปิด'}"
        )

    def report_text(self) -> str:
        st = self.db.stats()
        return (
            "📊 รายงานเดือนนี้\n"
            f"สมาชิกที่จ่ายเงิน: {st['paid_active']} คน\n"
            f"กำลังทดลองใช้: {st['trial_active']} คน\n"
            f"ผู้ใช้ทั้งหมด: {st['users_total']} คน\n"
            f"รายได้เดือนนี้: {st['revenue_this_month_thb']:,} บาท\n"
            f"สร้างคอนเทนต์: {st['generations_this_month']} ครั้ง (ล้มเหลว {st['failed_generations_this_month']})\n"
            f"token: เข้า {st['input_tokens_this_month']:,} / ออก {st['output_tokens_this_month']:,}\n"
            f"สลิปรอตรวจ: {st['pending_slips']}\n\n"
            "📣 ลูกค้ามาจากไหน (ใหม่เดือนนี้ / จ่ายเงินอยู่)\n"
            + "\n".join(f"• {growth.SOURCE_LABEL.get(r['src'], r['src'])}: {r['new_this_month']} / {r['paying']}"
                        for r in self.db.source_report())
        )

    def partners_text(self) -> str:
        rows = self.db.partner_report()
        if not rows:
            return "ยังไม่มีพาร์ทเนอร์\nเพิ่มด้วย: พาร์ทเนอร์ เพิ่ม KRUPLOY 30 ครูพลอย"
        lines = ["🤝 พาร์ทเนอร์/ตัวแทน (เดือนนี้)"]
        for r in rows:
            if r["rate_thb"] is None:
                lines.append(f"• {r['code']} {r['name']} ({r['commission_pct']}%)\n"
                             f"  สมัคร {r['signups']} · จ่ายอยู่ {r['paying']} · ยอด {r['revenue']:,} บ."
                             f" · ค่าคอม {r['commission']:,} บ.")
            else:
                lines.append(f"• {r['code']} {r['name']} (ตัวแทน {r['rate_thb']} บ./เดือน)\n"
                             f"  ทั้งสาย {r['signups']} (มาจากเพื่อนชวน {r['via_friends']}) · จ่ายอยู่ {r['paying']}"
                             f" · ได้เดือนนี้ {r['commission']:,} บ.\n"
                             f"  ได้รวม {r['earned_total']:,} · โอนแล้ว {r['paid_thb']:,} · ค้างโอน {r['owed']:,} บ.")
        return "\n".join(lines)

    async def _admin_command(self, user_id: str, reply_token: str | None, key: str, text: str = "") -> bool:
        parts = (text or key).split()
        if parts:
            parts[0] = parts[0].lower()
        if len(parts) >= 4 and parts[0] in ADMIN_PARTNERS and parts[1] in ("เพิ่ม", "add"):
            code, pct, name = parts[2].upper(), parts[3], " ".join(parts[4:]) or parts[2].upper()
            if not (code.isalnum() and code.isascii() and 4 <= len(code) <= 12 and pct.isdigit() and int(pct) <= 100):
                msg = "รูปแบบ: พาร์ทเนอร์ เพิ่ม KRUPLOY 30 ครูพลอย\n(โค้ดภาษาอังกฤษ/ตัวเลข 4-12 ตัว, %คอม 0-100)"
            elif self.db.add_partner(code, name, int(pct)):
                msg = (f"✅ เพิ่มพาร์ทเนอร์ {code} ({name}) ค่าคอม {pct}%\n\n"
                       f"ข้อความให้พาร์ทเนอร์ส่งต่อ:\n{growth.share_text(code, self.s.line_bot_id, self.s.profile)}")
            else:
                msg = f"โค้ด {code} มีอยู่แล้ว ลองโค้ดอื่นค่ะ"
            await self.line.send(user_id, reply_token, msg)
            return True
        if len(parts) >= 4 and parts[0] in ADMIN_AGENTS and parts[1] in ("จ่าย", "pay"):
            code = parts[2].upper()
            if not parts[3].isdigit() or int(parts[3]) <= 0 or not self.db.record_partner_payout(code, int(parts[3])):
                msg = "รูปแบบ: ตัวแทน จ่าย KRUPLOY 500 (ต้องเป็นตัวแทนที่เพิ่มด้วยคำสั่ง ตัวแทน เพิ่ม)"
            else:
                msg = f"✅ บันทึกว่าโอนให้ {code} {int(parts[3]):,} บาทแล้ว\n\n{self.partners_text()}"
            await self.line.send(user_id, reply_token, msg)
            return True
        if len(parts) >= 3 and parts[0] in ADMIN_AGENTS and parts[1] in ("รีเซ็ต", "reset"):
            token = self.db.set_partner_token(parts[2])
            msg = (f"🔑 รหัสผ่านใหม่ของ {parts[2].upper()} (แสดงครั้งเดียว รหัสเดิมใช้ไม่ได้แล้ว):\n{token}" if token
                   else "ไม่พบโค้ดตัวแทนนี้")
            await self.line.send(user_id, reply_token, msg)
            return True
        if len(parts) >= 3 and parts[0] in ADMIN_AGENTS and parts[1] in ("เพิ่ม", "add"):
            code, name = parts[2].upper(), " ".join(parts[3:]) or parts[2].upper()
            if not (code.isalnum() and code.isascii() and 4 <= len(code) <= 12):
                msg = "รูปแบบ: ตัวแทน เพิ่ม KRUPLOY ครูพลอย\n(โค้ดภาษาอังกฤษ/ตัวเลข 4-12 ตัว)"
            elif self.db.add_partner(code, name, 0, growth.AGENT_RATE_THB):
                token = self.db.set_partner_token(code)
                msg = (f"✅ เพิ่มตัวแทน {code} ({name}) รับ {growth.AGENT_RATE_THB} บาท/คน/เดือน "
                       f"ทุกคนที่ใช้โค้ดนี้และเพื่อนที่คนเหล่านั้นชวนต่อทุกชั้น\n\n"
                       f"หน้าดูยอดของตัวแทน: {self.s.public_base_url or '(ตั้ง PUBLIC_BASE_URL)'}/partner\n"
                       f"รหัสผ่าน (แสดงครั้งเดียว ส่งให้ตัวแทนเอง): {token}\n\n"
                       f"ข้อความให้ตัวแทนส่งต่อ:\n{growth.share_text(code, self.s.line_bot_id, self.s.profile)}")
            else:
                msg = f"โค้ด {code} มีอยู่แล้ว ลองโค้ดอื่นค่ะ"
            await self.line.send(user_id, reply_token, msg)
            return True
        if parts and parts[0] in ADMIN_CASH:
            target = parts[1] if len(parts) > 1 else ""
            months = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 1
            if not USER_ID.fullmatch(target) or not 1 <= months <= 12:
                msg = "รูปแบบ: รับเงินสด Uxxxxxxxx 1\n(เลขท้ายคือจำนวนเดือนที่จ่าย 1-12 ไม่ใส่ = 1 เดือน)"
            else:
                amount = self.s.monthly_price_thb * months
                end = self.db.add_paid_months(target, months, amount, "เงินสด (แอดมินบันทึก)", self.s.trial_days)
                msg = f"✅ บันทึกรับเงินสด {amount:,} บาท ({months} เดือน) ใช้ได้ถึง {end.astimezone():%d/%m/%Y}"
                try:
                    await self.line.push(target, f"✅ ชำระเงินเรียบร้อย ใช้งานได้ถึง {end.astimezone():%d/%m/%Y} ขอบคุณค่ะ 🙏")
                except Exception:  # noqa: BLE001
                    msg += "\n(ส่งข้อความแจ้งลูกค้าไม่สำเร็จ แต่บันทึกแล้ว)"
                await growth.reward_referrer(self.db, self.line, self.s, target)
            await self.line.send(user_id, reply_token, msg)
            return True
        if parts and parts[0] in ADMIN_GRANT:
            target = parts[1] if len(parts) > 1 else ""
            months = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 12
            if not USER_ID.fullmatch(target) or not 1 <= months <= 36:
                msg = ("รูปแบบ: เปิดสิทธิ์ Uxxxxxxxx 3\n(Uxxxx คือ ID ที่ทีมงานได้จากการพิมพ์ \"ไอดีฉัน\" ในแชทบอท · "
                       "เลขท้ายคือจำนวนเดือน 1-36 ไม่ใส่ = 12 เดือน)")
            else:
                end = self.db.add_paid_months(target, months, 0, "แอดมินเปิดให้ (ทีมงาน)", self.s.trial_days)
                msg = f"✅ เปิดสิทธิ์ให้ {target[:6]}… {months} เดือน ใช้ได้ถึง {end.astimezone():%d/%m/%Y} (ไม่นับเป็นรายได้)"
                try:
                    await self.line.push(target, f"✅ เปิดสิทธิ์ใช้งานให้แล้ว ใช้ได้ถึง {end.astimezone():%d/%m/%Y} ค่ะ 🙏")
                except Exception:  # noqa: BLE001 - the person may not have added the bot yet; the grant still stands
                    msg += "\n(ส่งข้อความแจ้งเขาไม่สำเร็จ ให้เขาเพิ่มเพื่อนบอทก่อน)"
            await self.line.send(user_id, reply_token, msg)
            return True
        if key in ADMIN_AGENTS:
            await self.line.send(user_id, reply_token, self.partners_text())
            return True
        if key in ADMIN_PARTNERS:
            await self.line.send(user_id, reply_token, self.partners_text())
            return True
        if key in ADMIN_REMIND:
            n = await growth.send_reminders(self.db, self.line, self.s)
            await self.line.send(user_id, reply_token, f"ส่งข้อความเตือนแล้ว {n} คน")
            return True
        if key in ADMIN_HELP:
            await self.line.send(user_id, reply_token, self.admin_help())
        elif key in ADMIN_REPORT:
            await self.line.send(user_id, reply_token, self.report_text())
        elif key in ADMIN_MENU:
            try:
                img = media.rich_menu_image(self.s.profile)
                buf = io.BytesIO()
                img.save(buf, "PNG", optimize=True)
                await self.line.setup_rich_menu(buf.getvalue(), media.RICH_MENU_SIZE,
                                                [b[2] for b in media.rich_menu_buttons(self.s.profile)])
                msg = "✅ ติดตั้งเมนูด้านล่างแชทแล้ว (ถ้ายังไม่เห็น ให้ปิดแชทแล้วเปิดใหม่)"
            except Exception as e:  # noqa: BLE001 - report any LINE API failure to the admin
                log.exception("Rich menu setup failed")
                msg = f"❌ ติดตั้งเมนูไม่สำเร็จ: {e}"
            await self.line.send(user_id, reply_token, msg)
        elif key in ADMIN_CLIP:
            if not self.studio:
                await self.line.send(user_id, reply_token,
                                     "ยังสร้างคลิปไม่ได้: ต้องตั้ง PUBLIC_BASE_URL ก่อน")
            else:
                await self.line.send(user_id, reply_token, "🎬 กำลังสร้างคลิป รอ 1-2 นาทีนะคะ...")
                await self.send_marketing_clip()
        else:
            return False
        return True

    async def send_marketing_clip(self) -> bool:
        """Make today's clip and push it to the admin. Returns True on success."""
        admin = self.s.admin_line_user_id
        try:
            script = await self.studio.make_clip()
        except Exception as e:  # noqa: BLE001 - tell the admin instead of failing silently
            log.exception("Marketing clip failed")
            if admin:
                await self.line.push(admin, f"❌ สร้างคลิปไม่สำเร็จ: {e}")
            return False
        video_url, preview_url = self.studio.urls(script)
        if admin:
            await self.line.push_video(admin, video_url, preview_url, self.studio.post_text(script))
        return True

    async def _generate(self, user_id: str, reply_token: str | None, *, text: str | None = None,
                        image_message_id: str | None = None) -> None:
        status, _ = self.db.access_status(user_id, self.s.trial_days)
        if status == "expired":
            await self.line.send(user_id, reply_token, "⏰ สิทธิ์การใช้งานหมดแล้วค่ะ\n\n" + self.pay_text())
            return
        if self.db.count_generations_today(user_id) >= DAILY_LIMIT[status]:
            await self.line.send(
                user_id, reply_token,
                f"วันนี้ใช้ครบ {DAILY_LIMIT[status]} ครั้งแล้วค่ะ พรุ่งนี้มาใช้ต่อได้เลย 😊",
            )
            return

        await self.line.show_loading(user_id)
        kind = "image" if image_message_id else "text"
        if image_message_id and not getattr(self.gen, "supports_images", True):
            await self.line.send(user_id, reply_token, NO_IMAGE_TEXT)
            return
        if image_message_id:
            try:
                image, media_type = await self.line.get_content(image_message_id)
            except Exception:  # noqa: BLE001 - any download failure gets the same answer
                log.exception("Could not download image %s", image_message_id)
                await self.line.send(user_id, reply_token, "โหลดรูปไม่สำเร็จ ลองส่งใหม่อีกครั้งนะคะ")
                return
            result = await self.gen.generate(image=image, media_type=media_type)
        else:
            result = await self.gen.generate(text=text)

        self.db.log_generation(user_id, kind, result.input_tokens, result.output_tokens, result.ok)
        await self.line.send(user_id, reply_token, fix_hashtags(result.text) if result.ok else result.text)
