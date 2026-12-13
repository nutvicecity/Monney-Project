"""SQLite storage for the food-ordering app: menu, orders, customers' points."""

import hashlib
import re
import json
import secrets
import sqlite3
import threading
from datetime import date, datetime, timedelta, timezone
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
CREATE TABLE IF NOT EXISTS riders (
    line_user_id TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    phone        TEXT NOT NULL,
    approved     INTEGER NOT NULL DEFAULT 0,      -- the platform owner approves every rider (they see addresses)
    active       INTEGER NOT NULL DEFAULT 1,
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS agents (                -- salespeople who bring shops and earn a share of each paid month
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    token_hash   TEXT NOT NULL UNIQUE,
    line_user_id TEXT NOT NULL DEFAULT '',
    rate         INTEGER NOT NULL DEFAULT 99,      -- baht per 30 paid days
    active       INTEGER NOT NULL DEFAULT 1,
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS commissions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id   TEXT NOT NULL,
    shop_id    TEXT NOT NULL,
    amount     INTEGER NOT NULL,
    days       INTEGER NOT NULL,
    until      TEXT NOT NULL,                      -- the shop's paid-until date after this payment
    created_at TEXT NOT NULL,
    voided     INTEGER NOT NULL DEFAULT 0,         -- the owner cancelled it (e.g. renewed by mistake)
    paid_out   INTEGER NOT NULL DEFAULT 0,         -- the owner has transferred it to the agent
    paid_at    TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS commissions_agent ON commissions(agent_id, paid_out);
CREATE TABLE IF NOT EXISTS payments (              -- "I transferred" notices from shops, confirmed by the owner
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    shop_id    TEXT NOT NULL,
    amount     INTEGER NOT NULL,
    note       TEXT NOT NULL DEFAULT '',
    status     TEXT NOT NULL DEFAULT 'pending',    -- pending | confirmed | rejected
    created_at TEXT NOT NULL,
    decided_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS applications (          -- new shops that came through a referral link; the owner approves them
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL,
    note       TEXT NOT NULL DEFAULT '',
    ref_shop   TEXT NOT NULL DEFAULT '',            -- the shop that shared the link ('' = a salesperson's own link)
    agent_id   TEXT NOT NULL DEFAULT '',            -- the salesperson at the top of the chain: gets the share for good
    status     TEXT NOT NULL DEFAULT 'pending',     -- pending | approved | rejected
    shop_id    TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    decided_at TEXT NOT NULL DEFAULT ''
);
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
               "sort", "paid_until", "plan_kind", "delivery_by", "address", "phone", "agent_id", "referred_by")
# columns added after the first release: (table, column, DDL) -- applied to existing databases on start
MIGRATIONS = [
    ("menu_items", "shop_id", "TEXT NOT NULL DEFAULT ''"), ("extras", "shop_id", "TEXT NOT NULL DEFAULT ''"),
    ("orders", "shop_id", "TEXT NOT NULL DEFAULT ''"), ("orders", "dispatch", "TEXT NOT NULL DEFAULT ''"),
    ("orders", "rider_id", "TEXT NOT NULL DEFAULT ''"),
    ("shops", "pw_hash", "TEXT NOT NULL DEFAULT ''"),     # a password the shop chose itself (scrypt); '' = random one only
    ("shops", "listed", "INTEGER NOT NULL DEFAULT 1"), ("shops", "paid_until", "TEXT NOT NULL DEFAULT ''"),
    ("shops", "plan_kind", "TEXT NOT NULL DEFAULT ''"), ("shops", "remind_sent", "TEXT NOT NULL DEFAULT ''"),
    ("shops", "delivery_by", "TEXT NOT NULL DEFAULT 'shop'"), ("shops", "address", "TEXT NOT NULL DEFAULT ''"),
    ("shops", "phone", "TEXT NOT NULL DEFAULT ''"), ("shops", "agent_id", "TEXT NOT NULL DEFAULT ''"),
    ("shops", "referred_by", "TEXT NOT NULL DEFAULT ''"),
]


def today_th() -> date:
    return datetime.now(timezone(timedelta(hours=7))).date()


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def make_password(pw: str) -> str:
    """A password a person chose: salted scrypt (slow on purpose, unlike the long random tokens)."""
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${h.hex()}"


def check_password(pw: str, stored: str) -> bool:
    try:
        kind, salt, h = stored.split("$")
    except ValueError:
        return False
    if kind != "scrypt":
        return False
    got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return secrets.compare_digest(got.hex(), h)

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
            for table, col, ddl in MIGRATIONS:  # databases written by earlier versions
                cols = {r["name"] for r in self._conn.execute(f"PRAGMA table_info({table})")}
                if col not in cols:
                    self._conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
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
                "open": 1, "active": 1, "sort": 0, "paid_until": "", "plan_kind": "", "delivery_by": "shop",
                "address": "", "phone": "", "agent_id": "", "referred_by": "", **{k: v for k, v in fields.items() if k in SHOP_FIELDS and v is not None}}
        with self._lock:
            self._conn.execute(
                "INSERT INTO shops (id,name,tagline,token_hash,line_user_id,delivery_fee,allow_cod,online_pay,listed,"
                "open,active,sort,paid_until,plan_kind,delivery_by,address,phone,agent_id,referred_by,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (shop_id, name, vals["tagline"], hash_token(token), vals["line_user_id"], vals["delivery_fee"],
                 vals["allow_cod"], vals["online_pay"], vals["listed"], vals["open"], vals["active"], vals["sort"],
                 vals["paid_until"], vals["plan_kind"], vals["delivery_by"], vals["address"], vals["phone"],
                 vals["agent_id"], vals["referred_by"], now().isoformat()))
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

    def delete_shop(self, shop_id: str) -> bool:
        """Remove a shop with its menu, extras and payment notices. Past orders and commission rows stay (they are
        the money history); they just show no shop name any more. Referral links to it stop working."""
        with self._lock:
            for table in ("menu_items", "extras", "payments"):
                self._conn.execute(f"DELETE FROM {table} WHERE shop_id = ?", (shop_id,))
            cur = self._conn.execute("DELETE FROM shops WHERE id = ?", (shop_id,))
            self._conn.commit()
            return cur.rowcount == 1

    def shop_secrets(self, shop_id: str) -> tuple[str, str] | None:
        """(token_hash, pw_hash) -- for checking a password, never sent anywhere."""
        with self._lock:
            r = self._conn.execute("SELECT token_hash, pw_hash FROM shops WHERE id = ?", (shop_id,)).fetchone()
        return (r["token_hash"], r["pw_hash"]) if r else None

    def set_shop_password(self, shop_id: str, pw: str) -> None:
        """The shop's own password replaces the random one (which stops working)."""
        with self._lock:
            self._conn.execute("UPDATE shops SET pw_hash = ?, token_hash = ? WHERE id = ?",
                               (make_password(pw), hash_token(secrets.token_urlsafe(24)), shop_id))
            self._conn.commit()

    def reset_shop_token(self, shop_id: str) -> str | None:
        """The owner's reset: a new random password, and the shop's own one (if any) is dropped."""
        token = secrets.token_urlsafe(12)
        with self._lock:
            cur = self._conn.execute("UPDATE shops SET token_hash = ?, pw_hash = '' WHERE id = ?", (hash_token(token), shop_id))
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

    # ---- subscription --------------------------------------------------
    def start_trial(self, shop_id: str, days: int) -> bool:
        """The free month starts with the shop's first confirmed order. True only for the call that started it."""
        until = (today_th() + timedelta(days=days)).isoformat()
        with self._lock:
            cur = self._conn.execute("UPDATE shops SET paid_until = ?, plan_kind = 'trial' "
                                     "WHERE id = ? AND paid_until = ''", (until, shop_id))
            self._conn.commit()
            return cur.rowcount == 1

    def renew_shop(self, shop_id: str, days: int) -> tuple[dict, dict | None] | None:
        """Add `days` after the current end date (or from today if it already ran out).
        Returns (shop, commission) -- the commission row is made in the same transaction when the shop has
        an active agent, so a renewal and the salesperson's share can never get out of step."""
        with self._lock:
            r = self._conn.execute("SELECT paid_until, agent_id FROM shops WHERE id = ?", (shop_id,)).fetchone()
            if r is None:
                return None
            base = max(today_th(), date.fromisoformat(r["paid_until"]) if r["paid_until"] else today_th())
            until = (base + timedelta(days=days)).isoformat()
            self._conn.execute("UPDATE shops SET paid_until = ?, plan_kind = 'paid', remind_sent = '' WHERE id = ?",
                               (until, shop_id))
            commission = None
            agent = self._conn.execute("SELECT * FROM agents WHERE id = ? AND active = 1",
                                       (r["agent_id"],)).fetchone() if r["agent_id"] else None
            if agent:
                amount = round(agent["rate"] * days / 30)
                cur = self._conn.execute(
                    "INSERT INTO commissions (agent_id,shop_id,amount,days,until,created_at) VALUES (?,?,?,?,?,?)",
                    (agent["id"], shop_id, amount, days, until, now().isoformat()))
                commission = {"id": cur.lastrowid, "agent_id": agent["id"], "amount": amount, "days": days}
            self._conn.commit()
        return self.shop(shop_id), commission

    # ---- sales agents ----------------------------------------------------
    def agents(self) -> list[dict]:
        with self._lock:
            rows = [_agent(r) for r in self._conn.execute("SELECT * FROM agents ORDER BY created_at")]
        for a in rows:
            a.update(self.agent_totals(a["id"]))
        return rows

    def agent(self, agent_id: str) -> dict | None:
        with self._lock:
            return _agent(self._conn.execute("SELECT * FROM agents WHERE id = ?", (agent_id,)).fetchone())

    def agent_by_token(self, token: str) -> dict | None:
        if not token:
            return None
        with self._lock:
            return _agent(self._conn.execute("SELECT * FROM agents WHERE token_hash = ?", (hash_token(token),)).fetchone())

    def create_agent(self, agent_id: str, name: str, rate: int = 99, line_user_id: str = "") -> tuple[dict, str]:
        token = secrets.token_urlsafe(12)
        with self._lock:
            self._conn.execute("INSERT INTO agents (id,name,token_hash,line_user_id,rate,created_at) VALUES (?,?,?,?,?,?)",
                               (agent_id, name, hash_token(token), line_user_id, rate, now().isoformat()))
            self._conn.commit()
        return self.agent(agent_id), token

    def update_agent(self, agent_id: str, patch: dict) -> dict | None:
        patch = {k: v for k, v in patch.items() if k in ("name", "line_user_id", "rate", "active") and v is not None}
        if patch:
            with self._lock:
                self._conn.execute(f"UPDATE agents SET {','.join(f'{k} = ?' for k in patch)} WHERE id = ?",
                                   (*patch.values(), agent_id))
                self._conn.commit()
        return self.agent(agent_id)

    def reset_agent_token(self, agent_id: str) -> str | None:
        token = secrets.token_urlsafe(12)
        with self._lock:
            cur = self._conn.execute("UPDATE agents SET token_hash = ? WHERE id = ?", (hash_token(token), agent_id))
            self._conn.commit()
        return token if cur.rowcount == 1 else None

    def agent_totals(self, agent_id: str) -> dict:
        with self._lock:
            owed, paid, n = self._conn.execute(
                "SELECT COALESCE(SUM(CASE WHEN paid_out = 0 THEN amount END),0), "
                "COALESCE(SUM(CASE WHEN paid_out = 1 THEN amount END),0), COUNT(*) "
                "FROM commissions WHERE agent_id = ? AND voided = 0", (agent_id,)).fetchone()
            shops = self._conn.execute("SELECT COUNT(*) FROM shops WHERE agent_id = ?", (agent_id,)).fetchone()[0]
        return {"owed": owed, "paid_out": paid, "payments": n, "shops": shops}

    def commissions(self, agent_id: str, limit: int = 100) -> list[dict]:
        with self._lock:
            rows = self._conn.execute("SELECT c.*, COALESCE(s.name, c.shop_id) AS shop_name FROM commissions c "
                                      "LEFT JOIN shops s ON s.id = c.shop_id WHERE c.agent_id = ? "
                                      "ORDER BY c.id DESC LIMIT ?", (agent_id, limit)).fetchall()
        return [dict(r) for r in rows]

    def agent_shops(self, agent_id: str) -> list[dict]:
        with self._lock:
            return [_shop(r) for r in self._conn.execute("SELECT * FROM shops WHERE agent_id = ? ORDER BY created_at",
                                                        (agent_id,))]

    def void_commission(self, commission_id: int) -> bool:
        """Cancel a share that was recorded by mistake. Not possible once it has been paid out."""
        with self._lock:
            cur = self._conn.execute("UPDATE commissions SET voided = 1 WHERE id = ? AND voided = 0 AND paid_out = 0",
                                     (commission_id,))
            self._conn.commit()
            return cur.rowcount == 1

    def pay_out(self, agent_id: str) -> int:
        """Mark everything owed as transferred. Returns the amount."""
        with self._lock:
            amount = self._conn.execute("SELECT COALESCE(SUM(amount),0) FROM commissions WHERE agent_id = ? "
                                        "AND paid_out = 0 AND voided = 0", (agent_id,)).fetchone()[0]
            self._conn.execute("UPDATE commissions SET paid_out = 1, paid_at = ? WHERE agent_id = ? "
                               "AND paid_out = 0 AND voided = 0", (now().isoformat(), agent_id))
            self._conn.commit()
        return amount

    # ---- referral applications ---------------------------------------------------
    def add_application(self, name: str, phone: str, ref_shop: str, agent_id: str, note: str = "") -> dict | None:
        """None when this phone number already belongs to a shop or an open/approved application."""
        digits = re.sub(r"\D", "", phone)
        with self._lock:
            for (p,) in (*self._conn.execute("SELECT phone FROM shops"),
                         *self._conn.execute("SELECT phone FROM applications WHERE status != 'rejected'")):
                if re.sub(r"\D", "", p) == digits:
                    return None
            cur = self._conn.execute(
                "INSERT INTO applications (name,phone,note,ref_shop,agent_id,created_at) VALUES (?,?,?,?,?,?)",
                (name, phone, note[:200], ref_shop, agent_id, now().isoformat()))
            self._conn.commit()
            return dict(self._conn.execute("SELECT * FROM applications WHERE id = ?", (cur.lastrowid,)).fetchone())

    def applications(self, status: str = "pending") -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT a.*, COALESCE(s.name, '') AS ref_name FROM applications a LEFT JOIN shops s ON s.id = a.ref_shop "
                "WHERE a.status = ? ORDER BY a.id", (status,)).fetchall()
        return [dict(r) for r in rows]

    def application(self, app_id: int) -> dict | None:
        with self._lock:
            r = self._conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        return dict(r) if r else None

    def decide_application(self, app_id: int, status: str, shop_id: str = "") -> bool:
        with self._lock:
            cur = self._conn.execute("UPDATE applications SET status = ?, shop_id = ?, decided_at = ? "
                                     "WHERE id = ? AND status = 'pending'", (status, shop_id, now().isoformat(), app_id))
            self._conn.commit()
            return cur.rowcount == 1

    def referred_shops(self, shop_id: str) -> list[dict]:
        with self._lock:
            return [_shop(r) for r in self._conn.execute(
                "SELECT * FROM shops WHERE referred_by = ? ORDER BY created_at", (shop_id,))]

    # ---- payment notices (shop says "I transferred"; the owner confirms after seeing the money) ----
    def add_payment(self, shop_id: str, amount: int, note: str) -> tuple[dict, bool]:
        """One open notice per shop: pressing the button twice returns the existing one."""
        with self._lock:
            r = self._conn.execute("SELECT * FROM payments WHERE shop_id = ? AND status = 'pending'", (shop_id,)).fetchone()
            created = r is None
            if created:
                cur = self._conn.execute("INSERT INTO payments (shop_id,amount,note,created_at) VALUES (?,?,?,?)",
                                         (shop_id, amount, note[:200], now().isoformat()))
                self._conn.commit()
                r = self._conn.execute("SELECT * FROM payments WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(r), created

    def payments(self, status: str = "pending", shop_id: str | None = None) -> list[dict]:
        q, args = "SELECT p.*, s.name AS shop_name FROM payments p LEFT JOIN shops s ON s.id = p.shop_id WHERE p.status = ?", [status]
        if shop_id:
            q += " AND p.shop_id = ?"
            args.append(shop_id)
        with self._lock:
            return [dict(r) for r in self._conn.execute(q + " ORDER BY p.id", args)]

    def payment(self, payment_id: int) -> dict | None:
        with self._lock:
            r = self._conn.execute("SELECT * FROM payments WHERE id = ?", (payment_id,)).fetchone()
        return dict(r) if r else None

    def decide_payment(self, payment_id: int, status: str) -> bool:
        """True only for the call that moved it out of 'pending' -- a double tap cannot renew twice."""
        with self._lock:
            cur = self._conn.execute("UPDATE payments SET status = ?, decided_at = ? WHERE id = ? AND status = 'pending'",
                                     (status, now().isoformat(), payment_id))
            self._conn.commit()
            return cur.rowcount == 1

    def reminded(self, shop_id: str) -> str:
        with self._lock:
            r = self._conn.execute("SELECT remind_sent FROM shops WHERE id = ?", (shop_id,)).fetchone()
        return r["remind_sent"] if r else ""

    def clear_reminders(self, shop_id: str) -> None:
        with self._lock:
            self._conn.execute("UPDATE shops SET remind_sent = '' WHERE id = ?", (shop_id,))
            self._conn.commit()

    def mark_reminded(self, shop_id: str, key: str) -> None:
        with self._lock:
            self._conn.execute("UPDATE shops SET remind_sent = remind_sent || ? WHERE id = ?", (f" {key}", shop_id))
            self._conn.commit()

    # ---- key/value (e.g. the riders' LINE group) ------------------------
    def kv_get(self, key: str, default: str = "") -> str:
        with self._lock:
            r = self._conn.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        return r["value"] if r else default

    def kv_set(self, key: str, value: str) -> None:
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO kv (key, value) VALUES (?, ?)", (key, value))
            self._conn.commit()

    # ---- riders and dispatch -------------------------------------------
    def rider(self, uid: str) -> dict | None:
        with self._lock:
            r = self._conn.execute("SELECT * FROM riders WHERE line_user_id = ?", (uid,)).fetchone()
        return dict(r) if r else None

    def riders(self) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._conn.execute("SELECT * FROM riders ORDER BY approved, created_at")]

    def upsert_rider(self, uid: str, name: str, phone: str) -> dict:
        with self._lock:
            if self._conn.execute("SELECT 1 FROM riders WHERE line_user_id = ?", (uid,)).fetchone():
                self._conn.execute("UPDATE riders SET name = ?, phone = ? WHERE line_user_id = ?", (name, phone, uid))
            else:
                self._conn.execute("INSERT INTO riders (line_user_id,name,phone,created_at) VALUES (?,?,?,?)",
                                   (uid, name, phone, now().isoformat()))
            self._conn.commit()
        return self.rider(uid)

    def update_rider(self, uid: str, patch: dict) -> dict | None:
        patch = {k: v for k, v in patch.items() if k in ("approved", "active") and v is not None}
        if patch:
            with self._lock:
                self._conn.execute(f"UPDATE riders SET {','.join(f'{k} = ?' for k in patch)} WHERE line_user_id = ?",
                                   (*patch.values(), uid))
                self._conn.commit()
        return self.rider(uid)

    def call_rider(self, order_id: str) -> bool:
        """The shop asks for a rider: only delivery orders that are being cooked, and only once."""
        with self._lock:
            cur = self._conn.execute(
                "UPDATE orders SET dispatch = 'calling', updated_at = ? WHERE id = ? AND mode = 'delivery' "
                "AND status = 'cooking' AND dispatch = ''", (now().isoformat(), order_id))
            self._conn.commit()
            return cur.rowcount == 1

    def open_jobs(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM orders WHERE dispatch = 'calling' AND status = 'cooking' "
                                      "ORDER BY updated_at").fetchall()
        return [_order(r) for r in rows]

    def rider_jobs(self, uid: str) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM orders WHERE rider_id = ? AND dispatch IN ('claimed','picked') "
                "AND status IN ('cooking','delivering') ORDER BY updated_at", (uid,)).fetchall()
        return [_order(r) for r in rows]

    def claim_job(self, order_id: str, uid: str, max_active: int) -> str:
        """First rider to ask wins. Returns 'ok' | 'taken' | 'busy'."""
        with self._lock:
            busy = self._conn.execute(
                "SELECT COUNT(*) FROM orders WHERE rider_id = ? AND dispatch IN ('claimed','picked') "
                "AND status IN ('cooking','delivering')", (uid,)).fetchone()[0]
            if busy >= max_active:
                return "busy"
            cur = self._conn.execute(
                "UPDATE orders SET dispatch = 'claimed', rider_id = ?, updated_at = ? "
                "WHERE id = ? AND dispatch = 'calling' AND status = 'cooking'", (uid, now().isoformat(), order_id))
            self._conn.commit()
            return "ok" if cur.rowcount == 1 else "taken"

    def release_job(self, order_id: str, uid: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE orders SET dispatch = 'calling', rider_id = '', updated_at = ? "
                "WHERE id = ? AND rider_id = ? AND dispatch = 'claimed' AND status = 'cooking'",
                (now().isoformat(), order_id, uid))
            self._conn.commit()
            return cur.rowcount == 1

    def mark_picked(self, order_id: str, uid: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE orders SET dispatch = 'picked', updated_at = ? WHERE id = ? AND rider_id = ? "
                "AND dispatch = 'claimed' AND status IN ('cooking','delivering')", (now().isoformat(), order_id, uid))
            self._conn.commit()
            return cur.rowcount == 1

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


def _agent(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    d.pop("token_hash", None)
    return d


def _shop(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    d.pop("token_hash", None)
    d["has_own_password"] = bool(d.pop("pw_hash", ""))
    return d


def _order(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    d["items"] = json.loads(d["items"])
    return d
