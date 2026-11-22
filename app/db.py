"""SQLite storage for users, subscriptions and usage stats."""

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
CREATE TABLE IF NOT EXISTS slips (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    line_user_id   TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    message_id     TEXT NOT NULL,
    resolved       INTEGER NOT NULL DEFAULT 0
);
"""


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
