"""Xom ashyo bo'limi oynasi."""
from datetime import date
from tkinter import messagebox

import customtkinter as ctk

import materials
from workers_view import fmt_money

ERROR_COLOR = "#c0392b"
OK_COLOR = "#1e8449"
KINDS = {"Kirim (olindi)": "in", "Chiqim (ishlatildi)": "out"}


class MaterialsView(ctk.CTkScrollableFrame):
    def __init__(self, master, user_id):
        super().__init__(master, fg_color="transparent")
        self.user_id = user_id
        self.ids = {}  # menyudagi nom -> material id

        # ---- Sarlavha va ogohlantirish ----
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=30, pady=(25, 8))
        ctk.CTkLabel(
            head, text="Xom ashyo", font=ctk.CTkFont(size=24, weight="bold")
        ).pack(side="left")
        self.alert_label = ctk.CTkLabel(
            head, text="", text_color=ERROR_COLOR,
            font=ctk.CTkFont(size=16, weight="bold"),
        )
        self.alert_label.pack(side="right")

        # ---- 1) Yangi material ----
        f1 = ctk.CTkFrame(self)
        f1.pack(fill="x", padx=30, pady=(0, 4))
        ctk.CTkLabel(f1, text="Yangi material:", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, columnspan=4, sticky="w", padx=12, pady=(8, 0)
        )
        self.e_name = ctk.CTkEntry(f1, placeholder_text="Nomi (sement, qum...)", width=200)
        self.unit_menu = ctk.CTkOptionMenu(f1, values=materials.UNITS, width=100)
        self.e_min = ctk.CTkEntry(f1, placeholder_text="Kam qolsa ogohlantir", width=170)
        self.e_name.grid(row=1, column=0, padx=8, pady=8)
        self.unit_menu.grid(row=1, column=1, padx=8, pady=8)
        self.e_min.grid(row=1, column=2, padx=8, pady=8)
        ctk.CTkButton(f1, text="Material qo'shish", width=150,
                      command=self._add_material).grid(row=1, column=3, padx=8, pady=8)

        # ---- 2) Kirim / chiqim ----
        f2 = ctk.CTkFrame(self)
        f2.pack(fill="x", padx=30, pady=(0, 4))
        ctk.CTkLabel(f2, text="Kirim yoki chiqim:", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, columnspan=4, sticky="w", padx=12, pady=(8, 0)
        )
        self.material_menu = ctk.CTkOptionMenu(f2, values=["Material yo'q"], width=200)
        self.kind_menu = ctk.CTkOptionMenu(f2, values=list(KINDS), width=180)
        self.e_qty = ctk.CTkEntry(f2, placeholder_text="Miqdor", width=110)
        self.e_price = ctk.CTkEntry(f2, placeholder_text="Narx (faqat kirimda)", width=160)
        self.e_note = ctk.CTkEntry(f2, placeholder_text="Kimdan / izoh", width=200)
        self.e_date = ctk.CTkEntry(f2, placeholder_text="Sana", width=120)
        self.e_date.insert(0, date.today().isoformat())
        self.material_menu.grid(row=1, column=0, padx=8, pady=8)
        self.kind_menu.grid(row=1, column=1, padx=8, pady=8)
        self.e_qty.grid(row=1, column=2, padx=8, pady=8)
        self.e_price.grid(row=1, column=3, padx=8, pady=8)
        self.e_note.grid(row=2, column=0, padx=8, pady=8)
        self.e_date.grid(row=2, column=1, padx=8, pady=8)
        ctk.CTkButton(f2, text="Saqlash", width=110,
                      command=self._add_move).grid(row=2, column=2, padx=8, pady=8)

        self.message = ctk.CTkLabel(self, text="", text_color=ERROR_COLOR)
        self.message.pack(anchor="w", padx=30)

        # ---- Materiallar ro'yxati ----
        self.list_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.list_frame.pack(fill="x", padx=30, pady=(5, 20))

        self.refresh()

    def _add_material(self):
        ok, msg = materials.add_material(
            self.user_id, self.e_name.get(), self.unit_menu.get(), self.e_min.get()
        )
        self.message.configure(text=msg, text_color=OK_COLOR if ok else ERROR_COLOR)
        if ok:
            self.e_name.delete(0, "end")
            self.e_min.delete(0, "end")
            self.refresh()

    def _add_move(self):
        material_id = self.ids.get(self.material_menu.get())
        kind = KINDS[self.kind_menu.get()]
        ok, msg = materials.add_move(
            self.user_id, material_id, kind, self.e_qty.get(),
            self.e_price.get(), self.e_note.get(), self.e_date.get(),
        )
        self.message.configure(text=msg, text_color=OK_COLOR if ok else ERROR_COLOR)
        if ok:
            for entry in (self.e_qty, self.e_price, self.e_note):
                entry.delete(0, "end")
            self.refresh()

    def _delete(self, material_id, name):
        if messagebox.askyesno(
            "O'chirish", f"«{name}» va uning barcha kirim-chiqimlari o'chirilsinmi?"
        ):
            materials.delete_material(self.user_id, material_id)
            self.refresh()

    def refresh(self):
        for widget in self.list_frame.winfo_children():
            widget.destroy()

        items = materials.list_materials(self.user_id)

        # Kirim/chiqim menyusini yangilash
        self.ids = {m["name"]: m["id"] for m in items}
        names = list(self.ids) or ["Material yo'q"]
        current = self.material_menu.get()
        self.material_menu.configure(values=names)
        self.material_menu.set(current if current in self.ids else names[0])

        if not items:
            ctk.CTkLabel(
                self.list_frame, text="Hozircha material yo'q. Yuqorida qo'shing.",
                text_color="gray",
            ).pack(pady=20)

        low_count = 0
        for m in items:
            card = ctk.CTkFrame(self.list_frame)
            card.pack(fill="x", pady=5)

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x")
            ctk.CTkLabel(
                top, text=m["name"], font=ctk.CTkFont(size=16, weight="bold")
            ).pack(side="left", padx=12, pady=(8, 2))
            ctk.CTkButton(
                top, text="O'chirish", width=80, fg_color="#c0392b",
                hover_color="#922b21",
                command=lambda i=m["id"], n=m["name"]: self._delete(i, n),
            ).pack(side="right", padx=10, pady=(8, 2))

            stock_text = f"Qoldiq: {fmt_money(m['stock'])} {m['unit']}"
            if m["low"]:
                low_count += 1
                stock_text += "   KAM QOLDI!"
                color = ERROR_COLOR
            else:
                color = OK_COLOR
            ctk.CTkLabel(
                card, text=stock_text, text_color=color,
                font=ctk.CTkFont(weight="bold"),
            ).pack(anchor="w", padx=12)

            info = []
            if m["min_qty"] > 0:
                info.append(f"Ogohlantirish chegarasi: {fmt_money(m['min_qty'])} {m['unit']}")
            if m["last_price"] > 0:
                info.append(f"Oxirgi narx: {fmt_money(m['last_price'])} so'm")
            if info:
                ctk.CTkLabel(card, text="   |   ".join(info), text_color="gray").pack(
                    anchor="w", padx=12
                )

            for mv in m["moves"]:
                sign = "+" if mv["kind"] == "in" else "-"
                line = f"{mv['move_date']}   {sign}{fmt_money(mv['qty'])} {m['unit']}"
                if mv["kind"] == "in" and mv["price"] > 0:
                    line += f"   × {fmt_money(mv['price'])} so'm"
                if mv["note"]:
                    line += f"   ({mv['note']})"
                ctk.CTkLabel(
                    card, text=line, anchor="w",
                    text_color=OK_COLOR if mv["kind"] == "in" else ERROR_COLOR,
                ).pack(anchor="w", padx=20)
            ctk.CTkLabel(card, text="").pack(pady=2)

        self.alert_label.configure(
            text=f"Kam qolgan: {low_count} ta" if low_count else ""
        )