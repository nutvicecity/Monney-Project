"""SQLite storage for the food-ordering app: menu, orders, customers' points."""

import hashlib
import json
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS menu_items (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    price       INTEGER NOT NULL,
    category    TEXT NOT NULL DEFAULT 'main',
    kind        TEXT NOT NULL DEFAULT 'rice',   -- drawn placeholder plate when there is no photo
    img_url     TEXT NOT NULL DEFAULT '',
    tag         TEXT NOT NULL DEFAULT '',
    prep_min    INTEGER NOT NULL DEFAULT 15,
    available   INTEGER NOT NULL DEFAULT 1,     -- 0 = sold out today
    active      INTEGER NOT NULL DEFAULT 1,     -- 0 = removed from the menu
    sort        INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS extras (
    id        TEXT PRIMARY KEY,
    label     TEXT NOT NULL,
    price     INTEGER NOT NULL,
    available INTEGER NOT NULL DEFAULT 1,
    sort      INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS customers (
    line_user_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL DEFAULT '',
    points       INTEGER NOT NULL DEFAULT 0,
    address      TEXT NOT NULL DEFAULT '',
    phone        TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    id           TEXT PRIMARY KEY,               -- short public code, e.g. A4821
    line_user_id TEXT NOT NULL,
    display_name TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    mode         TEXT NOT NULL,                  -- delivery | pickup | dine
    address      TEXT NOT NULL DEFAULT '',
    table_no     TEXT NOT NULL DEFAULT '',
    phone        TEXT NOT NULL DEFAULT '',
    note         TEXT NOT NULL DEFAULT '',
    items        TEXT NOT NULL,                  -- JSON list, prices frozen at order time
    food_total   INTEGER NOT NULL,
    fee          INTEGER NOT NULL,
    points_used  INTEGER NOT NULL DEFAULT 0,
    discount     INTEGER NOT NULL DEFAULT 0,
    total        INTEGER NOT NULL,
    pay_method   TEXT NOT NULL,                  -- pp | cod
    pay_status   TEXT NOT NULL,                  -- pending | paid | cod | failed
    status       TEXT NOT NULL,                  -- awaiting_payment | new | cooking | delivering | done | cancelled
    charge_id    TEXT,
    token        TEXT UNIQUE,                    -- random id in the public QR link
    qr_uri       TEXT,
    points_earned INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS orders_user ON orders(line_user_id, created_at);
CREATE INDEX IF NOT EXISTS orders_status ON orders(status);
CREATE TABLE IF NOT EXISTS shops (
    id            TEXT PRIMARY KEY,               -- url-safe slug, e.g. "kaomankai"
    name          TEXT NOT NULL,
    tagline       TEXT NOT NULL DEFAULT '',
    token_hash    TEXT NOT NULL UNIQUE,           -- sha256 of the shop's dashboard password (shown once)
    line_user_id  TEXT NOT NULL DEFAULT '',       -- who gets the "new order" LINE push
    delivery_fee  INTEGER NOT NULL DEFAULT 30,
    allow_cod     INTEGER NOT NULL DEFAULT 1,
    online_pay    INTEGER NOT NULL DEFAULT 0,     -- PromptPay checkout through the platform's Omise account
    listed        INTEGER NOT NULL DEFAULT 1,     -- 0 = not in the shop list; reachable only by its own link
    open          INTEGER NOT NULL DEFAULT 1,     -- the shop flips this itself (closed = cannot order)
    active        INTEGER NOT NULL DEFAULT 1,     -- platform switch: 0 = hidden from customers
    sort          INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL
);
"""

SHOP_ID = r"[a-z0-9][a-z0-9-]{1,29}"
SHOP_FIELDS = ("name", "tagline", "line_user_id", "delivery_fee", "allow_cod", "online_pay", "listed", "open", "active",
               "sort")


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

STATUSES = ("awaiting_payment", "new", "cooking", "delivering", "done", "cancelled")
ACTIVE = ("new", "cooking", "delivering")


def now() -> datetime:
    return datetime.now(timezone.utc)


class FoodDB:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            for table in ("menu_items", "extras", "orders"):  # databases from the one-shop version
                cols = {r["name"] for r in self._conn.execute(f"PRAGMA table_info({table})")}
                if "shop_id" not in cols:
                    self._conn.execute(f"ALTER TABLE {table} ADD COLUMN shop_id TEXT NOT NULL DEFAULT ''")
            self._conn.execute("CREATE INDEX IF NOT EXISTS menu_shop ON menu_items(shop_id)")
            self._conn.execute("CREATE INDEX IF NOT EXISTS orders_shop ON orders(shop_id, status)")
            self._conn.commit()

    # ---- shops -------------------------------------------------------
    def shops(self, include_inactive: bool = False, listed_only: bool = False) -> list[dict]:
        q = "SELECT * FROM shops WHERE 1=1" + ("" if include_inactive else " AND active = 1") + \
            (" AND listed = 1" if listed_only else "") + " ORDER BY sort, created_at"
        with self._lock:
            return [_shop(r) for r in self._conn.execute(q)]

    def shop(self, shop_id: str) -> dict | None:
        with self._lock:
            return _shop(self._conn.execute("SELECT * FROM shops WHERE id = ?", (shop_id,)).fetchone())

    def shop_by_token(self, token: str) -> dict | None:
        if not token:
            return None
        with self._lock:
            return _shop(self._conn.execute("SELECT * FROM shops WHERE token_hash = ?", (hash_token(token),)).fetchone())

    def create_shop(self, shop_id: str, name: str, **fields) -> tuple[dict, str]:
        """Returns (shop, dashboard password). The password is only ever available here."""
        token = secrets.token_urlsafe(12)
        vals = {"tagline": "", "line_user_id": "", "delivery_fee": 30, "allow_cod": 1, "online_pay": 0, "listed": 1,
                "open": 1, "active": 1, "sort": 0, **{k: v for k, v in fields.items() if k in SHOP_FIELDS and v is not None}}
        with self._lock:
            self._conn.execute(
                "INSERT INTO shops (id,name,tagline,token_hash,line_user_id,delivery_fee,allow_cod,online_pay,listed,"
                "open,active,sort,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (shop_id, name, vals["tagline"], hash_token(token), vals["line_user_id"], vals["delivery_fee"],
                 vals["allow_cod"], vals["online_pay"], vals["listed"], vals["open"], vals["active"], vals["sort"],
                 now().isoformat()))
            self._conn.commit()
        return self.shop(shop_id), token

    def update_shop(self, shop_id: str, patch: dict) -> dict | None:
        patch = {k: v for k, v in patch.items() if k in SHOP_FIELDS and v is not None}
        if patch:
            with self._lock:
                self._conn.execute(f"UPDATE shops SET {','.join(f'{k} = ?' for k in patch)} WHERE id = ?",
                                   (*patch.values(), shop_id))
                self._conn.commit()
        return self.shop(shop_id)

    def reset_shop_token(self, shop_id: str) -> str | None:
        token = secrets.token_urlsafe(12)
        with self._lock:
            cur = self._conn.execute("UPDATE shops SET token_hash = ? WHERE id = ?", (hash_token(token), shop_id))
            self._conn.commit()
        return token if cur.rowcount == 1 else None

    def adopt_legacy_rows(self, shop_id: str) -> None:
        """Rows written by the one-shop version have no shop: give them to `shop_id` (ids get its prefix)."""
        with self._lock:
            for table in ("menu_items", "extras"):
                self._conn.execute(f"UPDATE {table} SET id = ? || '.' || id, shop_id = ? WHERE shop_id = ''",
                                   (shop_id, shop_id))
            self._conn.execute("UPDATE orders SET shop_id = ? WHERE shop_id = ''", (shop_id,))
            self._conn.commit()

    # ---- menu --------------------------------------------------------
    def menu(self, shop_id: str, include_hidden: bool = False) -> list[dict]:
        q = "SELECT * FROM menu_items WHERE shop_id = ?" + ("" if include_hidden else " AND active = 1") + \
            " ORDER BY sort, rowid"
        with self._lock:
            return [dict(r) for r in self._conn.execute(q, (shop_id,))]

    def menu_item(self, item_id: str) -> dict | None:
        with self._lock:
            r = self._conn.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,)).fetchone()
        return dict(r) if r else None

    def upsert_item(self, item: dict) -> dict:
        cols = ("id", "shop_id", "name", "description", "price", "category", "kind", "img_url", "tag", "prep_min",
                "available", "active", "sort")
        with self._lock:
            cur = self._conn.execute("SELECT * FROM menu_items WHERE id = ?", (item["id"],)).fetchone()
            merged = {**(dict(cur) if cur else {"description": "", "category": "main", "kind": "rice", "img_url": "",
                                                "tag": "", "prep_min": 15, "available": 1, "active": 1,
                                                "sort": 0}), **item}
            self._conn.execute(
                f"INSERT OR REPLACE INTO menu_items ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                [merged[c] for c in cols])
            self._conn.commit()
        return self.menu_item(item["id"])

    def extras(self, shop_id: str, include_hidden: bool = False) -> list[dict]:
        q = "SELECT * FROM extras WHERE shop_id = ?" + ("" if include_hidden else " AND available = 1") + \
            " ORDER BY sort, rowid"
        with self._lock:
            return [dict(r) for r in self._conn.execute(q, (shop_id,))]

    def upsert_extra(self, extra: dict) -> None:
        with self._lock:
            cur = self._conn.execute("SELECT * FROM extras WHERE id = ?", (extra["id"],)).fetchone()
            merged = {**(dict(cur) if cur else {"available": 1, "sort": 0}), **extra}
            self._conn.execute("INSERT OR REPLACE INTO extras (id,shop_id,label,price,available,sort) VALUES (?,?,?,?,?,?)",
                               (merged["id"], merged["shop_id"], merged["label"], merged["price"], merged["available"],
                                merged["sort"]))
            self._conn.commit()

    # ---- customers ---------------------------------------------------
    def customer(self, user_id: str, name: str = "") -> dict:
        with self._lock:
            r = self._conn.execute("SELECT * FROM customers WHERE line_user_id = ?", (user_id,)).fetchone()
            if r is None:
                self._conn.execute("INSERT INTO customers (line_user_id, display_name, created_at) VALUES (?,?,?)",
                                   (user_id, name, now().isoformat()))
                self._conn.commit()
                r = self._conn.execute("SELECT * FROM customers WHERE line_user_id = ?", (user_id,)).fetchone()
            elif name and r["display_name"] != name:
                self._conn.execute("UPDATE customers SET display_name = ? WHERE line_user_id = ?", (name, user_id))
                self._conn.commit()
                r = self._conn.execute("SELECT * FROM customers WHERE line_user_id = ?", (user_id,)).fetchone()
            return dict(r)

    def remember_contact(self, user_id: str, address: str, phone: str) -> None:
        with self._lock:
            self._conn.execute("UPDATE customers SET address = ?, phone = ? WHERE line_user_id = ?",
                               (address, phone, user_id))
            self._conn.commit()

    def add_points(self, user_id: str, delta: int) -> None:
        with self._lock:
            self._conn.execute("UPDATE customers SET points = MAX(0, points + ?) WHERE line_user_id = ?",
                               (delta, user_id))
            self._conn.commit()

    # ---- orders ------------------------------------------------------
    def create_order(self, o: dict) -> dict:
        """Insert an order and, in the same transaction, take the redeemed points from the customer.
        Returns None if the customer no longer has enough points."""
        ts = now().isoformat()
        with self._lock:
            if o["points_used"]:
                cur = self._conn.execute(
                    "UPDATE customers SET points = points - ? WHERE line_user_id = ? AND points >= ?",
                    (o["points_used"], o["line_user_id"], o["points_used"]))
                if cur.rowcount != 1:
                    self._conn.rollback()
                    return None
            for _ in range(20):
                oid = "A" + str(secrets.randbelow(9000) + 1000)
                if not self._conn.execute("SELECT 1 FROM orders WHERE id = ?", (oid,)).fetchone():
                    break
            else:  # four-digit codes exhausted: fall back to a longer one
                oid = "A" + secrets.token_hex(4).upper()
            self._conn.execute(
                "INSERT INTO orders (id,shop_id,line_user_id,display_name,created_at,updated_at,mode,address,table_no,"
                "phone,note,items,food_total,fee,points_used,discount,total,pay_method,pay_status,status,token) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (oid, o["shop_id"], o["line_user_id"], o["display_name"], ts, ts, o["mode"], o["address"], o["table_no"],
                 o["phone"], o["note"], json.dumps(o["items"], ensure_ascii=False), o["food_total"], o["fee"],
                 o["points_used"], o["discount"], o["total"], o["pay_method"], o["pay_status"], o["status"],
                 secrets.token_urlsafe(16)))
            self._conn.commit()
        return self.order(oid)

    def order(self, order_id: str | None = None, *, token: str | None = None, charge_id: str | None = None) -> dict | None:
        col, val = (("id", order_id) if order_id else ("token", token) if token else ("charge_id", charge_id))
        with self._lock:
            r = self._conn.execute(f"SELECT * FROM orders WHERE {col} = ?", (val,)).fetchone()
        return _order(r)

    def user_orders(self, user_id: str, limit: int = 20) -> list[dict]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM orders WHERE line_user_id = ? ORDER BY created_at DESC LIMIT ?",
                                      (user_id, limit)).fetchall()
        return [_order(r) for r in rows]

    def orders_by_status(self, statuses: tuple[str, ...], limit: int = 100, shop_id: str | None = None) -> list[dict]:
        marks = ",".join("?" * len(statuses))
        where, args = (" AND shop_id = ?", [shop_id]) if shop_id else ("", [])
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM orders WHERE status IN ({marks}){where} ORDER BY created_at LIMIT ?",
                (*statuses, *args, limit)).fetchall()
        return [_order(r) for r in rows]

    def recent_orders(self, limit: int = 50, shop_id: str | None = None) -> list[dict]:
        where, args = ("WHERE shop_id = ? ", [shop_id]) if shop_id else ("", [])
        with self._lock:
            rows = self._conn.execute(f"SELECT * FROM orders {where}ORDER BY created_at DESC LIMIT ?",
                                      (*args, limit)).fetchall()
        return [_order(r) for r in rows]

    def attach_charge(self, order_id: str, charge_id: str, qr_uri: str | None) -> None:
        with self._lock:
            self._conn.execute("UPDATE orders SET charge_id = ?, qr_uri = ? WHERE id = ?", (charge_id, qr_uri, order_id))
            self._conn.commit()

    def pending_payment_orders(self, max_age_hours: int = 24) -> list[dict]:
        since = (now() - timedelta(hours=max_age_hours)).isoformat()
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM orders WHERE status = 'awaiting_payment' AND created_at > ?", (since,)).fetchall()
        return [_order(r) for r in rows]

    def mark_paid(self, order_id: str) -> bool:
        """awaiting_payment -> new. True only for the call that made the change (webhooks repeat)."""
        with self._lock:
            cur = self._conn.execute(
                "UPDATE orders SET status = 'new', pay_status = 'paid', updated_at = ? "
                "WHERE id = ? AND status = 'awaiting_payment'", (now().isoformat(), order_id))
            self._conn.commit()
            return cur.rowcount == 1

    def cancel(self, order_id: str, pay_status: str | None = None) -> bool:
        """Cancel an order that is not finished and give back any redeemed points. True if it changed."""
        with self._lock:
            r = self._conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            if r is None or r["status"] in ("done", "cancelled"):
                return False
            self._conn.execute("UPDATE orders SET status = 'cancelled', pay_status = ?, updated_at = ? WHERE id = ?",
                               (pay_status or r["pay_status"], now().isoformat(), order_id))
            if r["points_used"]:
                self._conn.execute("UPDATE customers SET points = points + ? WHERE line_user_id = ?",
                                   (r["points_used"], r["line_user_id"]))
            self._conn.commit()
            return True

    def advance(self, order_id: str, new_status: str, earn_rate: int) -> dict | None:
        """Move an order forward (shop action). Reaching 'done' credits points once.
        Returns the updated order, or None when the move is not allowed."""
        order_of = {"new": 1, "cooking": 2, "delivering": 3, "done": 4}
        with self._lock:
            r = self._conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            if r is None or r["status"] not in order_of or new_status not in order_of:
                return None
            if order_of[new_status] <= order_of[r["status"]]:
                return None
            earned = r["total"] // earn_rate if new_status == "done" else 0
            pay_status = "paid" if new_status == "done" and r["pay_status"] == "cod" else r["pay_status"]
            self._conn.execute(
                "UPDATE orders SET status = ?, pay_status = ?, points_earned = ?, updated_at = ? WHERE id = ?",
                (new_status, pay_status, earned, now().isoformat(), order_id))
            if earned:
                self._conn.execute("UPDATE customers SET points = points + ? WHERE line_user_id = ?",
                                   (earned, r["line_user_id"]))
            self._conn.commit()
        return self.order(order_id)

    def stats(self, shop_id: str | None = None) -> dict:
        sf, args = (" AND shop_id = ?", [shop_id]) if shop_id else ("", [])
        today = datetime.now(timezone(timedelta(hours=7))).replace(hour=0, minute=0, second=0, microsecond=0)
        since = today.astimezone(timezone.utc).isoformat()
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) n, COALESCE(SUM(total),0) s FROM orders WHERE created_at >= ? "
                f"AND status NOT IN ('cancelled','awaiting_payment'){sf}", (since, *args)).fetchone()
            active = self._conn.execute(
                f"SELECT COUNT(*) FROM orders WHERE status IN ('new','cooking','delivering'){sf}", args).fetchone()[0]
        return {"orders_today": row["n"], "sales_today": row["s"], "active_orders": active}


def _shop(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    d.pop("token_hash", None)
    return d


def _order(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    d["items"] = json.loads(d["items"])
    return d
