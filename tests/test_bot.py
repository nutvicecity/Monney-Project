import base64
import hashlib
import hmac
import json
from datetime import timedelta

import httpx2
import pytest
from fastapi.testclient import TestClient

from app import db as dbmod
from app.ai import GenerationResult
from app.config import Settings
from app.db import Database
from app.handlers import DAILY_LIMIT, BotHandler
from app.line_api import LineClient, verify_signature
from app.main import create_app

SECRET = "test-secret"


def settings(**kw):
    base = dict(line_channel_secret=SECRET, line_channel_access_token="tok", claude_model="claude-opus-5-5",
                claude_effort="low", db_path=":memory:", trial_days=7, monthly_price_thb=299,
                promptpay_id="0812345678", admin_token="admin")
    base.update(kw)
    return Settings(**base)


class FakeGenerator:
    def __init__(self):
        self.calls = []

    async def generate(self, **kw):
        self.calls.append(kw)
        return GenerationResult("📌 ชื่อสินค้า ...", ok=True, input_tokens=100, output_tokens=200)


@pytest.fixture
def env():
    sent = []

    def transport(request: httpx2.Request):
        if request.url.host == "api-data.line.me":
            return httpx2.Response(200, content=b"\xff\xd8img", headers={"content-type": "image/jpeg"})
        sent.append((request.url.path, json.loads(request.content or b"{}")))
        return httpx2.Response(200, json={})

    line = LineClient("tok", http=httpx2.AsyncClient(transport=httpx2.MockTransport(transport)))
    gen = FakeGenerator()
    handler = BotHandler(settings(), Database(":memory:"), line, gen)
    client = TestClient(create_app(handler))
    return client, handler, gen, sent


def sign(body: bytes) -> str:
    return base64.b64encode(hmac.new(SECRET.encode(), body, hashlib.sha256).digest()).decode()


def post_events(client, *events):
    body = json.dumps({"events": list(events)}).encode()
    return client.post("/callback", content=body, headers={"x-line-signature": sign(body)})


def text_event(text, user="U1"):
    return {"type": "message", "replyToken": "r", "source": {"userId": user},
            "message": {"type": "text", "id": "m1", "text": text}}


def image_event(user="U1"):
    return {"type": "message", "replyToken": "r", "source": {"userId": user},
            "message": {"type": "image", "id": "img1"}}


def replies(sent):
    return [b["messages"][0]["text"] for p, b in sent if p.endswith(("/reply", "/push"))]


def test_signature():
    assert verify_signature(SECRET, b"abc", sign(b"abc"))
    assert not verify_signature(SECRET, b"abc", sign(b"abd"))
    assert not verify_signature("", b"abc", sign(b"abc"))


def test_bad_signature_rejected(env):
    client, *_ = env
    r = client.post("/callback", content=b'{"events":[]}', headers={"x-line-signature": "nope"})
    assert r.status_code == 400


def test_follow_starts_trial(env):
    client, handler, _, sent = env
    post_events(client, {"type": "follow", "replyToken": "r", "source": {"userId": "U1"}})
    assert "ทดลองใช้ฟรี 7 วัน" in replies(sent)[0]
    assert handler.db.access_status("U1", 7)[0] == "trial"


def test_text_generates_content(env):
    client, handler, gen, sent = env
    post_events(client, text_event("ครีมกันแดด SPF50 ราคา 199"))
    assert gen.calls == [{"text": "ครีมกันแดด SPF50 ราคา 199"}]
    assert replies(sent) == ["📌 ชื่อสินค้า ..."]
    assert handler.db.stats()["generations_this_month"] == 1


def test_image_generates_content(env):
    client, _, gen, _ = env
    post_events(client, image_event())
    assert gen.calls[0]["image"] == b"\xff\xd8img"


def test_commands_do_not_call_claude(env):
    client, _, gen, sent = env
    post_events(client, text_event("สมัคร"), text_event("สถานะ"), text_event("ช่วยเหลือ"))
    assert gen.calls == []
    out = replies(sent)
    assert "299 บาท" in out[0] and "0812345678" in out[0]
    assert "ทดลองใช้" in out[1]
    assert "คำสั่ง" in out[2]


def expire(handler, user="U1"):
    handler.db.get_or_create_user(user, 7)
    past = (dbmod.now() - timedelta(days=1)).isoformat()
    handler.db._conn.execute("UPDATE users SET trial_ends_at = ? WHERE line_user_id = ?", (past, user))


def test_expired_user_gets_payment_info_and_slip_is_recorded(env):
    client, handler, gen, sent = env
    expire(handler)
    post_events(client, text_event("ขายเสื้อยืด"), image_event())
    assert gen.calls == []
    out = replies(sent)
    assert "สิทธิ์การใช้งานหมดแล้ว" in out[0]
    assert "ได้รับสลิป" in out[1]
    assert handler.db.stats()["pending_slips"] == 1


def test_admin_activate_restores_access(env):
    client, handler, gen, sent = env
    expire(handler)
    handler.db.add_slip("U1", "img1")
    assert client.post("/admin/activate", json={"user_id": "U1"}).status_code == 401
    r = client.post("/admin/activate", json={"user_id": "U1", "months": 1},
                    headers={"authorization": "Bearer admin"})
    assert r.status_code == 200
    assert handler.db.access_status("U1", 7)[0] == "paid"
    stats = client.get("/admin/stats", headers={"authorization": "Bearer admin"}).json()
    assert stats["paid_active"] == 1 and stats["revenue_this_month_thb"] == 299 and stats["pending_slips"] == 0
    assert "ชำระเงินเรียบร้อย" in replies(sent)[-1]
    post_events(client, text_event("ขายเสื้อยืด"))
    assert len(gen.calls) == 1


def test_daily_limit(env):
    client, handler, gen, sent = env
    for _ in range(DAILY_LIMIT["trial"]):
        handler.db.log_generation("U1", "text", 0, 0, True)
    post_events(client, text_event("ขายกระเป๋า"))
    assert gen.calls == []
    assert "ใช้ครบ" in replies(sent)[0]


def test_text_only_model_asks_for_description(env):
    client, handler, gen, sent = env
    gen.supports_images = False
    post_events(client, image_event(), text_event("ช่วยเหลือ"))
    assert gen.calls == []
    out = replies(sent)
    assert "อ่านรูปไม่ได้" in out[0]
    assert "ส่งรูปสินค้า" not in out[1] and "พิมพ์คำอธิบายสินค้า" in out[1]


def test_send_messages_falls_back_to_text_when_image_rejected():
    import asyncio
    calls = []

    def transport(request):
        body = json.loads(request.content)
        calls.append((request.url.path, [m["type"] for m in body["messages"]]))
        if any(m["type"] == "image" for m in body["messages"]):
            return httpx2.Response(400, json={"message": "Must be a valid HTTPS URL"})
        return httpx2.Response(200, json={})

    line = LineClient("t", http=httpx2.AsyncClient(transport=httpx2.MockTransport(transport)))
    msgs = [{"type": "text", "text": "pay"}, {"type": "image", "originalContentUrl": "x", "previewImageUrl": "x"}]
    asyncio.run(line.send_messages("U1", "r", msgs))
    assert calls == [("/v2/bot/message/reply", ["text", "image"]), ("/v2/bot/message/reply", ["text"])]
    calls.clear()
    asyncio.run(line.send_messages("U1", None, msgs))
    assert calls == [("/v2/bot/message/push", ["text", "image"]), ("/v2/bot/message/push", ["text"])]


def test_admin_backup_returns_a_real_database_copy(env, tmp_path):
    import sqlite3
    client, handler, gen, sent = env
    handler.db.get_or_create_user("UCOPY", 7)
    assert client.get("/admin/backup").status_code == 401
    r = client.get("/admin/backup", headers={"authorization": "Bearer admin"})
    assert r.status_code == 200 and r.content[:15] == b"SQLite format 3"
    f = tmp_path / "copy.db"
    f.write_bytes(r.content)
    assert sqlite3.connect(f).execute("SELECT COUNT(*) FROM users WHERE line_user_id = 'UCOPY'").fetchone()[0] == 1
