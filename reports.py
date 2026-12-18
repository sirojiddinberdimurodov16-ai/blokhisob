"""Hisobotlar mantiqi: haftalik ishchi hisobi (oynaga bog'liq emas)."""
from datetime import date, timedelta

import production
import trips
from database import db

WEEKDAYS = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba",
            "Juma", "Shanba", "Yakshanba"]


def _ensure(conn):
    trips._ensure(conn)
    production._ensure(conn)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS pay_settings (
            user_id     INTEGER PRIMARY KEY REFERENCES users(id),
            pay_weekday INTEGER NOT NULL
        )
        """
    )


def get_pay_weekday(user_id):
    """Egasi belgilagan pul berish kuni (0=dushanba ... 6=yakshanba) yoki None."""
    with db() as conn:
        _ensure(conn)
        row = conn.execute(
            "SELECT pay_weekday FROM pay_settings WHERE user_id = ?", (user_id,)
        ).fetchone()
    return row["pay_weekday"] if row else None


def set_pay_weekday(user_id, name):
    if name not in WEEKDAYS:
        return False, "Kunni tanlang."
    with db() as conn:
        _ensure(conn)
        conn.execute(
            "INSERT INTO pay_settings (user_id, pay_weekday) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET pay_weekday = excluded.pay_weekday",
            (user_id, WEEKDAYS.index(name)),
        )
    return True, f"Pul berish kuni saqlandi: {name}."


def period_end(pay_weekday, today=None):
    """Bugunni o'z ichiga olgan haftaning oxirgi kuni (pul beriladigan kun)."""
    today = today or date.today()
    return today + timedelta(days=(pay_weekday - today.weekday()) % 7)


def weekly_report(user_id, end):
    """end sanasida tugaydigan 7 kunlik hisob. (boshlanish, ishchilar, jami) qaytaradi."""
    start = end - timedelta(days=6)
    s, e = start.isoformat(), end.isoformat()

    with db() as conn:
        _ensure(conn)
        prod = {
            r["worker_id"]: r
            for r in conn.execute(
                "SELECT worker_id, COUNT(DISTINCT work_date) AS days, "
                "SUM(amount) AS amt FROM production "
                "WHERE user_id = ? AND work_date BETWEEN ? AND ? GROUP BY worker_id",
                (user_id, s, e),
            )
        }
        load = {
            r["worker_id"]: r["amt"]
            for r in conn.execute(
                "SELECT l.worker_id, SUM(l.amount) AS amt FROM trip_loaders l "
                "JOIN trips t ON t.id = l.trip_id "
                "WHERE t.user_id = ? AND t.trip_date BETWEEN ? AND ? "
                "GROUP BY l.worker_id",
                (user_id, s, e),
            )
        }
        names = {
            r["id"]: r["full_name"]
            for r in conn.execute(
                "SELECT id, full_name FROM workers WHERE user_id = ?", (user_id,)
            )
        }

    rows = []
    for wid in set(prod) | set(load):
        brick = prod[wid]["amt"] if wid in prod else 0
        days = prod[wid]["days"] if wid in prod else 0
        loading = load.get(wid, 0)
        rows.append({
            "name": names.get(wid, "?"),
            "days": days,
            "brick": brick,
            "loading": loading,
            "total": brick + loading,
        })
    rows.sort(key=lambda r: r["name"])

    totals = {
        "brick": sum(r["brick"] for r in rows),
        "loading": sum(r["loading"] for r in rows),
        "total": sum(r["total"] for r in rows),
    }
    return start, rows, totals