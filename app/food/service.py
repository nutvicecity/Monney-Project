"""Food ordering: LINE sign-in, server-side pricing, PromptPay checkout via Omise, order notifications.

Prices are always computed here from the menu in the database. The browser only says what it wants
(item ids, quantities, options) and never what it costs.
"""

import logging
import re
import secrets
import time
from datetime import date, datetime, timedelta

import httpx2 as httpx

from ..config import Settings
from ..line_api import LineClient
from ..omise import OmiseClient, OmiseError, qr_uri
from .db import ACTIVE, FoodDB, today_th

log = logging.getLogger(__name__)

MODES = ("delivery", "pickup", "dine")
SPICE = ("ไม่เผ็ด", "เผ็ดน้อย", "เผ็ดกลาง", "เผ็ดมาก")
POINTS_PER_BAHT = 10        # 1 point for every ฿10 paid, credited when the order is done
REDEEM_POINTS = 100         # 100 points = ฿20 off
REDEEM_BAHT = 20
REDEEM_MIN_FOOD = 100       # keep the discount well below the bill (also keeps charges above Omise's minimum)
MAX_LINES, MAX_QTY = 30, 20
LINE_API = "https://api.line.me"
PLAN_PRICE = 299            # baht per month, one plan for every shop
TRIAL_DAYS = 30             # free month, counted from the shop's first confirmed order
RENEW_DAYS = 30
REMIND_DAYS = 7             # warn the shop this many days before the plan ends
MAX_RIDER_JOBS = 2          # a rider can hold this many deliveries at once

STEP_TEXT = {  # mode -> [new, cooking, delivering, done]
    "delivery": ["รับออเดอร์แล้ว", "กำลังปรุงอาหาร", "ไรเดอร์กำลังไปส่ง", "ส่งถึงแล้ว"],
    "pickup": ["รับออเดอร์แล้ว", "กำลังปรุงอาหาร", "พร้อมให้รับที่ร้าน", "รับอาหารแล้ว"],
    "dine": ["รับออเดอร์แล้ว", "กำลังปรุงอาหาร", "กำลังเสิร์ฟ", "เสิร์ฟแล้ว"],
}
STATUS_INDEX = {"new": 0, "cooking": 1, "delivering": 2, "done": 3}


class FoodError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def status_label(order: dict) -> str:
    s = order["status"]
    if s == "awaiting_payment":
        return "รอชำระเงิน"
    if s == "cancelled":
        return "ยกเลิกแล้ว"
    return STEP_TEXT[order["mode"]][STATUS_INDEX[s]]


def baht(n: int) -> str:
    return f"฿{n:,}"


class FoodService:
    def __init__(self, settings: Settings, db: FoodDB, line: LineClient, omise: OmiseClient | None = None,
                 http: httpx.AsyncClient | None = None):
        self.s = settings
        self.db = db
        self.line = line
        self.omise = omise
        self._http = http or httpx.AsyncClient(timeout=15.0)
        self._tokens: dict[str, tuple[float, str, str]] = {}

    # ---- who is calling ------------------------------------------------
    async def authenticate(self, authorization: str, dev_user: str = "") -> tuple[str, str]:
        """Return (line_user_id, display_name) for a request, or raise FoodError(401).

        The LIFF app sends its LINE access token. We ask LINE who it belongs to, and, when
        LINE_LOGIN_CHANNEL_ID is set, that it was issued to our own LIFF app rather than some other
        LINE Login channel."""
        if self.s.food_dev and dev_user:
            return dev_user[:64], "ลูกค้าทดลอง"
        token = authorization.removeprefix("Bearer ").strip() if authorization.startswith("Bearer ") else ""
        if not token:
            raise FoodError(401, "กรุณาเปิดผ่านแอป LINE")
        hit = self._tokens.get(token)
        if hit and hit[0] > time.time():
            return hit[1], hit[2]
        try:
            r = await self._http.get(f"{LINE_API}/oauth2/v2.1/verify", params={"access_token": token})
            if r.status_code != 200:
                raise FoodError(401, "เข้าสู่ระบบ LINE ไม่สำเร็จ กรุณาเปิดแอปใหม่")
            info = r.json()
            if self.s.line_login_channel_id and str(info.get("client_id")) != self.s.line_login_channel_id:
                raise FoodError(401, "เข้าสู่ระบบ LINE ไม่สำเร็จ")
            r = await self._http.get(f"{LINE_API}/v2/profile", headers={"Authorization": f"Bearer {token}"})
            if r.status_code != 200:
                raise FoodError(401, "เข้าสู่ระบบ LINE ไม่สำเร็จ กรุณาเปิดแอปใหม่")
            profile = r.json()
        except httpx.HTTPError:
            raise FoodError(503, "เชื่อมต่อ LINE ไม่ได้ในขณะนี้ ลองใหม่อีกครั้ง")
        uid, name = profile["userId"], profile.get("displayName", "")
        if len(self._tokens) > 2000:
            self._tokens.clear()
        self._tokens[token] = (time.time() + min(int(info.get("expires_in", 300)), 300), uid, name)
        return uid, name

    # ---- shops & menu --------------------------------------------------
    def resolve_shop(self, shop_id: str | None) -> dict:
        """The shop an API call is about. With a single shop the id may be left out (old links keep working)."""
        if not shop_id:
            shops = self.db.shops()
            if len(shops) != 1:
                raise FoodError(400, "กรุณาเลือกร้าน")
            return shops[0]
        shop = self.db.shop(str(shop_id))
        if shop is None or not shop["active"]:
            raise FoodError(404, "ไม่พบร้านนี้")
        return shop

    # ---- subscription ---------------------------------------------------
    def plan_info(self, shop: dict) -> dict:
        """pending = free month not started yet (no order so far) | trial | paid | expired."""
        until = shop.get("paid_until") or ""
        if not until:
            return {"status": "pending", "until": "", "days_left": None, "price": PLAN_PRICE}
        left = (date.fromisoformat(until) - today_th()).days
        if left < 0:
            status = "expired"
        else:
            status = "trial" if shop.get("plan_kind") == "trial" else "paid"
        return {"status": status, "until": until, "days_left": left, "price": PLAN_PRICE}

    async def renew_shop(self, shop_id: str, days: int) -> tuple[dict, dict | None] | None:
        """The shop paid: extend its plan and, in the same step, record the salesperson's share and tell them."""
        res = self.db.renew_shop(shop_id, days)
        if res is None:
            return None
        shop, commission = res
        if commission:
            agent = self.db.agent(commission["agent_id"])
            totals = self.db.agent_totals(agent["id"])
            await self._push(agent["line_user_id"], f"💰 ร้าน {shop['name']} ต่ออายุแล้ว ได้ส่วนแบ่ง {baht(commission['amount'])}\n"
                                                    f"ยอดค้างรับรวม {baht(totals['owed'])}")
        return shop, commission

    async def notice_payment(self, shop_id: str, note: str) -> dict:
        shop = self.db.shop(shop_id)
        if shop is None:
            raise FoodError(404, "ไม่พบร้าน")
        pay, created = self.db.add_payment(shop_id, PLAN_PRICE, note.strip())
        if created:
            await self._push(self.s.admin_line_user_id, f"💸 ร้าน {shop['name']} แจ้งโอน {baht(PLAN_PRICE)} แล้ว"
                                                        f"{(chr(10) + 'หมายเหตุ: ' + pay['note']) if pay['note'] else ''}\n"
                                                        "ตรวจยอดเข้าบัญชี แล้วกดยืนยันที่หน้าผู้ดูแล > ร้านทั้งหมด")
        return pay

    def referral_source(self, ref: str) -> tuple[str, str] | None:
        """A link says who shared it: "shop:<id>", "agent:<id>", or nothing (the owner's own). Returns (ref_shop, agent_id), where agent_id is the
        salesperson at the top of the chain -- a referred shop always belongs to the same salesperson as the shop
        that referred it, however long the chain gets."""
        if not ref:   # the owner's own QR / link: no referrer, no salesperson
            return ("", "")
        kind, _, ident = ref.partition(":")
        if kind == "shop":
            shop = self.db.shop(ident)
            return (shop["id"], shop["agent_id"]) if shop else None
        if kind == "agent":
            agent = self.db.agent(ident)
            return ("", agent["id"]) if agent else None
        return None

    async def apply_for_shop(self, ref: str, name: str, phone: str, note: str) -> dict:
        src = self.referral_source(ref)
        if src is None:
            raise FoodError(400, "ลิงก์แนะนำไม่ถูกต้อง")
        if len(re.sub(r"\D", "", phone)) not in (9, 10):
            raise FoodError(400, "กรอกเบอร์โทรให้ถูกต้อง (9-10 หลัก)")
        app = self.db.add_application(name.strip(), phone.strip(), src[0], src[1], note.strip())
        if app is None:
            raise FoodError(409, "เบอร์นี้สมัครหรือเป็นร้านในระบบแล้ว")
        await self._push(self.s.admin_line_user_id, f"🆕 ใบสมัครร้านใหม่: {app['name']} โทร {app['phone']}\n"
                                                    "ดูและอนุมัติที่หน้าผู้ดูแล > ร้านทั้งหมด")
        return app

    async def approve_application(self, app_id: int, shop_id: str = "") -> tuple[dict, str]:
        app = self.db.application(app_id)
        if app is None:
            raise FoodError(404, "ไม่พบใบสมัคร")
        shop_id = shop_id or "r" + secrets.token_hex(3)
        if self.db.shop(shop_id):
            raise FoodError(409, "รหัสร้านนี้ถูกใช้แล้ว")
        if not self.db.decide_application(app_id, "approved", shop_id):
            raise FoodError(409, "ใบสมัครนี้ถูกจัดการไปแล้ว")
        return self.db.create_shop(shop_id, app["name"], phone=app["phone"], agent_id=app["agent_id"],
                                   referred_by=app["ref_shop"])

    async def confirm_plan_payment(self, payment_id: int) -> tuple[dict, dict | None]:
        pay = self.db.payment(payment_id)
        if pay is None:
            raise FoodError(404, "ไม่พบรายการ")
        if not self.db.decide_payment(payment_id, "confirmed"):
            raise FoodError(409, "รายการนี้ถูกจัดการไปแล้ว")
        shop, commission = await self.renew_shop(pay["shop_id"], RENEW_DAYS)
        await self._push(shop.get("line_user_id", ""), f"✅ รับยอดแล้ว ต่ออายุร้าน {shop['name']} ถึง {shop['paid_until']} ขอบคุณครับ")
        return shop, commission

    async def reject_plan_payment(self, payment_id: int) -> None:
        pay = self.db.payment(payment_id)
        if pay is None:
            raise FoodError(404, "ไม่พบรายการ")
        if not self.db.decide_payment(payment_id, "rejected"):
            raise FoodError(409, "รายการนี้ถูกจัดการไปแล้ว")
        shop = self.db.shop(pay["shop_id"])
        await self._push(shop.get("line_user_id", ""), "❌ ยังไม่พบยอดโอนของร้านคุณ ตรวจสอบแล้วแจ้งใหม่ หรือติดต่อผู้ดูแล")

    def shop_orderable(self, shop: dict) -> bool:
        return bool(shop["open"]) and self.plan_info(shop)["status"] != "expired"

    async def maintenance(self) -> None:
        """Hourly: warn shops whose plan is about to end, and tell the owner when one has ended."""
        for shop in self.db.shops(include_inactive=True):
            info, sent = self.plan_info(shop), self.db.reminded(shop["id"])
            until = info["until"]
            if not until:
                continue
            key = None
            if info["status"] == "expired" and f"{until}:end" not in sent:
                key = f"{until}:end"
                msg = (f"⛔ ร้าน {shop['name']} หมดอายุเมื่อ {until} ตอนนี้ลูกค้าสั่งไม่ได้แล้ว\n"
                       f"ต่ออายุ {PLAN_PRICE} บาท/เดือนเพื่อเปิดรับออเดอร์อีกครั้ง")
            elif 0 <= info["days_left"] <= REMIND_DAYS and f"{until}:soon" not in sent:
                key = f"{until}:soon"
                what = "ช่วงทดลองฟรี" if info["status"] == "trial" else "แพ็กเกจ"
                msg = (f"⏰ {what}ของร้าน {shop['name']} จะสิ้นสุดวันที่ {until} (อีก {info['days_left']} วัน)\n"
                       f"ต่ออายุ {PLAN_PRICE} บาท/เดือนเพื่อรับออเดอร์ต่อเนื่อง")
            if key:
                self.db.mark_reminded(shop["id"], key)
                for uid in {shop.get("line_user_id") or self.s.admin_line_user_id, self.s.admin_line_user_id} - {""}:
                    await self._push(uid, msg)

    def shop_can_pay_online(self, shop: dict) -> bool:
        return self.omise is not None and bool(shop["online_pay"])

    def public_shops(self) -> list[dict]:
        out = []
        for sh in self.db.shops(listed_only=True):
            if self.plan_info(sh)["status"] == "expired":
                continue  # a shop that stopped paying drops out of the list
            items = [i for i in self.db.menu(sh["id"]) if i["available"]]
            first = items[0] if items else None
            out.append({"id": sh["id"], "name": sh["name"], "tagline": sh["tagline"], "open": self.shop_orderable(sh),
                        "delivery_fee": sh["delivery_fee"], "dishes": len(items),
                        "from_price": min((i["price"] for i in items), default=None),
                        "kind": first["kind"] if first else "rice", "img_url": first["img_url"] if first else ""})
        return out

    def public_menu(self, shop_id: str | None = None) -> dict:
        sh = self.resolve_shop(shop_id)
        return {
            "shop": {"id": sh["id"], "name": sh["name"], "tagline": sh["tagline"], "open": self.shop_orderable(sh),
                     "address": sh["address"], "delivery_fee": sh["delivery_fee"], "cod": bool(sh["allow_cod"]),
                     "promptpay": self.shop_can_pay_online(sh), "redeem_points": REDEEM_POINTS,
                     "redeem_baht": REDEEM_BAHT, "redeem_min_food": REDEEM_MIN_FOOD,
                     "points_per_baht": POINTS_PER_BAHT},
            "items": [{k: i[k] for k in ("id", "name", "description", "price", "category", "kind", "img_url", "tag",
                                         "prep_min", "available")} for i in self.db.menu(sh["id"])],
            "extras": [{k: e[k] for k in ("id", "label", "price")} for e in self.db.extras(sh["id"])],
            "spice": list(SPICE),
        }

    def shop_name(self, order: dict) -> str:
        sh = self.db.shop(order.get("shop_id", ""))
        return sh["name"] if sh else self.s.shop_name

    # ---- pricing -------------------------------------------------------
    def build_items(self, raw_items: list, shop_id: str) -> list[dict]:
        if not isinstance(raw_items, list) or not raw_items:
            raise FoodError(400, "ตะกร้าว่างเปล่า")
        if len(raw_items) > MAX_LINES:
            raise FoodError(400, "สั่งได้ไม่เกิน 30 รายการต่อครั้ง")
        extras = {e["id"]: e for e in self.db.extras(shop_id)}
        lines = []
        for raw in raw_items:
            if not isinstance(raw, dict):
                raise FoodError(400, "รูปแบบรายการไม่ถูกต้อง")
            item = self.db.menu_item(str(raw.get("id", "")))
            if item is None or not item["active"] or item["shop_id"] != shop_id:
                raise FoodError(400, "มีเมนูที่ไม่มีในร้านแล้ว กรุณาเลือกใหม่")
            if not item["available"]:
                raise FoodError(409, f"ขออภัย {item['name']} หมดแล้ววันนี้")
            qty, spice = raw.get("qty", 1), raw.get("spice", 1)
            if not isinstance(qty, int) or isinstance(qty, bool) or not 1 <= qty <= MAX_QTY:
                raise FoodError(400, f"จำนวนต้องอยู่ระหว่าง 1–{MAX_QTY}")
            if not isinstance(spice, int) or isinstance(spice, bool) or not 0 <= spice < len(SPICE):
                raise FoodError(400, "ระดับความเผ็ดไม่ถูกต้อง")
            chosen = []
            for eid in dict.fromkeys(raw.get("extras") or []):
                if eid not in extras:
                    raise FoodError(400, "มีท็อปปิ้งที่ไม่มีแล้ว กรุณาเลือกใหม่")
                chosen.append({"id": eid, "label": extras[eid]["label"], "price": extras[eid]["price"]})
            unit = item["price"] + sum(e["price"] for e in chosen)
            lines.append({"id": item["id"], "name": item["name"], "kind": item["kind"], "img_url": item["img_url"],
                          "qty": qty, "spice": 0 if item["category"] == "drink" else spice, "drink": item["category"] == "drink", "extras": chosen, "unit": unit,
                          "note": str(raw.get("note") or "").strip()[:200]})
        return lines

    def quote(self, lines: list[dict], mode: str, use_points: bool, points: int, delivery_fee: int) -> dict:
        food = sum(l["unit"] * l["qty"] for l in lines)
        fee = delivery_fee if mode == "delivery" else 0
        redeem = use_points and points >= REDEEM_POINTS and food >= REDEEM_MIN_FOOD
        discount = REDEEM_BAHT if redeem else 0
        return {"food_total": food, "fee": fee, "points_used": REDEEM_POINTS if redeem else 0,
                "discount": discount, "total": food + fee - discount}

    # ---- checkout ------------------------------------------------------
    async def place_order(self, user_id: str, name: str, body: dict) -> dict:
        shop = self.resolve_shop(body.get("shop"))
        if not self.shop_orderable(shop):
            raise FoodError(409, f"ขณะนี้ {shop['name']} ปิดรับออเดอร์ค่ะ")
        mode = body.get("mode")
        if mode not in MODES:
            raise FoodError(400, "กรุณาเลือกวิธีรับอาหาร")
        pay = body.get("pay")
        if pay == "pp" and not self.shop_can_pay_online(shop):
            raise FoodError(400, "ร้านนี้ยังไม่เปิดรับชำระด้วยพร้อมเพย์")
        if pay == "cod" and not shop["allow_cod"]:
            raise FoodError(400, "ร้านนี้ไม่รับเงินสด กรุณาจ่ายด้วยพร้อมเพย์")
        if pay not in ("pp", "cod"):
            raise FoodError(400, "กรุณาเลือกวิธีชำระเงิน")
        address = str(body.get("address") or "").strip()[:300]
        table = str(body.get("table") or "").strip()[:20]
        phone = re.sub(r"[\s-]", "", str(body.get("phone") or ""))[:20]
        if mode == "delivery":
            if len(address) < 5:
                raise FoodError(400, "กรุณากรอกที่อยู่จัดส่ง")
            if not re.fullmatch(r"\+?\d{9,12}", phone):
                raise FoodError(400, "กรุณากรอกเบอร์โทรให้ไรเดอร์ติดต่อ")
        if mode == "dine" and not table:
            raise FoodError(400, "กรุณากรอกเลขโต๊ะ")

        lines = self.build_items(body.get("items"), shop["id"])
        customer = self.db.customer(user_id, name)
        q = self.quote(lines, mode, bool(body.get("use_points")), customer["points"], shop["delivery_fee"])
        order = self.db.create_order({
            "shop_id": shop["id"], "line_user_id": user_id, "display_name": name or customer["display_name"], "mode": mode,
            "address": address, "table_no": table, "phone": phone,
            "note": str(body.get("note") or "").strip()[:300], "items": lines, **q,
            "pay_method": pay, "pay_status": "pending" if pay == "pp" else "cod",
            "status": "awaiting_payment" if pay == "pp" else "new"})
        if order is None:
            raise FoodError(409, "แต้มสะสมไม่พอ กรุณาลองใหม่")
        if mode == "delivery":
            self.db.remember_contact(user_id, address, phone)

        if pay == "pp":
            try:
                charge = await self.omise.create_promptpay_charge(
                    order["total"], {"order_id": order["id"], "shop_id": shop["id"], "line_user_id": user_id})
            except OmiseError:
                log.exception("Could not create Omise charge for order %s", order["id"])
                self.db.cancel(order["id"], "failed")
                raise FoodError(502, "ระบบชำระเงินขัดข้องชั่วคราว กรุณาลองใหม่อีกครั้ง")
            self.db.attach_charge(order["id"], charge["id"], qr_uri(charge))
            return self.db.order(order["id"])
        await self.on_order_confirmed(order)
        return order

    async def confirm_payment(self, order: dict) -> str:
        """Ask Omise whether this order's charge was paid. Never trusts a webhook body."""
        if order["status"] != "awaiting_payment" or not order["charge_id"]:
            return "already_processed"
        charge = await self.omise.retrieve_charge(order["charge_id"])  # OmiseError -> caller decides
        status = charge.get("status")
        if status in ("failed", "expired", "reversed"):
            self.db.cancel(order["id"], "failed")
            return status
        if status != "successful" or not charge.get("paid"):
            return "pending"
        if (charge.get("amount") != order["total"] * 100 or str(charge.get("currency", "")).lower() != "thb"
                or (charge.get("metadata") or {}).get("order_id") != order["id"]):
            log.error("Charge %s does not match order %s; not confirming", order["charge_id"], order["id"])
            self.db.cancel(order["id"], "mismatch")
            return "mismatch"
        if not self.db.mark_paid(order["id"]):
            return "already_processed"
        await self.on_order_confirmed(self.db.order(order["id"]))
        return "paid"

    async def handle_webhook(self, event: dict) -> str:
        data = event.get("data") or {}
        if data.get("object") != "charge" or not data.get("id"):
            return "ignored"
        order = self.db.order(charge_id=data["id"])
        return "unknown_charge" if order is None else await self.confirm_payment(order)

    async def reconcile(self) -> None:
        """Re-check unpaid QR orders (webhooks can be missed) and drop ones nobody paid for."""
        for order in self.db.pending_payment_orders():
            try:
                await self.confirm_payment(order)
            except OmiseError:
                log.warning("Reconcile failed for order %s", order["id"], exc_info=True)
                continue
            order = self.db.order(order["id"])
            age = (datetime.now().astimezone() - datetime.fromisoformat(order["created_at"])).total_seconds()
            if order["status"] == "awaiting_payment" and age > 30 * 60:
                self.db.cancel(order["id"], "failed")
                await self._push(order["line_user_id"], f"ออเดอร์ #{order['id']} หมดเวลาชำระเงินและถูกยกเลิกแล้วค่ะ "
                                     "สั่งใหม่ได้ทุกเมื่อนะคะ 🙏")

    # ---- shop actions --------------------------------------------------
    async def set_status(self, order_id: str, status: str) -> dict:
        if status == "cancelled":
            if not self.db.cancel(order_id):
                raise FoodError(409, "ยกเลิกออเดอร์นี้ไม่ได้")
            order = self.db.order(order_id)
            await self._push(order["line_user_id"], f"ขออภัยค่ะ ออเดอร์ #{order_id} ถูกยกเลิกโดย {self.shop_name(order)}"
                                 + ("\nร้านจะติดต่อเรื่องคืนเงินให้ค่ะ" if order["pay_status"] == "paid" else ""))
            return order
        order = self.db.advance(order_id, status, POINTS_PER_BAHT)
        if order is None:
            raise FoodError(409, "เปลี่ยนสถานะไม่ได้ (ย้อนสถานะหรือข้ามขั้นไม่ได้)")
        text = f"🍽 {self.shop_name(order)} · ออเดอร์ #{order['id']}: {status_label(order)}"
        if status == "done" and order["points_earned"]:
            text += f"\nได้รับ {order['points_earned']} แต้มสะสม ขอบคุณที่อุดหนุนค่ะ 🙏"
        await self._push(order["line_user_id"], text)
        return order

    # ---- notifications -------------------------------------------------
    async def _push(self, user_id: str, text: str) -> None:
        """LINE being down or out of quota must never fail an order that is already saved."""
        if not user_id:
            return
        try:
            await self.line.push(user_id, text)
        except Exception:  # noqa: BLE001
            log.warning("LINE push to %s failed", user_id[:6], exc_info=True)

    async def on_order_confirmed(self, order: dict) -> None:
        """Order is real (paid by PromptPay, or cash on delivery): tell the customer and the shop."""
        paid = "ชำระผ่านพร้อมเพย์แล้ว" if order["pay_method"] == "pp" else "จ่ายเงินสดเมื่อรับอาหาร"
        if self.db.start_trial(order.get("shop_id", ""), TRIAL_DAYS):
            log.info("Shop %s: free month started by order %s", order.get("shop_id"), order["id"])
        shop = self.db.shop(order.get("shop_id", "")) or {}
        sname = shop.get("name") or self.s.shop_name
        await self._push(order["line_user_id"],
                             f"✅ {sname} ได้รับออเดอร์ #{order['id']} แล้วค่ะ\nยอด {baht(order['total'])} ({paid})\n"
                             "จะแจ้งทุกสถานะในแชทนี้ ติดตามได้ที่เมนู “ออเดอร์ของฉัน” ค่ะ")
        owner = shop.get("line_user_id") or self.s.admin_line_user_id  # shops without their own LINE go to the platform owner
        if owner:
            await self._push(owner, shop_ticket(order, sname))


    # ---- riders ---------------------------------------------------------
    def rider_view(self, uid: str) -> dict | None:
        r = self.db.rider(uid) if uid else None
        return {"name": r["name"], "phone": r["phone"]} if r else None

    async def register_rider(self, uid: str, name: str, phone: str) -> dict:
        name, phone = str(name or "").strip()[:40], re.sub(r"[\s-]", "", str(phone or ""))[:20]
        if len(name) < 2:
            raise FoodError(400, "กรุณากรอกชื่อ")
        if not re.fullmatch(r"\+?\d{9,12}", phone):
            raise FoodError(400, "กรุณากรอกเบอร์โทรให้ถูกต้อง")
        existing = self.db.rider(uid)
        rider = self.db.upsert_rider(uid, name, phone)
        if existing is None and self.s.admin_line_user_id:
            await self._push(self.s.admin_line_user_id, f"🛵 ไรเดอร์สมัครใหม่รออนุมัติ: {name} โทร {phone}\n"
                                                       "อนุมัติได้ที่หลังร้าน แท็บ “ไรเดอร์”")
        return rider

    def approved_rider(self, uid: str) -> dict:
        r = self.db.rider(uid)
        if r is None:
            raise FoodError(403, "ยังไม่ได้สมัครเป็นไรเดอร์")
        if not r["approved"] or not r["active"]:
            raise FoodError(403, "บัญชีไรเดอร์ยังรออนุมัติ หรือถูกระงับ")
        return r

    def job_view(self, o: dict, *, mine: bool) -> dict:
        shop = self.db.shop(o["shop_id"]) or {}
        v = {"id": o["id"], "status": o["status"], "dispatch": o["dispatch"], "shop_name": shop.get("name", ""),
             "shop_address": shop.get("address", ""), "address": o["address"], "fee": o["fee"],
             "food_total": o["food_total"], "total": o["total"],
             "collect": o["total"] if o["pay_status"] == "cod" else 0,   # cash to take from the customer
             "items": sum(i["qty"] for i in o["items"])}
        if mine:  # phone numbers only after the rider has taken the job
            v.update(customer_phone=o["phone"], customer=o["display_name"], shop_phone=shop.get("phone", ""),
                     note=o["note"])
        return v

    async def call_rider(self, order_id: str) -> None:
        order = self.db.order(order_id)
        if order is None or not self.db.call_rider(order_id):
            raise FoodError(409, "เรียกไรเดอร์ไม่ได้ (ต้องเป็นออเดอร์จัดส่งที่กำลังปรุง และเรียกได้ครั้งเดียว)")
        shop = self.db.shop(order["shop_id"]) or {}
        text = (f"🛵 งานส่งใหม่ #{order_id}\nรับที่: {shop.get('name', '')} {shop.get('address', '')}\n"
                f"ส่งที่: {order['address']}\nค่าส่ง {baht(order['fee'])}")
        await self._push(self.db.kv_get("rider_group"), text + "\nกดรับงานที่หน้าไรเดอร์ได้เลย")
        await self._notify_shop(order, f"เรียกไรเดอร์สำหรับออเดอร์ #{order_id} แล้ว รอไรเดอร์รับงาน")

    async def _notify_shop(self, order: dict, text: str) -> None:
        shop = self.db.shop(order.get("shop_id", "")) or {}
        owner = shop.get("line_user_id") or self.s.admin_line_user_id
        await self._push(owner, text)

    async def claim_job(self, uid: str, order_id: str) -> None:
        rider = self.approved_rider(uid)
        res = self.db.claim_job(order_id, uid, MAX_RIDER_JOBS)
        if res == "busy":
            raise FoodError(409, f"รับงานได้พร้อมกันไม่เกิน {MAX_RIDER_JOBS} งาน")
        if res == "taken":
            raise FoodError(409, "งานนี้มีไรเดอร์คนอื่นรับไปแล้ว")
        order = self.db.order(order_id)
        await self._push(order["line_user_id"], f"🛵 ไรเดอร์ {rider['name']} รับออเดอร์ #{order_id} แล้ว"
                                                  f" ติดต่อได้ที่ {rider['phone']}")
        await self._notify_shop(order, f"🛵 ไรเดอร์ {rider['name']} ({rider['phone']}) รับงานออเดอร์ #{order_id} แล้ว")

    async def release_job(self, uid: str, order_id: str) -> None:
        self.approved_rider(uid)
        if not self.db.release_job(order_id, uid):
            raise FoodError(409, "คืนงานไม่ได้ (คืนได้เฉพาะก่อนรับอาหารจากร้าน)")
        order = self.db.order(order_id)
        await self._notify_shop(order, f"ไรเดอร์คืนงานออเดอร์ #{order_id} กำลังหาไรเดอร์ใหม่")
        await self._push(self.db.kv_get("rider_group"), f"🛵 งาน #{order_id} กลับมาว่างอีกครั้ง")

    async def pickup_job(self, uid: str, order_id: str) -> None:
        self.approved_rider(uid)
        if not self.db.mark_picked(order_id, uid):
            raise FoodError(409, "ทำรายการไม่ได้")
        order = self.db.order(order_id)
        if order["status"] == "cooking":
            await self.set_status(order_id, "delivering")

    async def deliver_job(self, uid: str, order_id: str) -> None:
        self.approved_rider(uid)
        order = self.db.order(order_id)
        if order is None or order["rider_id"] != uid or order["dispatch"] != "picked" or order["status"] != "delivering":
            raise FoodError(409, "ต้องกดรับอาหารจากร้านก่อน")
        await self.set_status(order_id, "done")


def shop_ticket(order: dict, shop_name: str = "") -> str:
    lines = []
    for it in order["items"]:
        extra = "".join(f" +{e['label']}" for e in it["extras"])
        note = f" “{it['note']}”" if it["note"] else ""
        lines.append(f"• {it['name']} ×{it['qty']}{'' if it.get('drink') else ' (' + SPICE[it['spice']] + ')'}{extra}{note}")
    where = {"delivery": f"จัดส่ง: {order['address']} โทร {order['phone']}", "pickup": "รับที่ร้าน",
             "dine": f"ทานที่ร้าน โต๊ะ {order['table_no']}"}[order["mode"]]
    pay = "ชำระแล้ว" if order["pay_status"] == "paid" else "เก็บเงินสด"
    head = f"🔔 {shop_name} · " if shop_name else "🔔 "
    text = f"{head}ออเดอร์ใหม่ #{order['id']} · {baht(order['total'])} ({pay})\n" + "\n".join(lines) + f"\n{where}"
    if order["note"]:
        text += f"\nหมายเหตุ: {order['note']}"
    return text
