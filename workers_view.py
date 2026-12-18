"""Ishchilar bo'limi oynasi."""
from datetime import date

import customtkinter as ctk

import workers

ERROR_COLOR = "#c0392b"
OK_COLOR = "#1e8449"


def fmt_money(value):
    return f"{value:,.2f}".rstrip("0").rstrip(".").replace(",", " ")


class WorkersView(ctk.CTkFrame):
    def __init__(self, master, user_id):
        super().__init__(master, fg_color="transparent")
        self.user_id = user_id

        ctk.CTkLabel(
            self, text="Ishchilar", font=ctk.CTkFont(size=24, weight="bold")
        ).pack(anchor="w", padx=30, pady=(30, 10))

        # ---- Qo'shish formasi ----
        form = ctk.CTkFrame(self)
        form.pack(fill="x", padx=30, pady=(0, 10))

        self.e_name = ctk.CTkEntry(form, placeholder_text="Ism-familiya", width=220)
        self.e_phone = ctk.CTkEntry(form, placeholder_text="Telefon", width=160)
        self.e_position = ctk.CTkEntry(form, placeholder_text="Lavozimi", width=160)
        self.e_rate = ctk.CTkEntry(
            form, placeholder_text="Ishbay haq (so'm/dona)", width=220
        )
        self.e_date = ctk.CTkEntry(form, placeholder_text="Ishga kirgan sana", width=160)
        self.e_date.insert(0, date.today().isoformat())

        self.e_name.grid(row=0, column=0, padx=8, pady=8)
        self.e_phone.grid(row=0, column=1, padx=8, pady=8)
        self.e_position.grid(row=0, column=2, padx=8, pady=8)
        self.e_rate.grid(row=1, column=0, padx=8, pady=8)
        self.e_date.grid(row=1, column=1, padx=8, pady=8)
        ctk.CTkButton(form, text="Qo'shish", width=160, command=self._add).grid(
            row=1, column=2, padx=8, pady=8
        )

        self.message = ctk.CTkLabel(self, text="", text_color=ERROR_COLOR)
        self.message.pack(anchor="w", padx=30)

        # ---- Ro'yxat ----
        self.list_frame = ctk.CTkScrollableFrame(self)
        self.list_frame.pack(fill="both", expand=True, padx=30, pady=(5, 20))

        self.refresh()

    def _add(self):
        ok, msg = workers.add_worker(
            self.user_id,
            self.e_name.get(),
            self.e_phone.get(),
            self.e_position.get(),
            self.e_rate.get(),
            self.e_date.get(),
        )
        if not ok:
            self.message.configure(text=msg, text_color=ERROR_COLOR)
            return

        for entry in (self.e_name, self.e_phone, self.e_position, self.e_rate):
            entry.delete(0, "end")
        self.message.configure(text=msg, text_color=OK_COLOR)
        self.refresh()

    def _toggle(self, worker_id, make_active):
        workers.set_active(self.user_id, worker_id, make_active)
        self.refresh()

    def refresh(self):
        for widget in self.list_frame.winfo_children():
            widget.destroy()

        items = workers.list_workers(self.user_id)
        if not items:
            ctk.CTkLabel(
                self.list_frame, text="Hozircha ishchi yo'q.", text_color="gray"
            ).pack(pady=20)
            return

        for w in items:
            row = ctk.CTkFrame(self.list_frame)
            row.pack(fill="x", pady=4)

            gray = None if w["active"] else "gray"
            info = (
                f"{w['full_name']}\n"
                f"{w['position'] or '-'}  |  {w['phone'] or '-'}  |  "
                f"{fmt_money(w['rate'])} so'm/dona  |  {w['hire_date']}"
            )
            ctk.CTkLabel(row, text=info, justify="left", anchor="w", text_color=gray).pack(
                side="left", padx=12, pady=8
            )

            if w["active"]:
                ctk.CTkButton(
                    row, text="Ishdan ketdi", width=110, fg_color="#c0392b",
                    hover_color="#922b21",
                    command=lambda i=w["id"]: self._toggle(i, False),
                ).pack(side="right", padx=12)
            else:
                ctk.CTkButton(
                    row, text="Qayta faol", width=110, fg_color="#1e8449",
                    hover_color="#196f3d",
                    command=lambda i=w["id"]: self._toggle(i, True),
                ).pack(side="right", padx=12)