
"""BlokHisob saytining bosh sahifasi uchun statistika."""

from datetime import date

from database import db
import workers
import production
import orders
import trips
import materials
import day_loading


def get_dashboard_stats(user_id):
    today = date.today()
    month_start = today.strftime("%Y-%m-01")
    month_end = today.strftime("%Y-%m-%d")

    with db() as conn:
        # Kerakli jadvallar mavjudligini tekshiramiz.
        production._ensure(conn)
        orders._ensure(conn)
        trips._ensure(conn)
        materials._ensure(conn)
        day_loading._ensure(conn)

        # Faol ishchilar soni.
        workers_count = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM workers
            WHERE user_id = ? AND active = 1
            """,
            (user_id,)
        ).fetchone()["total"]

        # Joriy oyda ishlab chiqarilgan mahsulot.
        production_total = conn.execute(
            """
            SELECT COALESCE(SUM(quantity), 0) AS total
            FROM production
            WHERE user_id = ?
              AND work_date >= ?
              AND work_date <= ?
            """,
            (user_id, month_start, month_end)
        ).fetchone()["total"]

        # Jami buyurtmalar.
        orders_count = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM orders
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()["total"]

        # Jami reyslar.
        trips_count = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM trips
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()["total"]

        # Ombordagi materiallar soni.
        materials_count = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM materials
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()["total"]

        # Minimal qoldiqdan kamaygan materiallar.
        low_stock_count = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM (
                SELECT m.id, m.min_qty,
                    COALESCE(
                        SUM(
                            CASE
                                WHEN v.kind = 'in' THEN v.qty
                                ELSE -v.qty
                            END
                        ), 0
                    ) AS stock
                FROM materials m
                LEFT JOIN material_moves v
                    ON v.material_id = m.id
                WHERE m.user_id = ?
                GROUP BY m.id
            )
            WHERE min_qty > 0 AND stock <= min_qty
            """,
            (user_id,)
        ).fetchone()["total"]

    return {
        "workers_count": workers_count,
        "production_total": production_total,
        "orders_count": orders_count,
        "trips_count": trips_count,
        "materials_count": materials_count,
        "low_stock_count": low_stock_count,
    }
