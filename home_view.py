"""Bosh sahifa: zavodning bugungi holati."""
import customtkinter as ctk

import dashboard
from workers_view import fmt_money

ERROR_COLOR = "#c0392b"
OK_COLOR = "#1e8449"


class HomeView(ctk.CTkScrollableFrame):
    def __init__(self, master, user):
        super().__init__(master, fg_color="transparent")
        data = dashboard.get_summary(user["id"])

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=30, pady=(25, 4))
        ctk.CTkLabel(
            head, text="Bosh sahifa", font=ctk.CTkFont(size=24, weight="bold")
        ).pack(side="left")
        ctk.CTkLabel(head, text=data["today"], text_color="gray").pack(side="right")
        ctk.CTkLabel(
            self, text=f"Xush kelibsiz, {user['zavod_nomi']}!", text_color="gray"
        ).pack(anchor="w", padx=30, pady=(0, 10))

        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="x", padx=30)
        for c in range(3):
            grid.columnconfigure(c, weight=1, uniform="cards")

        debt_color = ERROR_COLOR if data["total_debt"] > 0 else OK_COLOR
        cards = [
            ("Bugun quyilgan g'isht", f"{fmt_money(data['day_qty'])} dona",
             f"Ishchilarga: {fmt_money(data['day_amount'])} so'm", None),
            ("Bu haftada quyilgan", f"{fmt_money(data['week_qty'])} dona",
             f"Ishchilarga: {fmt_money(data['week_amount'])} so'm", None),
            ("Bugungi kassa", f"{fmt_money(data['kassa'])} so'm",
             "Bugun mijozlardan tushgan pul", OK_COLOR),
            ("Faol buyurtmalar", f"{data['active_count']} ta",
             f"Jami qarz: {fmt_money(data['total_debt'])} so'm", debt_color),
            ("Bugungi reyslar", f"{data['trips_count']} ta",
             f"{fmt_money(data['trips_qty'])} dona, shundan yetkazilgan "
             f"{fmt_money(data['trips_done'])}", None),
            ("Kam qolgan xom ashyo", f"{len(data['low_materials'])} ta",
             "Pastda ko'rsatilgan" if data["low_materials"] else "Hammasi yetarli",
             ERROR_COLOR if data["low_materials"] else OK_COLOR),
        ]
        for i, (title, value, sub, color) in enumerate(cards):
            self._card(grid, i // 3, i % 3, title, value, sub, color)

        # ---- Kam qolgan xom ashyo ----
        if data["low_materials"]:
            self._section("Kam qolgan xom ashyo")
            box = ctk.CTkFrame(self)
            box.pack(fill="x", padx=30, pady=(0, 4))
            for m in data["low_materials"]:
                ctk.CTkLabel(
                    box,
                    text=f"{m['name']}: qoldiq {fmt_money(m['stock'])} {m['unit']} "
                         f"(chegara {fmt_money(m['min_qty'])})",
                    text_color=ERROR_COLOR, anchor="w",
                ).pack(anchor="w", padx=12, pady=3)

        # ---- Yaqin tayyor bo'ladigan buyurtmalar ----
        self._section("Yaqin tayyor bo'ladigan buyurtmalar")
        box = ctk.CTkFrame(self)
        box.pack(fill="x", padx=30, pady=(0, 20))
        if not data["upcoming"]:
            ctk.CTkLabel(box, text="Faol buyurtma yo'q.", text_color="gray").pack(
                anchor="w", padx=12, pady=8
            )
        for o in data["upcoming"]:
            overdue = o["ready_date"] < data["today"]
            text = f"{o['ready_date']}   #{o['queue_no']} {o['customer']}"
            if o["debt"] > 0:
                text += f"   |   qarz {fmt_money(o['debt'])} so'm"
            if overdue:
                text += "   |   MUDDATI O'TGAN"
            ctk.CTkLabel(
                box, text=text, anchor="w",
                text_color=ERROR_COLOR if overdue else None,
            ).pack(anchor="w", padx=12, pady=3)

    def _section(self, title):
        ctk.CTkLabel(
            self, text=title, font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", padx=30, pady=(14, 4))

    def _card(self, parent, row, col, title, value, sub, color):
        card = ctk.CTkFrame(parent)
        card.grid(row=row, column=col, padx=6, pady=6, sticky="nsew")
        ctk.CTkLabel(card, text=title, text_color="gray", anchor="w").pack(
            anchor="w", padx=14, pady=(10, 0)
        )
        ctk.CTkLabel(
            card, text=value, anchor="w", text_color=color,
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(anchor="w", padx=14)
        ctk.CTkLabel(
            card, text=sub, text_color="gray", anchor="w", justify="left",
            wraplength=210,
        ).pack(anchor="w", padx=14, pady=(0, 10))