"""FastAPI entry point: LINE webhook + admin endpoints.

Run locally:  uvicorn app.main:app --reload --port 8000
"""

import asyncio
import io
import json
import logging
import re
import tempfile
import time
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs

import anthropic
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from PIL import Image
from pydantic import BaseModel

from .ai import ContentGenerator
from .config import Settings, load_settings
from .db import Database
from .deepseek import DeepSeekGenerator, RoutingGenerator
from . import growth
from .handlers import BotHandler
from .line_api import LineClient, verify_signature
from .marketing import BANGKOK, MarketingStudio
from .omise import OmiseClient, OmiseError
from .payments import PaymentService
from . import home, partner_page, site

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("bot")


def build_generator(settings: Settings):
    claude = None
    if settings.anthropic_api_key:
        claude = ContentGenerator(anthropic.AsyncAnthropic(), settings.claude_model, settings.claude_effort,
                                  system=settings.profile.content_prompt,
                                  max_tokens=max(8000, settings.profile.max_tokens))
    if settings.deepseek_api_key:
        ds = DeepSeekGenerator(settings.deepseek_api_key, settings.deepseek_model,
                               vision=settings.deepseek_vision,
                               vision_model=settings.deepseek_vision_model or None,
                               system=settings.profile.content_prompt, max_tokens=settings.profile.max_tokens)
        images = "DeepSeek" if ds.supports_images else "not DeepSeek"
        log.info("Text -> DeepSeek (%s); images -> %s%s", settings.deepseek_model, images,
                 ", Claude as fallback" if claude else (", no fallback" if ds.supports_images else
                                                       " (set DEEPSEEK_VISION=true or ANTHROPIC_API_KEY)"))
        return RoutingGenerator(ds, claude)
    if claude is None:
        raise RuntimeError("Set DEEPSEEK_API_KEY or ANTHROPIC_API_KEY")
    return claude


def build_handler(settings: Settings) -> BotHandler:
    log.info("Niche: %s (%s), LINE %s", settings.profile.key, settings.profile.brand, settings.line_bot_id)
    db = Database(settings.db_path)
    line = LineClient(settings.line_channel_access_token)
    payments = None
    if settings.omise_secret_key and not settings.omise_secret_key.startswith("skey_"):
        log.error("OMISE_SECRET_KEY must be the Secret key (skey_...), not the Public key (pkey_...)")
    if settings.omise_enabled:
        log.info("Omise payments ON (%s key), pay links at %s",
                 "test" if settings.omise_secret_key.startswith("skey_test_") else "live", settings.public_base_url)
        payments = PaymentService(settings, db, line, OmiseClient(settings.omise_secret_key))
    else:
        missing = [n for n, v in (("OMISE_SECRET_KEY", settings.omise_secret_key.startswith("skey_")),
                                  ("PUBLIC_BASE_URL", settings.public_base_url)) if not v]
        log.info("Omise payments OFF (missing: %s): using manual slip checking", ", ".join(missing))
    generator = build_generator(settings)
    studio = None
    if not settings.line_bot_id:
        log.warning("LINE_BOT_ID is not set: marketing clips are off (set it to this bot's @id)")
    elif settings.public_base_url:
        studio = MarketingStudio(generator, media_dir(settings), settings.public_base_url,
                                 settings.line_bot_id, settings.trial_days, settings.profile)
    return BotHandler(
        settings=settings,
        db=db,
        line=line,
        generator=generator,
        payments=payments,
        studio=studio,
    )


def media_dir(settings: Settings) -> Path:
    """Generated clips live next to the database (on the persistent volume)."""
    if settings.db_path == ":memory:":
        return Path(tempfile.gettempdir()) / "bot-media"
    return Path(settings.db_path).parent / "media"


async def daily_loop(name: str, hour: int, job, already_done=lambda: False) -> None:
    """Run `job` once a day at `hour` (Bangkok). Catches up right away after a restart if
    today's slot has passed, and tries at most once per day so a failing job can't loop."""
    last_attempt = None
    while True:
        now = datetime.now(BANGKOK)
        run_at = now.replace(hour=hour, minute=0, second=0, microsecond=0)
        if now >= run_at and last_attempt != now.date() and not already_done():
            last_attempt = now.date()
            try:
                await job()
            except Exception:  # noqa: BLE001 - keep the scheduler alive
                log.exception("Daily job %s failed", name)
        now = datetime.now(BANGKOK)
        next_run = run_at if now < run_at else run_at + timedelta(days=1)
        await asyncio.sleep(max(60.0, (next_run - now).total_seconds()))


async def reconcile_loop(h: BotHandler, every: float = 60.0) -> None:
    """Ask Omise about unpaid QR charges every minute. Omise allows one webhook URL per
    account, so with several bots only one gets webhooks; this keeps the others (and any
    missed webhook) activating customers within about a minute."""
    while True:
        await asyncio.sleep(every)
        for charge in h.db.pending_charges(max_age_hours=24):
            try:
                await h.payments.confirm(charge["charge_id"])
            except Exception:  # noqa: BLE001 - try again next round
                log.warning("Reconcile failed for %s", charge["charge_id"], exc_info=True)


def create_app(handler: BotHandler | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if app.state.handler is None:
            app.state.handler = build_handler(load_settings())
        h = app.state.handler
        tasks = []
        if h.studio and h.s.marketing_daily and h.s.admin_line_user_id:
            log.info("Daily marketing clip at %02d:00 Bangkok -> admin", h.s.marketing_hour)
            tasks.append(asyncio.create_task(daily_loop(
                "marketing", h.s.marketing_hour, h.send_marketing_clip, h.studio.made_today)))
        elif h.studio and h.s.marketing_daily:
            log.info("Daily marketing clip OFF: set ADMIN_LINE_USER_ID (send 'ไอดีฉัน' to the bot)")
        if h.payments:
            tasks.append(asyncio.create_task(reconcile_loop(h)))
        if h.s.reminders_daily:
            log.info("Daily expiry reminders at %02d:00 Bangkok", h.s.reminder_hour)
            tasks.append(asyncio.create_task(daily_loop(
                "reminders", h.s.reminder_hour, lambda: growth.send_reminders(h.db, h.line, h.s))))
        yield
        for task in tasks:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    app = FastAPI(title="LINE Sales Content Bot", lifespan=lifespan)
    app.state.handler = handler
    partner_fails: dict[str, list[float]] = {}   # wrong-password attempts per IP

    def get_handler(request: Request) -> BotHandler:
        return request.app.state.handler

    def require_admin(request: Request, authorization: str = Header(default="")) -> None:
        token = request.app.state.handler.s.admin_token
        if not token or authorization != f"Bearer {token}":
            raise HTTPException(status_code=401, detail="unauthorized")

    @app.get("/media/{name}")
    async def media_file(name: str, h: BotHandler = Depends(get_handler)):
        # Names are random (date + token), so links can't be guessed; no path traversal allowed.
        if not h.studio or not re.fullmatch(r"\d{8}-[A-Za-z0-9_-]+\.(mp4|jpg)", name):
            raise HTTPException(status_code=404)
        path = h.studio.dir / name
        if not path.is_file():
            raise HTTPException(status_code=404)
        return FileResponse(path, media_type="video/mp4" if name.endswith(".mp4") else "image/jpeg")

    # ---- public website (service info and policies, needed for payment-provider review)
    @app.get("/", response_class=HTMLResponse)
    async def front(request: Request, h: BotHandler = Depends(get_handler)):
        # nutlab.in.th shows the Nutlab homepage; the bot's own domain keeps its product page.
        if home.is_home_host(h.s, request.headers.get("host", "")):
            return home.page(h.s)
        return site.landing(h.s)

    @app.get("/caption", response_class=HTMLResponse)
    async def caption_page(h: BotHandler = Depends(get_handler)):
        return site.landing(h.s, path="/caption")

    @app.get("/terms", response_class=HTMLResponse)
    async def terms(h: BotHandler = Depends(get_handler)):
        return site.terms(h.s)

    @app.get("/privacy", response_class=HTMLResponse)
    async def privacy(h: BotHandler = Depends(get_handler)):
        return site.privacy(h.s)

    @app.get("/refund", response_class=HTMLResponse)
    async def refund(h: BotHandler = Depends(get_handler)):
        return site.refund(h.s)

    @app.get("/partner", response_class=HTMLResponse)
    async def partner_page_route(h: BotHandler = Depends(get_handler)):
        return HTMLResponse(partner_page.page(h.s), headers={"Cache-Control": "no-store"})

    @app.post("/api/partner/summary")
    async def partner_summary(request: Request, authorization: str = Header(default=""),
                              h: BotHandler = Depends(get_handler)):
        ip = request.client.host if request.client else ""
        t = time.time()
        fails = [x for x in partner_fails.get(ip, []) if t - x < 3600]
        if len(fails) >= 20:
            raise HTTPException(status_code=429, detail="too many attempts")
        data = h.db.partner_summary(authorization.removeprefix("Bearer ").strip())
        if data is None:
            partner_fails[ip] = [*fails, t]
            raise HTTPException(status_code=401, detail="unauthorized")
        return JSONResponse(data, headers={"Cache-Control": "no-store"})

    @app.get("/health")
    async def health():
        return {"ok": True}

    @app.post("/callback")
    async def callback(request: Request, background: BackgroundTasks,
                       x_line_signature: str = Header(default=""),
                       h: BotHandler = Depends(get_handler)):
        body = await request.body()
        if not verify_signature(h.s.line_channel_secret, body, x_line_signature):
            raise HTTPException(status_code=400, detail="invalid signature")
        payload = json.loads(body or b"{}")
        # Answer LINE right away; Claude can take several seconds.
        for event in payload.get("events", []):
            background.add_task(_safe_handle, h, event)
        return {"ok": True}

    class ActivateRequest(BaseModel):
        user_id: str
        months: int = 1
        amount_thb: int | None = None
        note: str = ""

    @app.post("/admin/activate", dependencies=[Depends(require_admin)])
    async def activate(req: ActivateRequest, h: BotHandler = Depends(get_handler)):
        amount = req.amount_thb if req.amount_thb is not None else h.s.monthly_price_thb * req.months
        end = h.db.add_paid_months(req.user_id, req.months, amount, req.note, h.s.trial_days)
        await h.line.push(req.user_id, f"✅ ชำระเงินเรียบร้อย ใช้งานได้ถึง {end.astimezone():%d/%m/%Y} ขอบคุณค่ะ 🙏")
        await growth.reward_referrer(h.db, h.line, h.s, req.user_id)
        return {"user_id": req.user_id, "paid_until": end.isoformat()}

    @app.get("/admin/backup", dependencies=[Depends(require_admin)])
    async def backup(h: BotHandler = Depends(get_handler)):
        """The whole database as one SQLite file (used by the 'Move bot database' workflow)."""
        return Response(h.db.snapshot(), media_type="application/octet-stream",
                        headers={"Content-Disposition": 'attachment; filename="bot.db"', "Cache-Control": "no-store"})

    @app.get("/admin/stats", dependencies=[Depends(require_admin)])
    async def stats(h: BotHandler = Depends(get_handler)):
        return h.db.stats()

    @app.post("/admin/reconcile", dependencies=[Depends(require_admin)])
    async def reconcile(h: BotHandler = Depends(get_handler)):
        """Re-check unpaid charges with Omise, in case a webhook was missed."""
        if not h.payments:
            raise HTTPException(status_code=400, detail="Omise is not configured")
        results = {}
        for charge in h.db.pending_charges():
            try:
                results[charge["charge_id"]] = await h.payments.confirm(charge["charge_id"])
            except OmiseError as e:
                results[charge["charge_id"]] = f"error: {e}"
        return results

    # ---- Omise ----------------------------------------------------------
    @app.post("/webhooks/omise")
    async def omise_webhook(request: Request, h: BotHandler = Depends(get_handler)):
        if not h.payments:
            raise HTTPException(status_code=404)
        try:
            event = json.loads(await request.body() or b"{}")
        except ValueError:
            raise HTTPException(status_code=400, detail="invalid json")
        try:
            result = await h.payments.handle_webhook(event)
        except OmiseError:
            log.exception("Omise lookup failed; asking Omise to retry")
            raise HTTPException(status_code=502, detail="retry later")
        log.info("Omise webhook %s -> %s", event.get("key"), result)
        return {"result": result}

    # ---- web checkout: cart -> PromptPay QR on this site -> code to send to the LINE bot
    web_orders: dict[str, list[float]] = {}   # checkouts started per IP, to stop charge spam

    @app.get("/checkout", response_class=HTMLResponse)
    async def checkout_page(h: BotHandler = Depends(get_handler)):
        return HTMLResponse(site.checkout(h.s), headers={"Cache-Control": "no-store"})

    @app.post("/checkout")
    async def checkout_submit(request: Request, h: BotHandler = Depends(get_handler)):
        form = {k: v[0] for k, v in parse_qs((await request.body()).decode("utf-8", "replace")).items()}
        months = int(form["months"]) if form.get("months", "").isdigit() else 0
        if not h.payments or not h.s.omise_enabled:
            return HTMLResponse(site.checkout(h.s), status_code=503)
        if not 1 <= months <= site.MAX_WEB_MONTHS:
            return HTMLResponse(site.checkout(h.s, "กรุณาเลือกจำนวนรอบ"), status_code=400)
        if form.get("accept") != "1":
            return HTMLResponse(site.checkout(h.s, "กรุณายอมรับข้อกำหนดและนโยบายคืนเงินก่อนชำระเงิน"),
                                status_code=400)
        ip = (request.headers.get("x-forwarded-for", "").split(",")[0].strip()
              or (request.client.host if request.client else ""))
        t = time.time()
        recent = [x for x in web_orders.get(ip, []) if t - x < 3600]
        if len(recent) >= 10:
            return HTMLResponse(site.checkout(h.s, "สั่งซื้อหลายครั้งเกินไป กรุณาลองใหม่ภายหลัง"), status_code=429)
        web_orders[ip] = [*recent, t]
        token = await h.payments.web_checkout(months)
        if token is None:
            # The short code (e.g. "Omise 401 authentication_failure") tells the owner why without server logs.
            return HTMLResponse(site.checkout(h.s, "ระบบชำระเงินขัดข้องชั่วคราว กรุณาลองใหม่อีกสักครู่"
                                                   f" (รหัส: {h.payments.last_error or 'ไม่ทราบ'})"),
                                status_code=502)
        return RedirectResponse(f"/pay/{token}", status_code=303)

    @app.get("/pay/{token}", response_class=HTMLResponse)
    async def pay_page(token: str, h: BotHandler = Depends(get_handler)):
        charge = h.db.get_charge(token=token) if h.payments else None
        if charge is None:
            raise HTTPException(status_code=404)
        if charge["status"] == "pending":
            try:  # also works as a fallback when the webhook is slow
                await h.payments.confirm(charge["charge_id"])
            except OmiseError:
                log.warning("Could not refresh charge %s", charge["charge_id"])
            charge = h.db.get_charge(token=token)
        code = h.db.web_code_for_charge(charge["charge_id"])
        return HTMLResponse(site.pay(h.s, charge, code), headers={"Cache-Control": "no-store"})

    async def _qr_bytes(token: str, h: BotHandler) -> tuple[bytes, str]:
        charge = h.db.get_charge(token=token) if h.payments else None
        if charge is None or not charge["qr_uri"] or charge["status"] != "pending":
            raise HTTPException(status_code=404)
        try:
            return await h.payments.omise.download(charge["qr_uri"])
        except OmiseError:
            log.warning("QR download failed for %s", charge["charge_id"], exc_info=True)
            raise HTTPException(status_code=502, detail="QR unavailable")

    @app.get("/pay/{token}/qr")
    async def pay_qr(token: str, h: BotHandler = Depends(get_handler)):
        content, media_type = await _qr_bytes(token, h)
        return Response(content=content, media_type=media_type, headers={"Cache-Control": "private, max-age=300"})

    @app.get("/pay/{token}/qr.png")
    async def pay_qr_png(token: str, h: BotHandler = Depends(get_handler)):
        """The QR as a PNG for a LINE image message (LINE accepts only JPEG/PNG)."""
        content, media_type = await _qr_bytes(token, h)
        if media_type != "image/png":
            try:
                content = _to_png(content, media_type)
            except Exception:  # noqa: BLE001 - any conversion failure gets the same answer
                log.warning("Omise QR is %s; can't convert it for LINE", media_type, exc_info=True)
                raise HTTPException(status_code=415, detail="QR format not supported")
        return Response(content=content, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})

    @app.get("/admin/slips", dependencies=[Depends(require_admin)])
    async def slips(h: BotHandler = Depends(get_handler)):
        return h.db.pending_slips()

    return app


def _to_png(content: bytes, media_type: str) -> bytes:
    """Convert Omise's QR (an SVG in practice, which LINE can't show) to a PNG."""
    if media_type == "image/svg+xml" or content.lstrip().startswith((b"<svg", b"<?xml")):
        import cairosvg  # needs the system cairo library (libcairo2 in the Docker image)
        return cairosvg.svg2png(bytestring=content, output_width=1024, background_color="white")
    img = Image.open(io.BytesIO(content))
    img.load()
    out = io.BytesIO()
    img.convert("RGB").save(out, "PNG")
    return out.getvalue()


async def _safe_handle(h: BotHandler, event: dict) -> None:
    try:
        await h.handle_event(event)
    except Exception:  # noqa: BLE001 - never let one event crash the worker
        log.exception("Failed to handle event")


app = create_app()
