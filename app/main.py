"""FastAPI entry point: LINE webhook + admin endpoints.

Run locally:  uvicorn app.main:app --reload --port 8000
"""

import json
import logging
from contextlib import asynccontextmanager

import anthropic
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

from .ai import ContentGenerator
from .config import Settings, load_settings
from .db import Database
from .handlers import BotHandler
from .line_api import LineClient, verify_signature

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("bot")


def build_handler(settings: Settings) -> BotHandler:
    return BotHandler(
        settings=settings,
        db=Database(settings.db_path),
        line=LineClient(settings.line_channel_access_token),
        generator=ContentGenerator(anthropic.AsyncAnthropic(), settings.claude_model, settings.claude_effort),
    )


def create_app(handler: BotHandler | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if app.state.handler is None:
            app.state.handler = build_handler(load_settings())
        yield

    app = FastAPI(title="LINE Sales Content Bot", lifespan=lifespan)
    app.state.handler = handler

    def get_handler(request: Request) -> BotHandler:
        return request.app.state.handler

    def require_admin(request: Request, authorization: str = Header(default="")) -> None:
        token = request.app.state.handler.s.admin_token
        if not token or authorization != f"Bearer {token}":
            raise HTTPException(status_code=401, detail="unauthorized")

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
        return {"user_id": req.user_id, "paid_until": end.isoformat()}

    @app.get("/admin/stats", dependencies=[Depends(require_admin)])
    async def stats(h: BotHandler = Depends(get_handler)):
        return h.db.stats()

    @app.get("/admin/slips", dependencies=[Depends(require_admin)])
    async def slips(h: BotHandler = Depends(get_handler)):
        return h.db.pending_slips()

    return app


async def _safe_handle(h: BotHandler, event: dict) -> None:
    try:
        await h.handle_event(event)
    except Exception:  # noqa: BLE001 - never let one event crash the worker
        log.exception("Failed to handle event")


app = create_app()
