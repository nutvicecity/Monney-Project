"""Food-ordering server: LIFF customer app, shop dashboard, LINE bot webhook, Omise PromptPay.

Run:  uvicorn app.food.main:app --port 8000
Many shops in one deployment: the platform owner (ADMIN_TOKEN) creates shops in /shop; each shop gets its
own dashboard password and only ever sees its own orders and menu.
"""

import asyncio
import dataclasses
import hmac
import io
import json
import logging
import re
import secrets
import shutil
import time
from contextlib import asynccontextmanager, suppress
from html import escape
from pathlib import Path

from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from ..config import Settings, load_settings
from ..line_api import LineClient, verify_signature
from ..omise import OmiseClient, OmiseError
from .db import ACTIVE, SHOP_ID, FoodDB, check_password, hash_token, make_password
from . import backup, promptpay
from .qr import to_png
from .seed import seed_demo_menu
from .service import FoodError, FoodService, PLAN_PRICE, RENEW_DAYS, STEP_TEXT, baht, status_label

log = logging.getLogger("food")
STATIC = Path(__file__).parent / "static"
MAX_PHOTO_BYTES = 8 * 1024 * 1024
PHOTO_SIDE = 800                                    # saved as an 800x800 JPEG: sharp on a phone, ~60-120 KB


def make_photo(raw: bytes) -> bytes:
    """Decode whatever the shop uploaded, fix phone rotation, crop to a square and re-encode as a small JPEG.
    Re-encoding also drops EXIF (GPS!) and rejects anything that is not really an image."""
    from io import BytesIO
    from PIL import Image, ImageOps, UnidentifiedImageError
    Image.MAX_IMAGE_PIXELS = 60_000_000
    try:
        im = Image.open(BytesIO(raw))
        im.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError):
        raise FoodError(400, "ไฟล์นี้ไม่ใช่รูปภาพ (รองรับ JPG, PNG, WebP)")
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):               # transparent PNG: put it on white, not black
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    im = ImageOps.fit(im.convert("RGB"), (PHOTO_SIDE, PHOTO_SIDE), Image.LANCZOS)
    out = BytesIO()
    im.save(out, "JPEG", quality=84, optimize=True)
    return out.getvalue()


def build_service(settings: Settings) -> FoodService:
    db = FoodDB(settings.db_path)
    if not db.shops(include_inactive=True):
        # first start (or an upgrade from the one-shop version): create the first shop from the .env settings
        # and hand it any menu / orders that already exist
        db.create_shop("main", settings.shop_name, delivery_fee=settings.delivery_fee_thb,
                       allow_cod=int(settings.allow_cod), online_pay=1, line_user_id=settings.admin_line_user_id)
        db.adopt_legacy_rows("main")
        if not db.menu("main", include_hidden=True):
            seed_demo_menu(db, "main")
            log.info("Menu was empty: loaded the demo menu (edit it in /shop)")
    line = LineClient(settings.line_channel_access_token)
    omise = OmiseClient(settings.omise_secret_key) if settings.omise_enabled else None
    if omise is None:
        log.warning("Omise OFF (need OMISE_SECRET_KEY=skey_... and PUBLIC_BASE_URL): PromptPay checkout disabled")
    if not settings.food_dev and not settings.liff_id:
        log.warning("LIFF_ID is not set: customers cannot open the app from LINE")
    svc = FoodService(settings, db, line, omise)
    apply_system_settings(svc)
    if db.shop("tumsap") and not db.kv_get("tumsap_menu_v2"):
        # the real shop got 30 more dishes in this release: add them once (existing dishes and photos are never touched)
        from .tumsap import setup_tumsap
        setup_tumsap(db, Path(settings.db_path).resolve().parent / "photos")
        db.kv_set("tumsap_menu_v2", "1")
    return svc


# Settings the owner can change in the dashboard (saved in the database, they win over .env)
SYSTEM_FIELDS = {"shop_name": "ชื่อระบบ", "promptpay_id": "เลขพร้อมเพย์", "admin_line_user_id": "LINE userId เจ้าของ"}


def apply_system_settings(svc: FoodService) -> None:
    over = {k: v for k in SYSTEM_FIELDS if (v := svc.db.kv_get("sys_" + k))}
    if over:
        svc.s = dataclasses.replace(svc.s, **over)


async def reconcile_loop(svc: FoodService, every: float = 30.0) -> None:
    while True:
        await asyncio.sleep(every)
        try:
            await svc.reconcile()
        except Exception:  # noqa: BLE001 - keep the loop alive
            log.exception("Reconcile round failed")


async def maintenance_loop(svc: FoodService, every: float = 3600.0) -> None:
    while True:
        try:
            await svc.maintenance()
        except Exception:  # noqa: BLE001
            log.exception("Maintenance round failed")
        await asyncio.sleep(every)


def order_view(o: dict, svc: FoodService, *, for_shop: bool = False) -> dict:
    """What leaves the server: no internal ids (charge id, LINE user id) unless the shop needs them."""
    steps = STEP_TEXT[o["mode"]]
    shop = svc.db.shop(o["shop_id"]) or {}
    v = {k: o[k] for k in ("id", "shop_id", "created_at", "mode", "address", "table_no", "phone", "note", "items", "food_total",
                           "fee", "discount", "total", "pay_method", "pay_status", "status", "points_earned", "dispatch")}
    v.update(shop_name=shop.get("name", ""), status_label=status_label(o), steps=steps, token=o["token"] if o["status"] == "awaiting_payment" else None,
             has_qr=bool(o["qr_uri"]) and o["status"] == "awaiting_payment")
    v["rider"] = svc.rider_view(o["rider_id"]) if o["dispatch"] in ("claimed", "picked") else None
    if for_shop:
        v["customer"] = o["display_name"]
        v["delivery_by"] = shop.get("delivery_by", "shop")
    return v


class OrderIn(BaseModel):
    shop: str = ""
    items: list[dict] = Field(default_factory=list)
    mode: str = ""
    pay: str = ""
    address: str = ""
    table: str = ""
    phone: str = ""
    note: str = ""
    use_points: bool = False


class AgentNew(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,29}$")
    name: str = Field(min_length=1, max_length=60)
    rate: int = Field(default=99, ge=0, le=299)
    line_user_id: str = Field(default="", max_length=64)


class AgentPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    rate: int | None = Field(default=None, ge=0, le=299)
    line_user_id: str | None = Field(default=None, max_length=64)
    active: int | None = Field(default=None, ge=0, le=1)


class RiderIn(BaseModel):
    name: str = ""
    phone: str = ""


class RiderPatch(BaseModel):
    approved: int | None = Field(default=None, ge=0, le=1)
    active: int | None = Field(default=None, ge=0, le=1)


class RenewIn(BaseModel):
    days: int = Field(default=RENEW_DAYS, ge=1, le=366)


class StatusIn(BaseModel):
    status: str


DATE = r"^(\d{4}-\d{2}-\d{2})?$"


class ShopPatch(BaseModel):
    address: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=20)
    delivery_by: Literal["shop", "rider"] | None = None
    name: str | None = Field(default=None, min_length=1, max_length=60)
    tagline: str | None = Field(default=None, max_length=100)
    line_user_id: str | None = Field(default=None, max_length=64)
    delivery_fee: int | None = Field(default=None, ge=0, le=500)
    allow_cod: int | None = Field(default=None, ge=0, le=1)
    open: int | None = Field(default=None, ge=0, le=1)
    listed: int | None = Field(default=None, ge=0, le=1)   # a shop may opt out of the shared list itself


class ShopAdminPatch(ShopPatch):  # what only the platform owner may change
    online_pay: int | None = Field(default=None, ge=0, le=1)
    active: int | None = Field(default=None, ge=0, le=1)
    sort: int | None = None
    paid_until: str | None = Field(default=None, pattern=DATE)
    agent_id: str | None = Field(default=None, pattern=r"^([a-z0-9][a-z0-9-]{1,29})?$")   # "" = no salesperson
    plan_kind: Literal["", "trial", "paid"] | None = None


class ShopNew(ShopAdminPatch):
    id: str = Field(pattern=f"^{SHOP_ID}$")
    name: str = Field(min_length=1, max_length=60)


class ApplyIn(BaseModel):
    ref: str = Field(max_length=60)
    name: str = Field(min_length=1, max_length=60)
    phone: str = Field(min_length=9, max_length=20)
    note: str = Field(default="", max_length=200)


class ApproveIn(BaseModel):
    shop_id: str = Field(default="", pattern=f"^({SHOP_ID})?$")


class ItemIn(BaseModel):
    name: str | None = None
    description: str | None = None
    price: int | None = Field(default=None, ge=0, le=100000)
    category: str | None = None
    kind: str | None = None
    img_url: str | None = None
    tag: str | None = None
    prep_min: int | None = Field(default=None, ge=0, le=240)
    available: int | None = Field(default=None, ge=0, le=1)
    active: int | None = Field(default=None, ge=0, le=1)
    sort: int | None = None


def create_app(service: FoodService | None = None) -> FastAPI:
    apply_hits: dict[str, list[float]] = {}   # sign-up form attempts per IP (in memory is enough)
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if app.state.svc is None:
            app.state.svc = build_service(load_settings())
        tasks = [asyncio.create_task(maintenance_loop(app.state.svc))]
        if app.state.svc.omise:
            tasks.append(asyncio.create_task(reconcile_loop(app.state.svc)))
        yield
        for t in tasks:
            t.cancel()
            with suppress(asyncio.CancelledError):
                await t

    app = FastAPI(title="Food ordering", lifespan=lifespan)
    app.state.svc = service

    def get_svc(request: Request) -> FoodService:
        return request.app.state.svc

    login_cache: dict[str, tuple[float, str, str]] = {}   # hash of a "name:password" login -> (expires, kind, id)
    login_fails: dict[str, list[float]] = {}              # wrong passwords per IP

    def owner_password_active(svc: FoodService) -> bool:
        """The owner chose a password in the dashboard and has not changed ADMIN_TOKEN since (changing it = reset)."""
        return bool(svc.db.kv_get("owner_pw")) and svc.db.kv_get("owner_pw_env") == hash_token(svc.s.admin_token)

    def who_is(svc: FoodService, authorization: str, ip: str = "") -> tuple[str, str] | None:
        """(kind, id) for a dashboard login: platform owner, one shop, or one sales agent.
        Accepts a random password as before, or "name:password" for a password chosen in the dashboard
        ("admin" for the owner, the shop id for a shop)."""
        given = authorization.removeprefix("Bearer ").strip() if authorization.startswith("Bearer ") else ""
        if not given:
            return None
        t = time.time()
        fails = [x for x in login_fails.get(ip, []) if t - x < 900]
        if len(fails) >= 30:
            raise FoodError(429, "ใส่รหัสผิดหลายครั้งเกินไป รอ 15 นาทีแล้วลองใหม่")
        found = None
        if ":" in given:
            key = hash_token(given)
            hit = login_cache.get(key)
            if hit and hit[0] > t and (owner_password_active(svc) if hit[1] == "platform" else
                                       bool((sh := svc.db.shop(hit[2])) and sh["active"])):
                found = hit[1], hit[2]
            else:
                user, _, pw = given.partition(":")
                if user == "admin":
                    if owner_password_active(svc) and check_password(pw, svc.db.kv_get("owner_pw")):
                        found = "platform", ""
                else:
                    shop, sec = svc.db.shop(user), svc.db.shop_secrets(user)
                    if shop and shop["active"] and sec and sec[1] and check_password(pw, sec[1]):
                        found = "shop", shop["id"]
                if found:
                    login_cache[key] = (t + 600, *found)
        if found is None:  # an old random password (these never hold ":" unless ADMIN_TOKEN was typed that way)
            platform = svc.s.admin_token
            if platform and not owner_password_active(svc) and hmac.compare_digest(given.encode(), platform.encode()):
                found = "platform", ""
            elif (shop := svc.db.shop_by_token(given)) is not None and shop["active"]:
                found = "shop", shop["id"]
            elif (agent := svc.db.agent_by_token(given)) is not None and agent["active"]:
                found = "agent", agent["id"]
        if found is None:
            login_fails[ip] = [*fails, t]
        return found

    def client_ip(request: Request) -> str:
        return request.client.host if request.client else ""

    def admin_role(request: Request, authorization: str = Header(default="")) -> dict:
        """Who is on the dashboard: the platform owner (shop=None, sees every shop) or a single shop.
        A sales agent's password is deliberately NOT accepted here, so it opens nothing but /agent."""
        found = who_is(request.app.state.svc, authorization, client_ip(request))
        if found is None or found[0] == "agent":
            raise HTTPException(status_code=401, detail="unauthorized")
        return {"shop": found[1] or None}

    def agent_role(request: Request, authorization: str = Header(default="")) -> str:
        found = who_is(request.app.state.svc, authorization, client_ip(request))
        if found is None or found[0] != "agent":
            raise HTTPException(status_code=401, detail="unauthorized")
        return found[1]

    def require_platform(role: dict = Depends(admin_role)) -> dict:
        if role["shop"] is not None:
            raise HTTPException(status_code=403, detail="platform owner only")
        return role

    def target_shop(role: dict, svc: FoodService, shop: str | None) -> str:
        """The shop an admin call acts on: a shop's own, or (platform owner) the one named in ?shop=."""
        if role["shop"] is not None:
            return role["shop"]
        if not shop or svc.db.shop(shop) is None:
            raise FoodError(400, "ระบุร้านด้วย ?shop=")
        return shop

    def own_order(role: dict, svc: FoodService, order_id: str) -> dict:
        o = svc.db.order(order_id)
        if o is None or (role["shop"] is not None and o["shop_id"] != role["shop"]):
            raise HTTPException(status_code=404)  # a shop cannot even tell another shop's order exists
        return o

    @app.exception_handler(FoodError)
    async def food_error(_: Request, e: FoodError):
        return JSONResponse({"error": e.message}, status_code=e.status)

    async def me(authorization: str = Header(default=""), x_dev_user: str = Header(default=""),
                 svc: FoodService = Depends(get_svc)) -> tuple[str, str]:
        return await svc.authenticate(authorization, x_dev_user)

    # ---- pages ---------------------------------------------------------
    def page(name: str, svc: FoodService) -> HTMLResponse:
        cfg = json.dumps({"liffId": svc.s.liff_id, "dev": svc.s.food_dev, "shop": svc.s.shop_name})
        html = (STATIC / name).read_text(encoding="utf-8")
        html = html.replace("/*APP_CONFIG*/", f"window.APP_CONFIG={cfg.replace('<', chr(92) + 'u003c')};")
        return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    @app.get("/", response_class=HTMLResponse)
    @app.get("/food", response_class=HTMLResponse)
    async def customer_app(svc: FoodService = Depends(get_svc)):
        return page("index.html", svc)

    @app.get("/rider", response_class=HTMLResponse)
    @app.get("/food/rider", response_class=HTMLResponse)   # liff.line.me/<id>/rider lands here
    async def rider_app(svc: FoodService = Depends(get_svc)):
        return page("rider.html", svc)

    @app.get("/shop", response_class=HTMLResponse)
    async def shop_app(svc: FoodService = Depends(get_svc)):
        return page("shop.html", svc)

    @app.get("/apply", response_class=HTMLResponse)
    async def apply_page(svc: FoodService = Depends(get_svc)):
        return page("apply.html", svc)

    def apply_ref(svc: FoodService, ref: str) -> str:
        if len(ref) > 60 or svc.referral_source(ref) is None:
            raise HTTPException(status_code=404)
        return ref

    @app.get("/api/food/apply-qr.png")
    async def apply_qr(ref: str = "", svc: FoodService = Depends(get_svc)):
        """QR of a sign-up link (the owner's own, a shop's or a salesperson's) -- scan it to open the form."""
        import segno
        buf = io.BytesIO()
        segno.make(apply_link(svc, apply_ref(svc, ref)), error="m").save(buf, kind="png", scale=10, border=2, dark="#8A2412")
        return Response(buf.getvalue(), media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})

    @app.get("/apply/poster", response_class=HTMLResponse)
    async def apply_poster(ref: str = "", svc: FoodService = Depends(get_svc)):
        """A printable sign that says "scan to join" around the QR (put it on a counter, hand it out)."""
        q = escape(apply_ref(svc, ref), quote=True)
        return HTMLResponse(POSTER.replace("{QR}", f"/api/food/apply-qr.png?ref={q}").replace("{LINK}", escape(apply_link(svc, ref))))

    class SystemIn(BaseModel):
        shop_name: str | None = Field(default=None, max_length=60)
        promptpay_id: str | None = Field(default=None, max_length=40)
        admin_line_user_id: str | None = Field(default=None, max_length=60)

    @app.get("/admin/food/system", dependencies=[Depends(require_platform)])
    async def get_system(svc: FoodService = Depends(get_svc)):
        return {k: getattr(svc.s, k) for k in SYSTEM_FIELDS}

    @app.put("/admin/food/system", dependencies=[Depends(require_platform)])
    async def put_system(body: SystemIn, svc: FoodService = Depends(get_svc)):
        for k, v in body.model_dump(exclude_none=True).items():
            v = v.strip()
            if k == "promptpay_id" and v and len(re.sub(r"\D", "", v)) not in (10, 11, 13, 15):
                raise FoodError(400, "เลขพร้อมเพย์ต้องเป็นเบอร์มือถือ 10 หลัก หรือเลขบัตรประชาชน 13 หลัก")
            if k == "shop_name" and not v:
                raise FoodError(400, "ชื่อระบบห้ามว่าง")
            if k == "admin_line_user_id" and v and not re.fullmatch(r"U[0-9a-f]{32}", v):
                raise FoodError(400, "LINE userId ต้องขึ้นต้นด้วย U ตามด้วยตัวอักษร/ตัวเลข 32 ตัว")
            # empty = go back to the value in .env
            svc.db.kv_set("sys_" + k, v)
            if not v:
                svc.s = dataclasses.replace(svc.s, **{k: getattr(load_settings(), k)})
        apply_system_settings(svc)
        return {k: getattr(svc.s, k) for k in SYSTEM_FIELDS}

    @app.get("/admin/food/backup", dependencies=[Depends(require_platform)])
    async def download_backup(svc: FoodService = Depends(get_svc)):
        """Everything (database + photos) as one zip, so the owner can keep a copy away from the server."""
        with svc.db._lock:
            data = backup.archive(svc.db._conn, photo_dir(svc))
        name = time.strftime("food-backup-%Y%m%d-%H%M.zip")
        return Response(data, media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})

    @app.post("/api/food/apply")
    async def apply(body: ApplyIn, request: Request, svc: FoodService = Depends(get_svc)):
        """A shop owner who followed a friend's (or a salesperson's) link asks to join. Needs no login; the owner approves."""
        ip = request.client.host if request.client else ""
        t = time.time()
        hits = [x for x in apply_hits.get(ip, []) if t - x < 3600]
        if len(hits) >= 10:
            raise FoodError(429, "ส่งบ่อยเกินไป ลองใหม่ภายหลัง")
        apply_hits[ip] = [*hits, t]
        await svc.apply_for_shop(body.ref, body.name, body.phone, body.note)
        return {"ok": True}

    @app.get("/health")
    async def health():
        return {"ok": True}

    # ---- customer API --------------------------------------------------
    @app.get("/api/food/shops")
    async def shops(svc: FoodService = Depends(get_svc)):
        return svc.public_shops()

    @app.get("/api/food/menu")
    async def menu(shop: str = "", svc: FoodService = Depends(get_svc)):
        return svc.public_menu(shop)

    @app.get("/api/food/me")
    async def profile(who=Depends(me), svc: FoodService = Depends(get_svc)):
        uid, name = who
        c = svc.db.customer(uid, name)
        last = next((o for o in svc.db.user_orders(uid, 5) if o["status"] != "cancelled"), None)
        active = next((o for o in svc.db.user_orders(uid, 5) if o["status"] in ("awaiting_payment", *ACTIVE)), None)
        return {"name": c["display_name"], "points": c["points"], "address": c["address"], "phone": c["phone"],
                "last_order": order_view(last, svc) if last else None,
                "active_order": order_view(active, svc) if active else None}

    @app.post("/api/food/orders")
    async def create_order(body: OrderIn, who=Depends(me), svc: FoodService = Depends(get_svc)):
        uid, name = who
        order = await svc.place_order(uid, name, body.model_dump())
        return order_view(order, svc)

    @app.get("/api/food/orders")
    async def my_orders(who=Depends(me), svc: FoodService = Depends(get_svc)):
        return [order_view(o, svc) for o in svc.db.user_orders(who[0])]

    @app.get("/api/food/orders/{order_id}")
    async def get_order(order_id: str, who=Depends(me), svc: FoodService = Depends(get_svc)):
        o = svc.db.order(order_id)
        if o is None or o["line_user_id"] != who[0]:
            raise HTTPException(status_code=404)
        if o["status"] == "awaiting_payment" and svc.omise:
            try:  # works as a fallback when the webhook is slow
                await svc.confirm_payment(o)
            except OmiseError:
                log.warning("Could not refresh order %s", order_id)
            o = svc.db.order(order_id)
        return order_view(o, svc)

    @app.post("/api/food/orders/{order_id}/cancel")
    async def cancel_my_order(order_id: str, who=Depends(me), svc: FoodService = Depends(get_svc)):
        o = svc.db.order(order_id)
        if o is None or o["line_user_id"] != who[0]:
            raise HTTPException(status_code=404)
        if o["status"] not in ("awaiting_payment", "new") or o["pay_status"] == "paid":
            raise FoodError(409, "ออเดอร์นี้ยกเลิกเองไม่ได้ กรุณาติดต่อร้าน")
        svc.db.cancel(order_id)
        return order_view(svc.db.order(order_id), svc)

    @app.get("/api/food/pay/{token}/qr.png")
    async def qr_png(token: str, svc: FoodService = Depends(get_svc)):
        """The PromptPay QR for a pending order. The token is random and only ever sent to its owner."""
        o = svc.db.order(token=token)
        if o is None or not o["qr_uri"] or o["status"] != "awaiting_payment" or svc.omise is None:
            raise HTTPException(status_code=404)
        try:
            content, media_type = await svc.omise.download(o["qr_uri"])
        except OmiseError:
            raise HTTPException(status_code=502, detail="QR unavailable")
        if media_type != "image/png":
            try:
                content = to_png(content, media_type)
            except Exception:  # noqa: BLE001
                raise HTTPException(status_code=415, detail="QR format not supported")
        return Response(content, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})

    @app.post("/webhooks/omise")
    async def omise_webhook(request: Request, svc: FoodService = Depends(get_svc)):
        if svc.omise is None:
            raise HTTPException(status_code=404)
        try:
            event = json.loads(await request.body() or b"{}")
        except ValueError:
            raise HTTPException(status_code=400, detail="invalid json")
        try:
            result = await svc.handle_webhook(event)
        except OmiseError:
            log.exception("Omise lookup failed; asking Omise to retry")
            raise HTTPException(status_code=502, detail="retry later")
        return {"result": result}

    # ---- dashboard API (Bearer = ADMIN_TOKEN or a shop's own password) --
    @app.get("/admin/food/me")
    async def admin_me(request: Request, authorization: str = Header(default=""), svc: FoodService = Depends(get_svc)):
        found = who_is(svc, authorization, client_ip(request))
        if found is None:
            raise HTTPException(status_code=401, detail="unauthorized")
        kind, ident = found
        shop = svc.db.shop(ident) if kind == "shop" else None
        pending = svc.db.payments("pending", shop["id"]) if shop else []
        login = "admin" if kind == "platform" else ident if kind == "shop" else ""
        return {"kind": kind, "platform": kind == "platform", "login": login, "shop": shop and {**shop, "plan": svc.plan_info(shop)},
                "pay": {"promptpay_id": svc.s.promptpay_id, "qr": bool(re.sub(r"\D", "", svc.s.promptpay_id)), "price": PLAN_PRICE, "pending": bool(pending)} if shop else None,
                "agent": svc.db.agent(ident) if kind == "agent" else None,
                "refer": {"link": apply_link(svc, "shop:" + shop["id"]), "ref": "shop:" + shop["id"],
                          "count": len(svc.db.referred_shops(shop["id"]))} if shop else {"link": apply_link(svc, ""), "ref": "", "count": 0, "owner": True}}

    @app.get("/admin/food/orders")
    async def shop_orders(view: str = "active", shop: str = "", role: dict = Depends(admin_role),
                          svc: FoodService = Depends(get_svc)):
        sid = role["shop"] or (shop or None)  # platform owner: all shops unless ?shop=
        rows = (svc.db.orders_by_status(("awaiting_payment", *ACTIVE), shop_id=sid) if view == "active"
                else svc.db.recent_orders(60, shop_id=sid))
        return {"orders": [order_view(o, svc, for_shop=True) for o in rows], "stats": svc.db.stats(sid)}

    @app.post("/admin/food/orders/{order_id}/status")
    async def shop_set_status(order_id: str, body: StatusIn, role: dict = Depends(admin_role),
                              svc: FoodService = Depends(get_svc)):
        own_order(role, svc, order_id)
        if body.status not in ("cooking", "delivering", "done", "cancelled"):
            raise FoodError(400, "สถานะไม่ถูกต้อง")
        return order_view(await svc.set_status(order_id, body.status), svc, for_shop=True)

    @app.get("/admin/food/menu")
    async def shop_menu(shop: str = "", role: dict = Depends(admin_role), svc: FoodService = Depends(get_svc)):
        sid = target_shop(role, svc, shop)
        return {"shop": sid, "items": [{**i, "slug": i["id"].split(".", 1)[-1]} for i in svc.db.menu(sid, True)],
                "extras": svc.db.extras(sid, include_hidden=True)}

    @app.put("/admin/food/menu/{slug}")
    async def shop_upsert_item(slug: str, body: ItemIn, shop: str = "", role: dict = Depends(admin_role),
                               svc: FoodService = Depends(get_svc)):
        sid = target_shop(role, svc, shop)
        if not re.fullmatch(r"[a-z0-9_-]{1,40}", slug):
            raise FoodError(400, "รหัสเมนูใช้ได้เฉพาะ a-z 0-9 _ -")
        item_id = f"{sid}.{slug}"
        patch = {k: v for k, v in body.model_dump().items() if v is not None}
        if svc.db.menu_item(item_id) is None and not (patch.get("name") and "price" in patch):
            raise FoodError(400, "เมนูใหม่ต้องมีชื่อและราคา")
        if patch.get("img_url") and not patch["img_url"].startswith("https://"):
            raise FoodError(400, "ลิงก์รูปต้องขึ้นต้นด้วย https://")
        return svc.db.upsert_item({"id": item_id, "shop_id": sid, **patch})

    def photo_dir(svc: FoodService) -> Path:
        return Path(svc.s.db_path).resolve().parent / "photos"

    def drop_photo(svc: FoodService, url: str) -> None:
        """Delete the file behind one of our own /media/food/ URLs (never touches an external https link)."""
        m = re.fullmatch(r"/media/food/(" + SHOP_ID + r")/([a-z0-9_-]+-[0-9a-f]{8}\.jpg)", url or "")
        if m:
            (photo_dir(svc) / m.group(1) / m.group(2)).unlink(missing_ok=True)

    @app.post("/admin/food/menu/{slug}/photo")
    async def upload_photo(slug: str, request: Request, shop: str = "", role: dict = Depends(admin_role),
                           svc: FoodService = Depends(get_svc)):
        sid = target_shop(role, svc, shop)
        item = svc.db.menu_item(f"{sid}.{slug}")
        if item is None:
            raise HTTPException(status_code=404)
        raw = await request.body()
        if not raw:
            raise FoodError(400, "ไม่พบไฟล์รูป")
        if len(raw) > MAX_PHOTO_BYTES:
            raise FoodError(413, "รูปใหญ่เกิน 8 MB")
        data = await asyncio.to_thread(make_photo, raw)
        name = f"{slug}-{secrets.token_hex(4)}.jpg"
        folder = photo_dir(svc) / sid
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)
        drop_photo(svc, item["img_url"])
        return svc.db.upsert_item({"id": item["id"], "shop_id": sid, "img_url": f"/media/food/{sid}/{name}"})

    @app.delete("/admin/food/menu/{slug}/photo")
    async def remove_photo(slug: str, shop: str = "", role: dict = Depends(admin_role), svc: FoodService = Depends(get_svc)):
        sid = target_shop(role, svc, shop)
        item = svc.db.menu_item(f"{sid}.{slug}")
        if item is None:
            raise HTTPException(status_code=404)
        drop_photo(svc, item["img_url"])
        return svc.db.upsert_item({"id": item["id"], "shop_id": sid, "img_url": ""})

    @app.get("/media/food/{shop_id}/{name}")
    async def food_photo(shop_id: str, name: str, svc: FoodService = Depends(get_svc)):
        if not re.fullmatch(SHOP_ID, shop_id) or not re.fullmatch(r"[a-z0-9_-]+-[0-9a-f]{8}\.jpg", name):
            raise HTTPException(status_code=404)
        path = photo_dir(svc) / shop_id / name
        if not path.is_file():
            raise HTTPException(status_code=404)
        return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=31536000, immutable"})

    @app.get("/admin/food/shop")
    async def my_shop(shop: str = "", role: dict = Depends(admin_role), svc: FoodService = Depends(get_svc)):
        sh = svc.db.shop(target_shop(role, svc, shop))
        return {**sh, "plan": svc.plan_info(sh)}

    @app.put("/admin/food/shop")
    async def update_my_shop(body: ShopPatch, shop: str = "", role: dict = Depends(admin_role),
                             svc: FoodService = Depends(get_svc)):
        sh = svc.db.update_shop(target_shop(role, svc, shop), body.model_dump())
        return {**sh, "plan": svc.plan_info(sh)}

    @app.post("/admin/food/orders/{order_id}/call-rider")
    async def call_rider(order_id: str, role: dict = Depends(admin_role), svc: FoodService = Depends(get_svc)):
        o = own_order(role, svc, order_id)
        shop = svc.db.shop(o["shop_id"])
        if shop["delivery_by"] != "rider":
            raise FoodError(409, "ร้านนี้ตั้งค่าส่งเอง (เปลี่ยนได้ที่ ตั้งค่าร้าน)")
        await svc.call_rider(order_id)
        return order_view(svc.db.order(order_id), svc, for_shop=True)

    class PasswordIn(BaseModel):
        current: str = Field(max_length=200)
        new: str = Field(min_length=8, max_length=64)

    @app.post("/admin/food/password")
    async def change_password(body: PasswordIn, role: dict = Depends(admin_role), svc: FoodService = Depends(get_svc)):
        """Choose your own password (owner or shop). The random one stops working; log in with name + password."""
        new = body.new.strip()
        if len(new) < 8 or new != body.new:
            raise FoodError(400, "รหัสใหม่ต้องยาวอย่างน้อย 8 ตัว และไม่มีช่องว่างหน้า/หลัง")
        cur = body.current.strip()
        if role["shop"] is None:
            ok = check_password(cur, svc.db.kv_get("owner_pw")) if owner_password_active(svc) else \
                bool(svc.s.admin_token) and hmac.compare_digest(cur.encode(), svc.s.admin_token.encode())
            if not ok:
                raise FoodError(403, "รหัสเดิมไม่ถูกต้อง")
            svc.db.kv_set("owner_pw", make_password(new))
            svc.db.kv_set("owner_pw_env", hash_token(svc.s.admin_token))
            login = "admin"
        else:
            sid = role["shop"]
            token_hash, pw_hash = svc.db.shop_secrets(sid)
            ok = check_password(cur, pw_hash) if pw_hash else hmac.compare_digest(hash_token(cur), token_hash)
            if not ok:
                raise FoodError(403, "รหัสเดิมไม่ถูกต้อง")
            svc.db.set_shop_password(sid, new)
            login = sid
        login_cache.clear()
        return {"ok": True, "login": login}

    # ---- referral applications: the owner approves shops that arrived through a link ----
    @app.get("/admin/food/applications", dependencies=[Depends(require_platform)])
    async def list_applications(svc: FoodService = Depends(get_svc)):
        return [{**a, "agent_name": (svc.db.agent(a["agent_id"]) or {}).get("name", "")} for a in svc.db.applications()]

    @app.post("/admin/food/applications/{app_id}/approve", dependencies=[Depends(require_platform)])
    async def approve_application(app_id: int, body: ApproveIn | None = None, svc: FoodService = Depends(get_svc)):
        shop, token = await svc.approve_application(app_id, (body or ApproveIn()).shop_id)
        return {"shop": shop, "password": token, "link": shop_link(svc, shop["id"])}

    @app.post("/admin/food/applications/{app_id}/reject", dependencies=[Depends(require_platform)])
    async def reject_application(app_id: int, svc: FoodService = Depends(get_svc)):
        if svc.db.application(app_id) is None:
            raise HTTPException(status_code=404)
        if not svc.db.decide_application(app_id, "rejected"):
            raise FoodError(409, "ใบสมัครนี้ถูกจัดการไปแล้ว")
        return {"ok": True}

    # ---- platform owner only: create / manage shops ----------------------
    @app.get("/admin/food/shops", dependencies=[Depends(require_platform)])
    async def list_shops(svc: FoodService = Depends(get_svc)):
        return [{**sh, "plan": svc.plan_info(sh), "stats": svc.db.stats(sh["id"])}
                for sh in svc.db.shops(include_inactive=True)]

    @app.post("/admin/food/shops", dependencies=[Depends(require_platform)])
    async def create_shop(body: ShopNew, svc: FoodService = Depends(get_svc)):
        if svc.db.shop(body.id):
            raise FoodError(409, "รหัสร้านนี้ถูกใช้แล้ว")
        data = body.model_dump()
        if data.get("agent_id") and svc.db.agent(data["agent_id"]) is None:
            raise FoodError(400, "ไม่พบตัวแทนขายนี้")
        shop, token = svc.db.create_shop(data.pop("id"), data.pop("name"), **data)
        return {"shop": shop, "password": token, "link": shop_link(svc, shop["id"])}

    @app.put("/admin/food/shops/{shop_id}", dependencies=[Depends(require_platform)])
    async def update_shop(shop_id: str, body: ShopAdminPatch, svc: FoodService = Depends(get_svc)):
        if svc.db.shop(shop_id) is None:
            raise HTTPException(status_code=404)
        patch = body.model_dump()
        if patch.get("agent_id") and svc.db.agent(patch["agent_id"]) is None:
            raise FoodError(400, "ไม่พบตัวแทนขายนี้")
        if patch.get("paid_until") is not None:     # setting the date by hand also resets the reminders
            svc.db.clear_reminders(shop_id)
            if patch["paid_until"] and not patch.get("plan_kind"):
                patch["plan_kind"] = "paid"
        sh = svc.db.update_shop(shop_id, patch)
        return {**sh, "plan": svc.plan_info(sh)}

    @app.delete("/admin/food/shops/{shop_id}", dependencies=[Depends(require_platform)])
    async def delete_shop(shop_id: str, svc: FoodService = Depends(get_svc)):
        if svc.db.shop(shop_id) is None:
            raise HTTPException(status_code=404)
        if svc.db.orders_by_status(("awaiting_payment", *ACTIVE), shop_id=shop_id):
            raise FoodError(409, "ร้านนี้ยังมีออเดอร์ค้างอยู่ จัดการให้เสร็จหรือยกเลิกก่อน")
        if len(svc.db.shops(include_inactive=True)) <= 1:
            raise FoodError(409, "ลบร้านสุดท้ายไม่ได้ ต้องมีอย่างน้อย 1 ร้าน")
        svc.db.delete_shop(shop_id)
        shutil.rmtree(photo_dir(svc) / shop_id, ignore_errors=True)
        return {"ok": True}

    @app.post("/admin/food/shops/{shop_id}/renew", dependencies=[Depends(require_platform)])
    async def renew_shop(shop_id: str, body: RenewIn | None = None, svc: FoodService = Depends(get_svc)):
        res = await svc.renew_shop(shop_id, (body or RenewIn()).days)
        if res is None:
            raise HTTPException(status_code=404)
        sh, commission = res
        return {**sh, "plan": svc.plan_info(sh), "commission": commission}

    # ---- subscription payments: the shop transfers by PromptPay, tells us, the owner confirms ----
    class PayNoticeIn(BaseModel):
        note: str = Field(default="", max_length=200)

    @app.get("/admin/food/pay-qr.png")
    async def plan_pay_qr(role: dict = Depends(admin_role), svc: FoodService = Depends(get_svc)):
        """PromptPay QR for the monthly fee, amount fixed -- the shop scans it and pays the owner directly."""
        try:
            png = promptpay.qr_png(svc.s.promptpay_id, PLAN_PRICE)
        except ValueError as e:
            raise FoodError(400, str(e) if svc.s.promptpay_id else "ผู้ดูแลยังไม่ได้ตั้งเลขพร้อมเพย์")
        return Response(content=png, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})

    @app.post("/admin/food/payment")
    async def payment_notice(body: PayNoticeIn, role: dict = Depends(admin_role), svc: FoodService = Depends(get_svc)):
        if role["shop"] is None:
            raise FoodError(400, "ใช้ได้เฉพาะบัญชีร้าน")
        return await svc.notice_payment(role["shop"], body.note)

    @app.get("/admin/food/payments", dependencies=[Depends(require_platform)])
    async def pending_payments(svc: FoodService = Depends(get_svc)):
        return svc.db.payments("pending")

    @app.post("/admin/food/payments/{payment_id}/confirm", dependencies=[Depends(require_platform)])
    async def confirm_payment(payment_id: int, svc: FoodService = Depends(get_svc)):
        sh, commission = await svc.confirm_plan_payment(payment_id)
        return {**sh, "plan": svc.plan_info(sh), "commission": commission}

    @app.post("/admin/food/payments/{payment_id}/reject", dependencies=[Depends(require_platform)])
    async def reject_payment(payment_id: int, svc: FoodService = Depends(get_svc)):
        await svc.reject_plan_payment(payment_id)
        return {"ok": True}

    # ---- sales agents: platform owner manages them; an agent sees only their own shops and earnings ----
    @app.get("/admin/food/agents", dependencies=[Depends(require_platform)])
    async def list_agents(svc: FoodService = Depends(get_svc)):
        return svc.db.agents()

    @app.post("/admin/food/agents", dependencies=[Depends(require_platform)])
    async def create_agent(body: AgentNew, svc: FoodService = Depends(get_svc)):
        if svc.db.agent(body.id):
            raise FoodError(409, "รหัสตัวแทนนี้ถูกใช้แล้ว")
        agent, token = svc.db.create_agent(body.id, body.name, body.rate, body.line_user_id)
        return {"agent": agent, "password": token}

    @app.put("/admin/food/agents/{agent_id}", dependencies=[Depends(require_platform)])
    async def update_agent(agent_id: str, body: AgentPatch, svc: FoodService = Depends(get_svc)):
        a = svc.db.update_agent(agent_id, body.model_dump())
        if a is None:
            raise HTTPException(status_code=404)
        return {**a, **svc.db.agent_totals(agent_id)}

    @app.post("/admin/food/agents/{agent_id}/password", dependencies=[Depends(require_platform)])
    async def reset_agent_password(agent_id: str, svc: FoodService = Depends(get_svc)):
        token = svc.db.reset_agent_token(agent_id)
        if token is None:
            raise HTTPException(status_code=404)
        return {"password": token}

    @app.get("/admin/food/agents/{agent_id}/commissions", dependencies=[Depends(require_platform)])
    async def agent_commissions(agent_id: str, svc: FoodService = Depends(get_svc)):
        return svc.db.commissions(agent_id)

    @app.post("/admin/food/commissions/{commission_id}/void", dependencies=[Depends(require_platform)])
    async def void_commission(commission_id: int, svc: FoodService = Depends(get_svc)):
        if not svc.db.void_commission(commission_id):
            raise FoodError(409, "ยกเลิกรายการนี้ไม่ได้ (ยกเลิกไปแล้ว หรือโอนให้ตัวแทนแล้ว)")
        return {"ok": True}

    @app.post("/admin/food/agents/{agent_id}/payout", dependencies=[Depends(require_platform)])
    async def payout_agent(agent_id: str, svc: FoodService = Depends(get_svc)):
        agent = svc.db.agent(agent_id)
        if agent is None:
            raise HTTPException(status_code=404)
        amount = svc.db.pay_out(agent_id)
        if amount:
            await svc._push(agent["line_user_id"], f"✅ โอนส่วนแบ่งให้คุณแล้ว {baht(amount)} ขอบคุณที่ช่วยขายค่ะ")
        return {"paid": amount}

    @app.get("/admin/food/agent/summary")
    async def agent_summary(agent_id: str = Depends(agent_role), svc: FoodService = Depends(get_svc)):
        shops = [{"id": sh["id"], "name": sh["name"], "plan": svc.plan_info(sh), "active": sh["active"],
                  "referred_by": sh["referred_by"]}
                 for sh in svc.db.agent_shops(agent_id)]   # no orders, customers or passwords
        return {"agent": svc.db.agent(agent_id), "totals": svc.db.agent_totals(agent_id), "shops": shops,
                "link": apply_link(svc, "agent:" + agent_id),
                "commissions": svc.db.commissions(agent_id, 60)}

    @app.get("/admin/food/riders", dependencies=[Depends(require_platform)])
    async def list_riders(svc: FoodService = Depends(get_svc)):
        return svc.db.riders()

    @app.put("/admin/food/riders/{uid}", dependencies=[Depends(require_platform)])
    async def update_rider(uid: str, body: RiderPatch, svc: FoodService = Depends(get_svc)):
        r = svc.db.update_rider(uid, body.model_dump())
        if r is None:
            raise HTTPException(status_code=404)
        if body.approved == 1:
            await svc._push(uid, "✅ บัญชีไรเดอร์ของคุณได้รับอนุมัติแล้ว เปิดหน้าไรเดอร์เพื่อรับงานได้เลย")
        return r

    @app.post("/admin/food/shops/{shop_id}/password", dependencies=[Depends(require_platform)])
    async def reset_password(shop_id: str, svc: FoodService = Depends(get_svc)):
        login_cache.clear()
        token = svc.db.reset_shop_token(shop_id)
        if token is None:
            raise HTTPException(status_code=404)
        return {"password": token}

    # ---- rider API (LINE login; riders are approved by the platform owner) --
    @app.get("/api/rider/me")
    async def rider_me(who=Depends(me), svc: FoodService = Depends(get_svc)):
        r = svc.db.rider(who[0])
        return {"registered": r is not None, "approved": bool(r and r["approved"] and r["active"]),
                "name": r["name"] if r else who[1], "phone": r["phone"] if r else ""}

    @app.post("/api/rider/register")
    async def rider_register(body: RiderIn, who=Depends(me), svc: FoodService = Depends(get_svc)):
        r = await svc.register_rider(who[0], body.name, body.phone)
        return {"registered": True, "approved": bool(r["approved"])}

    @app.get("/api/rider/jobs")
    async def rider_jobs(who=Depends(me), svc: FoodService = Depends(get_svc)):
        svc.approved_rider(who[0])
        return {"open": [svc.job_view(o, mine=False) for o in svc.db.open_jobs()],
                "mine": [svc.job_view(o, mine=True) for o in svc.db.rider_jobs(who[0])]}

    @app.post("/api/rider/jobs/{order_id}/{action}")
    async def rider_action(order_id: str, action: str, who=Depends(me), svc: FoodService = Depends(get_svc)):
        fn = {"claim": svc.claim_job, "release": svc.release_job, "pickup": svc.pickup_job,
              "deliver": svc.deliver_job}.get(action)
        if fn is None:
            raise HTTPException(status_code=404)
        await fn(who[0], order_id)
        return {"ok": True}

    # ---- LINE bot ------------------------------------------------------
    @app.post("/callback")
    async def callback(request: Request, svc: FoodService = Depends(get_svc)):
        body = await request.body()
        if not verify_signature(svc.s.line_channel_secret, body, request.headers.get("x-line-signature", "")):
            raise HTTPException(status_code=400, detail="invalid signature")
        for event in json.loads(body or b"{}").get("events", []):
            try:
                await handle_line_event(svc, event)
            except Exception:  # noqa: BLE001 - one bad event must not fail the batch
                log.exception("Failed to handle LINE event")
        return {"ok": True}

    return app


def app_link(svc: FoodService) -> str:
    return f"https://liff.line.me/{svc.s.liff_id}" if svc.s.liff_id else svc.s.public_base_url + "/food"


def apply_link(svc: FoodService, ref: str) -> str:
    """The sign-up link for a new shop owner: a plain web page, so it works before they have anything set up."""
    return f"{svc.s.public_base_url}/apply?ref={ref}"


def shop_link(svc: FoodService, shop_id: str) -> str:
    """The link/QR a shop puts on its counter: opens straight into that shop's menu."""
    return f"{app_link(svc)}?shop={shop_id}"


async def handle_line_event(svc: FoodService, event: dict) -> None:
    source = event.get("source") or {}
    uid = source.get("userId")
    token = event.get("replyToken")
    if not uid:
        return
    if source.get("type") == "group":   # only one thing is understood in a group: the owner naming the riders' group
        text = ((event.get("message") or {}).get("text") or "").strip()
        if event.get("type") == "message" and text == "ตั้งกลุ่มไรเดอร์" and uid == svc.s.admin_line_user_id:
            svc.db.kv_set("rider_group", source["groupId"])
            await svc.line.reply(token, "ตั้งกลุ่มนี้เป็นกลุ่มไรเดอร์แล้วค่ะ งานส่งใหม่จะแจ้งที่นี่")
        return
    link = app_link(svc)
    name = svc.s.shop_name
    if event.get("type") == "follow":
        await svc.line.send(uid, token, f"ยินดีต้อนรับสู่ {name} ค่ะ 🍽\nสั่งอาหารได้เลยที่นี่ ไม่ต้องโหลดแอป\n👉 {link}")
        return
    if event.get("type") != "message" or (event.get("message") or {}).get("type") != "text":
        return
    text = event["message"]["text"].strip()
    if text in ("ไอดีฉัน", "ไอดี"):
        await svc.line.send(uid, token, f"ไอดี LINE ของคุณ:\n{uid}")
    elif "ไรเดอร์" in text:
        base = f"https://liff.line.me/{svc.s.liff_id}" if svc.s.liff_id else svc.s.public_base_url
        await svc.line.send(uid, token, f"สมัคร/รับงานส่งอาหารได้ที่นี่ 👉 {base}/rider")
    elif any(k in text for k in ("ติดตาม", "ออเดอร์", "สถานะ")):
        orders = svc.db.user_orders(uid, 1)
        if not orders:
            await svc.line.send(uid, token, f"ยังไม่มีออเดอร์ค่ะ สั่งอาหารได้ที่นี่ 👉 {link}")
        else:
            o = orders[0]
            await svc.line.send(uid, token, f"ออเดอร์ #{o['id']} ({baht(o['total'])})\nสถานะ: {status_label(o)}")
    else:
        await svc.line.send(uid, token, f"สั่งอาหารที่ {name} ได้เลยค่ะ 👉 {link}", quick=[
            ("สั่งอาหาร", "สั่งอาหาร"), ("ติดตามออเดอร์", "ติดตามออเดอร์")])


app = create_app()


POSTER = """<!doctype html><html lang="th"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>สแกนสมัครร้าน · ครัวอร่อยสั่งง่าย</title><style>
*{box-sizing:border-box;margin:0}@page{size:A5;margin:0}body{font-family:'Noto Sans Thai',system-ui,sans-serif;color:#2A1512;background:#fff;display:flex;justify-content:center}
.p{width:148mm;min-height:209mm;padding:12mm;text-align:center;background:linear-gradient(170deg,#fff,#FFF3EC 70%)}
.tag{display:inline-block;background:#B8321B;color:#fff;font-weight:700;padding:4px 14px;border-radius:20px;font-size:14px}
h1{color:#B8321B;font-size:30px;line-height:1.25;margin:10px 0 4px}p{color:#6b4f49;font-size:15px;line-height:1.6}
img{width:78mm;height:78mm;margin:8mm auto 4mm;display:block;border:1px solid #f0d6cb;border-radius:16px;background:#fff;padding:3mm}
ul{list-style:none;padding:0;margin-top:6mm;font-size:15px;line-height:1.9}.s{font-size:11px;color:#8a7066;word-break:break-all;margin-top:4mm}
button{margin:6mm auto 0;font:inherit;font-weight:700;color:#fff;background:#B8321B;border:0;border-radius:12px;padding:10px 20px;cursor:pointer}@media print{button{display:none}}
</style></head><body><div class="p"><span class="tag">สำหรับร้านอาหาร</span>
<h1>สแกนสมัคร<br>รับออเดอร์ผ่าน LINE</h1><p>ไม่หักค่า GP · 299 บาท/เดือน · ใช้ฟรี 1 เดือนนับจากออเดอร์แรก</p>
<img src="{QR}" alt="QR สมัครร้าน"><p><b>สแกนด้วยกล้องมือถือ</b> กรอกชื่อร้านและเบอร์โทร<br>ทีมงานติดต่อกลับเพื่อเปิดร้านให้</p>
<ul><li>✓ ลูกค้าสั่งในแชท LINE ไม่ต้องโหลดแอป</li><li>✓ ออเดอร์เด้งเตือนที่มือถือร้านทันที</li><li>✓ ตั้งเมนู ราคา รูปอาหารได้เอง</li></ul>
<div class="s">{LINK}</div><button onclick="print()">พิมพ์ / บันทึกเป็น PDF</button></div></body></html>"""
