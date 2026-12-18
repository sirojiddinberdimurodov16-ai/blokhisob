"""Kunlik ishlab chiqarish mantiqi: jamoa birga ishlaydi, pul teng bo'linadi."""
import time
from datetime import datetime

from database import db


def _ensure(conn):
    """Eski jadvalga batch_id ustunini (bir kunlik jamoa belgisi) qo'shadi."""
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(production)")]
    if "batch_id" not in cols:
        conn.execute("ALTER TABLE production ADD COLUMN batch_id INTEGER")


def get_price(user_id):
    """Egasi kiritgan bitta g'isht quyish narxi (kiritilmagan bo'lsa 0)."""
    with db() as conn:
        row = conn.execute(
            "SELECT brick_price FROM settings WHERE user_id = ?", (user_id,)
        ).fetchone()
    return row["brick_price"] if row else 0


def set_price(user_id, price_text):
    """Narxni saqlaydi. (muvaffaqiyat, xabar) qaytaradi."""
    try:
        price = float(price_text.replace(" ", "").replace(",", ".") or 0)
    except ValueError:
        return False, "Narx raqam bo'lishi kerak (masalan, 500)."
    if price <= 0:
        return False, "Narx 0 dan katta bo'lishi kerak."

    with db() as conn:
        conn.execute(
            "INSERT INTO settings (user_id, brick_price) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET brick_price = excluded.brick_price",
            (user_id, price),
        )
    return True, "Narx saqlandi. U faqat yangi yozuvlarga ta'sir qiladi."


def active_workers(user_id):
    with db() as conn:
        rows = conn.execute(
            "SELECT id, full_name FROM workers "
            "WHERE user_id = ? AND active = 1 ORDER BY full_name",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def add_team_record(user_id, worker_ids, work_date, qty_text):
    """Jamoa quygan g'ishtni yozadi, pulni ishlagan ishchilarga teng bo'ladi."""
    if not worker_ids:
        return False, "Bugun ishlagan ishchilarni belgilang."

    price = get_price(user_id)
    if price <= 0:
        return False, "Avval yuqorida g'isht quyish narxini kiriting va saqlang."

    try:
        qty = int(qty_text.replace(" ", ""))
    except ValueError:
        return False, "Soni butun son bo'lishi kerak (masalan, 1500)."
    if qty <= 0:
        return False, "Soni 0 dan katta bo'lishi kerak."

    try:
        day = datetime.strptime(work_date.strip(), "%Y-%m-%d")
    except ValueError:
        return False, "Sanani YYYY-OO-KK ko'rinishida yozing (masalan, 2026-11-24)."

    with db() as conn:
        _ensure(conn)
        marks = ",".join("?" * len(worker_ids))
        found = conn.execute(
            f"SELECT COUNT(*) AS n FROM workers WHERE user_id = ? AND id IN ({marks})",
            (user_id, *worker_ids),
        ).fetchone()["n"]
        if found != len(worker_ids):
            return False, "Ishchi topilmadi."

        batch = time.time_ns()
        share = round(qty * price / len(worker_ids), 2)
        for wid in worker_ids:
            conn.execute(
                "INSERT INTO production "
                "(user_id, worker_id, work_date, quantity, rate, amount, batch_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (user_id, wid, day.date().isoformat(), qty, price, share, batch),
            )

    msg = f"Saqlandi: {qty} dona, {len(worker_ids)} kishiga bo'lindi."
    if day.weekday() == 1:
        msg += " Diqqat: seshanba dam olish kuni."
    return True, msg


def list_day(user_id, work_date):
    """Bir kunlik jamoa yozuvlari. (guruhlar, jami dona, jami so'm) qaytaradi."""
    with db() as conn:
        _ensure(conn)
        rows = conn.execute(
            "SELECT p.id, COALESCE(p.batch_id, -p.id) AS bkey, w.full_name, "
            "p.quantity, p.rate, p.amount "
            "FROM production p JOIN workers w ON w.id = p.worker_id "
            "WHERE p.user_id = ? AND p.work_date = ? ORDER BY p.id",
            (user_id, work_date),
        ).fetchall()

    groups = {}
    for r in rows:
        g = groups.setdefault(
            r["bkey"],
            {"key": r["bkey"], "qty": r["quantity"], "rate": r["rate"],
             "total": 0, "workers": []},
        )
        g["total"] += r["amount"]
        g["workers"].append({"name": r["full_name"], "amount": r["amount"]})

    items = list(groups.values())
    total_qty = sum(g["qty"] for g in items)
    total_amount = sum(g["total"] for g in items)
    return items, total_qty, total_amount


def delete_batch(user_id, bkey):
    """Bitta jamoa yozuvini (hamma ishchilar qatori bilan) o'chiradi."""
    with db() as conn:
        _ensure(conn)
        conn.execute(
            "DELETE FROM production "
            "WHERE user_id = ? AND COALESCE(batch_id, -id) = ?",
            (user_id, bkey),
        )