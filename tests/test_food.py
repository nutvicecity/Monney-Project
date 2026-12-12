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
