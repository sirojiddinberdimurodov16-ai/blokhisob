
from database import db

with db() as conn:
    print("\n=== FOYDALANUVCHILAR ===")

    users = conn.execute(
        "SELECT id, username, zavod_nomi FROM users"
    ).fetchall()

    for user in users:
        print(dict(user))

    print("\n=== BAZADAGI JADVALLAR ===")

    tables = conn.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        ORDER BY name
    """).fetchall()

    for table in tables:
        name = table["name"]
        safe_name = name.replace('"', '""')

        columns = conn.execute(
            f'PRAGMA table_info("{safe_name}")'
        ).fetchall()

        column_names = [col["name"] for col in columns]

        count = conn.execute(
            f'SELECT COUNT(*) AS total FROM "{safe_name}"'
        ).fetchone()["total"]

        print(f"\nJadval: {name}")
        print("Ustunlar:", column_names)
        print("Yozuvlar soni:", count)

        if "user_id" in column_names:
            rows = conn.execute(
                f'''
                SELECT user_id, COUNT(*) AS total
                FROM "{safe_name}"
                GROUP BY user_id
                '''
            ).fetchall()

            print("Foydalanuvchilar bo'yicha:", [
                dict(row) for row in rows
            ])

print("\nTekshiruv tugadi.")
