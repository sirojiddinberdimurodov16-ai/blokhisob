"""Kunlik ortish: soni, narxi, ortgan ishchilar va ularning puli."""
from datetime import datetime

from database import db


def _ensure(conn):
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS daily_loaded (
            user_id   INTEGER NOT NULL REFERENCES users(id),
            work_date TEXT NOT NULL,
            qty       INTEGER NOT NULL,
            PRIMARY KEY (user_id, work_date)
        )
        """
    )
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(daily_loaded)")]
    if "rate" not in cols:
        conn.execute("ALTER TABLE daily_loaded ADD COLUMN rate REAL NOT NULL DEFAULT 0")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS daily_load_workers (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id   INTEGER NOT NULL REFERENCES users(id),
            work_date TEXT NOT NULL,
            worker_id INTEGER NOT NULL REFERENCES workers(id),
            amount    REAL NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS load_default (
            user_id INTEGER PRIMARY KEY REFERENCES users(id),
            rate    REAL NOT NULL DEFAULT 0
        )
        """
    )


def _num(text):
    return float(text.replace(" ", "").replace(",", ".") or 0)


def get_default_rate(user_id):
    """Egasi kiritgan 1 dona ortish narxi (kiritilmagan bo'lsa 0)."""
    with db() as conn:
        _ensure(conn)
        row = conn.execute(
            "SELECT rate FROM load_default WHERE user_id = ?", (user_id,)
        ).fetchone()
    return row["rate"] if row else 0


def set_default_rate(user_id, text):
    """1 dona ortish narxini saqlaydi (quyish narxidan alohida)."""
    try:
        rate = _num(text)
    except ValueError:
        return False, "Ortish narxi raqam bo'lishi kerak (masalan, 50)."
    if rate <= 0:
        return False, "Ortish narxi 0 dan katta bo'lishi kerak."
    with db() as conn:
        _ensure(conn)
        conn.execute(
            "INSERT INTO load_default (user_id, rate) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET rate = excluded.rate",
            (user_id, rate),
        )
    return True, "Ortish narxi saqlandi. U faqat yangi yozuvlarga ta'sir qiladi."


def get_day(user_id, day):
    """Shu kunning ortilgani: {qty, rate, total, workers:[{id,name,amount}]}."""
    with db() as conn:
        _ensure(conn)
        row = conn.execute(
            "SELECT qty, rate FROM daily_loaded WHERE user_id = ? AND work_date = ?",
            (user_id, day),
        ).fetchone()
        workers = [
            dict(r)
            for r in conn.execute(
                "SELECT w.id, w.full_name AS name, l.amount "
                "FROM daily_load_workers l JOIN workers w ON w.id = l.worker_id "
                "WHERE l.user_id = ? AND l.work_date = ? ORDER BY l.id",
                (user_id, day),
            )
        ]
    qty = row["qty"] if row else 0
    rate = row["rate"] if row else 0
    return {"qty": qty, "rate": rate, "total": round(qty * rate, 2), "workers": workers}


def set_loaded(user_id, day_text, qty_text, rate_text, worker_ids):
    """Shu kun uchun ortilgan sonni va pulini saqlaydi. Soni 0 bo'lsa tozalaydi."""
    try:
        day = datetime.strptime(day_text.strip(), "%Y-%m-%d").date().isoformat()
    except ValueError:
        return False, "Sanani YYYY-OO-KK ko'rinishida yozing (masalan, 2026-11-25)."
    try:
        qty = int(qty_text.replace(" ", "") or 0)
    except ValueError:
        return False, "Ortilgan soni butun son bo'lishi kerak (masalan, 1500)."
    if qty < 0:
        return False, "Soni manfiy bo'lmasligi kerak."
    try:
        rate = _num(rate_text)
    except ValueError:
        return False, "Ortish narxi raqam bo'lishi kerak."
    if rate < 0:
        return False, "Narx manfiy bo'lmasligi kerak."

    fee = round(qty * rate, 2)
    if qty > 0 and fee > 0 and not worker_ids:
        return False, "Ortgan ishchilarni belgilang."

    with db() as conn:
        _ensure(conn)
        if worker_ids:
            marks = ",".join("?" * len(worker_ids))
            found = conn.execute(
                f"SELECT COUNT(*) AS n FROM workers WHERE user_id = ? AND id IN ({marks})",
                (user_id, *worker_ids),
            ).fetchone()["n"]
            if found != len(worker_ids):
                return False, "Ishchi topilmadi."

        conn.execute(
            "DELETE FROM daily_load_workers WHERE user_id = ? AND work_date = ?",
            (user_id, day),
        )
        if qty == 0:
            conn.execute(
                "DELETE FROM daily_loaded WHERE user_id = ? AND work_date = ?",
                (user_id, day),
            )
            return True, "Shu kunning ortilgan soni tozalandi."

        conn.execute(
            "INSERT INTO daily_loaded (user_id, work_date, qty, rate) "
            "VALUES (?, ?, ?, ?) ON CONFLICT(user_id, work_date) "
            "DO UPDATE SET qty = excluded.qty, rate = excluded.rate",
            (user_id, day, qty, rate),
        )
        if fee > 0:
            share = round(fee / len(worker_ids), 2)
            for wid in worker_ids:
                conn.execute(
                    "INSERT INTO daily_load_workers (user_id, work_date, worker_id, amount) "
                    "VALUES (?, ?, ?, ?)",
                    (user_id, day, wid, share),
                )

    fee_text = f"{fee:,.0f}".replace(",", " ")
    return True, f"Saqlandi: {qty} dona ortildi, ortish puli {fee_text} so'm."