"""Hisobotlar bo'limi oynasi: haftalik ishchi hisobi."""
from datetime import timedelta

import customtkinter as ctk

import reports
from workers_view import fmt_money

ERROR_COLOR = "#c0392b"
OK_COLOR = "#1e8449"
COLS = (("Ishchi", 230), ("Ishlagan kun", 100), ("G'isht puli", 130),
        ("Yuklash puli", 130), ("Jami beriladi", 150))


class ReportsView(ctk.CTkScrollableFrame):
    def __init__(self, master, user_id):
        super().__init__(master, fg_color="transparent")
        self.user_id = user_id

        ctk.CTkLabel(
            self, text="Hisobotlar", font=ctk.CTkFont(size=24, weight="bold")
        ).pack(anchor="w", padx=30, pady=(25, 8))

        # ---- Pul beriladigan kun ----
        box = ctk.CTkFrame(self)
        box.pack(fill="x", padx=30, pady=(0, 4))
        ctk.CTkLabel(box, text="Ishchilarga pul beriladigan kun:").grid(
            row=0, column=0, padx=(12, 8), pady=8
        )
        self.day_menu = ctk.CTkOptionMenu(box, values=reports.WEEKDAYS, width=140)
        self.day_menu.grid(row=0, column=1, padx=8, pady=8)
        ctk.CTkButton(box, text="Saqlash", width=100, command=self._save_day).grid(
            row=0, column=2, padx=8, pady=8
        )

        saved = reports.get_pay_weekday(user_id)
        self.pay_weekday = saved if saved is not None else 6
        self.day_menu.set(reports.WEEKDAYS[self.pay_weekday])
        self.end = reports.period_end(self.pay_weekday)

        self.message = ctk.CTkLabel(self, text="", text_color=ERROR_COLOR)
        self.message.pack(anchor="w", padx=30)
        if saved is None:
            self.message.configure(
                text="Pul beriladigan kunni tanlab «Saqlash» ni bosing. "
                     "Hozircha yakshanba deb hisoblanyapti."
            )

        # ---- Hafta tanlash ----
        nav = ctk.CTkFrame(self, fg_color="transparent")
        nav.pack(fill="x", padx=30, pady=(4, 4))
        ctk.CTkButton(nav, text="< Oldingi hafta", width=130,
                      command=lambda: self._shift(-7)).pack(side="left")
        self.period_label = ctk.CTkLabel(
            nav, text="", font=ctk.CTkFont(size=16, weight="bold")
        )
        self.period_label.pack(side="left", padx=20)
        ctk.CTkButton(nav, text="Keyingi hafta >", width=130,
                      command=lambda: self._shift(7)).pack(side="left")

        ctk.CTkLabel(
            self, text="Haftalik ishchi hisobi",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(anchor="w", padx=30, pady=(10, 4))

        header = ctk.CTkFrame(self, fg_color=("gray75", "gray30"))
        header.pack(fill="x", padx=30)
        for i, (title, width) in enumerate(COLS):
            ctk.CTkLabel(
                header, text=title, width=width, anchor="w",
                font=ctk.CTkFont(weight="bold"),
            ).grid(row=0, column=i, padx=8, pady=6)

        self.table = ctk.CTkFrame(self, fg_color="transparent")
        self.table.pack(fill="x", padx=30, pady=(0, 20))

        self.refresh()

    def _save_day(self):
        name = self.day_menu.get()
        ok, msg = reports.set_pay_weekday(self.user_id, name)
        self.message.configure(text=msg, text_color=OK_COLOR if ok else ERROR_COLOR)
        if ok:
            self.pay_weekday = reports.WEEKDAYS.index(name)
            self.end = reports.period_end(self.pay_weekday)
            self.refresh()

    def _shift(self, days):
        self.end += timedelta(days=days)
        self.refresh()

    def _row(self, values, bold=False):
        row = ctk.CTkFrame(self.table, fg_color="transparent")
        row.pack(fill="x", pady=2)
        font = ctk.CTkFont(weight="bold") if bold else None
        for i, ((_, width), value) in enumerate(zip(COLS, values)):
            ctk.CTkLabel(row, text=value, width=width, anchor="w", font=font).grid(
                row=0, column=i, padx=8, pady=4
            )

    def refresh(self):
        for widget in self.table.winfo_children():
            widget.destroy()

        start, rows, totals = reports.weekly_report(self.user_id, self.end)
        self.period_label.configure(
            text=f"{start.isoformat()}  -  {self.end.isoformat()} "
                 f"({reports.WEEKDAYS[self.end.weekday()]})"
        )

        if not rows:
            ctk.CTkLabel(
                self.table, text="Bu hafta uchun yozuv yo'q.", text_color="gray"
            ).pack(pady=20)
            return

        for r in rows:
            self._row((
                r["name"], str(r["days"]), fmt_money(r["brick"]),
                fmt_money(r["loading"]), fmt_money(r["total"]),
            ))
        self._row((
            "JAMI", "", fmt_money(totals["brick"]),
            fmt_money(totals["loading"]), fmt_money(totals["total"]),
        ), bold=True)