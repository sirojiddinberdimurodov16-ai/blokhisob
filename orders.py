"""Buyurtmalar mantiqi: bir nechta mahsulot, zakalat, qismlab to'lov."""
from datetime import date, datetime

from database import db

PRODUCTS = [
    "Shlakoblok",
    "Shlakoblok shapkasi (uzun)",
    "Shapka (4 burchakli)",
    "Tumba (4 burchakli, ichi bo'sh)",
]
STATUSES = ["Kutilmoqda", "Tayyorlanmoqda", "Tayyor", "Yetkazildi"]


def _ensure(conn):
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS orders (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER NOT NULL REFERENCES users(id),
            queue_no   INTEGER NOT NULL,
            customer   TEXT NOT NULL,
            phone      TEXT NOT NULL DEFAULT '',
            product    TEXT NOT NULL,
            quantity   INTEGER NOT NULL,
            price      REAL NOT NULL,
            total      REAL NOT NULL,
            ready_date TEXT NOT NULL,
            status     TEXT NOT NULL DEFAULT 'Kutilmoqda',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(orders)")]
    if "discount" not in cols:
        conn.execute("ALTER TABLE orders ADD COLUMN discount REAL NOT NULL DEFAULT 0")

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS payments (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id  INTEGER NOT NULL REFERENCES users(id),
            order_id INTEGER NOT NULL REFERENCES orders(id),
            amount   REAL NOT NULL,
            pay_date TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS order_items (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL REFERENCES orders(id),
            product  TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            price    REAL NOT NULL
        )
        """
    )
    # Eski (bitta mahsulotli) buyurtmalarni yangi tizimga o'tkazadi
    conn.execute(
        "INSERT INTO order_items (order_id, product, quantity, price) "
        "SELECT id, product, quantity, price FROM orders "
        "WHERE id NOT IN (SELECT order_id FROM order_items)"
    )


def _num(text):
    return float(text.replace(" ", "").replace(",", ".") or 0)


def _money(value):
    return f"{value:,.0f}".replace(",", " ")


def parse_item(product, qty_text, price_text):
    """Bitta mahsulot qatorini tekshiradi. (True, (tur, soni, narx)) yoki (False, xabar)."""
    if product not in PRODUCTS:
        return False, "Mahsulot turini tanlang."
    try:
        qty = int(qty_text.replace(" ", ""))
    except ValueError:
        return False, "Soni butun son bo'lishi kerak (masalan, 2000)."
    if qty <= 0:
        return False, "Soni 0 dan katta bo'lishi kerak."
    try:
        price = _num(price_text)
    except ValueError:
        return False, "Narx raqam bo'lishi kerak (masalan, 3000)."
    if price <= 0:
        return False, "Narx 0 dan katta bo'lishi kerak."
    return True, (product, qty, price)


def add_order(user_id, customer, phone, items, deposit_text, ready_date):
    """items: [(tur, soni, narx), ...]. (muvaffaqiyat, xabar) qaytaradi."""
    customer = customer.strip()
    if not customer:
        return False, "Mijoz ismini kiriting."
    if not items:
        return False, "Kamida bitta mahsulot qo'shing."

    try:
        deposit = _num(deposit_text or "0")
    except ValueError:
        return False, "Zakalat raqam bo'lishi kerak."
    if deposit < 0:
        return False, "Zakalat manfiy bo'lmasligi kerak."

    total = sum(q * p for _, q, p in items)
    if deposit > total:
        return False, "Zakalat umumiy narxdan katta bo'lishi mumkin emas."

    try:
        ready = datetime.strptime(ready_date.strip(), "%Y-%m-%d")
    except ValueError:
        return False, "Sanani YYYY-OO-KK ko'rinishida yozing (masalan, 2026-11-28)."

    total_qty = sum(q for _, q, _ in items)
    with db() as conn:
        _ensure(conn)
        queue_no = conn.execute(
            "SELECT COALESCE(MAX(queue_no), 0) + 1 AS n FROM orders WHERE user_id = ?",
            (user_id,),
        ).fetchone()["n"]
        cur = conn.execute(
            "INSERT INTO orders (user_id, queue_no, customer, phone, product, "
            "quantity, price, total, ready_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, queue_no, customer, phone.strip(), "Aralash", total_qty, 0,
             total, ready.date().isoformat()),
        )
        order_id = cur.lastrowid
        for product, qty, price in items:
            conn.execute(
                "INSERT INTO order_items (order_id, product, quantity, price) "
                "VALUES (?, ?, ?, ?)",
                (order_id, product, qty, price),
            )
        if deposit > 0:
            conn.execute(
                "INSERT INTO payments (user_id, order_id, amount, pay_date) "
                "VALUES (?, ?, ?, ?)",
                (user_id, order_id, deposit, date.today().isoformat()),
            )

    msg = f"Buyurtma #{queue_no} saqlandi."
    if ready.weekday() == 1:
        msg += " Diqqat: tayyor sanasi seshanba, dam olish kuni."
    return True, msg


def list_orders(user_id):
    """Avval tugallanmaganlar (navbat bo'yicha), keyin yetkazilganlar."""
    with db() as conn:
        _ensure(conn)
        rows = conn.execute(
            "SELECT o.*, COALESCE((SELECT SUM(amount) FROM payments p "
            "WHERE p.order_id = o.id), 0) AS paid "
            "FROM orders o WHERE o.user_id = ? "
            "ORDER BY (o.status = 'Yetkazildi'), o.queue_no",
            (user_id,),
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["debt"] = round(d["total"] - d["discount"] - d["paid"], 2)
            d["items"] = [
                dict(i)
                for i in conn.execute(
                    "SELECT product, quantity, price FROM order_items "
                    "WHERE order_id = ? ORDER BY id",
                    (d["id"],),
                ).fetchall()
            ]
            result.append(d)
    return result


def _order_money(conn, user_id, order_id):
    return conn.execute(
        "SELECT o.total, o.discount, COALESCE((SELECT SUM(amount) FROM payments p "
        "WHERE p.order_id = o.id), 0) AS paid "
        "FROM orders o WHERE o.id = ? AND o.user_id = ?",
        (order_id, user_id),
    ).fetchone()


def add_payment(user_id, order_id, amount_text):
    """Qisman to'lov: yozilgan summa qarzdan ayriladi, qolgani qarz bo'lib turadi."""
    try:
        amount = _num(amount_text)
    except ValueError:
        return False, "Summa raqam bo'lishi kerak."
    if amount <= 0:
        return False, "Summa 0 dan katta bo'lishi kerak."

    with db() as conn:
        _ensure(conn)
        row = _order_money(conn, user_id, order_id)
        if row is None:
            return False, "Buyurtma topilmadi."
        debt = round(row["total"] - row["discount"] - row["paid"], 2)
        if amount > debt:
            return False, "To'lov qolgan qarzdan katta bo'lishi mumkin emas."
        conn.execute(
            "INSERT INTO payments (user_id, order_id, amount, pay_date) "
            "VALUES (?, ?, ?, ?)",
            (user_id, order_id, amount, date.today().isoformat()),
        )
    left = round(debt - amount, 2)
    if left <= 0:
        return True, "To'lov saqlandi. Qarz to'liq yopildi."
    return True, f"To'lov saqlandi. Qolgan qarz: {_money(left)} so'm."


def settle(user_id, order_id):
    """'To'liq to'landi': butun qolgan qarz to'lov sifatida yoziladi."""
    with db() as conn:
        _ensure(conn)
        row = _order_money(conn, user_id, order_id)
        if row is None:
            return False, "Buyurtma topilmadi."
        debt = round(row["total"] - row["discount"] - row["paid"], 2)
        if debt <= 0:
            return False, "Bu buyurtmada qarz yo'q."
        conn.execute(
            "INSERT INTO payments (user_id, order_id, amount, pay_date) "
            "VALUES (?, ?, ?, ?)",
            (user_id, order_id, debt, date.today().isoformat()),
        )
    return True, f"To'liq to'landi ({_money(debt)} so'm)."


def set_status(user_id, order_id, status):
    if status not in STATUSES:
        return
    with db() as conn:
        _ensure(conn)
        conn.execute(
            "UPDATE orders SET status = ? WHERE id = ? AND user_id = ?",
            (status, order_id, user_id),
        )


def delete_order(user_id, order_id):
    with db() as conn:
        _ensure(conn)
        owned = conn.execute(
            "SELECT id FROM orders WHERE id = ? AND user_id = ?", (order_id, user_id)
        ).fetchone()
        if owned is None:
            return
        conn.execute("DELETE FROM order_items WHERE order_id = ?", (order_id,))
        conn.execute("DELETE FROM payments WHERE order_id = ?", (order_id,))
        conn.execute("DELETE FROM orders WHERE id = ?", (order_id,))