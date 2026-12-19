"""Automatic PromptPay checkout through Omise."""

import logging
import secrets

from . import growth
from .config import Settings
from .db import Database
from .line_api import LineClient
from .omise import OmiseClient, OmiseError, qr_uri

log = logging.getLogger(__name__)

# Stored as line_user_id for charges made on the website, before any LINE user is known.
WEB_ORDER = ""

# An unpaid QR is reused for this long, so typing "สมัคร" repeatedly doesn't create new charges.
REUSE_PENDING_MINUTES = 60


class PaymentService:
    def __init__(self, settings: Settings, db: Database, line: LineClient, omise: OmiseClient):
        self.s = settings
        self.db = db
        self.line = line
        self.omise = omise
        self.last_error = ""  # short "Omise <HTTP status> <code>" of the last refused web order, shown on the page

    def pay_link(self, token: str) -> str:
        # openExternalBrowser=1 makes LINE open the page in the phone's normal browser:
        # LINE's in-app browser didn't show the QR image.
        return f"{self.s.public_base_url}/pay/{token}?openExternalBrowser=1"

    def qr_image_url(self, token: str) -> str:
        return f"{self.s.public_base_url}/pay/{token}/qr.png"

    async def checkout(self, user_id: str, months: int = 1) -> list[dict]:
        """Create (or reuse) a PromptPay charge and return the LINE messages to send:
        instructions with a backup link, then the QR code itself as an image."""
        amount = self.s.monthly_price_thb * months
        charge = self.db.recent_pending_charge(user_id, REUSE_PENDING_MINUTES)
        if charge is None:
            token = secrets.token_urlsafe(16)
            try:
                omise_charge = await self.omise.create_promptpay_charge(
                    amount, {"line_user_id": user_id, "months": str(months), "token": token}
                )
            except OmiseError as e:
                log.error("Omise refused the charge for %s (key %s): %s", user_id, self.omise.key_mode, e)
                return [{"type": "text",
                         "text": "ระบบชำระเงินขัดข้องชั่วคราว รบกวนพิมพ์ \"สมัคร\" อีกครั้งในอีกสักครู่นะคะ 🙏"}]
            self.db.add_charge(omise_charge["id"], token, user_id, amount, months, qr_uri(omise_charge))
            charge = self.db.get_charge(token=token)
        text = (
            f"💳 แพ็กเกจรายเดือน {charge['amount_thb']} บาท / {30 * charge['months']} วัน\n\n"
            "วิธีจ่าย: กดที่รูป QR ด้านล่าง → บันทึกรูป → เปิดแอปธนาคาร → สแกน → เลือกรูปจากเครื่อง\n\n"
            f"ถ้ารูปไม่ขึ้น เปิดลิงก์นี้แทน:\n{self.pay_link(charge['token'])}\n\n"
            "จ่ายเสร็จ ระบบจะเปิดสิทธิ์และแจ้งในแชทนี้อัตโนมัติภายใน 1-2 นาทีค่ะ"
        )
        messages = [{"type": "text", "text": text}]
        if charge["qr_uri"]:
            url = self.qr_image_url(charge["token"])
            messages.append({"type": "image", "originalContentUrl": url, "previewImageUrl": url})
        return messages

    async def web_checkout(self, months: int) -> str | None:
        """Create a PromptPay charge for an order placed on the website (no LINE user yet).
        Returns the token of its /pay page, or None if Omise is unavailable. After payment the
        page shows a code; the customer sends it to the bot to get the paid days."""
        amount = self.s.monthly_price_thb * months
        token = secrets.token_urlsafe(16)
        try:
            omise_charge = await self.omise.create_promptpay_charge(
                amount, {"source": "web", "months": str(months), "token": token}
            )
        except OmiseError as e:
            log.error("Omise refused the web-order charge (key %s): %s", self.omise.key_mode, e)
            self.last_error = " ".join(str(x) for x in ("Omise", e.status, e.code) if x)
            return None
        self.db.add_charge(omise_charge["id"], token, WEB_ORDER, amount, months, qr_uri(omise_charge))
        return token

    async def redeem(self, user_id: str, code: str) -> str:
        """A LINE user sent a web-order code: give them its paid days. Returns the reply text."""
        result, end = self.db.redeem_web_code(user_id, code, self.s.trial_days)
        if result == "ok":
            await growth.reward_referrer(self.db, self.line, self.s, user_id)
            until = f" ใช้งานได้ถึง {end.astimezone():%d/%m/%Y}" if end else ""
            return f"✅ เปิดสิทธิ์จากคำสั่งซื้อบนเว็บแล้ว{until} ขอบคุณค่ะ 🙏\nส่งรูปหรือรายละเอียดมาได้เลยค่ะ"
        if result == "mine":
            return "โค้ดนี้เปิดสิทธิ์ให้บัญชีนี้ไปแล้วค่ะ พิมพ์ \"สถานะ\" เพื่อดูวันหมดอายุได้เลย"
        if result == "used":
            return "โค้ดนี้ถูกใช้กับบัญชี LINE อื่นไปแล้วค่ะ ถ้าไม่ได้ใช้เอง ติดต่อเราได้ตามช่องทางบนหน้าเว็บ"
        return "ไม่พบโค้ดนี้ค่ะ ลองตรวจตัวอักษรอีกครั้ง หรือเปิดหน้าคำสั่งซื้อบนเว็บเพื่อดูโค้ดค่ะ"

    async def handle_webhook(self, event: dict) -> str:
        """Process an Omise webhook event. Returns a short status for logging/tests.

        The event body is never trusted: the charge is re-fetched from Omise with our secret key.
        """
        data = event.get("data") or {}
        if data.get("object") != "charge" or not data.get("id"):
            return "ignored"
        return await self.confirm(data["id"])

    async def confirm(self, charge_id: str) -> str:
        local = self.db.get_charge(charge_id=charge_id)
        if local is None:
            return "unknown_charge"  # not created by this bot
        if local["status"] == "successful":
            return "already_processed"

        charge = await self.omise.retrieve_charge(charge_id)  # OmiseError -> caller returns 5xx, Omise retries
        status = charge.get("status")
        if status in ("failed", "expired", "reversed"):
            self.db.set_charge_status(charge_id, status)
            return status
        if status != "successful" or not charge.get("paid"):
            return "pending"

        metadata = charge.get("metadata") or {}
        web = local["line_user_id"] == WEB_ORDER
        owner_ok = (metadata.get("token") == local["token"] if web
                    else metadata.get("line_user_id") == local["line_user_id"])
        if (charge.get("amount") != local["amount_thb"] * 100
                or str(charge.get("currency", "")).lower() != "thb"
                or not owner_ok):
            log.error("Charge %s does not match local record; not activating", charge_id)
            self.db.set_charge_status(charge_id, "mismatch")
            return "mismatch"

        if web:
            self.db.complete_web_charge(charge_id)   # the /pay page now shows the code
            return "web_paid"

        end = self.db.add_paid_months(
            local["line_user_id"], local["months"], local["amount_thb"],
            note="omise", trial_days=self.s.trial_days, charge_id=charge_id,
        )
        if end is None:
            return "already_processed"
        await self.line.push(
            local["line_user_id"],
            f"✅ ได้รับชำระเงินแล้ว ใช้งานได้ถึง {end.astimezone():%d/%m/%Y} ขอบคุณค่ะ 🙏\n"
            "ส่งรูปหรือคำอธิบายสินค้ามาได้เลยค่ะ",
        )
        await growth.reward_referrer(self.db, self.line, self.s, local["line_user_id"])
        return "activated"
