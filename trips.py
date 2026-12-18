"""Reyslar mantiqi: yetkazib berish, har bir mahsulot uchun alohida yuklash narxi."""
from datetime import datetime

import orders
from database import db

PRODUCTS = orders.PRODUCTS
DEFAULT_QTY = {"Shlakoblok": 500}


def _ensure(conn):
    orders._ensure(conn)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS trips (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER NOT NULL REFERENCES users(id),
            order_id   INTEGER NOT NULL REFERENCES orders(id),
            trip_date  TEXT NOT NULL,
            driver     TEXT NOT NULL DEFAULT '',
            load_fee   REAL NOT NULL DEFAULT 0,
            delivered  INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(trips)")]
    if "rate" not in cols:
        conn.execute("ALTER TABLE trips ADD COLUMN rate REAL NOT NULL DEFAULT 0")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS trip_items (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            trip_id  INTEGER NOT NULL REFERENCES trips(id),
            product  TEXT NOT NULL,
            quantity INTEGER NOT NULL
        )
        """
    )
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(trip_items)")]
    if "rate" not in cols:
        conn.execute("ALTER TABLE trip_items ADD COLUMN rate REAL NOT NULL DEFAULT 0")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS trip_loaders (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            trip_id   INTEGER NOT NULL REFERENCES trips(id),
            worker_id INTEGER NOT NULL REFERENCES workers(id),
            amount    REAL NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS load_rates (
            user_id INTEGER NOT NULL REFERENCES users(id),
            product TEXT NOT NULL,
            rate    REAL NOT NULL DEFAULT 0,
            PRIMARY KEY (user_id, product)
        )
        """
    )


def _num(text):
    return float(text.replace(" ", "").replace(",", ".") or 0)


def get_load_rates(user_id):
    """{mahsulot: 1 dona yuklash narxi}. Kiritilmagani 0."""
    with db() as conn:
        _ensure(conn)
        rows = conn.execute(
            "SELECT product, rate FROM load_rates WHERE user_id = ?", (user_id,)
        ).fetchall()
    rates = {p: 0 for p in PRODUCTS}
    for r in rows:
        if r["product"] in rates:
            rates[r["product"]] = r["rate"]
    return rates


def parse_rates(rate_texts):
    """{mahsulot: matn} -> (True, {mahsulot: narx}) yoki (False, xabar)."""
    rates = {}
    for product, text in rate_texts.items():
        try:
            rate = _num(text)
        except ValueError:
            return False, f"{product}: narx raqam bo'lishi kerak."
        if rate < 0:
            return False, f"{product}: narx manfiy bo'lmasligi kerak."
        rates[product] = rate
    return True, rates


def set_load_rates(user_id, rate_texts):
    ok, rates = parse_rates(rate_texts)
    if not ok:
        return False, rates
    with db() as conn:
        _ensure(conn)
        for product, rate in rates.items():
            conn.execute(
                "INSERT INTO load_rates (user_id, product, rate) VALUES (?, ?, ?) "
                "ON CONFLICT(user_id, product) DO UPDATE SET rate = excluded.rate",
                (user_id, product, rate),
            )
    return True, "Yuklash narxlari saqlandi."


def _ordered_and_sent(conn, order_id):
    ordered = {
        r["product"]: r["q"]
        for r in conn.execute(
            "SELECT product, SUM(quantity) AS q FROM order_items "
            "WHERE order_id = ? GROUP BY product",
            (order_id,),
        )
    }
    sent = {
        r["product"]: r["q"]
        for r in conn.execute(
            "SELECT ti.product, SUM(ti.quantity) AS q FROM trip_items ti "
            "JOIN trips t ON t.id = ti.trip_id WHERE t.order_id = ? "
            "GROUP BY ti.product",
            (order_id,),
        )
    }
    return ordered, sent


def order_progress(user_id):
    """Har bir buyurtma: mahsulot bo'yicha buyurtma, yuborilgan va qolgan soni."""
    with db() as conn:
        _ensure(conn)
        rows = conn.execute(
            "SELECT id, queue_no, customer FROM orders WHERE user_id = ? "
            "ORDER BY queue_no",
            (user_id,),
        ).fetchall()
        result = []
        for r in rows:
            ordered, sent = _ordered_and_sent(conn, r["id"])
            lines = [
                {
                    "product": p,
                    "ordered": q,
                    "sent": sent.get(p, 0),
                    "left": q - sent.get(p, 0),
                }
                for p, q in ordered.items()
            ]
            result.append(
                {"id": r["id"], "queue_no": r["queue_no"],
                 "customer": r["customer"], "lines": lines}
            )
    return result


def parse_qtys(qtys):
    """{mahsulot: matn} -> (True, {mahsulot: son}) yoki (False, xabar)."""
    items = {}
    for product, text in qtys.items():
        text = text.replace(" ", "")
        if not text:
            continue
        try:
            qty = int(text)
        except ValueError:
            return False, f"{product}: soni butun son bo'lishi kerak."
        if qty < 0:
            return False, f"{product}: soni manfiy bo'lmasligi kerak."
        if qty > 0:
            items[product] = qty
    return True, items


def calc_fee(items, rates):
    """Yuklash haqi = har bir mahsulot soni x o'z narxi, yig'indisi."""
    return round(sum(q * rates.get(p, 0) for p, q in items.items()), 2)


def add_trip(user_id, order_id, trip_date, driver, qtys, rate_texts, worker_ids):
    """Yuklash haqi mahsulot bo'yicha hisoblanadi va ishchilarga teng bo'linadi."""
    if order_id is None:
        return False, "Buyurtmani tanlang."

    ok, items = parse_qtys(qtys)
    if not ok:
        return False, items
    if not items:
        return False, "Kamida bitta mahsulot sonini yozing."

    ok, rates = parse_rates(rate_texts)
    if not ok:
        return False, rates

    fee = calc_fee(items, rates)
    if fee > 0 and not worker_ids:
        return False, "Yuklagan ishchilarni belgilang."

    try:
        day = datetime.strptime(trip_date.strip(), "%Y-%m-%d")
    except ValueError:
        return False, "Sanani YYYY-OO-KK ko'rinishida yozing (masalan, 2026-11-25)."

    with db() as conn:
        _ensure(conn)
        order = conn.execute(
            "SELECT id FROM orders WHERE id = ? AND user_id = ?", (order_id, user_id)
        ).fetchone()
        if order is None:
            return False, "Buyurtma topilmadi."

        ordered, sent = _ordered_and_sent(conn, order_id)
        for product, qty in items.items():
            if product not in ordered:
                return False, f"«{product}» bu buyurtmada yo'q."
            left = ordered[product] - sent.get(product, 0)
            if qty > left:
                return False, f"{product}: buyurtmada faqat {left} dona qoldi."

        if worker_ids:
            marks = ",".join("?" * len(worker_ids))
            found = conn.execute(
                f"SELECT COUNT(*) AS n FROM workers WHERE user_id = ? AND id IN ({marks})",
                (user_id, *worker_ids),
            ).fetchone()["n"]
            if found != len(worker_ids):
                return False, "Ishchi topilmadi."

        cur = conn.execute(
            "INSERT INTO trips (user_id, order_id, trip_date, driver, load_fee, rate) "
            "VALUES (?, ?, ?, ?, ?, 0)",
            (user_id, order_id, day.date().isoformat(), driver.strip(), fee),
        )
        trip_id = cur.lastrowid
        for product, qty in items.items():
            conn.execute(
                "INSERT INTO trip_items (trip_id, product, quantity, rate) "
                "VALUES (?, ?, ?, ?)",
                (trip_id, product, qty, rates.get(product, 0)),
            )
        if fee > 0:
            share = round(fee / len(worker_ids), 2)
            for wid in worker_ids:
                conn.execute(
                    "INSERT INTO trip_loaders (trip_id, worker_id, amount) "
                    "VALUES (?, ?, ?)",
                    (trip_id, wid, share),
                )

    msg = "Reys saqlandi."
    if day.weekday() == 1:
        msg += " Diqqat: seshanba dam olish kuni."
    return True, msg


def list_trips(user_id, limit=60):
    with db() as conn:
        _ensure(conn)
        rows = conn.execute(
            "SELECT t.*, o.queue_no, o.customer FROM trips t "
            "JOIN orders o ON o.id = t.order_id WHERE t.user_id = ? "
            "ORDER BY t.trip_date DESC, t.id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["items"] = [
                dict(i)
                for i in conn.execute(
                    "SELECT product, quantity, rate FROM trip_items "
                    "WHERE trip_id = ? ORDER BY id",
                    (d["id"],),
                )
            ]
            d["loaders"] = [
                dict(i)
                for i in conn.execute(
                    "SELECT w.full_name, l.amount FROM trip_loaders l "
                    "JOIN workers w ON w.id = l.worker_id WHERE l.trip_id = ? ORDER BY l.id",
                    (d["id"],),
                )
            ]
            result.append(d)
    return result


def set_delivered(user_id, trip_id, delivered):
    with db() as conn:
        _ensure(conn)
        conn.execute(
            "UPDATE trips SET delivered = ? WHERE id = ? AND user_id = ?",
            (1 if delivered else 0, trip_id, user_id),
        )


def delete_trip(user_id, trip_id):
    with db() as conn:
        _ensure(conn)
        owned = conn.execute(
            "SELECT id FROM trips WHERE id = ? AND user_id = ?", (trip_id, user_id)
        ).fetchone()
        if owned is None:
            return
        conn.execute("DELETE FROM trip_items WHERE trip_id = ?", (trip_id,))
        conn.execute("DELETE FROM trip_loaders WHERE trip_id = ?", (trip_id,))
        conn.execute("DELETE FROM trips WHERE id = ?", (trip_id,))