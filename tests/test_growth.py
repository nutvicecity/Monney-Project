import asyncio
import json
from datetime import timedelta

import httpx2
import pytest
from fastapi.testclient import TestClient

from app import db as dbmod
from app import growth
from app.db import Database
from app.handlers import BotHandler
from app.line_api import LineClient
from app.main import create_app
from tests.test_bot import FakeGenerator, post_events, settings, text_event


@pytest.fixture
def env():
    sent = []

    def transport(request: httpx2.Request):
        if request.url.path.endswith(("/reply", "/push")):
            sent.append(json.loads(request.content))
        return httpx2.Response(200, json={})

    line = LineClient("tok", http=httpx2.AsyncClient(transport=httpx2.MockTransport(transport)))
    s = settings(admin_line_user_id="UADMIN")
    handler = BotHandler(s, Database(":memory:"), line, FakeGenerator())
    return TestClient(create_app(handler)), handler, sent


def msgs(sent):
    return [m for b in sent for m in b["messages"]]


def texts(sent):
    return [m["text"] for m in msgs(sent) if m["type"] == "text"]


def trial_end(h, user):
    return dbmod._parse(h.db.get_or_create_user(user, 7)["trial_ends_at"])


def test_welcome_asks_source_and_records_answer(env):
    client, h, sent = env
    post_events(client, {"type": "follow", "replyToken": "r", "source": {"userId": "U1"}})
    quick = msgs(sent)[0]["quickReply"]["items"]
    assert [i["action"]["label"] for i in quick][:2] == ["TikTok", "Facebook"]
    post_events(client, text_event("มาจาก TikTok"), text_event("มาจาก Facebook"))
    assert h.db.get_or_create_user("U1", 7)["source"] == "tiktok"  # first answer wins
    assert h.gen.calls == []


def test_referral_flow_rewards_both_sides_once(env):
    client, h, sent = env
    post_events(client, text_event("ชวนเพื่อน", user="UREF"))
    code = h.db.get_or_create_user("UREF", 7)["referral_code"]
    assert len(code) == 6 and f"โค้ด {code}" in texts(sent)[-1]  # share text is its own message

    before = trial_end(h, "UNEW")
    post_events(client, text_event(f"สวัสดีค่ะ โค้ด {code.lower()}", user="UNEW"))
    assert "ใช้โค้ดสำเร็จ" in texts(sent)[-1]
    assert trial_end(h, "UNEW") - before >= timedelta(days=6, hours=23)
    assert h.db.get_or_create_user("UNEW", 7)["source"] == "friend"

    post_events(client, text_event(f"โค้ด {code}", user="UNEW"), text_event(f"code {code}", user="UREF"),
                text_event("โค้ด ZZZZZZ", user="UX"))
    assert "ใช้โค้ดไปแล้ว" in texts(sent)[-3] and "ของตัวเอง" in texts(sent)[-2] and "ไม่พบโค้ด" in texts(sent)[-1]

    ref_before = trial_end(h, "UREF")
    r = client.post("/admin/activate", json={"user_id": "UNEW"}, headers={"authorization": "Bearer admin"})
    assert r.status_code == 200
    assert trial_end(h, "UREF") - ref_before >= timedelta(days=6, hours=23)
    assert any("เพื่อนที่คุณชวนสมัครสมาชิกแล้ว" in t for t in texts(sent))
    # A renewal doesn't pay the referrer again.
    client.post("/admin/activate", json={"user_id": "UNEW"}, headers={"authorization": "Bearer admin"})
    assert sum("เพื่อนที่คุณชวน" in t for t in texts(sent)) == 1


def test_code_only_for_new_customers(env):
    client, h, sent = env
    code = h.db.referral_code("UREF", 7)
    h.db.add_paid_months("UOLD", 1, 299, trial_days=7)
    post_events(client, text_event(f"โค้ด {code}", user="UOLD"))
    assert "ลูกค้าใหม่" in texts(sent)[-1]


def test_partner_admin_and_commission(env):
    client, h, sent = env
    post_events(client, text_event("พาร์ทเนอร์ เพิ่ม kruploy 30 Kru Ploy", user="UADMIN"))
    assert "เพิ่มพาร์ทเนอร์ KRUPLOY (Kru Ploy)" in texts(sent)[-1]
    post_events(client, text_event("พาร์ทเนอร์ เพิ่ม KRUPLOY 30 x", user="UADMIN"))
    assert "มีอยู่แล้ว" in texts(sent)[-1]
    post_events(client, text_event("โค้ด KRUPLOY", user="U1"), text_event("โค้ด KRUPLOY", user="U2"))
    h.db.add_paid_months("U1", 1, 299, trial_days=7)
    [row] = h.db.partner_report()
    assert (row["signups"], row["paying"], row["revenue"], row["commission"]) == (2, 1, 299, 89)
    post_events(client, text_event("พาร์ทเนอร์", user="UADMIN"), text_event("รายงาน", user="UADMIN"))
    assert "ค่าคอม 89 บ." in texts(sent)[-2]
    assert "พาร์ทเนอร์: 2 / 1" in texts(sent)[-1]
    # Non-admins can't run admin commands (it's treated as a product request instead).
    post_events(client, text_event("พาร์ทเนอร์", user="U1"))
    assert h.gen.calls[-1] == {"text": "พาร์ทเนอร์"}


def set_times(h, user, trial_end=None, paid_until=None):
    h.db.get_or_create_user(user, 7)
    with h.db._lock:
        if trial_end is not None:
            h.db._conn.execute("UPDATE users SET trial_ends_at=? WHERE line_user_id=?", (trial_end.isoformat(), user))
        if paid_until is not None:
            h.db._conn.execute("UPDATE users SET paid_until=? WHERE line_user_id=?", (paid_until.isoformat(), user))
        h.db._conn.commit()


def test_reminders_once_per_stage(env):
    client, h, sent = env
    now = dbmod.now()
    set_times(h, "USOON", trial_end=now + timedelta(days=1))
    set_times(h, "UENDED", trial_end=now - timedelta(hours=3))
    set_times(h, "ULATER", trial_end=now + timedelta(days=5))
    set_times(h, "URENEW", paid_until=now + timedelta(days=2))
    set_times(h, "UPAIDLATER", paid_until=now + timedelta(days=20))
    n = asyncio.run(growth.send_reminders(h.db, h.line, h.s))
    assert n == 3
    to = [b["to"] for b in sent]
    assert sorted(to) == ["UENDED", "URENEW", "USOON"]
    assert all(b["messages"][-1]["quickReply"] for b in sent)
    assert asyncio.run(growth.send_reminders(h.db, h.line, h.s)) == 0  # no repeats
    # Trial ends -> second-stage reminder for the user warned earlier.
    set_times(h, "USOON", trial_end=now - timedelta(hours=1))
    assert asyncio.run(growth.send_reminders(h.db, h.line, h.s)) == 1


def test_admin_remind_command(env):
    client, h, sent = env
    set_times(h, "USOON", trial_end=dbmod.now() + timedelta(days=1))
    post_events(client, text_event("เตือน", user="UADMIN"))
    assert "ส่งข้อความเตือนแล้ว 1 คน" in texts(sent)[-1]
