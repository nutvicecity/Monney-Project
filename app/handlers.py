"""Turns LINE webhook events into bot behaviour."""

import logging

from .ai import ContentGenerator
from .config import Settings
from .db import Database
from .deepseek import NO_IMAGE_TEXT
from .line_api import LineClient
from .payments import PaymentService

log = logging.getLogger(__name__)

# Fair-use caps per day so one user can't run up the API bill.
DAILY_LIMIT = {"trial": 10, "paid": 60}

HELP_COMMANDS = {"ช่วยเหลือ", "help", "วิธีใช้", "เมนู"}
STATUS_COMMANDS = {"สถานะ", "status"}
PAY_COMMANDS = {"สมัคร", "ชำระเงิน", "จ่ายเงิน", "ต่ออายุ", "pay"}


class BotHandler:
    def __init__(self, settings: Settings, db: Database, line: LineClient, generator: ContentGenerator,
                 payments: PaymentService | None = None):
        self.s = settings
        self.db = db
        self.line = line
        self.gen = generator
        self.payments = payments  # None -> manual PromptPay + slip checking

    # ---- canned messages ----------------------------------------------
    def help_text(self) -> str:
        return (
            "สวัสดีค่ะ 👋 บอทนี้ช่วยเขียนคอนเทนต์ขายของให้อัตโนมัติ\n\n"
            + ("📷 ส่งรูปสินค้า หรือ ✍️ พิมพ์คำอธิบายสินค้า (ชื่อ ราคา จุดเด่น)\n"
               if getattr(self.gen, "supports_images", True)
               else "✍️ พิมพ์คำอธิบายสินค้า (ชื่อ ราคา ขนาด จุดเด่น)\n")
            + "แล้วรับได้ทันที: ชื่อสินค้าติด SEO, แคปชันขาย, สคริปต์คลิป TikTok และแฮชแท็ก\n\n"
            "คำสั่ง:\n"
            "• สถานะ — ดูวันหมดอายุ\n"
            "• สมัคร — วิธีชำระเงิน\n"
            "• ช่วยเหลือ — ดูเมนูนี้"
        )

    def welcome_text(self) -> str:
        return f"🎉 ทดลองใช้ฟรี {self.s.trial_days} วัน เริ่มแล้ว!\n\n" + self.help_text()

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
            await self.line.send(user_id, reply_token, self.welcome_text())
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
            if key in PAY_COMMANDS:
                self.db.get_or_create_user(user_id, self.s.trial_days)
                text_out = await self.payments.checkout(user_id) if self.payments else self.pay_text()
                await self.line.send(user_id, reply_token, text_out)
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
        await self.line.send(user_id, reply_token, result.text)
