"""Xom ashyo mantiqi: kirim, chiqim, qoldiq (oynaga bog'liq emas)."""
from datetime import date, datetime

from database import db

UNITS = ["mashina", "qop", "tonna", "kub", "kg", "litr", "dona"]


def _ensure(conn):
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS materials (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            name    TEXT NOT NULL,
            unit    TEXT NOT NULL,
            min_qty REAL NOT NULL DEFAULT 0
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS material_moves (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(id),
            material_id INTEGER NOT NULL REFERENCES materials(id),
            move_date   TEXT NOT NULL,
            kind        TEXT NOT NULL,
            qty         REAL NOT NULL,
            price       REAL NOT NULL DEFAULT 0,
            note        TEXT NOT NULL DEFAULT ''
        )
        """
    )


def _num(text):
    return float(text.replace(" ", "").replace(",", ".") or 0)


def add_material(user_id, name, unit, min_text):
    name = name.strip()
    if not name:
        return False, "Material nomini kiriting."
    if unit not in UNITS:
        return False, "O'lchov birligini tanlang."
    try:
        min_qty = _num(min_text)
    except ValueError:
        return False, "Minimal qoldiq raqam bo'lishi kerak."
    if min_qty < 0:
        return False, "Minimal qoldiq manfiy bo'lmasligi kerak."

    with db() as conn:
        _ensure(conn)
        exists = conn.execute(
            "SELECT id FROM materials WHERE user_id = ? AND lower(name) = lower(?)",
            (user_id, name),
        ).fetchone()
        if exists:
            return False, "Bu material allaqachon bor."
        conn.execute(
            "INSERT INTO materials (user_id, name, unit, min_qty) VALUES (?, ?, ?, ?)",
            (user_id, name, unit, min_qty),
        )
    return True, "Material qo'shildi."


def list_materials(user_id):
    """Har bir material: qoldiq, oxirgi narx, kam qolgani va oxirgi 4 harakat."""
    with db() as conn:
        _ensure(conn)
        rows = conn.execute(
            "SELECT m.*, COALESCE((SELECT SUM(CASE WHEN kind = 'in' THEN qty ELSE -qty END) "
            "FROM material_moves v WHERE v.material_id = m.id), 0) AS stock, "
            "COALESCE((SELECT price FROM material_moves v WHERE v.material_id = m.id "
            "AND kind = 'in' ORDER BY v.id DESC LIMIT 1), 0) AS last_price "
            "FROM materials m WHERE m.user_id = ? ORDER BY m.name",
            (user_id,),
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["stock"] = round(d["stock"], 3)
            d["low"] = d["min_qty"] > 0 and d["stock"] <= d["min_qty"]
            d["moves"] = [
                dict(x)
                for x in conn.execute(
                    "SELECT move_date, kind, qty, price, note FROM material_moves "
                    "WHERE material_id = ? ORDER BY move_date DESC, id DESC LIMIT 4",
                    (d["id"],),
                ).fetchall()
            ]
            result.append(d)
    return result


def add_move(user_id, material_id, kind, qty_text, price_text, note, move_date):
    """kind: 'in' (kirim) yoki 'out' (chiqim). (muvaffaqiyat, xabar)."""
    if material_id is None:
        return False, "Materialni tanlang."
    try:
        qty = _num(qty_text)
    except ValueError:
        return False, "Miqdor raqam bo'lishi kerak."
    if qty <= 0:
        return False, "Miqdor 0 dan katta bo'lishi kerak."
    try:
        price = _num(price_text)
    except ValueError:
        return False, "Narx raqam bo'lishi kerak."
    if price < 0:
        return False, "Narx manfiy bo'lmasligi kerak."
    try:
        day = datetime.strptime(move_date.strip(), "%Y-%m-%d")
    except ValueError:
        return False, "Sanani YYYY-OO-KK ko'rinishida yozing (masalan, 2026-11-25)."

    with db() as conn:
        _ensure(conn)
        row = conn.execute(
            "SELECT m.name, m.unit, COALESCE((SELECT SUM(CASE WHEN kind = 'in' "
            "THEN qty ELSE -qty END) FROM material_moves v WHERE v.material_id = m.id), 0) "
            "AS stock FROM materials m WHERE m.id = ? AND m.user_id = ?",
            (material_id, user_id),
        ).fetchone()
        if row is None:
            return False, "Material topilmadi."
        if kind == "out" and qty > row["stock"] + 1e-9:
            return False, f"Omborda yetarli emas. Qoldiq: {row['stock']:g} {row['unit']}."
        conn.execute(
            "INSERT INTO material_moves (user_id, material_id, move_date, kind, qty, price, note) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, material_id, day.date().isoformat(), kind, qty,
             price if kind == "in" else 0, note.strip()),
        )
    word = "Kirim" if kind == "in" else "Chiqim"
    return True, f"{word} saqlandi: {qty:g} {row['unit']} ({row['name']})."


def delete_material(user_id, material_id):
    with db() as conn:
        _ensure(conn)
        owned = conn.execute(
            "SELECT id FROM materials WHERE id = ? AND user_id = ?",
            (material_id, user_id),
        ).fetchone()
        if owned is None:
            return
        conn.execute("DELETE FROM material_moves WHERE material_id = ?", (material_id,))
        conn.execute("DELETE FROM materials WHERE id = ?", (material_id,))