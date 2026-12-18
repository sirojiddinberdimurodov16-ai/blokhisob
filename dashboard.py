"""Bosh sahifa hisob-kitobi: bugungi holat (oynaga bog'liq emas)."""
from datetime import date, timedelta

import materials
import orders
import production
import trips
from database import db


def _production(conn, user_id, start, end):
    """Quyilgan dona va ishchilarga hisoblangan pul (jamoa yozuvi bir marta sanaladi)."""
    row = conn.execute(
        "SELECT COALESCE(SUM(q), 0) AS qty, COALESCE(SUM(a), 0) AS amount FROM ("
        "SELECT MAX(quantity) AS q, SUM(amount) AS a FROM production "
        "WHERE user_id = ? AND work_date BETWEEN ? AND ? "
        "GROUP BY work_date, COALESCE(batch_id, -id))",
        (user_id, start, end),
    ).fetchone()
    return row["qty"], row["amount"]


def get_summary(user_id):
    today = date.today()
    today_iso = today.isoformat()
    week_start = (today - timedelta(days=today.weekday())).isoformat()

    with db() as conn:
        trips._ensure(conn)
        production._ensure(conn)

        day_qty, day_amount = _production(conn, user_id, today_iso, today_iso)
        week_qty, week_amount = _production(conn, user_id, week_start, today_iso)

        kassa = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM payments "
            "WHERE user_id = ? AND pay_date = ?",
            (user_id, today_iso),
        ).fetchone()["s"]

        trip_row = conn.execute(
            "SELECT COUNT(DISTINCT t.id) AS trips, "
            "COALESCE(SUM(ti.quantity), 0) AS qty, "
            "COALESCE(SUM(CASE WHEN t.delivered = 1 THEN ti.quantity ELSE 0 END), 0) AS done "
            "FROM trips t LEFT JOIN trip_items ti ON ti.trip_id = t.id "
            "WHERE t.user_id = ? AND t.trip_date = ?",
            (user_id, today_iso),
        ).fetchone()

    all_orders = orders.list_orders(user_id)
    active = [o for o in all_orders if o["status"] != "Yetkazildi"]
    total_debt = sum(o["debt"] for o in active if o["debt"] > 0)
    upcoming = sorted(active, key=lambda o: (o["ready_date"], o["queue_no"]))[:5]

    low = [m for m in materials.list_materials(user_id) if m["low"]]

    return {
        "today": today_iso,
        "day_qty": day_qty,
        "day_amount": day_amount,
        "week_qty": week_qty,
        "week_amount": week_amount,
        "kassa": kassa,
        "trips_count": trip_row["trips"],
        "trips_qty": trip_row["qty"],
        "trips_done": trip_row["done"],
        "active_count": len(active),
        "total_debt": total_debt,
        "upcoming": upcoming,
        "low_materials": low,
    }