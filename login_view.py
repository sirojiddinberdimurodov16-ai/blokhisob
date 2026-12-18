"""Kirish va ro'yxatdan o'tish oynasi."""
import customtkinter as ctk

import auth

TAB_LOGIN = "Kirish"
TAB_REGISTER = "Ro'yxatdan o'tish"
ERROR_COLOR = "#c0392b"
OK_COLOR = "#1e8449"


class LoginView(ctk.CTkFrame):
    def __init__(self, master, on_success):
        super().__init__(master)
        self.on_success = on_success

        card = ctk.CTkFrame(self)
        card.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            card, text="BlokHisob", font=ctk.CTkFont(size=28, weight="bold")
        ).pack(padx=40, pady=(30, 4))
        ctk.CTkLabel(
            card, text="G'isht va blok zavodi hisobi", text_color="gray"
        ).pack(pady=(0, 10))

        self.tabs = ctk.CTkTabview(card, width=330, height=360)
        self.tabs.pack(padx=30, pady=(0, 30))
        self.tabs.add(TAB_LOGIN)
        self.tabs.add(TAB_REGISTER)

        self._build_login_tab(self.tabs.tab(TAB_LOGIN))
        self._build_register_tab(self.tabs.tab(TAB_REGISTER))

        # Birinchi marta ochilganda hali hech kim yo'q: ro'yxatdan o'tish ochiladi
        if not auth.users_exist():
            self.tabs.set(TAB_REGISTER)

    # ---------- Kirish ----------
    def _build_login_tab(self, tab):
        self.login_username = ctk.CTkEntry(tab, placeholder_text="Login", width=270)
        self.login_username.pack(pady=(25, 10))

        self.login_password = ctk.CTkEntry(
            tab, placeholder_text="Parol", show="*", width=270
        )
        self.login_password.pack(pady=10)
        self.login_password.bind("<Return>", lambda e: self._do_login())

        self.login_message = ctk.CTkLabel(
            tab, text="", text_color=ERROR_COLOR, wraplength=270
        )
        self.login_message.pack(pady=5)

        ctk.CTkButton(tab, text="Kirish", width=270, command=self._do_login).pack(
            pady=10
        )

    def _do_login(self):
        user = auth.login(self.login_username.get(), self.login_password.get())
        if user is None:
            self.login_message.configure(
                text="Login yoki parol noto'g'ri.", text_color=ERROR_COLOR
            )
            return
        self.on_success(user)

    # ---------- Ro'yxatdan o'tish ----------
    def _build_register_tab(self, tab):
        self.reg_zavod = ctk.CTkEntry(tab, placeholder_text="Zavod nomi", width=270)
        self.reg_zavod.pack(pady=(15, 8))

        self.reg_username = ctk.CTkEntry(tab, placeholder_text="Login", width=270)
        self.reg_username.pack(pady=8)

        self.reg_password = ctk.CTkEntry(
            tab, placeholder_text="Parol (kamida 6 belgi)", show="*", width=270
        )
        self.reg_password.pack(pady=8)

        self.reg_password2 = ctk.CTkEntry(
            tab, placeholder_text="Parolni takrorlang", show="*", width=270
        )
        self.reg_password2.pack(pady=8)
        self.reg_password2.bind("<Return>", lambda e: self._do_register())

        self.reg_message = ctk.CTkLabel(
            tab, text="", text_color=ERROR_COLOR, wraplength=270
        )
        self.reg_message.pack(pady=4)

        ctk.CTkButton(
            tab, text="Ro'yxatdan o'tish", width=270, command=self._do_register
        ).pack(pady=8)

    def _do_register(self):
        if self.reg_password.get() != self.reg_password2.get():
            self.reg_message.configure(
                text="Parollar bir xil emas.", text_color=ERROR_COLOR
            )
            return

        ok, message = auth.register(
            self.reg_username.get(), self.reg_zavod.get(), self.reg_password.get()
        )
        if not ok:
            self.reg_message.configure(text=message, text_color=ERROR_COLOR)
            return

        # Muvaffaqiyatli: kirish oynasiga o'tib, loginni to'ldirib qo'yamiz
        username = self.reg_username.get().strip().lower()
        for entry in (
            self.reg_zavod,
            self.reg_username,
            self.reg_password,
            self.reg_password2,
        ):
            entry.delete(0, "end")
        self.reg_message.configure(text="")

        self.tabs.set(TAB_LOGIN)
        self.login_username.delete(0, "end")
        self.login_username.insert(0, username)
        self.login_message.configure(text=message, text_color=OK_COLOR)
        self.login_password.focus()