"""Buyurtmalar bo'limi oynasi: butun sahifa o'raladi, to'lov oynasi bilan."""
import tkinter
from datetime import date, timedelta
from tkinter import messagebox

import customtkinter as ctk

import orders
from workers_view import fmt_money

ERROR_COLOR = "#c0392b"
OK_COLOR = "#1e8449"


class PayDialog(ctk.CTkToplevel):
    """To'lov oynasi: qarzni ko'rsatadi, qoldiqni o'zi hisoblaydi."""

    def __init__(self, master, customer, debt):
        super().__init__(master)
        self.title("To'lov")
        self.geometry("440x380")
        self.resizable(False, False)
        self.debt = debt
        self.result = None  # ("pay" yoki "full", summa matni)

        ctk.CTkLabel(
            self, text=customer, font=ctk.CTkFont(size=18, weight="bold")
        ).pack(pady=(20, 4))
        ctk.CTkLabel(
            self, text=f"Qolgan qarz: {fmt_money(debt)} so'm",
            text_color=ERROR_COLOR, font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(pady=(0, 12))

        self.entry = ctk.CTkEntry(
            self, placeholder_text="Mijoz bergan summa (so'm)", width=320
        )
        self.entry.pack(pady=6)
        self.entry.bind("<KeyRelease>", self._update)
        self.entry.bind("<Return>", lambda e: self._pay())

        self.info = ctk.CTkLabel(self, text="", wraplength=380)
        self.info.pack(pady=4)

        ctk.CTkButton(
            self, text="To'lovni saqlash", width=320, command=self._pay
        ).pack(pady=(8, 4))
        ctk.CTkButton(
            self, text="To'liq to'landi", width=320, fg_color=OK_COLOR,
            hover_color="#196f3d", command=self._full,
        ).pack(pady=4)

        ctk.CTkLabel(
            self,
            text=(
                "«To'lovni saqlash»: yozgan summangiz qarzdan ayriladi, qolgani "
                "qarz bo'lib turadi. «To'liq to'landi»: butun qolgan qarz bir "
                "bosishda to'lanadi."
            ),
            text_color="gray", wraplength=380, justify="left",
        ).pack(pady=(10, 0), padx=20)

        self.transient(master.winfo_toplevel())
        self.after(150, self._focus)

    def _focus(self):
        try:
            self.grab_set()
            self.lift()
            self.entry.focus()
        except tkinter.TclError:
            pass

    def _update(self, _event=None):
        text = self.entry.get().replace(" ", "").replace(",", ".")
        if not text:
            self.info.configure(text="")
            return
        try:
            amount = float(text)
        except ValueError:
            self.info.configure(text="Summa raqam bo'lishi kerak.", text_color=ERROR_COLOR)
            return
        left = self.debt - amount
        if left > 0:
            self.info.configure(
                text=f"Qoladi: {fmt_money(left)} so'm", text_color=ERROR_COLOR
            )
        elif left == 0:
            self.info.configure(text="Qarz to'liq yopiladi.", text_color=OK_COLOR)
        else:
            self.info.configure(
                text="Summa qarzdan katta bo'lishi mumkin emas.", text_color=ERROR_COLOR
            )

    def _pay(self):
        self.result = ("pay", self.entry.get())
        self.destroy()

    def _full(self):
        self.result = ("full", "")
        self.destroy()


class OrdersView(ctk.CTkScrollableFrame):
    def __init__(self, master, user_id):
        super().__init__(master, fg_color="transparent")
        self._wheel_acc = 0
        self.user_id = user_id
        self.draft = []  # hali saqlanmagan mahsulot qatorlari

        # ---- Sarlavha va jami qarz ----
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=30, pady=(25, 8))
        ctk.CTkLabel(
            head, text="Buyurtmalar", font=ctk.CTkFont(size=24, weight="bold")
        ).pack(side="left")
        self.total_label = ctk.CTkLabel(
            head, text="", text_color=ERROR_COLOR,
            font=ctk.CTkFont(size=16, weight="bold"),
        )
        self.total_label.pack(side="right")

        # ---- 1) Mijoz ma'lumoti ----
        f1 = ctk.CTkFrame(self)
        f1.pack(fill="x", padx=30, pady=(0, 4))
        self.e_customer = ctk.CTkEntry(f1, placeholder_text="Mijoz ismi", width=200)
        self.e_phone = ctk.CTkEntry(f1, placeholder_text="Telefon", width=150)
        self.e_ready = ctk.CTkEntry(f1, placeholder_text="Tayyor bo'lish sanasi", width=150)
        self.e_ready.insert(0, (date.today() + timedelta(days=3)).isoformat())
        self.e_customer.grid(row=0, column=0, padx=8, pady=8)
        self.e_phone.grid(row=0, column=1, padx=8, pady=8)
        self.e_ready.grid(row=0, column=2, padx=8, pady=8)

        # ---- 2) Mahsulot qatorini qo'shish ----
        f2 = ctk.CTkFrame(self)
        f2.pack(fill="x", padx=30, pady=(0, 4))
        self.product_menu = ctk.CTkOptionMenu(f2, values=orders.PRODUCTS, width=240)
        self.e_qty = ctk.CTkEntry(f2, placeholder_text="Soni (dona)", width=110)
        self.e_price = ctk.CTkEntry(f2, placeholder_text="1 donasi narxi", width=130)
        self.e_price.bind("<Return>", lambda e: self._add_line())
        self.product_menu.grid(row=0, column=0, padx=8, pady=8)
        self.e_qty.grid(row=0, column=1, padx=8, pady=8)
        self.e_price.grid(row=0, column=2, padx=8, pady=8)
        ctk.CTkButton(f2, text="+ Mahsulot qo'shish", width=160,
                      command=self._add_line).grid(row=0, column=3, padx=8, pady=8)

        # ---- 3) Hozirgi buyurtma tarkibi ----
        self.draft_box = ctk.CTkFrame(self, fg_color=("gray85", "gray20"))
        self.draft_box.pack(fill="x", padx=30, pady=(0, 4))

        # ---- 4) Zakalat va saqlash ----
        f3 = ctk.CTkFrame(self)
        f3.pack(fill="x", padx=30, pady=(0, 4))
        self.e_deposit = ctk.CTkEntry(f3, placeholder_text="Zakalat (so'm)", width=150)
        self.e_deposit.grid(row=0, column=0, padx=8, pady=8)
        ctk.CTkButton(f3, text="Buyurtmani saqlash", width=180,
                      command=self._save).grid(row=0, column=1, padx=8, pady=8)

        self.message = ctk.CTkLabel(self, text="", text_color=ERROR_COLOR)
        self.message.pack(anchor="w", padx=30)

        # ---- Buyurtmalar ro'yxati ----
        self.list_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.list_frame.pack(fill="x", padx=30, pady=(5, 20))

        self.refresh_draft()
        self.refresh()

    # ---------- Touchpad va g'ildirak ----------
    def _mouse_wheel_all(self, event):
        """Touchpad (mayda qadamlar) va oddiy g'ildirak bilan silliq aylantirish."""
        check = getattr(self, "check_if_master_is_canvas", None)
        if check is not None and not check(event.widget):
            return
        if self._parent_canvas.yview() == (0.0, 1.0):
            return  # hammasi sig'ib turibdi, aylantirish kerak emas
        self._wheel_acc += event.delta
        steps = int(self._wheel_acc / 40)
        if steps:
            self._wheel_acc -= steps * 40
            self._parent_canvas.yview("scroll", -steps, "units")

    # ---------- Hozirgi buyurtma tarkibi ----------
    def _add_line(self):
        ok, result = orders.parse_item(
            self.product_menu.get(), self.e_qty.get(), self.e_price.get()
        )
        if not ok:
            self.message.configure(text=result, text_color=ERROR_COLOR)
            return
        self.draft.append(result)
        self.e_qty.delete(0, "end")
        self.e_price.delete(0, "end")
        self.message.configure(text="")
        self.refresh_draft()
        self.e_qty.focus()

    def _remove_line(self, index):
        del self.draft[index]
        self.refresh_draft()

    def refresh_draft(self):
        for widget in self.draft_box.winfo_children():
            widget.destroy()

        if not self.draft:
            ctk.CTkLabel(
                self.draft_box,
                text="Buyurtmaga hali mahsulot qo'shilmagan.",
                text_color="gray",
            ).pack(anchor="w", padx=12, pady=6)
            return

        total = 0
        for i, (product, qty, price) in enumerate(self.draft):
            line = ctk.CTkFrame(self.draft_box, fg_color="transparent")
            line.pack(fill="x")
            summa = qty * price
            total += summa
            ctk.CTkLabel(
                line,
                text=(f"{product}: {fmt_money(qty)} × {fmt_money(price)} = "
                      f"{fmt_money(summa)} so'm"),
                anchor="w",
            ).pack(side="left", padx=12, pady=2)
            ctk.CTkButton(
                line, text="x", width=30, fg_color="#c0392b", hover_color="#922b21",
                command=lambda idx=i: self._remove_line(idx),
            ).pack(side="right", padx=10, pady=2)
        ctk.CTkLabel(
            self.draft_box, text=f"Buyurtma jami: {fmt_money(total)} so'm",
            font=ctk.CTkFont(weight="bold"),
        ).pack(anchor="e", padx=12, pady=(2, 6))

    # ---------- Saqlash ----------
    def _save(self):
        ok, msg = orders.add_order(
            self.user_id,
            self.e_customer.get(),
            self.e_phone.get(),
            self.draft,
            self.e_deposit.get(),
            self.e_ready.get(),
        )
        if not ok:
            self.message.configure(text=msg, text_color=ERROR_COLOR)
            return
        for entry in (self.e_customer, self.e_phone, self.e_qty,
                      self.e_price, self.e_deposit):
            entry.delete(0, "end")
        self.draft.clear()
        self.message.configure(text=msg, text_color=OK_COLOR)
        self.refresh_draft()
        self.refresh()

    # ---------- Boshqa amallar ----------
    def _pay(self, order):
        dialog = PayDialog(self, order["customer"], order["debt"])
        self.wait_window(dialog)
        if dialog.result is None:
            return
        kind, text = dialog.result
        if kind == "full":
            ok, msg = orders.settle(self.user_id, order["id"])
        else:
            ok, msg = orders.add_payment(self.user_id, order["id"], text)
        self.message.configure(text=msg, text_color=OK_COLOR if ok else ERROR_COLOR)
        if ok:
            self.refresh()

    def _status(self, order_id, status):
        orders.set_status(self.user_id, order_id, status)

    def _delete(self, order_id):
        if messagebox.askyesno("O'chirish", "Buyurtma va uning to'lovlari o'chirilsinmi?"):
            orders.delete_order(self.user_id, order_id)
            self.refresh()

    # ---------- Buyurtmalar ro'yxati ----------
    def refresh(self):
        for widget in self.list_frame.winfo_children():
            widget.destroy()

        items = orders.list_orders(self.user_id)
        if not items:
            ctk.CTkLabel(
                self.list_frame, text="Hozircha buyurtma yo'q.", text_color="gray"
            ).pack(pady=20)

        total_debt = 0
        for o in items:
            card = ctk.CTkFrame(self.list_frame)
            card.pack(fill="x", pady=5)

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x")
            ctk.CTkLabel(
                top,
                text=f"#{o['queue_no']}  {o['customer']}  |  {o['phone'] or '-'}",
                font=ctk.CTkFont(weight="bold"),
            ).pack(side="left", padx=12, pady=(8, 2))
            ctk.CTkButton(
                top, text="O'chirish", width=80, fg_color="#c0392b",
                hover_color="#922b21", command=lambda i=o["id"]: self._delete(i),
            ).pack(side="right", padx=10, pady=(8, 2))

            lines = "\n".join(
                f"{it['product']}: {fmt_money(it['quantity'])} dona × "
                f"{fmt_money(it['price'])} = {fmt_money(it['quantity'] * it['price'])} so'm"
                for it in o["items"]
            )
            summary = (
                f"Jami: {fmt_money(o['total'])} so'm   |   "
                f"To'langan: {fmt_money(o['paid'])} so'm"
            )
            summary += f"\nTayyor bo'lish sanasi: {o['ready_date']}"
            ctk.CTkLabel(
                card, anchor="w", justify="left", text=f"{lines}\n{summary}",
            ).pack(anchor="w", padx=12)

            bottom = ctk.CTkFrame(card, fg_color="transparent")
            bottom.pack(fill="x", pady=(2, 8))
            debt = o["debt"]
            if debt > 0:
                debt_text, debt_color = f"Qarz: {fmt_money(debt)} so'm", ERROR_COLOR
                if o["status"] != "Yetkazildi":
                    total_debt += debt
            else:
                debt_text, debt_color = "To'liq to'langan", OK_COLOR
            ctk.CTkLabel(
                bottom, text=debt_text, text_color=debt_color,
                font=ctk.CTkFont(weight="bold"),
            ).pack(side="left", padx=12)

            menu = ctk.CTkOptionMenu(
                bottom, values=orders.STATUSES, width=150,
                command=lambda v, i=o["id"]: self._status(i, v),
            )
            menu.set(o["status"])
            menu.pack(side="right", padx=10)
            if debt > 0:
                ctk.CTkButton(
                    bottom, text="To'lov qo'shish", width=120,
                    command=lambda ord_=o: self._pay(ord_),
                ).pack(side="right", padx=4)

        self.total_label.configure(
            text=f"Faol buyurtmalar bo'yicha jami qarz: {fmt_money(total_debt)} so'm"
        )