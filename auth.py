"""Ro'yxatdan o'tish va kirish mantiqi (oynaga bog'liq emas)."""
import hashlib
import hmac
import os
import sqlite3

from database import db

ITERATIONS = 200_000  # parolni buzish qiyin bo'lishi uchun hisoblash soni


def _hash_password(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, ITERATIONS
    ).hex()


def users_exist() -> bool:
    with db() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()
    return row["n"] > 0


def register(username: str, zavod_nomi: str, password: str):
    """Yangi zavod egasini ro'yxatdan o'tkazadi. (muvaffaqiyat, xabar) qaytaradi."""
    username = username.strip().lower()
    zavod_nomi = zavod_nomi.strip()

    if len(username) < 3:
        return False, "Login kamida 3 ta belgidan iborat bo'lsin."
    if not zavod_nomi:
        return False, "Zavod nomini kiriting."
    if len(password) < 6:
        return False, "Parol kamida 6 ta belgidan iborat bo'lsin."

    salt = os.urandom(16)
    try:
        with db() as conn:
            conn.execute(
                "INSERT INTO users (username, zavod_nomi, salt, password_hash) "
                "VALUES (?, ?, ?, ?)",
                (username, zavod_nomi, salt.hex(), _hash_password(password, salt)),
            )
    except sqlite3.IntegrityError:
        return False, "Bu login band. Boshqa login tanlang."
    return True, "Ro'yxatdan o'tdingiz. Endi kirishingiz mumkin."


def login(username: str, password: str):
    """Login va parol to'g'ri bo'lsa foydalanuvchi ma'lumotini, aks holda None qaytaradi."""
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username.strip().lower(),)
        ).fetchone()
    if row is None:
        return None

    actual = _hash_password(password, bytes.fromhex(row["salt"]))
    if hmac.compare_digest(row["password_hash"], actual):
        return {
            "id": row["id"],
            "username": row["username"],
            "zavod_nomi": row["zavod_nomi"],
        }
    return None