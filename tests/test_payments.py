import json
from urllib.parse import parse_qs

import httpx2
import pytest
from fastapi.testclient import TestClient

from app.db import Database
from app.handlers import BotHandler
from app.line_api import LineClient
from app.main import create_app
from app.omise import OmiseClient
from app.payments import PaymentService
from tests.test_bot import FakeGenerator, expire, post_events, replies, settings, text_event

QR = "https://api.omise.co/charges/chrg_test_1/documents/docu_1/downloads/qr"


class FakeOmise:
    """In-memory stand-in for api.omise.co."""

    def __init__(self):
        self.charges = {}
        self.created = []
        self.down = False

    def __call__(self, request: httpx2.Request):
        if self.down:
            return httpx2.Response(503, json={"object": "error", "code": "service_unavailable", "message": "x"})
        assert request.headers["authorization"].startswith("Basic ")
        if request.method == "POST" and request.url.path == "/charges":
            form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            self.created.append(form)
            cid = f"chrg_test_{len(self.created)}"
            self.charges[cid] = {
                "object": "charge", "id": cid, "amount": int(form["amount"]), "currency": "THB",
                "status": "pending", "paid": False,
                "metadata": {k[9:-1]: v for k, v in form.items() if k.startswith("metadata[")},
                "source": {"type": "promptpay", "scannable_code": {"image": {"download_uri": QR}}},
            }
            return httpx2.Response(200, json=self.charges[cid])
        if request.method == "GET" and request.url.path.startswith("/charges/") and request.url.path.count("/") == 2:
            return httpx2.Response(200, json=self.charges[request.url.path.split("/")[2]])
        if str(request.url) == QR:
            return httpx2.Response(200, content=b"\x89PNGDATA", headers={"content-type": "image/png"})
        return httpx2.Response(404, json={"object": "error", "code": "not_found", "message": "nope"})

    def pay(self, cid):
        self.charges[cid].update(status="successful", paid=True)


@pytest.fixture
def env():
    sent = []

    def line_transport(request):
        sent.append((request.url.path, json.loads(request.content or b"{}")))
        return httpx2.Response(200, json={})

    fake = FakeOmise()
    s = settings(omise_secret_key="skey_test_x", public_base_url="https://bot.example.com")
    db = Database(":memory:")
    line = LineClient("tok", http=httpx2.AsyncClient(transport=httpx2.MockTransport(line_transport)))
    omise = OmiseClient(s.omise_secret_key, http=httpx2.AsyncClient(transport=httpx2.MockTransport(fake)))
    handler = BotHandler(s, db, line, FakeGenerator(), PaymentService(s, db, line, omise))
    return TestClient(create_app(handler)), handler, fake, sent


def checkout(client, sent):
    post_events(client, text_event("สมัคร"))
    msg = replies(sent)[-1]
    link = next(line for line in msg.splitlines() if line.startswith("https://bot.example.com/pay/"))
    assert link.endswith("?openExternalBrowser=1")
    return link.removeprefix("https://bot.example.com").removesuffix("?openExternalBrowser=1")


def webhook(client, cid):
    event = {"object": "event", "key": "charge.complete", "data": {"object": "charge", "id": cid}}
    return client.post("/webhooks/omise", json=event)


def test_checkout_creates_promptpay_charge(env):
    client, handler, fake, sent = env
    path = checkout(client, sent)
    form = fake.created[0]
    assert form["amount"] == "29900" and form["currency"] == "thb" and form["source[type]"] == "promptpay"
    assert form["metadata[line_user_id]"] == "U1"
    # Asking again reuses the unpaid QR.
    assert checkout(client, sent) == path and len(fake.created) == 1


def test_pay_page_and_qr(env):
    client, _, _, sent = env
    path = checkout(client, sent)
    page = client.get(path)
    assert page.status_code == 200 and "299 บาท" in page.text
    qr = client.get(path + "/qr")
    assert qr.content == b"\x89PNGDATA" and qr.headers["content-type"] == "image/png"
    assert client.get("/pay/not-a-token").status_code == 404


def test_webhook_activates_once(env):
    client, handler, fake, sent = env
    expire(handler)
    checkout(client, sent)
    assert webhook(client, "chrg_test_1").json() == {"result": "pending"}  # not paid yet
    fake.pay("chrg_test_1")
    assert webhook(client, "chrg_test_1").json() == {"result": "activated"}
    assert webhook(client, "chrg_test_1").json() == {"result": "already_processed"}
    assert handler.db.access_status("U1", 7)[0] == "paid"
    stats = handler.db.stats()
    assert stats["paid_active"] == 1 and stats["revenue_this_month_thb"] == 299
    assert sum("ได้รับชำระเงินแล้ว" in t for t in replies(sent)) == 1


def test_forged_webhook_payload_is_not_trusted(env):
    client, handler, fake, sent = env
    expire(handler)
    checkout(client, sent)
    # The body claims success, but Omise still says pending.
    forged = {"key": "charge.complete", "data": {"object": "charge", "id": "chrg_test_1",
                                                 "status": "successful", "paid": True}}
    assert client.post("/webhooks/omise", json=forged).json() == {"result": "pending"}
    assert webhook(client, "chrg_unknown").json() == {"result": "unknown_charge"}
    assert handler.db.access_status("U1", 7)[0] == "expired"


def test_amount_mismatch_does_not_activate(env):
    client, handler, fake, sent = env
    expire(handler)
    checkout(client, sent)
    fake.pay("chrg_test_1")
    fake.charges["chrg_test_1"]["amount"] = 100
    assert webhook(client, "chrg_test_1").json() == {"result": "mismatch"}
    assert handler.db.access_status("U1", 7)[0] == "expired"


def test_omise_outage_asks_for_retry(env):
    client, _, fake, sent = env
    checkout(client, sent)
    fake.down = True
    assert webhook(client, "chrg_test_1").status_code == 502


def test_pay_page_confirms_without_webhook_and_reconcile(env):
    client, handler, fake, sent = env
    path = checkout(client, sent)
    fake.pay("chrg_test_1")
    assert "ชำระเงินเรียบร้อย" in client.get(path).text
    assert handler.db.access_status("U1", 7)[0] == "paid"
    assert client.post("/admin/reconcile", headers={"authorization": "Bearer admin"}).json() == {}


def test_reconcile_picks_up_missed_webhook(env):
    client, handler, fake, sent = env
    checkout(client, sent)
    fake.pay("chrg_test_1")
    r = client.post("/admin/reconcile", headers={"authorization": "Bearer admin"})
    assert r.json() == {"chrg_test_1": "activated"}


def test_expired_charge_page(env):
    client, handler, fake, sent = env
    path = checkout(client, sent)
    fake.charges["chrg_test_1"]["status"] = "expired"
    assert "หมดอายุ" in client.get(path).text
    # A new checkout creates a fresh charge.
    checkout(client, sent)
    assert len(fake.created) == 2


def test_reconcile_loop_activates_without_webhook(env):
    import asyncio
    from app.main import reconcile_loop
    client, handler, fake, sent = env
    checkout(client, sent)
    fake.pay("chrg_test_1")

    async def run_once():
        task = asyncio.create_task(reconcile_loop(handler, every=0.01))
        for _ in range(100):
            await asyncio.sleep(0.01)
            if handler.db.access_status("U1", 7)[0] == "paid":
                break
        task.cancel()

    asyncio.run(run_once())
    assert handler.db.access_status("U1", 7)[0] == "paid"



def test_checkout_sends_qr_image_in_chat(env):
    client, _, _, sent = env
    path = checkout(client, sent)
    image = sent[-1][1]["messages"][1]
    assert image["type"] == "image"
    assert image["originalContentUrl"] == f"https://bot.example.com{path}/qr.png" == image["previewImageUrl"]
    r = client.get(path + "/qr.png")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"


def test_qr_png_converts_other_formats(env, monkeypatch):
    import io
    from PIL import Image
    client, handler, fake, sent = env
    path = checkout(client, sent)
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(buf, "JPEG")

    async def fake_download(uri):
        return buf.getvalue(), "image/jpeg"

    monkeypatch.setattr(handler.payments.omise, "download", fake_download)
    r = client.get(path + "/qr.png")
    assert r.status_code == 200 and r.content[:8] == b"\x89PNG\r\n\x1a\n"

    svg = (b'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="120">'
           b'<rect x="10" y="30" width="30" height="30" fill="#000"/></svg>')

    async def svg_download(uri):
        return svg, "image/svg+xml"

    monkeypatch.setattr(handler.payments.omise, "download", svg_download)
    r = client.get(path + "/qr.png")
    assert r.status_code == 200 and r.content[:8] == b"\x89PNG\r\n\x1a\n"
    img = Image.open(io.BytesIO(r.content)).convert("RGB")
    assert img.width == 1024 and img.getpixel((5, 5)) == (255, 255, 255)  # white, not transparent

    async def broken_download(uri):
        return b"not an image", "application/octet-stream"

    monkeypatch.setattr(handler.payments.omise, "download", broken_download)
    assert client.get(path + "/qr.png").status_code == 415


def web_order(client, months="1"):
    r = client.post("/checkout", data={"months": months, "accept": "1"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/pay/")
    return r.headers["location"]


def test_web_checkout_pays_on_site_then_code_activates_in_line(env):
    client, handler, fake, sent = env
    assert client.post("/checkout", data={"months": "1"}).status_code == 400   # terms not accepted
    assert client.post("/checkout", data={"months": "9", "accept": "1"}).status_code == 400
    link = web_order(client, "2")
    form = fake.created[-1]
    assert form["amount"] == "59800" and form["metadata[source]"] == "web"
    assert "metadata[line_user_id]" not in form
    page = client.get(link).text
    assert f"{link}/qr" in page and "598 บาท" in page
    cid = f"chrg_test_{len(fake.created)}"
    fake.pay(cid)
    assert webhook(client, cid).status_code == 200
    page = client.get(link).text
    code = handler.db.web_code_for_charge(cid)
    assert code and code.startswith("PAY") and code in page
    post_events(client, text_event(f"โค้ด {code.lower()}"))
    assert "เปิดสิทธิ์" in replies(sent)[-1]
    assert handler.db.access_status("U1", 7)[0] == "paid"
    post_events(client, text_event(code))
    assert "บัญชีนี้ไปแล้ว" in replies(sent)[-1]
    post_events(client, text_event(code, user="U2"))
    assert "บัญชี LINE อื่น" in replies(sent)[-1]
    post_events(client, text_event("PAYZZZZZZZ"))
    assert "ไม่พบ" in replies(sent)[-1]


def test_web_checkout_is_throttled_per_ip(env):
    client, *_ = env
    for _ in range(10):
        web_order(client)
    assert client.post("/checkout", data={"months": "1", "accept": "1"}).status_code == 429


def test_web_checkout_error_shows_omise_code(env):
    client, handler, fake, sent = env
    fake.down = True
    r = client.post("/checkout", data={"months": "1", "accept": "1"})
    assert r.status_code == 502
    assert "Omise 503 service_unavailable" in r.text and "skey_" not in r.text
