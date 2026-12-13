import asyncio
import base64
import dataclasses
import hashlib
import hmac
import json
from pathlib import Path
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
    db.create_shop("main", "ร้านทดสอบ", delivery_fee=30, allow_cod=1, online_pay=1)
    seed_demo_menu(db, "main")
    line = LineClient("tok", http=httpx2.AsyncClient(transport=httpx2.MockTransport(line_transport)))
    omise = OmiseClient(s.omise_secret_key, http=httpx2.AsyncClient(transport=httpx2.MockTransport(fake)))
    svc = FoodService(s, db, line, omise)
    return TestClient(create_app(svc)), svc, fake, sent


U1 = {"X-Dev-User": "U1"}
ADMIN = {"Authorization": "Bearer admin"}


def order_body(**kw):
    body = {"items": [{"id": "main.rice", "qty": 1, "spice": 1, "extras": ["main.egg"]},
                      {"id": "main.pasta", "qty": 2, "spice": 2}],
            "mode": "pickup", "pay": "cod"}
    body.update(kw)
    return body


def texts(sent, to=None):
    return [b["messages"][0]["text"] for p, b in sent if p.endswith("/push") and (to is None or b["to"] == to)]


def test_menu_is_public(env):
    client, *_ = env
    m = client.get("/api/food/menu").json()
    assert [i["id"] for i in m["items"]] == ["main.rice", "main.pasta", "main.salad", "main.stew"]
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
    assert any("ได้รับออเดอร์" in t for t in texts(sent, "U1"))


@pytest.mark.parametrize("patch,msg", [
    ({"items": []}, "ว่างเปล่า"),
    ({"items": [{"id": "nope", "qty": 1}]}, "ไม่มีในร้าน"),
    ({"items": [{"id": "main.rice", "qty": 0}]}, "จำนวน"),
    ({"items": [{"id": "main.rice", "qty": 99}]}, "จำนวน"),
    ({"items": [{"id": "main.rice", "qty": 1, "spice": 9}]}, "ความเผ็ด"),
    ({"items": [{"id": "main.rice", "qty": 1, "extras": ["nope"]}]}, "ท็อปปิ้ง"),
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
    assert client.put("/admin/food/menu/pasta?shop=main", json={"available": 0}, headers=ADMIN).status_code == 200
    r = client.post("/api/food/orders", json=order_body(), headers=U1)
    assert r.status_code == 409 and "หมด" in r.json()["error"]
    assert "main.pasta" not in [i["id"] for i in client.get("/api/food/menu").json()["items"] if i["available"]]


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
    r = client.put("/admin/food/menu/tea?shop=main", json={"name": "ชาเย็น", "price": 45, "category": "drink"}, headers=ADMIN)
    assert r.status_code == 200 and r.json()["price"] == 45
    assert client.put("/admin/food/menu/BAD ID?shop=main", json={"name": "x", "price": 1}, headers=ADMIN).status_code in (400, 404)
    assert client.put("/admin/food/menu/new1?shop=main", json={"price": 5}, headers=ADMIN).status_code == 400
    assert client.put("/admin/food/menu/rice?shop=main", json={"img_url": "http://x/y.jpg"}, headers=ADMIN).status_code == 400
    client.put("/admin/food/menu/tea?shop=main", json={"active": 0}, headers=ADMIN)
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


# ---- many shops in one deployment ---------------------------------------
def make_shop(client, sid, name, **kw):
    r = client.post("/admin/food/shops", json={"id": sid, "name": name, **kw}, headers=ADMIN)
    assert r.status_code == 200, r.text
    password = r.json()["password"]
    h = {"Authorization": f"Bearer {password}"}
    assert client.put(f"/admin/food/menu/soup", json={"name": f"ซุป {name}", "price": 60}, headers=h).status_code == 200
    return password, h


def test_shop_list_and_menus_are_separate(env):
    client, svc, fake, sent = env
    make_shop(client, "noodle", "ก๋วยเตี๋ยว", tagline="อร่อยทุกชาม")
    shops = client.get("/api/food/shops").json()
    assert [x["id"] for x in shops] == ["main", "noodle"]
    assert shops[1]["tagline"] == "อร่อยทุกชาม" and shops[1]["from_price"] == 60
    assert [i["id"] for i in client.get("/api/food/menu?shop=noodle").json()["items"]] == ["noodle.soup"]
    assert len(client.get("/api/food/menu?shop=main").json()["items"]) == 4
    assert client.get("/api/food/menu?shop=ghost").status_code == 404
    assert client.get("/api/food/menu").status_code == 400  # two shops: customer must pick one


def test_unlisted_shop_is_reachable_only_by_its_own_link(env):
    client, *_ = env
    _, noodle = make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    assert client.put("/admin/food/shop", json={"listed": 0}, headers=noodle).json()["listed"] == 0
    assert [x["id"] for x in client.get("/api/food/shops").json()] == ["main"]
    assert client.get("/api/food/menu?shop=noodle").status_code == 200
    body = order_body(shop="noodle", items=[{"id": "noodle.soup", "qty": 1}])
    assert client.post("/api/food/orders", json=body, headers=U1).status_code == 200


def test_single_shop_needs_no_shop_param(env):
    client, *_ = env
    assert client.get("/api/food/menu").status_code == 200


def test_cart_cannot_mix_shops_or_borrow_another_shops_menu(env):
    client, svc, fake, sent = env
    make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    body = order_body(shop="noodle", items=[{"id": "main.rice", "qty": 1}])
    assert client.post("/api/food/orders", json=body, headers=U1).status_code == 400
    ok = order_body(shop="noodle", items=[{"id": "noodle.soup", "qty": 2}])
    r = client.post("/api/food/orders", json=ok, headers=U1)
    assert r.status_code == 200 and r.json()["total"] == 120 and r.json()["shop_name"] == "ก๋วยเตี๋ยว"


def test_each_shop_has_its_own_fee_cod_and_online_payment(env):
    client, svc, fake, sent = env
    make_shop(client, "noodle", "ก๋วยเตี๋ยว", delivery_fee=10, allow_cod=0)
    deliver = dict(mode="delivery", address="99/1 ถนนสุขุมวิท", phone="0812345678",
                   items=[{"id": "noodle.soup", "qty": 1}], shop="noodle")
    assert client.post("/api/food/orders", json={**deliver, "pay": "cod"}, headers=U1).status_code == 400  # no cash
    assert client.post("/api/food/orders", json={**deliver, "pay": "pp"}, headers=U1).status_code == 400  # online_pay off
    client.put("/admin/food/shops/noodle", json={"online_pay": 1}, headers=ADMIN)
    r = client.post("/api/food/orders", json={**deliver, "pay": "pp"}, headers=U1)
    assert r.status_code == 200 and r.json()["fee"] == 10 and r.json()["total"] == 70


def test_a_shop_only_sees_and_controls_its_own_orders(env):
    client, svc, fake, sent = env
    _, noodle = make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    a = client.post("/api/food/orders", json=order_body(shop="main"), headers=U1).json()
    b = client.post("/api/food/orders", json=order_body(shop="noodle", items=[{"id": "noodle.soup", "qty": 1}]),
                    headers=U1).json()
    mine = client.get("/admin/food/orders", headers=noodle).json()
    assert [o["id"] for o in mine["orders"]] == [b["id"]] and mine["stats"]["orders_today"] == 1
    assert client.post(f"/admin/food/orders/{a['id']}/status", json={"status": "cooking"}, headers=noodle).status_code == 404
    assert client.post(f"/admin/food/orders/{b['id']}/status", json={"status": "cooking"}, headers=noodle).status_code == 200
    everything = client.get("/admin/food/orders", headers=ADMIN).json()["orders"]  # the platform owner sees all
    assert {o["id"] for o in everything} == {a["id"], b["id"]}
    assert svc.db.order(a["id"])["status"] == "new"


def test_shop_cannot_edit_another_shops_menu_or_platform_settings(env):
    client, *_ = env
    _, noodle = make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    client.put("/admin/food/menu/soup", json={"price": 99}, headers=noodle)
    assert client.get("/api/food/menu?shop=main").json()["items"][0]["price"] == 159  # main untouched
    # ?shop= is ignored for a shop login: this edits noodle's own (new, nameless) item, never main's rice
    assert client.put("/admin/food/menu/rice?shop=main", json={"price": 1}, headers=noodle).status_code == 400
    assert client.get("/api/food/menu?shop=main").json()["items"][0]["price"] == 159
    assert client.get("/admin/food/shops", headers=noodle).status_code == 403
    assert client.post("/admin/food/shops", json={"id": "zz", "name": "x"}, headers=noodle).status_code == 403
    assert client.put("/admin/food/shops/main", json={"active": 0}, headers=noodle).status_code == 403
    # ... but it can open/close itself
    assert client.put("/admin/food/shop", json={"open": 0}, headers=noodle).json()["open"] == 0


def test_closed_shop_refuses_orders_and_hidden_shop_disappears(env):
    client, *_ = env
    _, noodle = make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    client.put("/admin/food/shop", json={"open": 0}, headers=noodle)
    body = order_body(shop="noodle", items=[{"id": "noodle.soup", "qty": 1}])
    r = client.post("/api/food/orders", json=body, headers=U1)
    assert r.status_code == 409 and "ปิด" in r.json()["error"]
    client.put("/admin/food/shops/noodle", json={"active": 0}, headers=ADMIN)
    assert [x["id"] for x in client.get("/api/food/shops").json()] == ["main"]
    assert client.get("/admin/food/orders", headers=noodle).status_code == 401  # a disabled shop cannot log in


def test_shop_password_is_shown_once_and_can_be_reset(env):
    client, svc, *_ = env
    password, h = make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    assert password not in json.dumps(client.get("/admin/food/shops", headers=ADMIN).json())
    new = client.post("/admin/food/shops/noodle/password", headers=ADMIN).json()["password"]
    assert client.get("/admin/food/orders", headers=h).status_code == 401
    assert client.get("/admin/food/orders", headers={"Authorization": f"Bearer {new}"}).status_code == 200
    assert client.post("/admin/food/shops", json={"id": "noodle", "name": "ซ้ำ"}, headers=ADMIN).status_code == 409
    assert client.post("/admin/food/shops", json={"id": "Bad Id", "name": "x"}, headers=ADMIN).status_code == 422


def test_new_order_goes_to_that_shops_owner_on_line(env):
    client, svc, fake, sent = env
    make_shop(client, "noodle", "ก๋วยเตี๋ยว", line_user_id="UNOODLE")
    r = client.post("/api/food/orders", json=order_body(shop="noodle", items=[{"id": "noodle.soup", "qty": 1}]),
                    headers=U1).json()
    assert any("ก๋วยเตี๋ยว" in t and "ออเดอร์ใหม่ #" + r["id"] in t for t in texts(sent, "UNOODLE"))
    assert not texts(sent, "UADMIN")  # the platform owner is not spammed with every shop's tickets
    client.post("/api/food/orders", json=order_body(shop="main"), headers=U1)  # main has no owner id of its own -> admin
    assert texts(sent, "UADMIN")


def test_upgrading_a_one_shop_database_keeps_menu_and_orders(tmp_path):
    import sqlite3
    path = str(tmp_path / "old.db")
    old = FoodDB(":memory:")  # build the old layout by hand: tables without shop_id
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE menu_items (id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
            price INTEGER NOT NULL, category TEXT NOT NULL DEFAULT 'main', kind TEXT NOT NULL DEFAULT 'rice',
            img_url TEXT NOT NULL DEFAULT '', tag TEXT NOT NULL DEFAULT '', prep_min INTEGER NOT NULL DEFAULT 15,
            available INTEGER NOT NULL DEFAULT 1, active INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE extras (id TEXT PRIMARY KEY, label TEXT NOT NULL, price INTEGER NOT NULL,
            available INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE orders (id TEXT PRIMARY KEY, line_user_id TEXT NOT NULL, display_name TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL, mode TEXT NOT NULL, address TEXT NOT NULL DEFAULT '',
            table_no TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
            items TEXT NOT NULL, food_total INTEGER NOT NULL, fee INTEGER NOT NULL, points_used INTEGER NOT NULL DEFAULT 0,
            discount INTEGER NOT NULL DEFAULT 0, total INTEGER NOT NULL, pay_method TEXT NOT NULL, pay_status TEXT NOT NULL,
            status TEXT NOT NULL, charge_id TEXT, token TEXT UNIQUE, qr_uri TEXT, points_earned INTEGER NOT NULL DEFAULT 0);
        INSERT INTO menu_items (id,name,price) VALUES ('rice','ข้าวเดิม',100);
        INSERT INTO extras (id,label,price) VALUES ('egg','ไข่',10);
        INSERT INTO orders VALUES ('A1000','U9','x','2026-01-01T00:00:00+00:00','2026-01-01T00:00:00+00:00','pickup','','','','',
            '[]',100,0,0,0,100,'cod','cod','done',NULL,'tok',NULL,10);
    """)
    conn.commit(); conn.close()
    from app.food.main import build_service
    svc = build_service(settings(db_path=path, shop_name="ร้านเดิม", admin_line_user_id="UADMIN"))
    assert [x["id"] for x in svc.db.shops()] == ["main"]
    assert [i["id"] for i in svc.db.menu("main")] == ["main.rice"]
    assert [e["id"] for e in svc.db.extras("main")] == ["main.egg"]
    assert svc.db.order("A1000")["shop_id"] == "main"
    assert svc.db.shop("main")["name"] == "ร้านเดิม" and svc.db.shop("main")["line_user_id"] == "UADMIN"
    build_service(settings(db_path=path))  # starting again must not duplicate or re-prefix anything
    assert [i["id"] for i in FoodDB(path).menu("main")] == ["main.rice"]


# ---- subscription: free month from the first order, paid-until date, expiry -----------------
from datetime import date, timedelta  # noqa: E402

from app.food.db import today_th  # noqa: E402


def ymd(days: int) -> str:
    return (today_th() + timedelta(days=days)).isoformat()


def test_free_month_starts_with_the_first_order_not_at_signup(env):
    client, svc, *_ = env
    _, noodle = make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    plan = client.get("/admin/food/shop", headers=noodle).json()["plan"]
    assert plan["status"] == "pending" and plan["until"] == "" and plan["price"] == 299
    body = order_body(shop="noodle", items=[{"id": "noodle.soup", "qty": 1}])
    assert client.post("/api/food/orders", json=body, headers=U1).status_code == 200
    plan = client.get("/admin/food/shop", headers=noodle).json()["plan"]
    assert plan["status"] == "trial" and plan["until"] == ymd(30) and plan["days_left"] == 30
    client.post("/api/food/orders", json=body, headers=U1)
    assert client.get("/admin/food/shop", headers=noodle).json()["plan"]["until"] == ymd(30)  # only the first counts


def test_expired_shop_stops_taking_orders_and_leaves_the_list(env):
    client, svc, *_ = env
    _, noodle = make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    r = client.put("/admin/food/shops/noodle", json={"paid_until": ymd(-1), "plan_kind": "trial"}, headers=ADMIN)
    assert r.json()["plan"]["status"] == "expired"
    body = order_body(shop="noodle", items=[{"id": "noodle.soup", "qty": 1}])
    assert client.post("/api/food/orders", json=body, headers=U1).status_code == 409
    assert [x["id"] for x in client.get("/api/food/shops").json()] == ["main"]
    assert client.get("/api/food/menu?shop=noodle").json()["shop"]["open"] is False
    assert client.get("/admin/food/orders", headers=noodle).status_code == 200   # can still log in and finish orders


def test_renew_adds_30_days_from_today_or_from_the_end_date(env):
    client, svc, *_ = env
    make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    client.put("/admin/food/shops/noodle", json={"paid_until": ymd(-5)}, headers=ADMIN)
    r = client.post("/admin/food/shops/noodle/renew", headers=ADMIN).json()
    assert r["paid_until"] == ymd(30) and r["plan"]["status"] == "paid"
    assert client.post("/admin/food/shops/noodle/renew", json={"days": 30}, headers=ADMIN).json()["paid_until"] == ymd(60)
    assert client.post("/admin/food/shops/ghost/renew", headers=ADMIN).status_code == 404
    assert client.put("/admin/food/shops/noodle", json={"paid_until": "soon"}, headers=ADMIN).status_code == 422


def test_shops_cannot_set_their_own_plan(env):
    client, *_ = env
    _, noodle = make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    client.put("/admin/food/shop", json={"paid_until": ymd(999)}, headers=noodle)   # silently ignored field
    assert client.get("/admin/food/shop", headers=noodle).json()["plan"]["status"] == "pending"
    assert client.post("/admin/food/shops/noodle/renew", headers=noodle).status_code == 403


def test_reminders_go_out_once_a_week_before_and_once_at_the_end(env):
    client, svc, fake, sent = env
    make_shop(client, "noodle", "ก๋วยเตี๋ยว", line_user_id="UNOODLE")
    client.put("/admin/food/shops/noodle", json={"paid_until": ymd(5), "plan_kind": "trial"}, headers=ADMIN)
    asyncio.run(svc.maintenance()); asyncio.run(svc.maintenance())
    soon = texts(sent, "UNOODLE")
    assert len(soon) == 1 and "อีก 5 วัน" in soon[0] and "299" in soon[0]
    assert len(texts(sent, "UADMIN")) == 1                       # the platform owner hears about it too
    client.put("/admin/food/shops/noodle", json={"paid_until": ymd(-1)}, headers=ADMIN)
    asyncio.run(svc.maintenance()); asyncio.run(svc.maintenance())
    assert len([t for t in texts(sent, "UNOODLE") if "หมดอายุ" in t]) == 1
    client.post("/admin/food/shops/noodle/renew", headers=ADMIN)     # renewing re-arms the reminders
    client.put("/admin/food/shops/noodle", json={"paid_until": ymd(3)}, headers=ADMIN)
    asyncio.run(svc.maintenance())
    assert len([t for t in texts(sent, "UNOODLE") if "อีก 3 วัน" in t]) == 1


# ---- riders -----------------------------------------------------------------
R1, R2 = {"X-Dev-User": "R1"}, {"X-Dev-User": "R2"}


def delivery_order(client, headers=U1, **kw):
    body = order_body(mode="delivery", address="99/1 ถนนสุขุมวิท", phone="0812345678", **kw)
    r = client.post("/api/food/orders", json=body, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def setup_rider_shop(client):
    client.put("/admin/food/shop?shop=main", json={"delivery_by": "rider", "address": "ตลาดสด ซอย 5", "phone": "021112222"},
               headers=ADMIN)


def approved_rider(client, headers, name="สมชาย", phone="0899999999"):
    uid = headers["X-Dev-User"]
    assert client.post("/api/rider/register", json={"name": name, "phone": phone}, headers=headers).status_code == 200
    assert client.put(f"/admin/food/riders/{uid}", json={"approved": 1}, headers=ADMIN).status_code == 200


def test_rider_must_register_and_be_approved_before_seeing_jobs(env):
    client, svc, fake, sent = env
    assert client.get("/api/rider/jobs", headers=R1).status_code == 403
    assert client.get("/api/rider/me", headers=R1).json()["registered"] is False
    assert client.post("/api/rider/register", json={"name": "x", "phone": "1"}, headers=R1).status_code == 400
    r = client.post("/api/rider/register", json={"name": "สมชาย", "phone": "089-999-9999"}, headers=R1)
    assert r.json() == {"registered": True, "approved": False}
    assert any("สมัครใหม่" in t for t in texts(sent, "UADMIN"))
    assert client.get("/api/rider/jobs", headers=R1).status_code == 403      # pending approval
    assert client.get("/admin/food/riders", headers=ADMIN).json()[0]["phone"] == "0899999999"
    client.put("/admin/food/riders/R1", json={"approved": 1}, headers=ADMIN)
    assert any("อนุมัติแล้ว" in t for t in texts(sent, "R1"))
    assert client.get("/api/rider/jobs", headers=R1).json() == {"open": [], "mine": []}
    assert client.get("/admin/food/riders", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_delivery_runs_from_shop_call_to_rider_handoff_to_done(env):
    client, svc, fake, sent = env
    setup_rider_shop(client)
    approved_rider(client, R1)
    o = delivery_order(client)
    assert client.post(f"/admin/food/orders/{o['id']}/call-rider", headers=ADMIN).status_code == 409   # not cooking yet
    client.post(f"/admin/food/orders/{o['id']}/status", json={"status": "cooking"}, headers=ADMIN)
    r = client.post(f"/admin/food/orders/{o['id']}/call-rider", headers=ADMIN)
    assert r.status_code == 200 and r.json()["dispatch"] == "calling"
    assert client.post(f"/admin/food/orders/{o['id']}/call-rider", headers=ADMIN).status_code == 409  # only once

    job = client.get("/api/rider/jobs", headers=R1).json()["open"][0]
    assert job["id"] == o["id"] and job["shop_address"] == "ตลาดสด ซอย 5" and job["collect"] == 582
    assert "customer_phone" not in job and "phone" not in job                # no phone before claiming

    assert client.post(f"/api/rider/jobs/{o['id']}/claim", headers=R1).status_code == 200
    mine = client.get("/api/rider/jobs", headers=R1).json()
    assert mine["open"] == [] and mine["mine"][0]["customer_phone"] == "0812345678"
    assert any("สมชาย" in t and "0899999999" in t for t in texts(sent, "U1"))      # customer is told who is coming
    assert client.get(f"/api/food/orders/{o['id']}", headers=U1).json()["rider"] == {"name": "สมชาย", "phone": "0899999999"}
    shop_view = client.get("/admin/food/orders", headers=ADMIN).json()["orders"][0]
    assert shop_view["rider"]["name"] == "สมชาย" and shop_view["dispatch"] == "claimed"

    assert client.post(f"/api/rider/jobs/{o['id']}/deliver", headers=R1).status_code == 409   # must pick up first
    assert client.post(f"/api/rider/jobs/{o['id']}/pickup", headers=R1).status_code == 200
    assert svc.db.order(o["id"])["status"] == "delivering"
    assert any("ไรเดอร์กำลังไปส่ง" in t for t in texts(sent, "U1"))
    assert client.post(f"/api/rider/jobs/{o['id']}/deliver", headers=R1).status_code == 200
    done = svc.db.order(o["id"])
    assert done["status"] == "done" and done["pay_status"] == "paid" and done["points_earned"] == 58
    assert client.get("/api/rider/jobs", headers=R1).json()["mine"] == []


def test_only_one_rider_wins_a_job_and_a_rider_can_hand_it_back(env):
    client, svc, fake, sent = env
    setup_rider_shop(client)
    approved_rider(client, R1); approved_rider(client, R2, name="สมหญิง", phone="0888888888")
    o = delivery_order(client)
    client.post(f"/admin/food/orders/{o['id']}/status", json={"status": "cooking"}, headers=ADMIN)
    client.post(f"/admin/food/orders/{o['id']}/call-rider", headers=ADMIN)
    assert client.post(f"/api/rider/jobs/{o['id']}/claim", headers=R1).status_code == 200
    r = client.post(f"/api/rider/jobs/{o['id']}/claim", headers=R2)
    assert r.status_code == 409 and "คนอื่นรับ" in r.json()["error"]
    assert client.post(f"/api/rider/jobs/{o['id']}/pickup", headers=R2).status_code == 409   # not R2's job
    assert client.post(f"/api/rider/jobs/{o['id']}/release", headers=R2).status_code == 409
    assert client.post(f"/api/rider/jobs/{o['id']}/release", headers=R1).status_code == 200
    assert client.get("/api/rider/jobs", headers=R2).json()["open"][0]["id"] == o["id"]
    assert client.post(f"/api/rider/jobs/{o['id']}/claim", headers=R2).status_code == 200
    assert svc.db.order(o["id"])["rider_id"] == "R2"
    client.post(f"/api/rider/jobs/{o['id']}/pickup", headers=R2)
    assert client.post(f"/api/rider/jobs/{o['id']}/release", headers=R2).status_code == 409   # too late: food is out


def test_rider_is_limited_to_two_jobs_and_cancelled_orders_vanish(env):
    client, svc, fake, sent = env
    setup_rider_shop(client)
    approved_rider(client, R1)
    ids = []
    for i in range(3):
        o = delivery_order(client, headers={"X-Dev-User": f"C{i}"})
        client.post(f"/admin/food/orders/{o['id']}/status", json={"status": "cooking"}, headers=ADMIN)
        client.post(f"/admin/food/orders/{o['id']}/call-rider", headers=ADMIN)
        ids.append(o["id"])
    assert client.post(f"/api/rider/jobs/{ids[0]}/claim", headers=R1).status_code == 200
    assert client.post(f"/api/rider/jobs/{ids[1]}/claim", headers=R1).status_code == 200
    assert client.post(f"/api/rider/jobs/{ids[2]}/claim", headers=R1).status_code == 409
    client.post(f"/admin/food/orders/{ids[2]}/status", json={"status": "cancelled"}, headers=ADMIN)
    assert ids[2] not in [j["id"] for j in client.get("/api/rider/jobs", headers=R1).json()["open"]]


def test_shop_that_delivers_itself_cannot_call_riders_and_pickup_orders_cannot_either(env):
    client, svc, *_ = env
    o = delivery_order(client)
    client.post(f"/admin/food/orders/{o['id']}/status", json={"status": "cooking"}, headers=ADMIN)
    assert client.post(f"/admin/food/orders/{o['id']}/call-rider", headers=ADMIN).status_code == 409  # delivery_by=shop
    setup_rider_shop(client)
    p = client.post("/api/food/orders", json=order_body(mode="pickup"), headers=U1).json()
    client.post(f"/admin/food/orders/{p['id']}/status", json={"status": "cooking"}, headers=ADMIN)
    assert client.post(f"/admin/food/orders/{p['id']}/call-rider", headers=ADMIN).status_code == 409


def test_owner_names_the_riders_group_from_inside_the_group(env):
    client, svc, fake, sent = env
    ev = lambda uid: {"type": "message", "replyToken": "r", "source": {"type": "group", "groupId": "GRP", "userId": uid},
                      "message": {"type": "text", "text": "ตั้งกลุ่มไรเดอร์"}}
    asyncio.run(handle_line_event(svc, ev("someone-else")))
    assert svc.db.kv_get("rider_group") == ""
    asyncio.run(handle_line_event(svc, ev("UADMIN")))
    assert svc.db.kv_get("rider_group") == "GRP"
    setup_rider_shop(client)
    o = delivery_order(client)
    client.post(f"/admin/food/orders/{o['id']}/status", json={"status": "cooking"}, headers=ADMIN)
    client.post(f"/admin/food/orders/{o['id']}/call-rider", headers=ADMIN)
    assert any("งานส่งใหม่" in t for t in texts(sent, "GRP"))


def test_database_from_the_multi_shop_release_gains_plan_and_rider_columns(tmp_path):
    import sqlite3
    path = str(tmp_path / "v2.db")
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE shops (id TEXT PRIMARY KEY, name TEXT NOT NULL, tagline TEXT NOT NULL DEFAULT '',
            token_hash TEXT NOT NULL UNIQUE, line_user_id TEXT NOT NULL DEFAULT '', delivery_fee INTEGER NOT NULL DEFAULT 30,
            allow_cod INTEGER NOT NULL DEFAULT 1, online_pay INTEGER NOT NULL DEFAULT 0, listed INTEGER NOT NULL DEFAULT 1,
            open INTEGER NOT NULL DEFAULT 1, active INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL);
        INSERT INTO shops (id,name,token_hash,created_at) VALUES ('old','ร้านเก่า','h','2026-01-01T00:00:00+00:00');
    """)
    conn.commit(); conn.close()
    db = FoodDB(path)
    shop = db.shop("old")
    assert shop["paid_until"] == "" and shop["delivery_by"] == "shop" and shop["address"] == ""
    assert db.start_trial("old", 30) and db.shop("old")["plan_kind"] == "trial"


# ---- sales agents: a share of every paid month ---------------------------------
AG = lambda token: {"Authorization": f"Bearer {token}"}


def make_agent(client, aid="somchai", rate=99, **kw):
    r = client.post("/admin/food/agents", json={"id": aid, "name": "เพื่อนสมชาย", "rate": rate, **kw}, headers=ADMIN)
    assert r.status_code == 200, r.text
    return r.json()["password"]


def test_renewing_a_shop_records_the_agents_share_automatically(env):
    client, svc, fake, sent = env
    tok = make_agent(client, line_user_id="UAGENT")
    make_shop(client, "noodle", "ก๋วยเตี๋ยว", agent_id="somchai")
    r = client.post("/admin/food/shops/noodle/renew", headers=ADMIN).json()
    assert r["commission"]["amount"] == 99 and r["commission"]["days"] == 30
    assert any("ส่วนแบ่ง ฿99" in t and "ค้างรับรวม ฿99" in t for t in texts(sent, "UAGENT"))
    client.post("/admin/food/shops/noodle/renew", headers=ADMIN)
    s = client.get("/admin/food/agent/summary", headers=AG(tok)).json()
    assert s["totals"] == {"owed": 198, "paid_out": 0, "payments": 2, "shops": 1}
    assert [c["amount"] for c in s["commissions"]] == [99, 99] and s["commissions"][0]["shop_name"] == "ก๋วยเตี๋ยว"


def test_no_share_for_the_free_month_for_shops_without_an_agent_or_for_hand_edited_dates(env):
    client, svc, *_ = env
    tok = make_agent(client)
    make_shop(client, "noodle", "ก๋วยเตี๋ยว", agent_id="somchai")
    client.post("/api/food/orders", json=order_body(shop="noodle", items=[{"id": "noodle.soup", "qty": 1}]), headers=U1)
    client.put("/admin/food/shops/noodle", json={"paid_until": ymd(90)}, headers=ADMIN)     # a hand edit is not a payment
    make_shop(client, "tea", "ชา")                                                          # no agent
    assert client.post("/admin/food/shops/tea/renew", headers=ADMIN).json()["commission"] is None
    assert client.get("/admin/food/agent/summary", headers=AG(tok)).json()["totals"]["owed"] == 0


def test_share_is_prorated_by_days_and_uses_the_agents_own_rate(env):
    client, *_ = env
    tok = make_agent(client, rate=100)
    make_shop(client, "noodle", "ก๋วยเตี๋ยว", agent_id="somchai")
    assert client.post("/admin/food/shops/noodle/renew", json={"days": 365}, headers=ADMIN).json()["commission"]["amount"] == 1217
    client.put("/admin/food/agents/somchai", json={"rate": 89}, headers=ADMIN)
    assert client.post("/admin/food/shops/noodle/renew", json={"days": 15}, headers=ADMIN).json()["commission"]["amount"] == 44  # 44.5 -> 44


def test_reassigning_a_shop_only_affects_future_payments(env):
    client, *_ = env
    a = make_agent(client, "a1"); b = make_agent(client, "b1")
    make_shop(client, "noodle", "ก๋วยเตี๋ยว", agent_id="a1")
    client.post("/admin/food/shops/noodle/renew", headers=ADMIN)
    assert client.put("/admin/food/shops/noodle", json={"agent_id": "b1"}, headers=ADMIN).status_code == 200
    client.post("/admin/food/shops/noodle/renew", headers=ADMIN)
    assert client.get("/admin/food/agent/summary", headers=AG(a)).json()["totals"]["owed"] == 99
    assert client.get("/admin/food/agent/summary", headers=AG(b)).json()["totals"]["owed"] == 99
    assert client.get("/admin/food/agent/summary", headers=AG(a)).json()["shops"] == []      # a1 no longer sees it
    assert client.put("/admin/food/shops/noodle", json={"agent_id": "ghost"}, headers=ADMIN).status_code == 400
    client.put("/admin/food/agents/b1", json={"active": 0}, headers=ADMIN)                   # a stopped agent earns nothing new
    assert client.post("/admin/food/shops/noodle/renew", headers=ADMIN).json()["commission"] is None


def test_void_and_payout(env):
    client, svc, fake, sent = env
    tok = make_agent(client, line_user_id="UAGENT")
    make_shop(client, "noodle", "ก๋วยเตี๋ยว", agent_id="somchai")
    for _ in range(3):
        client.post("/admin/food/shops/noodle/renew", headers=ADMIN)
    rows = client.get("/admin/food/agents/somchai/commissions", headers=ADMIN).json()
    assert client.post(f"/admin/food/commissions/{rows[0]['id']}/void", headers=ADMIN).status_code == 200   # renewed by mistake
    assert client.post(f"/admin/food/commissions/{rows[0]['id']}/void", headers=ADMIN).status_code == 409
    assert client.get("/admin/food/agents", headers=ADMIN).json()[0]["owed"] == 198
    assert client.post("/admin/food/agents/somchai/payout", headers=ADMIN).json() == {"paid": 198}
    assert any("โอนส่วนแบ่ง" in t and "฿198" in t for t in texts(sent, "UAGENT"))
    assert client.post("/admin/food/agents/somchai/payout", headers=ADMIN).json() == {"paid": 0}      # nothing twice
    assert client.post(f"/admin/food/commissions/{rows[1]['id']}/void", headers=ADMIN).status_code == 409  # already paid
    s = client.get("/admin/food/agent/summary", headers=AG(tok)).json()["totals"]
    assert s["owed"] == 0 and s["paid_out"] == 198


def test_an_agent_password_opens_nothing_but_their_own_summary(env):
    client, svc, *_ = env
    tok = make_agent(client)
    _, noodle = make_shop(client, "noodle", "ก๋วยเตี๋ยว", agent_id="somchai")
    h = AG(tok)
    for path in ("/admin/food/orders", "/admin/food/shops", "/admin/food/riders", "/admin/food/agents", "/admin/food/menu?shop=main"):
        assert client.get(path, headers=h).status_code in (401, 403), path
    assert client.post("/admin/food/shops/noodle/renew", headers=h).status_code in (401, 403)
    assert client.get("/admin/food/me", headers=h).json()["kind"] == "agent"
    s = client.get("/admin/food/agent/summary", headers=h).json()
    assert s["shops"][0]["id"] == "noodle" and "token" not in json.dumps(s) and "password" not in json.dumps(s)
    assert client.get("/admin/food/agent/summary", headers=noodle).status_code == 401     # a shop is not an agent
    assert client.get("/admin/food/agent/summary", headers=ADMIN).status_code == 401
    client.put("/admin/food/agents/somchai", json={"active": 0}, headers=ADMIN)
    assert client.get("/admin/food/agent/summary", headers=h).status_code == 401


def test_agent_password_shown_once_reset_and_duplicates_refused(env):
    client, *_ = env
    tok = make_agent(client)
    assert client.post("/admin/food/agents", json={"id": "somchai", "name": "ซ้ำ"}, headers=ADMIN).status_code == 409
    assert tok not in json.dumps(client.get("/admin/food/agents", headers=ADMIN).json())
    new = client.post("/admin/food/agents/somchai/password", headers=ADMIN).json()["password"]
    assert client.get("/admin/food/agent/summary", headers=AG(tok)).status_code == 401
    assert client.get("/admin/food/agent/summary", headers=AG(new)).status_code == 200
    assert client.post("/admin/food/agents", json={"id": "x", "name": "x", "rate": 999}, headers=ADMIN).status_code == 422


# ---- shop says "I transferred", owner confirms ----------------------------------
def test_payment_notice_then_confirm_renews_once_and_pays_the_agent(env):
    client, svc, fake, sent = env
    tok = make_agent(client)
    r = client.post("/admin/food/shops", json={"id": "noodle", "name": "ก๋วยเตี๋ยว", "agent_id": "somchai",
                                                "line_user_id": "USHOP"}, headers=ADMIN)
    SH = {"Authorization": "Bearer " + r.json()["password"]}
    assert client.get("/admin/food/me", headers=SH).json()["pay"]["pending"] is False
    n = client.post("/admin/food/payment", json={"note": "โอน 10:30"}, headers=SH)
    assert n.status_code == 200 and n.json()["amount"] == 299
    client.post("/admin/food/payment", json={}, headers=SH)                 # second tap = same notice
    pend = client.get("/admin/food/payments", headers=ADMIN).json()
    assert len(pend) == 1 and pend[0]["shop_name"] == "ก๋วยเตี๋ยว"
    assert client.get("/admin/food/me", headers=SH).json()["pay"]["pending"] is True
    assert client.get("/admin/food/payments", headers=SH).status_code == 403   # shops cannot list or confirm
    assert client.post(f"/admin/food/payments/{pend[0]['id']}/confirm", headers=SH).status_code == 403
    ok = client.post(f"/admin/food/payments/{pend[0]['id']}/confirm", headers=ADMIN)
    assert ok.status_code == 200 and ok.json()["plan"]["status"] == "paid" and ok.json()["commission"]["amount"] == 99
    assert client.post(f"/admin/food/payments/{pend[0]['id']}/confirm", headers=ADMIN).status_code == 409  # no double renewal
    assert client.get("/admin/food/payments", headers=ADMIN).json() == []
    assert client.get("/admin/food/agent/summary", headers=AG(tok)).json()["totals"]["owed"] == 99
    assert any("ต่ออายุ" in t for t in texts(sent, "USHOP"))


def test_rejected_notice_does_not_renew_and_the_shop_can_notify_again(env):
    client, *_ = env
    r = client.post("/admin/food/shops", json={"id": "tea", "name": "ชา"}, headers=ADMIN)
    SH = {"Authorization": "Bearer " + r.json()["password"]}
    client.post("/admin/food/payment", json={}, headers=SH)
    pid = client.get("/admin/food/payments", headers=ADMIN).json()[0]["id"]
    assert client.post(f"/admin/food/payments/{pid}/reject", headers=ADMIN).status_code == 200
    assert client.get("/admin/food/shops", headers=ADMIN).json()[0]["plan"]["status"] == "pending"
    assert client.post("/admin/food/payment", json={}, headers=SH).status_code == 200
    assert len(client.get("/admin/food/payments", headers=ADMIN).json()) == 1


def test_platform_account_cannot_send_a_payment_notice(env):
    client, *_ = env
    assert client.post("/admin/food/payment", json={}, headers=ADMIN).status_code == 400


# ---- food photo upload --------------------------------------------------------
def png_bytes(size=(1600, 900), color=(200, 30, 30), mode="RGB"):
    from io import BytesIO
    from PIL import Image
    buf = BytesIO()
    Image.new(mode, size, color).save(buf, "PNG")
    return buf.getvalue()


def test_photo_upload_resizes_serves_and_replaces(env, tmp_path):
    from io import BytesIO
    from PIL import Image
    client, svc, *_ = env
    r = client.post("/admin/food/menu/rice/photo?shop=main", content=png_bytes(), headers=ADMIN)
    assert r.status_code == 200, r.text
    url = r.json()["img_url"]
    assert url.startswith("/media/food/main/rice-") and url.endswith(".jpg")
    got = client.get(url)
    assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg" and "immutable" in got.headers["cache-control"]
    assert Image.open(BytesIO(got.content)).size == (800, 800)          # cropped square, never bigger
    shown = {i["id"]: i["img_url"] for i in client.get("/api/food/menu?shop=main").json()["items"]}
    assert shown["main.rice"] == url                                    # customers see it in the public menu
    first = Path(svc.s.db_path).parent / "photos" / "main" / url.rsplit("/", 1)[1]
    assert first.is_file()
    url2 = client.post("/admin/food/menu/rice/photo?shop=main", content=png_bytes(color=(0, 150, 60)), headers=ADMIN).json()["img_url"]
    assert url2 != url and not first.exists()                           # the old file is deleted, not leaked
    assert client.delete("/admin/food/menu/rice/photo?shop=main", headers=ADMIN).json()["img_url"] == ""
    assert client.get(url2).status_code == 404


def test_photo_upload_rejects_non_images_empty_huge_and_other_shops(env):
    client, svc, *_ = env
    assert client.post("/admin/food/menu/rice/photo?shop=main", content=b"<html>not an image</html>", headers=ADMIN).status_code == 400
    assert client.post("/admin/food/menu/rice/photo?shop=main", content=b"", headers=ADMIN).status_code == 400
    assert client.post("/admin/food/menu/rice/photo?shop=main", content=b"x" * (8 * 1024 * 1024 + 1), headers=ADMIN).status_code == 413
    assert client.post("/admin/food/menu/nope/photo?shop=main", content=png_bytes(), headers=ADMIN).status_code == 404
    assert client.post("/admin/food/menu/rice/photo?shop=main", content=png_bytes()).status_code == 401
    tok, h = make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    # a shop can only touch its own menu: "rice" belongs to main, so noodle gets 404, not a write
    assert client.post("/admin/food/menu/rice/photo", content=png_bytes(), headers=h).status_code == 404
    assert client.post("/admin/food/menu/soup/photo", content=png_bytes(mode="RGBA", color=(0, 0, 0, 0)), headers=h).status_code == 200


def test_media_route_refuses_path_tricks(env):
    client, *_ = env
    for bad in ("/media/food/main/..%2f..%2fbot.db", "/media/food/main/x.jpg", "/media/food/Bad/x-12345678.jpg", "/media/food/main/rice-zzzzzzzz.jpg"):
        assert client.get(bad).status_code == 404


# ---- PromptPay QR for the monthly fee -----------------------------------------
def parse_tlv(s):
    out, i = {}, 0
    while i < len(s):
        tag, n = s[i:i + 2], int(s[i + 2:i + 4])
        out[tag] = s[i + 4:i + 4 + n]
        i += 4 + n
    return out


def test_promptpay_payload_is_valid_emv_with_the_right_amount_and_crc():
    from app.food import promptpay
    assert promptpay._crc16(b"123456789") == 0x29B1                     # the standard CRC-16/CCITT-FALSE check value
    p = promptpay.payload("081-234-5678", 299)
    f = parse_tlv(p)
    assert f["00"] == "01" and f["01"] == "12" and f["53"] == "764" and f["54"] == "299.00" and f["58"] == "TH"
    acct = parse_tlv(f["29"])
    assert acct["00"] == "A000000677010111" and acct["01"] == "0066812345678"
    assert f["63"] == f"{promptpay._crc16(p[:-4].encode()):04X}"
    assert parse_tlv(parse_tlv(promptpay.payload("1234567890123", 299))["29"])["02"] == "1234567890123"
    assert parse_tlv(promptpay.payload("+66812345678"))["01"] == "11"       # no amount = reusable QR
    with pytest.raises(ValueError):
        promptpay.payload("12345")


def test_plan_qr_endpoint_needs_login_and_a_configured_promptpay_id(env):
    client, svc, *_ = env
    assert client.get("/admin/food/pay-qr.png").status_code == 401
    svc.s = dataclasses.replace(svc.s, promptpay_id="")
    r = client.get("/admin/food/pay-qr.png", headers=ADMIN)
    assert r.status_code == 400 and "พร้อมเพย์" in r.json()["error"]
    svc.s = dataclasses.replace(svc.s, promptpay_id="0812345678")
    r = client.get("/admin/food/pay-qr.png", headers=ADMIN)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content[:4] == b"\x89PNG"
    _, h = make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    assert client.get("/admin/food/pay-qr.png", headers=h).status_code == 200
    assert client.get("/admin/food/me", headers=h).json()["pay"]["qr"] is True


# ---- demo shops come with pictures ----------------------------------------------
def test_demo_shops_get_pictures_once_and_never_overwrite_an_upload(tmp_path):
    from app.food.db import FoodDB
    from app.food.seed import seed_demo_shops
    db = FoodDB(str(tmp_path / "d.db"))
    photos = tmp_path / "photos"
    seed_demo_shops(db, photos)
    items = {i["id"]: i["img_url"] for sid in ("kaomankai", "noodle", "tea") for i in db.menu(sid, include_hidden=True)}
    assert len(items) == 11 and all(u.startswith("/media/food/") for u in items.values())
    for url in items.values():
        sid, name = url.split("/")[3:5]
        assert (photos / sid / name).is_file()
    db.upsert_item({"id": "tea.milktea", "shop_id": "tea", "img_url": "/media/food/tea/milktea-00000000.jpg"})   # the shop's own upload
    seed_demo_shops(db, photos)                                                                                 # re-running is safe
    assert db.menu_item("tea.milktea")["img_url"] == "/media/food/tea/milktea-00000000.jpg"
    assert len(list((photos / "tea").glob("*.jpg"))) == 4


def test_demo_seed_replaces_old_illustrations_but_not_uploads(tmp_path):
    from app.food.db import FoodDB
    from app.food.seed import seed_demo_shops
    db = FoodDB(str(tmp_path / "d.db"))
    seed_demo_shops(db)                                                    # shops without pictures yet
    photos = tmp_path / "photos"
    (photos / "tea").mkdir(parents=True)
    (photos / "tea" / "milktea-84e6e292.jpg").write_bytes(b"old illustration")
    (photos / "tea" / "greentea-abcd1234.jpg").write_bytes(b"shop upload")
    db.upsert_item({"id": "tea.milktea", "shop_id": "tea", "img_url": "/media/food/tea/milktea-84e6e292.jpg"})
    db.upsert_item({"id": "tea.greentea", "shop_id": "tea", "img_url": "/media/food/tea/greentea-abcd1234.jpg"})
    seed_demo_shops(db, photos)
    assert db.menu_item("tea.milktea")["img_url"] != "/media/food/tea/milktea-84e6e292.jpg"
    assert not (photos / "tea" / "milktea-84e6e292.jpg").exists()
    assert db.menu_item("tea.greentea")["img_url"] == "/media/food/tea/greentea-abcd1234.jpg"
    assert (photos / "tea" / "greentea-abcd1234.jpg").exists()


def test_demo_seed_tops_up_old_demo_shops_without_touching_edits(tmp_path):
    from app.food.db import FoodDB
    from app.food.seed import seed_demo_shops
    db = FoodDB(str(tmp_path / "d.db"))
    db.create_shop("tea", "ร้านเดิม")
    db.upsert_item({"id": "tea.milktea", "shop_id": "tea", "name": "แก้ชื่อเอง", "price": 99, "category": "drink"})
    seed_demo_shops(db)
    assert db.menu_item("tea.milktea")["name"] == "แก้ชื่อเอง"
    assert {i["id"] for i in db.menu("tea")} >= {"tea.thai", "tea.cocoa"}
    assert len(db.extras("tea")) == 2 and db.shop("kaomankai")["phone"]


def test_drinks_have_no_spice_level_in_the_order(env):
    client, svc, fake, sent = env
    client.put("/admin/food/menu/tea?shop=main", json={"name": "ชานม", "price": 39, "category": "drink"}, headers=ADMIN)
    body = order_body(items=[{"id": "main.tea", "qty": 1, "spice": 3}, {"id": "main.rice", "qty": 1, "spice": 2}], mode="pickup")
    r = client.post("/api/food/orders", json=body, headers=U1)
    assert r.status_code == 200, r.text
    items = {i["id"]: i for i in r.json()["items"]}
    assert items["main.tea"]["spice"] == 0 and items["main.rice"]["spice"] == 2


# ---- referral chain: every shop below a salesperson pays that salesperson, however deep ----
def apply(client, ref, name, phone, **kw):
    return client.post("/api/food/apply", json={"ref": ref, "name": name, "phone": phone, **kw})


def approve_next(client):
    [a] = client.get("/admin/food/applications", headers=ADMIN).json()
    r = client.post(f"/admin/food/applications/{a['id']}/approve", json={}, headers=ADMIN)
    assert r.status_code == 200, r.text
    return r.json()


def test_referral_chain_pays_the_top_salesperson_at_every_depth(env):
    client, svc, fake, sent = env
    make_agent(client, line_user_id="UAGENT")
    # S's own link -> shop A -> B -> C
    assert apply(client, "agent:somchai", "ร้าน A", "081-111-1111").status_code == 200
    a = approve_next(client)
    assert a["shop"]["agent_id"] == "somchai" and a["shop"]["referred_by"] == ""
    assert apply(client, f"shop:{a['shop']['id']}", "ร้าน B", "082-222-2222").status_code == 200
    b = approve_next(client)
    assert b["shop"]["agent_id"] == "somchai" and b["shop"]["referred_by"] == a["shop"]["id"]
    assert apply(client, f"shop:{b['shop']['id']}", "ร้าน C", "083-333-3333").status_code == 200
    c = approve_next(client)
    assert c["shop"]["agent_id"] == "somchai"
    for s in (a, b, c):
        r = client.post(f"/admin/food/shops/{s['shop']['id']}/renew", headers=ADMIN).json()
        assert r["commission"]["agent_id"] == "somchai" and r["commission"]["amount"] == 99
    # only one person is ever paid
    assert [x["id"] for x in client.get("/admin/food/agents", headers=ADMIN).json()] == ["somchai"]
    assert client.get("/admin/food/agents", headers=ADMIN).json()[0]["owed"] == 297


def test_referral_without_a_salesperson_pays_nobody_and_inactive_agent_pays_owner(env):
    client, svc, fake, sent = env
    make_shop(client, "plain", "ร้านไม่มีเซลล์")
    apply(client, "shop:plain", "ร้านเพื่อน", "081-000-0001")
    s = approve_next(client)["shop"]
    assert s["agent_id"] == "" and s["referred_by"] == "plain"
    assert client.post(f"/admin/food/shops/{s['id']}/renew", headers=ADMIN).json()["commission"] is None
    make_agent(client)
    apply(client, "agent:somchai", "ร้านใหม่", "081-000-0002")
    s2 = approve_next(client)["shop"]
    client.put("/admin/food/agents/somchai", json={"active": 0}, headers=ADMIN)       # salesperson left
    assert client.post(f"/admin/food/shops/{s2['id']}/renew", headers=ADMIN).json()["commission"] is None


def test_apply_rules_bad_link_duplicates_phone_and_rate_limit(env):
    client, svc, fake, sent = env
    make_agent(client)
    make_shop(client, "plain", "ร้าน", phone="090-999-9999")
    assert apply(client, "shop:nope", "x", "081-234-5678").status_code == 400
    assert apply(client, "garbage", "x", "081-234-5678").status_code == 400
    assert apply(client, "agent:somchai", "x", "123").status_code in (400, 422)
    assert apply(client, "agent:somchai", "ซ้ำเบอร์ร้านเดิม", "0909999999").status_code == 409     # same number as an existing shop
    assert apply(client, "agent:somchai", "ร้านจริง", "081-234-5678").status_code == 200
    assert apply(client, "agent:somchai", "สมัครซ้ำ", "0812345678").status_code == 409            # same number, other formatting
    app_id = client.get("/admin/food/applications", headers=ADMIN).json()[0]["id"]
    assert client.post(f"/admin/food/applications/{app_id}/reject", headers=ADMIN).status_code == 200
    assert client.post(f"/admin/food/applications/{app_id}/approve", json={}, headers=ADMIN).status_code == 409   # already decided
    assert apply(client, "agent:somchai", "ร้านจริง สมัครใหม่", "081-234-5678").status_code == 200   # a rejected number may retry
    codes = [apply(client, "agent:somchai", f"ร้าน{i}", f"08{i:08d}").status_code for i in range(10)]
    assert 429 in codes


def test_applications_are_owner_only_and_shop_sees_its_referral_link(env):
    client, svc, fake, sent = env
    pw, h = make_shop(client, "plain", "ร้าน")
    assert client.get("/admin/food/applications", headers=h).status_code in (401, 403)
    assert client.post("/admin/food/applications/1/approve", json={}, headers=h).status_code in (401, 403)
    me = client.get("/admin/food/me", headers=h).json()
    assert me["refer"]["link"] == "https://shop.example.com/apply?ref=shop:plain" and me["refer"]["count"] == 0
    apply(client, "shop:plain", "ร้านเพื่อน", "081-555-5555")
    approve_next(client)
    assert client.get("/admin/food/me", headers=h).json()["refer"]["count"] == 1
    assert client.get("/apply").status_code == 200


def test_owner_can_delete_a_shop_but_not_with_open_orders_or_the_last_shop(env):
    client, svc, fake, sent = env
    pw, h = make_shop(client, "extra", "ร้านที่จะลบ")
    assert client.delete("/admin/food/shops/extra", headers=h).status_code in (401, 403)           # a shop cannot delete itself
    r = client.post("/api/food/orders", json=order_body(shop="extra", items=[{"id": "extra.soup", "qty": 1, "spice": 0}]), headers=U1)
    assert r.status_code == 200, r.text
    assert client.delete("/admin/food/shops/extra", headers=ADMIN).status_code == 409             # an order is still being made
    client.post(f"/admin/food/orders/{r.json()['id']}/status", json={"status": "cancelled"}, headers=h)
    assert client.delete("/admin/food/shops/extra", headers=ADMIN).status_code == 200
    assert svc.db.shop("extra") is None and not svc.db.menu("extra", include_hidden=True)
    assert svc.db.order(r.json()["id"]) is not None                                                # the history stays
    assert client.delete("/admin/food/shops/extra", headers=ADMIN).status_code == 404
    assert client.get("/admin/food/orders?view=history", headers=ADMIN).status_code == 200      # no crash on an orphaned order
    assert client.delete("/admin/food/shops/main", headers=ADMIN).status_code == 409               # last shop stays


def test_tumsap_real_shop_setup_is_complete_and_repeatable(tmp_path):
    from app.food.db import FoodDB
    from app.food.tumsap import EXTRAS, MENU, PHOTOS, setup_tumsap
    db = FoodDB(str(tmp_path / "d.db"))
    assert len(MENU) == 60 and len({m[0] for m in MENU}) == 60
    assert all((PHOTOS / f"{m[0]}.jpg").is_file() for m in MENU[:30])     # the second 30 wait for their AI photos
    token = setup_tumsap(db, tmp_path / "photos")
    assert token and db.shop("tumsap")["name"] == "เติมทรัพย์"
    items = db.menu("tumsap", include_hidden=True)
    assert len(items) == 60 and all(i["img_url"].startswith("/media/food/tumsap/") for i in items[:30])
    assert len(db.extras("tumsap", include_hidden=True)) == len(EXTRAS)
    db.upsert_item({"id": "tumsap.kapao-moo", "shop_id": "tumsap", "price": 55, "img_url": "/media/food/tumsap/own-1234abcd.jpg"})
    assert setup_tumsap(db, tmp_path / "photos") is None                       # second run: no new password
    kapao = db.menu_item("tumsap.kapao-moo")
    assert kapao["price"] == 55 and kapao["img_url"].endswith("own-1234abcd.jpg")     # the shop's edits survive


def test_owner_qr_signup_has_no_salesperson_and_qr_images_exist(env):
    client, svc, fake, sent = env
    make_agent(client)
    make_shop(client, "plain", "ร้าน")
    me = client.get("/admin/food/me", headers=ADMIN).json()
    assert me["refer"]["link"] == "https://shop.example.com/apply?ref=" and me["refer"]["owner"]
    assert apply(client, "", "ร้านสแกน QR", "081-777-7777").status_code == 200       # the owner's own QR: no ref
    a = client.get("/admin/food/applications", headers=ADMIN).json()[0]
    assert a["agent_id"] in ("", None) and a["ref_shop"] in ("", None)
    for ref in ("", "shop:plain", "agent:somchai"):
        r = client.get("/api/food/apply-qr.png", params={"ref": ref})
        assert r.status_code == 200 and r.content[:8] == b"\x89PNG\r\n\x1a\n"
        p = client.get("/apply/poster", params={"ref": ref})
        assert p.status_code == 200 and "apply-qr.png" in p.text
    assert client.get("/api/food/apply-qr.png", params={"ref": "shop:nope"}).status_code == 404
    assert client.get("/apply/poster", params={"ref": "<script>"}).status_code == 404


def test_backup_download_is_owner_only_and_holds_the_database(env, tmp_path):
    import io, sqlite3, zipfile
    from app.food import backup
    client, svc, fake, sent = env
    pw, h = make_shop(client, "plain", "ร้าน")
    assert client.get("/admin/food/backup", headers=h).status_code in (401, 403)
    assert client.get("/admin/food/backup").status_code == 401
    r = client.get("/admin/food/backup", headers=ADMIN)
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    z = zipfile.ZipFile(io.BytesIO(r.content))
    db_file = tmp_path / "restored.db"
    db_file.write_bytes(z.read("food.db"))
    names = {row[0] for row in sqlite3.connect(db_file).execute("SELECT id FROM shops")}
    assert {"main", "plain"} <= names
    photos = tmp_path / "photos" / "plain"
    photos.mkdir(parents=True)
    (photos / "a.jpg").write_bytes(b"jpg")
    z2 = zipfile.ZipFile(io.BytesIO(backup.archive(svc.db._conn, tmp_path / "photos")))
    assert z2.read("photos/plain/a.jpg") == b"jpg"


# ---- passwords people choose themselves -----------------------------------------
def B(x):
    return {"Authorization": f"Bearer {x}"}


def test_shop_chooses_its_own_password(env):
    client, *_ = env
    old, h = make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    assert client.get("/admin/food/me", headers=h).json()["login"] == "noodle"
    bad = client.post("/admin/food/password", json={"current": "wrong", "new": "noodle-2026"}, headers=h)
    assert bad.status_code == 403
    assert client.post("/admin/food/password", json={"current": old, "new": "short"}, headers=h).status_code == 422
    r = client.post("/admin/food/password", json={"current": old, "new": "noodle-2026"}, headers=h)
    assert r.json() == {"ok": True, "login": "noodle"}
    assert client.get("/admin/food/orders", headers=h).status_code == 401              # the random one is dead
    mine = B("noodle:noodle-2026")
    assert client.get("/admin/food/orders", headers=mine).status_code == 200
    assert client.get("/admin/food/orders", headers=B("noodle:wrong-pass")).status_code == 401
    assert client.get("/admin/food/orders", headers=B("main:noodle-2026")).status_code == 401  # not another shop's
    assert client.get("/admin/food/shops", headers=mine).status_code in (401, 403)          # still only a shop
    listed = json.dumps(client.get("/admin/food/shops", headers=ADMIN).json())
    assert "pw_hash" not in listed and "scrypt" not in listed
    # changing it again needs the chosen password
    assert client.post("/admin/food/password", json={"current": "noodle-2026", "new": "noodle-2027"},
                       headers=mine).status_code == 200
    assert client.get("/admin/food/orders", headers=B("noodle:noodle-2026")).status_code == 401
    # owner resets a forgotten password: the chosen one stops, the new random one works
    new = client.post("/admin/food/shops/noodle/password", headers=ADMIN).json()["password"]
    assert client.get("/admin/food/orders", headers=B("noodle:noodle-2027")).status_code == 401
    assert client.get("/admin/food/orders", headers=B(new)).status_code == 200
    # a closed shop cannot log in with its chosen password either
    client.post("/admin/food/password", json={"current": new, "new": "noodle-2028"}, headers=B(new))
    client.put("/admin/food/shops/noodle", json={"active": 0}, headers=ADMIN)
    assert client.get("/admin/food/orders", headers=B("noodle:noodle-2028")).status_code == 401


def test_owner_chooses_a_password_and_env_token_is_the_emergency_reset(env):
    client, svc, *_ = env
    assert client.get("/admin/food/me", headers=ADMIN).json()["login"] == "admin"
    assert client.post("/admin/food/password", json={"current": "nope", "new": "owner-secret-1"},
                       headers=ADMIN).status_code == 403
    assert client.post("/admin/food/password", json={"current": "admin", "new": "owner-secret-1"},
                       headers=ADMIN).json()["login"] == "admin"
    assert client.get("/admin/food/shops", headers=ADMIN).status_code == 401           # .env token no longer logs in
    assert client.get("/admin/food/shops", headers=B("admin:owner-secret-1")).status_code == 200
    assert client.get("/admin/food/shops", headers=B("admin:wrong-secret")).status_code == 401
    # forgot it: put a new ADMIN_TOKEN in .env -> that token works again and the chosen one stops
    svc.s = dataclasses.replace(svc.s, admin_token="brand-new-token")
    assert client.get("/admin/food/shops", headers=B("brand-new-token")).status_code == 200
    assert client.get("/admin/food/shops", headers=B("admin:owner-secret-1")).status_code == 401


def test_too_many_wrong_passwords_are_slowed_down(env):
    client, *_ = env
    codes = [client.get("/admin/food/orders", headers=B(f"main:guess-{i}")).status_code for i in range(31)]
    assert codes[:30] == [401] * 30 and codes[30] == 429


def test_owner_changes_system_settings_in_dashboard(env):
    client, svc, *_ = env
    assert client.get("/admin/food/system", headers=ADMIN).json()["shop_name"] == "ร้านทดสอบ"
    r = client.put("/admin/food/system", json={"shop_name": "กินซะก่อน", "promptpay_id": "0812345678"}, headers=ADMIN)
    assert r.status_code == 200 and r.json()["promptpay_id"] == "0812345678"
    assert svc.s.shop_name == "กินซะก่อน" and json.dumps("กินซะก่อน") in client.get("/shop").text
    assert client.put("/admin/food/system", json={"promptpay_id": "123"}, headers=ADMIN).status_code == 400
    assert client.put("/admin/food/system", json={"admin_line_user_id": "bad"}, headers=ADMIN).status_code == 400
    assert client.put("/admin/food/system", json={"shop_name": "  "}, headers=ADMIN).status_code == 400
    _, h = make_shop(client, "noodle", "ก๋วยเตี๋ยว")
    assert client.get("/admin/food/system", headers=h).status_code in (401, 403)
    assert client.put("/admin/food/system", json={"shop_name": "x"}, headers=h).status_code in (401, 403)
    from app.food.main import apply_system_settings
    svc.s = dataclasses.replace(svc.s, shop_name="จาก .env")
    apply_system_settings(svc)                      # a restart re-applies what was saved in the dashboard
    assert svc.s.shop_name == "กินซะก่อน"


def test_tumsap_has_60_unique_dishes_and_tops_up_once(tmp_path):
    from app.food.tumsap import MENU, setup_tumsap
    from app.food.main import build_service
    assert len(MENU) == 60 and len({m[0] for m in MENU}) == 60
    db = FoodDB(str(tmp_path / "food.db"))
    setup_tumsap(db)
    assert len(db.menu("tumsap", include_hidden=True)) == 60
    db.upsert_item({"id": "tumsap.kapao-moo", "shop_id": "tumsap", "name": "แก้ชื่อเอง"})
    setup_tumsap(db)                                   # topping up again never overwrites edits
    assert [i for i in db.menu("tumsap", include_hidden=True) if i["id"] == "tumsap.kapao-moo"][0]["name"] == "แก้ชื่อเอง"
    # an existing server that only has the first 30 dishes gets the rest once at start-up
    db2 = FoodDB(str(tmp_path / "old.db"))
    setup_tumsap(db2)
    extra_ids = [it["id"] for it in db2.menu("tumsap", include_hidden=True)[30:]]
    with db2._lock:
        for iid in extra_ids:
            db2._conn.execute("DELETE FROM menu_items WHERE id = ?", (iid,))
        db2._conn.commit()
    assert len(db2.menu("tumsap", include_hidden=True)) == 30
    s = settings(db_path=str(tmp_path / "old.db"), food_dev=True)
    svc = build_service(s)
    assert len(svc.db.menu("tumsap", include_hidden=True)) == 60 and svc.db.kv_get("tumsap_menu_v2") == "1"
