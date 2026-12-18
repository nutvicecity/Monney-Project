"""SQLite storage for users, subscriptions and usage stats."""

import hashlib
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    line_user_id   TEXT PRIMARY KEY,
    created_at     TEXT NOT NULL,
    trial_ends_at  TEXT NOT NULL,
    paid_until     TEXT
);
CREATE TABLE IF NOT EXISTS generations (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    line_user_id   TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    kind           TEXT NOT NULL,          -- 'text' or 'image'
    input_tokens   INTEGER NOT NULL DEFAULT 0,
    output_tokens  INTEGER NOT NULL DEFAULT 0,
    ok             INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS payments (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    line_user_id   TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    amount_thb     INTEGER NOT NULL,
    months         INTEGER NOT NULL,
    note           TEXT,
    charge_id      TEXT                    -- Omise charge id; NULL for manual activations
);
CREATE TABLE IF NOT EXISTS charges (
    charge_id      TEXT PRIMARY KEY,       -- Omise charge id (chrg_...)
    token          TEXT NOT NULL UNIQUE,   -- random id used in the public /pay/<token> link
    line_user_id   TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    amount_thb     INTEGER NOT NULL,
    months         INTEGER NOT NULL,
    qr_uri         TEXT,
    status         TEXT NOT NULL DEFAULT 'pending'
);
CREATE TABLE IF NOT EXISTS partners (
    code           TEXT PRIMARY KEY,       -- upper-case, typed by customers: "โค้ด KRUPLOY"
    name           TEXT NOT NULL,
    commission_pct INTEGER NOT NULL,
    created_at     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS web_codes (
    code           TEXT PRIMARY KEY,       -- shown on the website after a web checkout is paid
    charge_id      TEXT NOT NULL UNIQUE,   -- the Omise charge that paid for it
    amount_thb     INTEGER NOT NULL,
    months         INTEGER NOT NULL,
    created_at     TEXT NOT NULL,
    redeemed_by    TEXT,                   -- LINE user who sent the code to the bot
    redeemed_at    TEXT
);
CREATE TABLE IF NOT EXISTS slips (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    line_user_id   TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    message_id     TEXT NOT NULL,
    resolved       INTEGER NOT NULL DEFAULT 0
);
"""


# Web-order codes: no 0/O/1/I so they can be read off a screen and typed without mistakes.
WEB_CODE_PREFIX = "PAY"
WEB_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def now() -> datetime:
    return datetime.now(timezone.utc)


def _parse(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


class Database:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            cols = {r["name"] for r in self._conn.execute("PRAGMA table_info(payments)")}
            if "charge_id" not in cols:  # databases created before Omise support
                self._conn.execute("ALTER TABLE payments ADD COLUMN charge_id TEXT")
            self._conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS payments_charge_id ON payments(charge_id)"
                " WHERE charge_id IS NOT NULL"
            )
            # Growth features (referrals, partners, reminders, acquisition source)
            ucols = {r["name"] for r in self._conn.execute("PRAGMA table_info(users)")}
            for col, ddl in (("referral_code", "TEXT"), ("referred_by", "TEXT"), ("source", "TEXT"),
                             ("reminder_stage", "INTEGER NOT NULL DEFAULT 0"),
                             ("renewal_reminded_for", "TEXT"),
                             ("referral_rewarded", "INTEGER NOT NULL DEFAULT 0"),
                             ("agent", "TEXT")):      # the partner at the top of this customer's referral chain
                if col not in ucols:
                    self._conn.execute(f"ALTER TABLE users ADD COLUMN {col} {ddl}")
            pcols = {r["name"] for r in self._conn.execute("PRAGMA table_info(partners)")}
            for col, ddl in (("rate_thb", "INTEGER"), ("paid_thb", "INTEGER NOT NULL DEFAULT 0"),
                             ("token_hash", "TEXT")):   # password for the partner's own /partner page
                if col not in pcols:   # rate_thb: fixed baht per paid 30 days; NULL = the older %-of-revenue partner
                    self._conn.execute(f"ALTER TABLE partners ADD COLUMN {col} {ddl}")
            self._conn.execute("UPDATE users SET agent = referred_by WHERE agent IS NULL AND referred_by IN "
                               "(SELECT code FROM partners)")
            while self._conn.execute(           # customers who came from a friend inherit the friend's partner
                    "UPDATE users SET agent = (SELECT r.agent FROM users r WHERE r.referral_code = users.referred_by) "
                    "WHERE agent IS NULL AND referred_by IS NOT NULL AND "
                    "(SELECT r.agent FROM users r WHERE r.referral_code = users.referred_by) IS NOT NULL").rowcount:
                pass
            self._conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS users_referral_code ON users(referral_code)"
                " WHERE referral_code IS NOT NULL"
            )
            self._conn.commit()

    # ---- users -------------------------------------------------------
    def get_or_create_user(self, user_id: str, trial_days: int) -> sqlite3.Row:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM users WHERE line_user_id = ?", (user_id,)
            ).fetchone()
            if row is None:
                created = now()
                self._conn.execute(
                    "INSERT INTO users (line_user_id, created_at, trial_ends_at) VALUES (?, ?, ?)",
                    (user_id, created.isoformat(), (created + timedelta(days=trial_days)).isoformat()),
                )
                self._conn.commit()
                row = self._conn.execute(
                    "SELECT * FROM users WHERE line_user_id = ?", (user_id,)
                ).fetchone()
            return row

    def snapshot(self) -> bytes:
        """A consistent copy of the whole database as one SQLite file (for moving servers / backups)."""
        import os
        import tempfile
        fd, tmp = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            dst = sqlite3.connect(tmp)
            with self._lock:
                self._conn.backup(dst)
            dst.close()
            return Path(tmp).read_bytes()
        finally:
            os.unlink(tmp)

    def access_status(self, user_id: str, trial_days: int) -> tuple[str, datetime | None]:
        """Return ('paid'|'trial'|'expired', access_end)."""
        row = self.get_or_create_user(user_id, trial_days)
        t = now()
        paid_until = _parse(row["paid_until"])
        if paid_until and paid_until > t:
            return "paid", paid_until
        trial_end = _parse(row["trial_ends_at"])
        if trial_end and trial_end > t:
            return "trial", trial_end
        return "expired", paid_until or trial_end

    def add_paid_months(self, user_id: str, months: int, amount_thb: int, note: str = "",
                        trial_days: int = 0, charge_id: str | None = None) -> datetime | None:
        """Extend a subscription from today or the current end date, whichever is later.

        With a charge_id the call is idempotent: a charge that was already recorded
        returns None and changes nothing (Omise may deliver a webhook more than once).
        """
        self.get_or_create_user(user_id, trial_days)
        with self._lock:
            if charge_id and self._conn.execute(
                "SELECT 1 FROM payments WHERE charge_id = ?", (charge_id,)
            ).fetchone():
                return None
            row = self._conn.execute(
                "SELECT paid_until FROM users WHERE line_user_id = ?", (user_id,)
            ).fetchone()
            current = _parse(row["paid_until"])
            start = max(current, now()) if current else now()
            new_end = start + timedelta(days=30 * months)
            self._conn.execute(
                "UPDATE users SET paid_until = ? WHERE line_user_id = ?",
                (new_end.isoformat(), user_id),
            )
            self._conn.execute(
                "UPDATE slips SET resolved = 1 WHERE line_user_id = ?", (user_id,)
            )
            self._conn.execute(
                "INSERT INTO payments (line_user_id, created_at, amount_thb, months, note, charge_id)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, now().isoformat(), amount_thb, months, note, charge_id),
            )
            if charge_id:
                self._conn.execute(
                    "UPDATE charges SET status = 'successful' WHERE charge_id = ?", (charge_id,)
                )
            self._conn.commit()
        return new_end

    # ---- Omise charges -----------------------------------------------
    def add_charge(self, charge_id: str, token: str, user_id: str, amount_thb: int, months: int,
                   qr_uri: str | None) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO charges (charge_id, token, line_user_id, created_at, amount_thb, months, qr_uri)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (charge_id, token, user_id, now().isoformat(), amount_thb, months, qr_uri),
            )
            self._conn.commit()

    def get_charge(self, *, token: str | None = None, charge_id: str | None = None) -> dict | None:
        col, val = ("token", token) if token else ("charge_id", charge_id)
        with self._lock:
            row = self._conn.execute(f"SELECT * FROM charges WHERE {col} = ?", (val,)).fetchone()
        return dict(row) if row else None

    def set_charge_status(self, charge_id: str, status: str) -> None:
        with self._lock:
            self._conn.execute("UPDATE charges SET status = ? WHERE charge_id = ?", (status, charge_id))
            self._conn.commit()

    def recent_pending_charge(self, user_id: str, max_age_minutes: int) -> dict | None:
        """Reuse an unpaid QR instead of creating a new charge on every 'สมัคร'."""
        since = (now() - timedelta(minutes=max_age_minutes)).isoformat()
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM charges WHERE line_user_id = ? AND status = 'pending' AND created_at >= ?"
                " ORDER BY created_at DESC LIMIT 1",
                (user_id, since),
            ).fetchone()
        return dict(row) if row else None

    # ---- web checkout: paid on the website, then linked to a LINE user by a code ------
    def web_code_for_charge(self, charge_id: str) -> str | None:
        with self._lock:
            row = self._conn.execute("SELECT code FROM web_codes WHERE charge_id = ?", (charge_id,)).fetchone()
        return row["code"] if row else None

    def complete_web_charge(self, charge_id: str) -> str:
        """Mark a paid web charge successful and return its redeem code (made once)."""
        with self._lock:
            row = self._conn.execute("SELECT code FROM web_codes WHERE charge_id = ?", (charge_id,)).fetchone()
            if row:
                return row["code"]
            charge = self._conn.execute("SELECT * FROM charges WHERE charge_id = ?", (charge_id,)).fetchone()
            while True:
                code = WEB_CODE_PREFIX + "".join(secrets.choice(WEB_CODE_ALPHABET) for _ in range(7))
                if not self._conn.execute("SELECT 1 FROM web_codes WHERE code = ?", (code,)).fetchone():
                    break
            self._conn.execute(
                "INSERT INTO web_codes (code, charge_id, amount_thb, months, created_at) VALUES (?, ?, ?, ?, ?)",
                (code, charge_id, charge["amount_thb"], charge["months"], now().isoformat()),
            )
            self._conn.execute("UPDATE charges SET status = 'successful' WHERE charge_id = ?", (charge_id,))
            self._conn.commit()
        return code

    def redeem_web_code(self, user_id: str, code: str, trial_days: int) -> tuple[str, datetime | None]:
        """Give the LINE user the paid days of a web order. Returns (result, new end date):
        'ok', 'unknown', 'used' (by someone else) or 'mine' (this user already redeemed it)."""
        code = code.upper()
        with self._lock:
            row = self._conn.execute("SELECT * FROM web_codes WHERE code = ?", (code,)).fetchone()
            if row is None:
                return "unknown", None
            if row["redeemed_by"]:
                return ("mine" if row["redeemed_by"] == user_id else "used"), None
            claimed = self._conn.execute(
                "UPDATE web_codes SET redeemed_by = ?, redeemed_at = ? WHERE code = ? AND redeemed_by IS NULL",
                (user_id, now().isoformat(), code),
            ).rowcount
            self._conn.commit()
        if not claimed:
            return "used", None
        end = self.add_paid_months(user_id, row["months"], row["amount_thb"], note="web",
                                   trial_days=trial_days, charge_id=row["charge_id"])
        return "ok", end

    def pending_charges(self, max_age_hours: int = 48) -> list[dict]:
        since = (now() - timedelta(hours=max_age_hours)).isoformat()
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM charges WHERE status = 'pending' AND created_at >= ? ORDER BY created_at",
                (since,),
            ).fetchall()
        return [dict(r) for r in rows]

    def add_slip(self, user_id: str, message_id: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO slips (line_user_id, created_at, message_id) VALUES (?, ?, ?)",
                (user_id, now().isoformat(), message_id),
            )
            self._conn.commit()

    def pending_slips(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT line_user_id, created_at, message_id FROM slips WHERE resolved = 0 ORDER BY id"
            ).fetchall()
        return [dict(r) for r in rows]

    # ---- usage -------------------------------------------------------
    def log_generation(self, user_id: str, kind: str, input_tokens: int, output_tokens: int, ok: bool) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO generations (line_user_id, created_at, kind, input_tokens, output_tokens, ok)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, now().isoformat(), kind, input_tokens, output_tokens, int(ok)),
            )
            self._conn.commit()

    def count_generations_today(self, user_id: str) -> int:
        since = now().replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        with self._lock:
            return self._conn.execute(
                "SELECT COUNT(*) FROM generations WHERE line_user_id = ? AND created_at >= ? AND ok = 1",
                (user_id, since),
            ).fetchone()[0]

    # ---- dashboard ---------------------------------------------------
    def stats(self) -> dict:
        t = now()
        month_start = t.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
        ts = t.isoformat()
        with self._lock:
            q = lambda sql, *a: self._conn.execute(sql, a).fetchone()[0]  # noqa: E731
            return {
                "users_total": q("SELECT COUNT(*) FROM users"),
                "paid_active": q("SELECT COUNT(*) FROM users WHERE paid_until > ?", ts),
                "trial_active": q(
                    "SELECT COUNT(*) FROM users WHERE trial_ends_at > ? AND (paid_until IS NULL OR paid_until <= ?)",
                    ts, ts,
                ),
                "revenue_this_month_thb": q(
                    "SELECT COALESCE(SUM(amount_thb), 0) FROM payments WHERE created_at >= ?", month_start
                ),
                "generations_this_month": q(
                    "SELECT COUNT(*) FROM generations WHERE created_at >= ? AND ok = 1", month_start
                ),
                "failed_generations_this_month": q(
                    "SELECT COUNT(*) FROM generations WHERE created_at >= ? AND ok = 0", month_start
                ),
                "input_tokens_this_month": q(
                    "SELECT COALESCE(SUM(input_tokens), 0) FROM generations WHERE created_at >= ?", month_start
                ),
                "output_tokens_this_month": q(
                    "SELECT COALESCE(SUM(output_tokens), 0) FROM generations WHERE created_at >= ?", month_start
                ),
                "pending_slips": q("SELECT COUNT(*) FROM slips WHERE resolved = 0"),
            }

    # ---- referrals / partners / source --------------------------------
    CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I to avoid typos

    def referral_code(self, user_id: str, trial_days: int) -> str:
        row = self.get_or_create_user(user_id, trial_days)
        if row["referral_code"]:
            return row["referral_code"]
        with self._lock:
            while True:
                code = "".join(secrets.choice(self.CODE_ALPHABET) for _ in range(6))
                taken = self._conn.execute(
                    "SELECT 1 FROM users WHERE referral_code = ? UNION SELECT 1 FROM partners WHERE code = ?",
                    (code, code)).fetchone()
                if not taken:
                    break
            self._conn.execute("UPDATE users SET referral_code = ? WHERE line_user_id = ?", (code, user_id))
            self._conn.commit()
        return code

    def has_paid(self, user_id: str) -> bool:
        with self._lock:
            return self._conn.execute(
                "SELECT 1 FROM payments WHERE line_user_id = ? LIMIT 1", (user_id,)).fetchone() is not None

    def apply_code(self, user_id: str, code: str, bonus_days: int, trial_days: int) -> tuple[str, str | None]:
        """Redeem a friend's referral code or a partner code once, as a new customer.
        Returns (result, referrer_user_id) where result is one of
        ok_friend / ok_partner / not_found / own / already / not_new."""
        code = code.strip().upper()
        row = self.get_or_create_user(user_id, trial_days)
        if row["referred_by"]:
            return "already", None
        if self.has_paid(user_id):
            return "not_new", None
        with self._lock:
            owner = self._conn.execute("SELECT line_user_id FROM users WHERE referral_code = ?", (code,)).fetchone()
            partner = self._conn.execute("SELECT code FROM partners WHERE code = ?", (code,)).fetchone()
            if owner is None and partner is None:
                return "not_found", None
            if owner is not None and owner["line_user_id"] == user_id:
                return "own", None
            kind = "friend" if owner is not None else "partner"
            trial_end = _parse(row["trial_ends_at"])
            new_end = max(trial_end, now()) + timedelta(days=bonus_days)
            agent = code if kind == "partner" else self._conn.execute(     # a friend's customer belongs to the friend's partner
                "SELECT agent FROM users WHERE line_user_id = ?", (owner["line_user_id"],)).fetchone()["agent"]
            self._conn.execute(
                "UPDATE users SET referred_by = ?, agent = ?, trial_ends_at = ?, reminder_stage = 0,"
                " source = COALESCE(source, ?) WHERE line_user_id = ?",
                (code, agent, new_end.isoformat(), "friend" if kind == "friend" else f"partner:{code}", user_id))
            self._conn.commit()
        return f"ok_{kind}", owner["line_user_id"] if owner is not None else None

    def claim_referral_reward(self, user_id: str) -> str | None:
        """After a referred customer's first payment: mark the reward as given (once) and
        return the referring user's ID. Partner referrals earn commission instead."""
        with self._lock:
            row = self._conn.execute(
                "SELECT u.referred_by, u.referral_rewarded, r.line_user_id AS referrer FROM users u"
                " LEFT JOIN users r ON r.referral_code = u.referred_by WHERE u.line_user_id = ?",
                (user_id,)).fetchone()
            if row is None or row["referral_rewarded"] or not row["referrer"]:
                return None
            if self._conn.execute("SELECT COUNT(*) FROM payments WHERE line_user_id = ?", (user_id,)).fetchone()[0] != 1:
                return None
            self._conn.execute("UPDATE users SET referral_rewarded = 1 WHERE line_user_id = ?", (user_id,))
            self._conn.commit()
            return row["referrer"]

    def extend_access(self, user_id: str, days: int, trial_days: int) -> datetime:
        """Give free days: on top of an active subscription, otherwise on the trial."""
        row = self.get_or_create_user(user_id, trial_days)
        t = now()
        paid_until = _parse(row["paid_until"])
        with self._lock:
            if paid_until and paid_until > t:
                end = paid_until + timedelta(days=days)
                self._conn.execute("UPDATE users SET paid_until = ? WHERE line_user_id = ?", (end.isoformat(), user_id))
            else:
                end = max(_parse(row["trial_ends_at"]), t) + timedelta(days=days)
                self._conn.execute("UPDATE users SET trial_ends_at = ?, reminder_stage = 0 WHERE line_user_id = ?",
                                   (end.isoformat(), user_id))
            self._conn.commit()
        return end

    def set_source(self, user_id: str, source: str, trial_days: int) -> bool:
        self.get_or_create_user(user_id, trial_days)
        with self._lock:
            cur = self._conn.execute(
                "UPDATE users SET source = ? WHERE line_user_id = ? AND source IS NULL", (source, user_id))
            self._conn.commit()
            return cur.rowcount == 1

    def add_partner(self, code: str, name: str, commission_pct: int, rate_thb: int | None = None) -> bool:
        """rate_thb: a fixed amount per paid 30 days for every customer in the partner's whole referral chain
        (customers, their friends, those friends' friends...). Without it the partner earns commission_pct of revenue."""
        code = code.strip().upper()
        with self._lock:
            if self._conn.execute("SELECT 1 FROM users WHERE referral_code = ?", (code,)).fetchone():
                return False
            cur = self._conn.execute(
                "INSERT OR IGNORE INTO partners (code, name, commission_pct, rate_thb, created_at) VALUES (?, ?, ?, ?, ?)",
                (code, name, commission_pct, rate_thb, now().isoformat()))
            self._conn.commit()
            return cur.rowcount == 1

    def partner_report(self) -> list[dict]:
        """Per partner, counting the whole chain: signups, paying now, revenue this month, what is earned this month
        and in total, what has been paid out, and what is still owed (fixed-rate partners)."""
        t = now()
        month_start = t.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
        with self._lock:
            rows = self._conn.execute(
                """SELECT p.code, p.name, p.commission_pct, p.rate_thb, p.paid_thb,
                          (SELECT COUNT(*) FROM users u WHERE u.agent = p.code) AS signups,
                          (SELECT COUNT(*) FROM users u WHERE u.agent = p.code AND u.referred_by != p.code) AS via_friends,
                          (SELECT COUNT(*) FROM users u WHERE u.agent = p.code AND u.paid_until > ?) AS paying,
                          (SELECT COALESCE(SUM(pay.amount_thb), 0) FROM payments pay JOIN users u
                             ON u.line_user_id = pay.line_user_id
                           WHERE u.agent = p.code AND pay.created_at >= ?) AS revenue,
                          (SELECT COALESCE(SUM(pay.months), 0) FROM payments pay JOIN users u
                             ON u.line_user_id = pay.line_user_id
                           WHERE u.agent = p.code AND pay.amount_thb > 0 AND pay.created_at >= ?) AS months_now,
                          (SELECT COALESCE(SUM(pay.months), 0) FROM payments pay JOIN users u
                             ON u.line_user_id = pay.line_user_id
                           WHERE u.agent = p.code AND pay.amount_thb > 0) AS months_all
                   FROM partners p ORDER BY p.created_at""", (t.isoformat(), month_start, month_start)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            if r["rate_thb"] is None:
                d["commission"] = r["revenue"] * r["commission_pct"] // 100
                d["earned_total"] = d["owed"] = None
            else:
                d["commission"] = r["months_now"] * r["rate_thb"]      # free/gifted months (amount 0) earn nothing
                d["earned_total"] = r["months_all"] * r["rate_thb"]
                d["owed"] = d["earned_total"] - r["paid_thb"]
            out.append(d)
        return out

    def set_partner_token(self, code: str) -> str | None:
        """New password for the partner's page (the old one stops working). Only ever returned here."""
        token = secrets.token_urlsafe(9)
        with self._lock:
            cur = self._conn.execute("UPDATE partners SET token_hash = ? WHERE code = ?",
                                     (hashlib.sha256(token.encode()).hexdigest(), code.strip().upper()))
            self._conn.commit()
        return token if cur.rowcount == 1 else None

    def partner_summary(self, token: str) -> dict | None:
        """Everything a partner may see about their own chain. Customers are numbered, never named: no LINE ids."""
        if not token:
            return None
        h = hashlib.sha256(token.encode()).hexdigest()
        with self._lock:
            p = self._conn.execute("SELECT code FROM partners WHERE token_hash = ?", (h,)).fetchone()
        if p is None:
            return None
        code = p["code"]
        rep = next(r for r in self.partner_report() if r["code"] == code)
        t = now()
        with self._lock:
            users = self._conn.execute(
                "SELECT u.line_user_id, u.created_at, u.referred_by, u.paid_until, u.trial_ends_at,"
                " (SELECT COALESCE(SUM(pay.months),0) FROM payments pay WHERE pay.line_user_id = u.line_user_id"
                "  AND pay.amount_thb > 0) AS months FROM users u WHERE u.agent = ? ORDER BY u.created_at", (code,)).fetchall()
            by_month = self._conn.execute(
                "SELECT substr(pay.created_at,1,7) AS m, SUM(pay.months) AS months FROM payments pay JOIN users u"
                " ON u.line_user_id = pay.line_user_id WHERE u.agent = ? AND pay.amount_thb > 0"
                " GROUP BY m ORDER BY m DESC LIMIT 12", (code,)).fetchall()
        rate = rep["rate_thb"]
        customers = []
        for i, u in enumerate(users, 1):
            paid, trial = _parse(u["paid_until"]), _parse(u["trial_ends_at"])
            status = "paid" if paid and paid > t else "trial" if trial and trial > t else "expired"
            customers.append({"n": i, "joined": u["created_at"][:10], "via": "code" if u["referred_by"] == code else "friend",
                              "status": status, "months": u["months"], "earned": u["months"] * rate if rate is not None else None})
        return {"code": code, "name": rep["name"], "rate": rate, "pct": rep["commission_pct"],
                "totals": {k: rep[k] for k in ("signups", "via_friends", "paying", "commission", "earned_total", "paid_thb", "owed")},
                "customers": customers,
                "months": [{"month": m["m"], "months": m["months"], "earned": m["months"] * rate if rate is not None else None}
                           for m in by_month]}

    def record_partner_payout(self, code: str, amount: int) -> bool:
        with self._lock:
            cur = self._conn.execute("UPDATE partners SET paid_thb = paid_thb + ? WHERE code = ? AND rate_thb IS NOT NULL",
                                     (amount, code.strip().upper()))
            self._conn.commit()
            return cur.rowcount == 1

    def source_report(self) -> list[dict]:
        """Signups this month and paying customers now, by where customers said they came from."""
        t = now()
        month_start = t.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
        with self._lock:
            rows = self._conn.execute(
                """SELECT COALESCE(CASE WHEN source LIKE 'partner:%' THEN 'partner' ELSE source END, 'unknown')
                          AS src,
                          SUM(created_at >= ?) AS new_this_month,
                          SUM(paid_until > ?) AS paying
                   FROM users GROUP BY src ORDER BY new_this_month DESC""", (month_start, t.isoformat())).fetchall()
        return [dict(r) for r in rows]

    # ---- reminders ---------------------------------------------------
    def due_trial_reminders(self, days_before: int = 2) -> list[tuple[str, int, datetime]]:
        """Never-paid users whose trial ends soon (stage 1) or just ended (stage 2)."""
        t = now()
        out = []
        with self._lock:
            rows = self._conn.execute(
                "SELECT line_user_id, trial_ends_at, reminder_stage FROM users WHERE paid_until IS NULL").fetchall()
        for r in rows:
            end = _parse(r["trial_ends_at"])
            if t < end <= t + timedelta(days=days_before) and r["reminder_stage"] < 1:
                out.append((r["line_user_id"], 1, end))
            elif end <= t < end + timedelta(days=1) and r["reminder_stage"] < 2:
                out.append((r["line_user_id"], 2, end))
        return out

    def mark_trial_reminded(self, user_id: str, stage: int) -> None:
        with self._lock:
            self._conn.execute("UPDATE users SET reminder_stage = ? WHERE line_user_id = ?", (stage, user_id))
            self._conn.commit()

    def due_renewal_reminders(self, days_before: int = 3) -> list[tuple[str, datetime]]:
        """Paying users whose subscription ends within days_before, once per period."""
        t = now()
        with self._lock:
            rows = self._conn.execute(
                "SELECT line_user_id, paid_until, renewal_reminded_for FROM users WHERE paid_until > ? AND paid_until <= ?",
                (t.isoformat(), (t + timedelta(days=days_before)).isoformat())).fetchall()
        return [(r["line_user_id"], _parse(r["paid_until"])) for r in rows
                if r["renewal_reminded_for"] != r["paid_until"]]

    def mark_renewal_reminded(self, user_id: str) -> None:
        with self._lock:
            self._conn.execute("UPDATE users SET renewal_reminded_for = paid_until WHERE line_user_id = ?", (user_id,))
            self._conn.commit()
