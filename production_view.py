"""Ishlab chiqarish oynasi: quyish va ortish (har biri o'z narxi bilan)."""
from datetime import date, datetime

import customtkinter as ctk

import day_loading
import production
from workers_view import fmt_money

ERROR_COLOR = "#c0392b"
OK_COLOR = "#1e8449"


class ProductionView(ctk.CTkFrame):
    def __init__(self, master, user_id):
        super().__init__(master, fg_color="transparent")
        self.user_id = user_id

        ctk.CTkLabel(
            self, text="Ishlab chiqarish", font=ctk.CTkFont(size=24, weight="bold")
        ).pack(anchor="w", padx=30, pady=(30, 10))

        # ---- Quyish narxi ----
        price_box = ctk.CTkFrame(self)
        price_box.pack(fill="x", padx=30, pady=(0, 6))
        ctk.CTkLabel(price_box, text="1 ta g'isht quyish narxi (so'm):").grid(
            row=0, column=0, padx=(12, 8), pady=8
        )
        self.e_price = ctk.CTkEntry(price_box, width=120)
        self.e_price.grid(row=0, column=1, padx=8, pady=8)
        self.e_price.bind("<Return>", lambda e: self._save_price())
        current = production.get_price(user_id)
        if current > 0:
            self.e_price.insert(0, fmt_money(current))
        ctk.CTkButton(
            price_box, text="Narxni saqlash", width=130, command=self._save_price
        ).grid(row=0, column=2, padx=8, pady=8)

        # ---- Ortish narxi (alohida) ----
        lprice_box = ctk.CTkFrame(self)
        lprice_box.pack(fill="x", padx=30, pady=(0, 6))
        ctk.CTkLabel(lprice_box, text="1 ta g'isht ortish narxi (so'm):").grid(
            row=0, column=0, padx=(12, 8), pady=8
        )
        self.e_lprice = ctk.CTkEntry(lprice_box, width=120)
        self.e_lprice.grid(row=0, column=1, padx=8, pady=8)
        self.e_lprice.bind("<Return>", lambda e: self._save_lprice())
        lcur = day_loading.get_default_rate(user_id)
        if lcur > 0:
            self.e_lprice.insert(0, fmt_money(lcur))
        ctk.CTkButton(
            lprice_box, text="Narxni saqlash", width=130, command=self._save_lprice
        ).grid(row=0, column=2, padx=8, pady=8)

        self.workers = production.active_workers(user_id)

        # ---- Bugun ishlagan ishchilar (quyish) ----
        team_box = ctk.CTkFrame(self)
        team_box.pack(fill="x", padx=30, pady=(0, 6))
        ctk.CTkLabel(
            team_box, text="Bugun ishlagan ishchilar:",
            font=ctk.CTkFont(weight="bold"),
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=12, pady=(8, 2))
        self.checks = self._checkboxes(team_box)

        # ---- Soni, sana, tugmalar (quyish) ----
        form = ctk.CTkFrame(self)
        form.pack(fill="x", padx=30, pady=(0, 6))
        self.e_qty = ctk.CTkEntry(
            form, placeholder_text="Jamoa jami nechta quydi", width=210
        )
        self.e_qty.bind("<Return>", lambda e: self._add())
        self.e_date = ctk.CTkEntry(form, placeholder_text="Sana", width=130)
        self.e_date.insert(0, date.today().isoformat())
        self.e_qty.grid(row=0, column=0, padx=8, pady=8)
        self.e_date.grid(row=0, column=1, padx=8, pady=8)
        ctk.CTkButton(form, text="Hisoblash va saqlash", width=170,
                      command=self._add).grid(row=0, column=2, padx=8, pady=8)
        ctk.CTkButton(form, text="Sanani ko'rsat", width=130,
                      command=self.refresh).grid(row=0, column=3, padx=8, pady=8)

        # ---- Ortish (alohida blok) ----
        load_box = ctk.CTkFrame(self)
        load_box.pack(fill="x", padx=30, pady=(0, 6))
        ctk.CTkLabel(
            load_box, text="Bugun ortgan ishchilar:",
            font=ctk.CTkFont(weight="bold"),
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=12, pady=(8, 2))
        self.load_checks = self._checkboxes(load_box)
        n = (len(self.workers) + 2) // 3 + 1
        self.e_loaded = ctk.CTkEntry(
            load_box, placeholder_text="Shu kuni nechta ortildi", width=210
        )
        self.e_loaded.bind("<Return>", lambda e: self._save_loaded())
        self.e_loaded.grid(row=n, column=0, padx=8, pady=8, sticky="w")
        ctk.CTkButton(load_box, text="Ortildini saqlash", width=170,
                      command=self._save_loaded).grid(row=n, column=1, padx=8, pady=8)

        self.message = ctk.CTkLabel(self, text="", text_color=ERROR_COLOR)
        self.message.pack(anchor="w", padx=30)

        if not self.workers:
            self.message.configure(
                text="Avval 'Ishchilar' bo'limida ishchi qo'shing.",
                text_color=ERROR_COLOR,
            )
        elif current <= 0:
            self.message.configure(
                text="Avval g'isht quyish narxini kiriting va saqlang.",
                text_color=ERROR_COLOR,
            )

        # ---- Natijalar ----
        self.table = ctk.CTkScrollableFrame(self)
        self.table.pack(fill="both", expand=True, padx=30, pady=(5, 5))

        self.total_label = ctk.CTkLabel(
            self, text="", justify="right", font=ctk.CTkFont(size=16, weight="bold")
        )
        self.total_label.pack(anchor="e", padx=40, pady=(0, 15))

        self.refresh()

    def _checkboxes(self, parent):
        checks = {}
        for i, w in enumerate(self.workers):
            var = ctk.BooleanVar(value=True)
            ctk.CTkCheckBox(
                parent, text=w["full_name"], variable=var,
                onvalue=True, offvalue=False,
            ).grid(row=1 + i // 3, column=i % 3, sticky="w", padx=12, pady=4)
            checks[w["id"]] = var
        if not self.workers:
            ctk.CTkLabel(parent, text="Faol ishchi yo'q.", text_color="gray").grid(
                row=1, column=0, padx=12, pady=6
            )
        return checks

    def _save_price(self):
        ok, msg = production.set_price(self.user_id, self.e_price.get())
        self.message.configure(text=msg, text_color=OK_COLOR if ok else ERROR_COLOR)

    def _save_lprice(self):
        ok, msg = day_loading.set_default_rate(self.user_id, self.e_lprice.get())
        self.message.configure(text=msg, text_color=OK_COLOR if ok else ERROR_COLOR)

    def _current_day(self):
        text = self.e_date.get().strip()
        try:
            datetime.strptime(text, "%Y-%m-%d")
        except ValueError:
            return None
        return text

    def _add(self):
        chosen = [wid for wid, var in self.checks.items() if var.get()]
        ok, msg = production.add_team_record(
            self.user_id, chosen, self.e_date.get(), self.e_qty.get()
        )
        if not ok:
            self.message.configure(text=msg, text_color=ERROR_COLOR)
            return
        self.e_qty.delete(0, "end")
        self.message.configure(text=msg, text_color=OK_COLOR)
        self.refresh()
        self.e_qty.focus()

    def _save_loaded(self):
        rate = day_loading.get_default_rate(self.user_id)
        if rate <= 0:
            self.message.configure(
                text="Avval g'isht ortish narxini kiriting va saqlang.",
                text_color=ERROR_COLOR,
            )
            return
        chosen = [wid for wid, var in self.load_checks.items() if var.get()]
        ok, msg = day_loading.set_loaded(
            self.user_id, self.e_date.get(), self.e_loaded.get(), str(rate), chosen
        )
        self.message.configure(text=msg, text_color=OK_COLOR if ok else ERROR_COLOR)
        if ok:
            self.refresh()

    def _delete(self, bkey):
        production.delete_batch(self.user_id, bkey)
        self.refresh()

    def _worker_line(self, card, name, amount):
        line = ctk.CTkFrame(card, fg_color="transparent")
        line.pack(fill="x")
        ctk.CTkLabel(line, text=name, anchor="w", width=300).pack(
            side="left", padx=14, pady=3
        )
        ctk.CTkLabel(line, text=f"{fmt_money(amount)} so'm", anchor="e", width=160).pack(
            side="left", padx=8, pady=3
        )

    def refresh(self):
        for widget in self.table.winfo_children():
            widget.destroy()

        day = self._current_day()
        if day is None:
            self.message.configure(
                text="Sanani YYYY-OO-KK ko'rinishida yozing.", text_color=ERROR_COLOR
            )
            self.total_label.configure(text="")
            return

        groups, total_qty, total_amount = production.list_day(self.user_id, day)
        load = day_loading.get_day(self.user_id, day)

        self.e_loaded.delete(0, "end")
        if load["qty"] > 0:
            self.e_loaded.insert(0, str(load["qty"]))
        if load["workers"]:
            saved = {w["id"] for w in load["workers"]}
            for wid, var in self.load_checks.items():
                var.set(wid in saved)

        # ---- Quyilgan ----
        ctk.CTkLabel(
            self.table, text="Shu kuni quyilgan",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(anchor="w", padx=4, pady=(6, 2))
        if not groups:
            ctk.CTkLabel(
                self.table, text="Bu kun uchun yozuv yo'q.", text_color="gray"
            ).pack(anchor="w", padx=4, pady=6)

        for g in groups:
            card = ctk.CTkFrame(self.table)
            card.pack(fill="x", pady=6, padx=2)
            head = ctk.CTkFrame(card, fg_color=("gray75", "gray30"))
            head.pack(fill="x")
            ctk.CTkLabel(
                head,
                text=(f"Jamoa quydi: {fmt_money(g['qty'])} dona  ×  "
                      f"{fmt_money(g['rate'])} so'm  =  {fmt_money(g['total'])} so'm"),
                font=ctk.CTkFont(weight="bold"),
            ).pack(side="left", padx=12, pady=8)
            ctk.CTkButton(
                head, text="O'chirish", width=80, fg_color="#c0392b",
                hover_color="#922b21", command=lambda k=g["key"]: self._delete(k),
            ).pack(side="right", padx=10)
            for w in g["workers"]:
                self._worker_line(card, w["name"], w["amount"])

        # ---- Ortilgan ----
        ctk.CTkLabel(
            self.table, text="Shu kuni ortilgan",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(anchor="w", padx=4, pady=(14, 2))
        if load["qty"] == 0:
            ctk.CTkLabel(
                self.table, text="Bu kun uchun ortish kiritilmagan.", text_color="gray"
            ).pack(anchor="w", padx=4, pady=6)
        else:
            card = ctk.CTkFrame(self.table)
            card.pack(fill="x", pady=6, padx=2)
            head = ctk.CTkFrame(card, fg_color=("gray75", "gray30"))
            head.pack(fill="x")
            ctk.CTkLabel(
                head,
                text=(f"Jamoa ortdi: {fmt_money(load['qty'])} dona  ×  "
                      f"{fmt_money(load['rate'])} so'm  =  {fmt_money(load['total'])} so'm"),
                font=ctk.CTkFont(weight="bold"),
            ).pack(side="left", padx=12, pady=8)
            for w in load["workers"]:
                self._worker_line(card, w["name"], w["amount"])

        self.total_label.configure(
            text=(f"Quyildi: {fmt_money(total_qty)} dona  |  {fmt_money(total_amount)} so'm\n"
                  f"Ortildi: {fmt_money(load['qty'])} dona  |  {fmt_money(load['total'])} so'm")
        )