"""Kirgandan keyin chiqadigan asosiy oyna."""
import customtkinter as ctk

from home_view import HomeView
from workers_view import WorkersView
from production_view import ProductionView
from orders_view import OrdersView
from materials_view import MaterialsView
from trips_view import TripsView
from reports_view import ReportsView

MENU = [
    "Bosh sahifa",
    "Ishchilar",
    "Ishlab chiqarish",
    "Xom ashyo",
    "Buyurtmalar",
    "Reyslar",
    "Hisobotlar",
]


class MainView(ctk.CTkFrame):
    def __init__(self, master, user, on_logout):
        super().__init__(master)
        self.user = user

        # Yuqori panel
        top = ctk.CTkFrame(self, height=54, corner_radius=0)
        top.pack(fill="x")
        ctk.CTkLabel(
            top, text=user["zavod_nomi"], font=ctk.CTkFont(size=18, weight="bold")
        ).pack(side="left", padx=20, pady=12)
        ctk.CTkButton(top, text="Chiqish", width=90, command=on_logout).pack(
            side="right", padx=20
        )
        ctk.CTkLabel(top, text=user["username"], text_color="gray").pack(
            side="right", padx=5
        )

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True)

        # Chap menyu
        side = ctk.CTkFrame(body, width=200, corner_radius=0)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        for name in MENU:
            ctk.CTkButton(
                side,
                text=name,
                anchor="w",
                height=38,
                fg_color="transparent",
                text_color=("gray10", "gray90"),
                hover_color=("gray75", "gray30"),
                command=lambda n=name: self.show_section(n),
            ).pack(fill="x", padx=10, pady=(8, 0))

        # O'ng tomon: tanlangan bo'lim
        self.content = ctk.CTkFrame(body, fg_color="transparent")
        self.content.pack(side="left", fill="both", expand=True)

        self.show_section("Bosh sahifa")

    def show_section(self, name):
        for widget in self.content.winfo_children():
            widget.destroy()

        uid = self.user["id"]
        if name == "Bosh sahifa":
            HomeView(self.content, self.user).pack(fill="both", expand=True)
        elif name == "Ishchilar":
            WorkersView(self.content, uid).pack(fill="both", expand=True)
        elif name == "Ishlab chiqarish":
            ProductionView(self.content, uid).pack(fill="both", expand=True)
        elif name == "Xom ashyo":
            MaterialsView(self.content, uid).pack(fill="both", expand=True)
        elif name == "Buyurtmalar":
            OrdersView(self.content, uid).pack(fill="both", expand=True)
        elif name == "Reyslar":
            TripsView(self.content, uid).pack(fill="both", expand=True)
        elif name == "Hisobotlar":
            ReportsView(self.content, uid).pack(fill="both", expand=True)