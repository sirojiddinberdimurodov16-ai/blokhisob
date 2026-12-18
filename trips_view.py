"""Reyslar bo'limi oynasi."""
from datetime import date
from tkinter import messagebox

import customtkinter as ctk

import production
import trips
from workers_view import fmt_money

ERROR_COLOR = "#c0392b"
OK_COLOR = "#1e8449"


class TripsView(ctk.CTkScrollableFrame):
    def __init__(self, master, user_id):
        super().__init__(master, fg_color="transparent")
        self.user_id = user_id
        self.order_map = {}

        ctk.CTkLabel(
            self, text="Reyslar", font=ctk.CTkFont(size=24, weight="bold")
        ).pack(anchor="w", padx=30, pady=(25, 8))

        # ---- Standart yuklash narxlari (har bir mahsulot uchun alohida) ----
        rate_box = ctk.CTkFrame(self)
        rate_box.pack(fill="x", padx=30, pady=(0, 4))
        ctk.CTkLabel(
            rate_box, text="1 dona yuklash narxi (so'm):",
            font=ctk.CTkFont(weight="bold"),
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=12, pady=(8, 2))
        saved_rates = trips.get_load_rates(user_id)
        self.default_entries = {}
        for i, product in enumerate(trips.PRODUCTS):
            ctk.CTkLabel(rate_box, text=product, anchor="w").grid(
                row=1 + i, column=0, sticky="w", padx=12, pady=4
            )
            entry = ctk.CTkEntry(rate_box, width=120)
            entry.grid(row=1 + i, column=1, padx=8, pady=4, sticky="w")
            if saved_rates[product] > 0:
                entry.insert(0, fmt_money(saved_rates[product]))
            self.default_entries[product] = entry
        ctk.CTkButton(
            rate_box, text="Narxlarni saqlash", width=150,
            command=self._save_default_rates,
        ).grid(row=1 + len(trips.PRODUCTS), column=0, padx=12, pady=(4, 10), sticky="w")

        # ---- Yangi reys ----
        form = ctk.CTkFrame(self)
        form.pack(fill="x", padx=30, pady=(0, 4))
        ctk.CTkLabel(form, text="Yangi reys:", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, columnspan=4, sticky="w", padx=12, pady=(8, 0)
        )
        self.order_menu = ctk.CTkOptionMenu(
            form, values=["Ochiq buyurtma yo'q"], width=260,
            command=self._on_order_change,
        )
        self.e_date = ctk.CTkEntry(form, placeholder_text="Sana", width=120)
        self.e_date.insert(0, date.today().isoformat())
        self.e_driver = ctk.CTkEntry(form, placeholder_text="Haydovchi / mashina", width=200)
        self.order_menu.grid(row=1, column=0, padx=8, pady=8)
        self.e_date.grid(row=1, column=1, padx=8, pady=8)
        self.e_driver.grid(row=1, column=2, columnspan=2, padx=8, pady=8, sticky="w")

        self.info_label = ctk.CTkLabel(
            form, text="", justify="left", anchor="w", text_color="gray"
        )
        self.info_label.grid(row=2, column=0, columnspan=4, sticky="w", padx=12)

        self.qty_entries = {}
        self.rate_entries = {}
        for i, product in enumerate(trips.PRODUCTS):
            ctk.CTkLabel(form, text=product, anchor="w").grid(
                row=3 + i, column=0, sticky="w", padx=12, pady=4
            )
            qty = ctk.CTkEntry(form, placeholder_text="Soni (dona)", width=120)
            qty.grid(row=3 + i, column=1, padx=8, pady=4, sticky="w")
            qty.bind("<KeyRelease>", lambda e: self._preview())
            self.qty_entries[product] = qty

            rate = ctk.CTkEntry(form, placeholder_text="1 dona yuklash narxi", width=160)
            rate.grid(row=3 + i, column=2, padx=8, pady=4, sticky="w")
            rate.bind("<KeyRelease>", lambda e: self._preview())
            self.rate_entries[product] = rate

        row = 3 + len(trips.PRODUCTS)
        self.preview_label = ctk.CTkLabel(
            form, text="", anchor="w", justify="left", font=ctk.CTkFont(weight="bold")
        )
        self.preview_label.grid(
            row=row, column=0, columnspan=4, sticky="w", padx=12, pady=(8, 4)
        )

        ctk.CTkLabel(
            form, text="Yuklagan ishchilar:", font=ctk.CTkFont(weight="bold")
        ).grid(row=row + 1, column=0, columnspan=4, sticky="w", padx=12, pady=(8, 2))
        self.workers = production.active_workers(user_id)
        self.checks = {}
        for i, w in enumerate(self.workers):
            var = ctk.BooleanVar(value=True)
            ctk.CTkCheckBox(
                form, text=w["full_name"], variable=var, onvalue=True, offvalue=False,
                command=self._preview,
            ).grid(row=row + 2 + i // 3, column=i % 3, sticky="w", padx=12, pady=4)
            self.checks[w["id"]] = var
        if not self.workers:
            ctk.CTkLabel(form, text="Faol ishchi yo'q.", text_color="gray").grid(
                row=row + 2, column=0, padx=12, pady=4, sticky="w"
            )
        last = row + 3 + len(self.workers) // 3
        ctk.CTkButton(form, text="Reysni saqlash", width=160, command=self._save).grid(
            row=last, column=0, padx=8, pady=10, sticky="w"
        )

        self.message = ctk.CTkLabel(self, text="", text_color=ERROR_COLOR)
        self.message.pack(anchor="w", padx=30)

        # ---- Reyslar ro'yxati ----
        self.list_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.list_frame.pack(fill="x", padx=30, pady=(5, 20))

        self.refresh()

    @staticmethod
    def _set_entry(entry, text):
        entry.delete(0, "end")
        if text:
            entry.insert(0, text)

    def _fill_rates_from_defaults(self):
        rates = trips.get_load_rates(self.user_id)
        for product, entry in self.rate_entries.items():
            self._set_entry(entry, fmt_money(rates[product]) if rates[product] > 0 else "")

    # ---------- Standart narxlar ----------
    def _save_default_rates(self):
        ok, msg = trips.set_load_rates(
            self.user_id, {p: e.get() for p, e in self.default_entries.items()}
        )
        self.message.configure(text=msg, text_color=OK_COLOR if ok else ERROR_COLOR)
        if ok:
            self._fill_rates_from_defaults()
            self._preview()

    # ---------- Yuklash haqini oldindan ko'rsatish ----------
    def _preview(self):
        ok, items = trips.parse_qtys({p: e.get() for p, e in self.qty_entries.items()})
        if not ok or not items:
            self.preview_label.configure(text="")
            return
        ok, rates = trips.parse_rates({p: e.get() for p, e in self.rate_entries.items()})
        if not ok:
            self.preview_label.configure(text="")
            return
        parts = []
        for product, qty in items.items():
            rate = rates.get(product, 0)
            parts.append(f"{fmt_money(qty)} x {fmt_money(rate)} = {fmt_money(qty * rate)}")
        fee = trips.calc_fee(items, rates)
        count = sum(1 for var in self.checks.values() if var.get())
        text = "Yuklash haqi: " + "  +  ".join(parts) + f"  =  {fmt_money(fee)} so'm"
        if count and fee > 0:
            text += f"  (har biriga {fmt_money(fee / count)})"
        self.preview_label.configure(text=text, wraplength=700)

    # ---------- Buyurtma tanlanganda ----------
    def _on_order_change(self, label):
        order = self.order_map.get(label)
        for entry in self.qty_entries.values():
            entry.delete(0, "end")
        if order is None:
            self.info_label.configure(text="")
            self._preview()
            return

        lines = []
        for ln in order["lines"]:
            lines.append(
                f"{ln['product']}: buyurtma {fmt_money(ln['ordered'])}, "
                f"yuborilgan {fmt_money(ln['sent'])}, qoldi {fmt_money(ln['left'])}"
            )
            default = trips.DEFAULT_QTY.get(ln["product"])
            if default and ln["left"] > 0:
                self.qty_entries[ln["product"]].insert(0, str(min(default, ln["left"])))
        self.info_label.configure(text="\n".join(lines))
        self._preview()

    # ---------- Saqlash ----------
    def _save(self):
        order = self.order_map.get(self.order_menu.get())
        chosen = [wid for wid, var in self.checks.items() if var.get()]
        ok, msg = trips.add_trip(
            self.user_id,
            order["id"] if order else None,
            self.e_date.get(),
            self.e_driver.get(),
            {p: e.get() for p, e in self.qty_entries.items()},
            {p: e.get() for p, e in self.rate_entries.items()},
            chosen,
        )
        self.message.configure(text=msg, text_color=OK_COLOR if ok else ERROR_COLOR)
        if ok:
            self.e_driver.delete(0, "end")
            self.refresh()

    def _toggle(self, trip_id, var):
        trips.set_delivered(self.user_id, trip_id, var.get())

    def _delete(self, trip_id):
        if messagebox.askyesno("O'chirish", "Reys o'chirilsinmi?"):
            trips.delete_trip(self.user_id, trip_id)
            self.refresh()

    # ---------- Yangilash ----------
    def refresh(self):
        progress = trips.order_progress(self.user_id)
        self.order_map = {}
        for p in progress:
            if any(ln["left"] > 0 for ln in p["lines"]):
                self.order_map[f"#{p['queue_no']}  {p['customer']}"] = p
        labels = list(self.order_map) or ["Ochiq buyurtma yo'q"]
        current = self.order_menu.get()
        self.order_menu.configure(values=labels)
        self.order_menu.set(current if current in self.order_map else labels[0])
        self._on_order_change(self.order_menu.get())

        self._fill_rates_from_defaults()
        self._preview()

        for widget in self.list_frame.winfo_children():
            widget.destroy()
        items = trips.list_trips(self.user_id)
        if not items:
            ctk.CTkLabel(
                self.list_frame, text="Hozircha reys yo'q.", text_color="gray"
            ).pack(pady=20)

        for t in items:
            card = ctk.CTkFrame(self.list_frame)
            card.pack(fill="x", pady=5)

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x")
            title = f"{t['trip_date']}   #{t['queue_no']} {t['customer']}"
            if t["driver"]:
                title += f"   |   {t['driver']}"
            ctk.CTkLabel(top, text=title, font=ctk.CTkFont(weight="bold")).pack(
                side="left", padx=12, pady=(8, 2)
            )
            ctk.CTkButton(
                top, text="O'chirish", width=80, fg_color="#c0392b",
                hover_color="#922b21", command=lambda i=t["id"]: self._delete(i),
            ).pack(side="right", padx=10, pady=(8, 2))

            lines = []
            for it in t["items"]:
                line = f"{it['product']}: {fmt_money(it['quantity'])} dona"
                if it["rate"] > 0:
                    line += (
                        f"  x {fmt_money(it['rate'])} = "
                        f"{fmt_money(it['quantity'] * it['rate'])} so'm"
                    )
                lines.append(line)
            ctk.CTkLabel(card, text="\n".join(lines), anchor="w", justify="left").pack(
                anchor="w", padx=12
            )

            if t["load_fee"] > 0:
                who = ", ".join(
                    f"{l['full_name']} {fmt_money(l['amount'])}" for l in t["loaders"]
                )
                ctk.CTkLabel(
                    card,
                    text=f"Yuklash haqi jami: {fmt_money(t['load_fee'])} so'm  ({who})",
                    anchor="w", justify="left", text_color="gray", wraplength=700,
                ).pack(anchor="w", padx=12)

            var = ctk.BooleanVar(value=bool(t["delivered"]))
            ctk.CTkCheckBox(
                card, text="Yetkazildi", variable=var, onvalue=True, offvalue=False,
                command=lambda i=t["id"], v=var: self._toggle(i, v),
            ).pack(anchor="w", padx=12, pady=(4, 8))