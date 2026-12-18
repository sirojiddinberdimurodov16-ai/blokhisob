"""BlokHisob: dasturni ishga tushirish nuqtasi. PyCharm'da shu faylni Run qiling."""
import customtkinter as ctk

from database import init_db
from login_view import LoginView
from main_view import MainView


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("BlokHisob")
        self.geometry("960x620")
        self.minsize(760, 520)

        self.current_view = None
        self.show_login()

    def _switch(self, view):
        if self.current_view is not None:
            self.current_view.destroy()
        self.current_view = view
        view.pack(fill="both", expand=True)

    def show_login(self):
        self._switch(LoginView(self, on_success=self.show_main))

    def show_main(self, user):
        self._switch(MainView(self, user, on_logout=self.show_login))


if __name__ == "__main__":
    init_db()
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")
    App().mainloop()