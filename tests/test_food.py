import asyncio
import base64
import hashlib
import hmac
import json
from urllib.parse import parse_qs

import httpx2
import pytest
from fastapi.testclient import TestClient

from app.food.db import FoodDB
from app.food.main import create_app, handle_line_event
from app.food.seed import seed_demo_menu
from app.food.service import FoodService
from app.line_api import LineClient
from app.omise import OmiseClient
from tests.test_bot import settings

QR = "https://api.omise.co/charges/chrg_test_1/documents/docu_1/downloads/qr"
SECRET = "test-secret"


class FakeOmise:
    def __init__(self):
        self.charges, self.created, self.down = {}, [], False

    def __call__(self, request: httpx2.Request):
        if self.down:
            return httpx2.Response(503, json={"object": "error", "code": "x", "message": "x"})
        if request.method == "POST" and request.url.path == "/charges":
            form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            self.created.append(form)
            cid = f"chrg_test_{len(self.created)}"
            self.charges[cid] = {
                "object": "charge", "id": cid, "amount": int(form["amount"]), "currency": "THB",
                "status": "pending", "paid": False,
                "metadata": {k[9:-1]: v for k, v in form.items() if k.startswith("metadata[")},
                "source": {"scannable_code": {"image": {"download_uri": QR}}}}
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
    s = settings(omise_secret_key="skey_test_x", public_base_url="https://shop.example.com", food_dev=True,
                 admin_line_user_id="UADMIN", shop_name="ร้านทดสอบ", liff_id="1234-abcd")
    db = FoodDB(":memory:")
    seed_demo_menu(db)
    line = LineClient("tok", http=httpx2.AsyncClient(transport=httpx2.MockTransport(line_transport)))
    omise = OmiseClient(s.omise_secret_key, http=httpx2.AsyncClient(transport=httpx2.MockTransport(fake)))
    svc = FoodService(s, db, line, omise)
    return TestClient(create_app(svc)), svc, fake, sent


U1 = {"X-Dev-User": "U1"}
ADMIN = {"Authorization": "Bearer admin"}


def order_body(**kw):
    body = {"items": [{"id": "rice", "qty": 1, "spice": 1, "extras": ["egg"]},
                      {"id": "pasta", "qty": 2, "spice": 2}],
            "mode": "pickup", "pay": "cod"}
    body.update(kw)
    return body


def texts(sent, to=None):
    return [b["messages"][0]["text"] for p, b in sent if p.endswith("/push") and (to is None or b["to"] == to)]


def test_menu_is_public(env):
    client, *_ = env
    m = client.get("/api/food/menu").json()
    assert [i["id"] for i in m["items"]] == ["rice", "pasta", "salad", "stew"]
    assert m["shop"]["delivery_fee"] == 30 and m["shop"]["promptpay"] is True


def test_needs_login(env):
    client, *_ = env
    assert client.get("/api/food/me").status_code == 401
    assert client.post("/api/food/orders", json=order_body()).status_code == 401


def test_server_computes_prices_ignoring_client(env):
    client, svc, fake, sent = env
    body = order_body(mode="delivery", address="99/1 ถนนสุขุมวิท", phone="0812345678")
    body["items"][0]["unit"] = 1      # client-supplied prices are ignored
    body["total"] = 1
    r = client.post("/api/food/orders", json=body, headers=U1)
    assert r.status_code == 200, r.text
    o = r.json()
    # rice 159 + egg 15 = 174, pasta 189*2 = 378, delivery 30
    assert o["food_total"] == 552 and o["fee"] == 30 and o["total"] == 582
    assert o["status"] == "new" and o["pay_status"] == "cod"
    assert "U1" not in json.dumps(o)  # internal ids stay on the server
    assert any("ออเดอร์ใหม่ #" + o["id"] in t for t in texts(sent, "UADMIN"))
    assert any("ร้านได้รับออเดอร์" in t for t in texts(sent, "U1"))


@pytest.mark.parametrize("patch,msg", [
    ({"items": []}, "ว่างเปล่า"),
    ({"items": [{"id": "nope", "qty": 1}]}, "ไม่มีในร้าน"),
    ({"items": [{"id": "rice", "qty": 0}]}, "จำนวน"),
    ({"items": [{"id": "rice", "qty": 99}]}, "จำนวน"),
    ({"items": [{"id": "rice", "qty": 1, "spice": 9}]}, "ความเผ็ด"),
    ({"items": [{"id": "rice", "qty": 1, "extras": ["nope"]}]}, "ท็อปปิ้ง"),
    ({"mode": "teleport"}, "วิธีรับอาหาร"),
    ({"pay": "bitcoin"}, "วิธีชำระ"),
    ({"mode": "delivery"}, "ที่อยู่"),
    ({"mode": "delivery", "address": "99/1 สุขุมวิท"}, "เบอร์โทร"),
    ({"mode": "dine"}, "เลขโต๊ะ"),
])
def test_validation(env, patch, msg):
    client, *_ = env
    r = client.post("/api/food/orders", json=order_body(**patch), headers=U1)
    assert r.status_code == 400 and msg in r.json()["error"]


def test_sold_out_item_is_refused(env):
    client, *_ = env
    assert client.put("/admin/food/menu/pasta", json={"available": 0}, headers=ADMIN).status_code == 200
    r = client.post("/api/food/orders", json=order_body(), headers=U1)
    assert r.status_code == 409 and "หมด" in r.json()["error"]
    assert "pasta" not in [i["id"] for i in client.get("/api/food/menu").json()["items"] if i["available"]]


def test_promptpay_flow(env):
    client, svc, fake, sent = env
    o = client.post("/api/food/orders", json=order_body(pay="pp"), headers=U1).json()
    assert o["status"] == "awaiting_payment" and o["has_qr"] and o["token"]
    form = fake.created[0]
    assert form["amount"] == str(o["total"] * 100) and form["metadata[order_id]"] == o["id"]
    assert not texts(sent, "UADMIN")  # the shop hears about it only once it is paid

    qr = client.get(f"/api/food/pay/{o['token']}/qr.png")
    assert qr.content == b"\x89PNGDATA"
    assert client.get("/api/food/pay/bad/qr.png").status_code == 404

    assert client.get(f"/api/food/orders/{o['id']}", headers=U1).json()["status"] == "awaiting_payment"
    fake.pay("chrg_test_1")
    got = client.get(f"/api/food/orders/{o['id']}", headers=U1).json()  # polling confirms it, no webhook needed
    assert got["status"] == "new" and got["pay_status"] == "paid" and got["token"] is None
    assert len([t for t in texts(sent, "UADMIN") if o["id"] in t]) == 1
    assert client.get(f"/api/food/pay/{o['token']}/qr.png").status_code == 404  # paid: QR is gone


def test_webhook_confirms_once_and_checks_amount(env):
    client, svc, fake, sent = env
    o = client.post("/api/food/orders", json=order_body(pay="pp"), headers=U1).json()
    event = {"key": "charge.complete", "data": {"object": "charge", "id": "chrg_test_1"}}
    assert client.post("/webhooks/omise", json=event).json() == {"result": "pending"}
    fake.pay("chrg_test_1")
    assert client.post("/webhooks/omise", json=event).json() == {"result": "paid"}
    assert client.post("/webhooks/omise", json=event).json() == {"result": "already_processed"}
    assert client.post("/webhooks/omise", json={"data": {"object": "charge", "id": "chrg_other"}}).json() == \
        {"result": "unknown_charge"}
    assert len([t for t in texts(sent, "UADMIN") if o["id"] in t]) == 1

    o2 = client.post("/api/food/orders", json=order_body(pay="pp"), headers=U1).json()
    fake.charges["chrg_test_2"]["amount"] = 100  # paid, but the wrong amount
    fake.pay("chrg_test_2")
    event["data"]["id"] = "chrg_test_2"
    assert client.post("/webhooks/omise", json=event).json() == {"result": "mismatch"}
    assert svc.db.order(o2["id"])["status"] == "cancelled"


def test_omise_down_cancels_order_and_returns_points(env):
    client, svc, fake, _ = env
    svc.db.customer("U1", "x")
    svc.db.add_points("U1", 150)
    fake.down = True
    r = client.post("/api/food/orders", json=order_body(pay="pp", use_points=True), headers=U1)
    assert r.status_code == 502
    assert svc.db.customer("U1")["points"] == 150
    assert svc.db.recent_orders()[0]["status"] == "cancelled"


def test_points_redeem_and_earn(env):
    client, svc, fake, sent = env
    svc.db.customer("U1", "x")
    svc.db.add_points("U1", 120)
    o = client.post("/api/food/orders", json=order_body(use_points=True), headers=U1).json()
    assert o["discount"] == 20 and o["total"] == 159 + 15 + 378 - 20
    assert svc.db.customer("U1")["points"] == 20
    # 99 points is not enough to redeem
    o2 = client.post("/api/food/orders", json=order_body(use_points=True), headers=U1).json()
    assert o2["discount"] == 0
    for st in ("cooking", "delivering", "done"):
        assert client.post(f"/admin/food/orders/{o['id']}/status", json={"status": st}, headers=ADMIN).status_code == 200
    assert svc.db.customer("U1")["points"] == 20 + o["total"] // 10
    assert any("แต้มสะสม" in t for t in texts(sent, "U1"))
    # a finished order cannot be moved back or credited twice
    r = client.post(f"/admin/food/orders/{o['id']}/status", json={"status": "cooking"}, headers=ADMIN)
    assert r.status_code == 409
    assert svc.db.customer("U1")["points"] == 20 + o["total"] // 10


def test_cancel_returns_points(env):
    client, svc, *_ = env
    svc.db.customer("U1", "x")
    svc.db.add_points("U1", 100)
    o = client.post("/api/food/orders", json=order_body(use_points=True), headers=U1).json()
    assert svc.db.customer("U1")["points"] == 0
    assert client.post(f"/api/food/orders/{o['id']}/cancel", headers=U1).json()["status"] == "cancelled"
    assert svc.db.customer("U1")["points"] == 100
    assert client.post(f"/api/food/orders/{o['id']}/cancel", headers=U1).status_code == 409


def test_cannot_see_or_cancel_other_peoples_orders(env):
    client, *_ = env
    o = client.post("/api/food/orders", json=order_body(), headers=U1).json()
    other = {"X-Dev-User": "U2"}
    assert client.get(f"/api/food/orders/{o['id']}", headers=other).status_code == 404
    assert client.post(f"/api/food/orders/{o['id']}/cancel", headers=other).status_code == 404
    assert client.get("/api/food/orders", headers=other).json() == []


def test_dev_login_is_off_by_default():
    svc = FoodService(settings(), FoodDB(":memory:"), LineClient("tok"))
    client = TestClient(create_app(svc))
    assert client.get("/api/food/me", headers=U1).status_code == 401


def test_shop_api_needs_admin_token(env):
    client, *_ = env
    assert client.get("/admin/food/orders").status_code == 401
    assert client.get("/admin/food/orders", headers={"Authorization": "Bearer wrong"}).status_code == 401
    client.post("/api/food/orders", json=order_body(), headers=U1)
    r = client.get("/admin/food/orders", headers=ADMIN).json()
    assert len(r["orders"]) == 1 and r["stats"]["orders_today"] == 1 and r["orders"][0]["customer"]


def test_shop_menu_editing(env):
    client, *_ = env
    r = client.put("/admin/food/menu/tea", json={"name": "ชาเย็น", "price": 45, "category": "drink"}, headers=ADMIN)
    assert r.status_code == 200 and r.json()["price"] == 45
    assert client.put("/admin/food/menu/BAD ID", json={"name": "x", "price": 1}, headers=ADMIN).status_code in (400, 404)
    assert client.put("/admin/food/menu/new1", json={"price": 5}, headers=ADMIN).status_code == 400
    assert client.put("/admin/food/menu/rice", json={"img_url": "http://x/y.jpg"}, headers=ADMIN).status_code == 400
    client.put("/admin/food/menu/tea", json={"active": 0}, headers=ADMIN)
    assert "tea" not in [i["id"] for i in client.get("/api/food/menu").json()["items"]]


def test_pages_serve_with_config(env):
    client, *_ = env
    r = client.get("/food")
    assert r.status_code == 200 and '"liffId": "1234-abcd"' in r.text and "/*APP_CONFIG*/" not in r.text
    assert client.get("/shop").status_code == 200


def sign(body: bytes) -> str:
    return base64.b64encode(hmac.new(SECRET.encode(), body, hashlib.sha256).digest()).decode()


def test_line_bot_replies_with_app_link(env):
    client, svc, fake, sent = env
    body = json.dumps({"events": [{"type": "message", "replyToken": "r", "source": {"userId": "U1"},
                                   "message": {"type": "text", "id": "1", "text": "สวัสดี"}}]}).encode()
    assert client.post("/callback", content=body, headers={"x-line-signature": "bad"}).status_code == 400
    assert client.post("/callback", content=body, headers={"x-line-signature": sign(body)}).status_code == 200
    assert "https://liff.line.me/1234-abcd" in sent[-1][1]["messages"][0]["text"]


def test_line_bot_tracks_order(env):
    client, svc, fake, sent = env
    o = client.post("/api/food/orders", json=order_body(), headers=U1).json()
    asyncio.run(handle_line_event(svc, {"type": "message", "replyToken": "r", "source": {"userId": "U1"},
                                  "message": {"type": "text", "id": "1", "text": "ติดตามออเดอร์"}}))
    assert f"#{o['id']}" in sent[-1][1]["messages"][0]["text"] and "รับออเดอร์แล้ว" in sent[-1][1]["messages"][0]["text"]


def test_line_outage_does_not_fail_the_order(env):
    client, svc, *_ = env

    def boom(request):
        raise httpx2.ConnectError("line is down")

    svc.line = LineClient("tok", http=httpx2.AsyncClient(transport=httpx2.MockTransport(boom)))
    r = client.post("/api/food/orders", json=order_body(), headers=U1)
    assert r.status_code == 200 and r.json()["status"] == "new"
