
"""Ishchilar mantiqi. Flask sayt va desktop dastur uchun umumiy."""

from datetime import date, datetime

from database import db


def add_worker(user_id, full_name, phone, position, rate_text, hire_date):
    """Yangi ishchi qo'shadi."""

    full_name = full_name.strip()

    if not full_name:
        return False, "Ism-familiyani kiriting."

    try:
        rate = float(rate_text.replace(" ", "").replace(",", ".") or 0)
    except ValueError:
        return False, "Ishbay haq raqam bo'lishi kerak."

    if rate < 0:
        return False, "Ishbay haq manfiy bo'lmasligi kerak."

    hire_date = hire_date.strip() or date.today().isoformat()

    try:
        datetime.strptime(hire_date, "%Y-%m-%d")
    except ValueError:
        return False, "Sanani YYYY-MM-DD ko'rinishida kiriting."

    with db() as conn:
        conn.execute(
            """
            INSERT INTO workers
            (user_id, full_name, phone, position, rate, hire_date)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                full_name,
                phone.strip(),
                position.strip(),
                rate,
                hire_date
            )
        )

    return True, "Ishchi muvaffaqiyatli qo'shildi."


def list_workers(user_id):
    """Faqat joriy foydalanuvchining ishchilarini qaytaradi."""

    with db() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM workers
            WHERE user_id = ?
            ORDER BY active DESC, full_name
            """,
            (user_id,)
        ).fetchall()

    return [dict(row) for row in rows]


def set_active(user_id, worker_id, active):
    """Ishchini faol yoki nofaol holatga o'tkazadi."""

    with db() as conn:
        result = conn.execute(
            """
            UPDATE workers
            SET active = ?
            WHERE id = ? AND user_id = ?
            """,
            (1 if active else 0, worker_id, user_id)
        )

    return result.rowcount > 0
