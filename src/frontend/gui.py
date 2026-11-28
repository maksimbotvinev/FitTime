"""FitTime: графический интерфейс (Tkinter)."""
import logging
import os
import sys
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))

import auth  # noqa: E402
import db  # noqa: E402
import services  # noqa: E402

# ---- Тема: тёмно-индиго меню, фиолетовые плоские кнопки ----
SIDEBAR = "#2B2D5B"
SIDEBAR_HOVER = "#3C3F7E"
ACCENT = "#6C5CE7"
ACCENT_HOVER = "#5848C9"
BG = "#F4F5FB"
CARD = "#FFFFFF"
TEXT = "#23264A"
MUTED = "#7A7E9E"
DANGER = "#E5484D"
DANGER_HOVER = "#C93A3F"
MINE_ROW = "#E9E6FD"
BORDER = "#C9CBE6"
FONT = "Segoe UI" if sys.platform.startswith("win") else "DejaVu Sans"


class FlatButton(tk.Button):
    """Плоская цветная кнопка с эффектом наведения. kind: primary / danger / ghost."""

    def __init__(self, parent, text, command, kind="primary"):
        colors = {"primary": (ACCENT, ACCENT_HOVER, "white"),
                  "danger": (DANGER, DANGER_HOVER, "white"),
                  "ghost": ("#E4E5F4", "#D3D5EC", TEXT)}
        bg, hover, fg = colors[kind]
        super().__init__(parent, text=text, command=command, bg=bg, fg=fg,
                         activebackground=hover, activeforeground=fg, relief="flat", bd=0,
                         padx=16, pady=8, cursor="hand2", font=(FONT, 10, "bold"), highlightthickness=0)
        self.bind("<Enter>", lambda e: self.config(bg=hover))
        self.bind("<Leave>", lambda e: self.config(bg=bg))


def setup_style(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Fit.Treeview", rowheight=32, font=(FONT, 10), background=CARD,
                    fieldbackground=CARD, foreground=TEXT, borderwidth=0)
    style.configure("Fit.Treeview.Heading", font=(FONT, 10, "bold"), background="#E4E5F4",
                    foreground=TEXT, relief="flat", padding=6)
    style.map("Fit.Treeview", background=[("selected", ACCENT)], foreground=[("selected", "white")])


def make_table(parent, columns):
    """Таблица с вертикальной прокруткой. columns: [(ключ, заголовок, ширина)]."""
    frame = tk.Frame(parent, bg=CARD)
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings",
                        selectmode="browse", style="Fit.Treeview")
    for key, title, width in columns:
        tree.heading(key, text=title)
        tree.column(key, width=width, stretch=False)
    scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    return frame, tree


# ======================================================================= DIALOGS
class ClientDialog(tk.Toplevel):
    """Окно добавления / изменения клиента."""

    def __init__(self, parent, client, on_save):
        super().__init__(parent)
        self.title("Изменить клиента" if client else "Новый клиент")
        self.configure(bg=CARD)
        self.resizable(False, False)
        self.on_save = on_save
        tk.Label(self, text="ФИО", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", padx=20, pady=(16, 2))
        self.fio = tk.Entry(self, width=36, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, font=(FONT, 11))
        self.fio.pack(padx=20)
        tk.Label(self, text="Телефон", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", padx=20, pady=(10, 2))
        self.phone = tk.Entry(self, width=36, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, font=(FONT, 11))
        self.phone.pack(padx=20)
        if client:
            self.fio.insert(0, client["fio"])
            self.phone.insert(0, client["phone"])
        self.error = tk.Label(self, text="", bg=CARD, fg=DANGER, font=(FONT, 9))
        self.error.pack(anchor="w", padx=20, pady=(8, 0))
        bar = tk.Frame(self, bg=CARD)
        bar.pack(fill="x", padx=20, pady=16)
        FlatButton(bar, "Сохранить", self.submit).pack(side="left")
        FlatButton(bar, "Отмена", self.destroy, "ghost").pack(side="left", padx=8)

    def submit(self):
        err = self.on_save(self.fio.get(), self.phone.get())
        if err:
            self.error.config(text=err)
        else:
            self.destroy()


class RegisterDialog(tk.Toplevel):
    """Окно регистрации клиента."""

    def __init__(self, parent, on_save):
        super().__init__(parent)
        self.title("Регистрация")
        self.configure(bg=CARD)
        self.resizable(False, False)
        self.on_save = on_save
        tk.Label(self, text="ФИО", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", padx=20, pady=(16, 2))
        self.fio = tk.Entry(self, width=36, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, font=(FONT, 11))
        self.fio.pack(padx=20)
        tk.Label(self, text="Телефон", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", padx=20, pady=(10, 2))
        self.phone = tk.Entry(self, width=36, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, font=(FONT, 11))
        self.phone.pack(padx=20)
        tk.Label(self, text="Логин", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", padx=20, pady=(10, 2))
        self.login = tk.Entry(self, width=36, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, font=(FONT, 11))
        self.login.pack(padx=20)
        tk.Label(self, text="Пароль (от 6 символов)", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", padx=20, pady=(10, 2))
        self.password = tk.Entry(self, width=36, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, font=(FONT, 11), show="•")
        self.password.pack(padx=20)
        self.error = tk.Label(self, text="", bg=CARD, fg=DANGER, font=(FONT, 9))
        self.error.pack(anchor="w", padx=20, pady=(8, 0))
        bar = tk.Frame(self, bg=CARD)
        bar.pack(fill="x", padx=20, pady=16)
        FlatButton(bar, "Зарегистрироваться", self.submit).pack(side="left")
        FlatButton(bar, "Отмена", self.destroy, "ghost").pack(side="left", padx=8)

    def submit(self):
        err = self.on_save(self.login.get().strip(), self.password.get(), self.fio.get(), self.phone.get())
        if err:
            self.error.config(text=err)
        else:
            self.destroy()


class ClassDialog(tk.Toplevel):
    """Окно добавления / изменения занятия."""

    def __init__(self, parent, cls, on_save):
        super().__init__(parent)
        self.title("Изменить занятие" if cls else "Новое занятие")
        self.configure(bg=CARD)
        self.resizable(False, False)
        self.on_save = on_save
        self.trainers = db.get_trainers()
        self.halls = db.get_halls()
        tk.Label(self, text="Название", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", padx=20, pady=(16, 2))
        self.title_entry = tk.Entry(self, width=36, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, font=(FONT, 11))
        self.title_entry.pack(padx=20)
        tk.Label(self, text="Дата (ГГГГ-ММ-ДД)", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", padx=20, pady=(10, 2))
        self.date = tk.Entry(self, width=36, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, font=(FONT, 11))
        self.date.pack(padx=20)
        tk.Label(self, text="Время (ЧЧ:ММ)", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", padx=20, pady=(10, 2))
        self.time = tk.Entry(self, width=36, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, font=(FONT, 11))
        self.time.pack(padx=20)
        tk.Label(self, text="Длительность, мин", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", padx=20, pady=(10, 2))
        self.duration = tk.Entry(self, width=36, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, font=(FONT, 11))
        self.duration.pack(padx=20)
        tk.Label(self, text="Тренер", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", padx=20, pady=(10, 2))
        self.trainer = ttk.Combobox(self, state="readonly", width=34, font=(FONT, 10),
                                    values=[f'{t["name"]} — {t["specialization"]}' for t in self.trainers])
        self.trainer.pack(padx=20)
        tk.Label(self, text="Зал", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", padx=20, pady=(10, 2))
        self.hall = ttk.Combobox(self, state="readonly", width=34, font=(FONT, 10),
                                 values=[f'{h["number"]} (мест: {h["capacity"]})' for h in self.halls])
        self.hall.pack(padx=20)
        self.trainer.current(0)
        self.hall.current(0)
        self.duration.insert(0, "60")
        if cls:
            self.title_entry.insert(0, cls["title"])
            self.date.insert(0, cls["starts_at"][:10])
            self.time.insert(0, cls["starts_at"][11:])
            self.duration.delete(0, "end")
            self.duration.insert(0, str(cls["duration"]))
            self.trainer.current([t["id"] for t in self.trainers].index(cls["trainer_id"]))
            self.hall.current([h["id"] for h in self.halls].index(cls["hall_id"]))
        self.error = tk.Label(self, text="", bg=CARD, fg=DANGER, font=(FONT, 9))
        self.error.pack(anchor="w", padx=20, pady=(8, 0))
        bar = tk.Frame(self, bg=CARD)
        bar.pack(fill="x", padx=20, pady=16)
        FlatButton(bar, "Сохранить", self.submit).pack(side="left")
        FlatButton(bar, "Отмена", self.destroy, "ghost").pack(side="left", padx=8)

    def submit(self):
        data = {"title": self.title_entry.get(), "duration": self.duration.get(),
                "starts_at": self.date.get().strip() + " " + self.time.get().strip(),
                "trainer_id": str(self.trainers[self.trainer.current()]["id"]),
                "hall_id": str(self.halls[self.hall.current()]["id"])}
        err = self.on_save(data)
        if err:
            self.error.config(text=err)
        else:
            self.destroy()


# ========================================================================= VIEWS
class ScheduleView(tk.Frame):
    """Расписание: клиент записывается, администратор управляет занятиями."""
    COLUMNS = [("when", "Дата и время", 150), ("title", "Занятие", 230), ("trainer", "Тренер", 160),
               ("hall", "Зал", 80), ("dur", "Мин.", 60), ("free", "Свободно", 110)]

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        tk.Label(self, text="Расписание занятий", bg=BG, fg=TEXT, font=(FONT, 18, "bold")).pack(anchor="w")
        frame, self.tree = make_table(self, self.COLUMNS)
        frame.pack(fill="both", expand=True, pady=12)
        self.tree.tag_configure("mine", background=MINE_ROW)
        role = app.user["role"]
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x")
        if auth.can(role, "book"):
            FlatButton(bar, "✔  Записаться", self.on_book).pack(side="left")
            tk.Label(bar, text="  Занятия, на которые вы записаны, выделены цветом",
                     bg=BG, fg=MUTED, font=(FONT, 9)).pack(side="left")
        if auth.can(role, "manage_classes"):
            FlatButton(bar, "＋  Добавить занятие", self.on_add).pack(side="left")
            FlatButton(bar, "✎  Изменить", self.on_edit, "ghost").pack(side="left", padx=8)
            FlatButton(bar, "✕  Удалить", self.on_delete, "danger").pack(side="left")
        # Старый вариант (отладка), пока оставил:
        # for c in db.get_schedule():
        #     print(c["id"], c["title"], c["starts_at"])
        #     tmp = c["capacity"] - c["booked"]
        #     print("свободно:", tmp)
        #     if tmp < 0:
        #         print("ОШИБКА: мест меньше нуля")
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        mine = set()
        if self.app.user["client_id"]:
            mine = {b["class_id"] for b in db.get_active_bookings_of_client(self.app.user["client_id"])}
        data = db.get_schedule()
        for c in data:
            free = f'{c["capacity"] - c["booked"]} из {c["capacity"]}'
            tag = ("mine",) if c["id"] in mine else ()
            self.tree.insert("", "end", iid=str(c["id"]), tags=tag,
                             values=(c["starts_at"], c["title"], c["trainer"], c["hall"], c["duration"], free))

    def selected_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("FitTime", "Выберите занятие в списке")
            return None
        return int(sel[0])

    def on_book(self):
        class_id = self.selected_id()
        if class_id is None:
            return
        ok, msg = services.book_class(self.app.user["client_id"], class_id)
        if ok:
            messagebox.showinfo("Запись", msg)
        else:
            messagebox.showerror("Запись", msg)
        self.refresh()

    def save_new(self, form):
        ok, msg = services.save_class(form)
        if ok:
            self.refresh()
            return None
        return msg

    def on_add(self):
        ClassDialog(self, None, self.save_new)

    def on_edit(self):
        class_id = self.selected_id()
        if class_id is None:
            return

        def save(form):
            ok, msg = services.save_class(form, class_id)
            if ok:
                self.refresh()
                return None
            return msg
        ClassDialog(self, db.get_class(class_id), save)

    def on_delete(self):
        class_id = self.selected_id()
        if class_id is None:
            return
        if messagebox.askyesno("Удаление", "Удалить занятие и все записи на него?"):
            db.delete_class(class_id)
            self.refresh()


class MyBookingsView(tk.Frame):
    """Записи текущего клиента."""
    COLUMNS = [("id", "№", 60), ("title", "Занятие", 260), ("when", "Дата и время", 160), ("status", "Статус", 130)]

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        tk.Label(self, text="Мои записи", bg=BG, fg=TEXT, font=(FONT, 18, "bold")).pack(anchor="w")
        frame, self.tree = make_table(self, self.COLUMNS)
        frame.pack(fill="both", expand=True, pady=12)
        FlatButton(self, "✕  Отменить запись", self.on_cancel, "danger").pack(anchor="w")
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for b in db.get_orders_by_client(self.app.user["client_id"]):
            self.tree.insert("", "end", iid=str(b["id"]), values=(b["id"], b["title"], b["starts_at"], b["status"]))

    def on_cancel(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("FitTime", "Выберите запись в списке")
            return
        ok, msg = services.cancel_booking(int(sel[0]), self.app.user["client_id"])
        if ok:
            messagebox.showinfo("Запись", msg)
        else:
            messagebox.showerror("Запись", msg)
        self.refresh()


class TrainerView(tk.Frame):
    """Занятия тренера и список участников выбранного занятия."""
    COLUMNS = [("when", "Дата и время", 150), ("title", "Занятие", 200), ("hall", "Зал", 80)]

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        tk.Label(self, text="Мои занятия и участники", bg=BG, fg=TEXT, font=(FONT, 18, "bold")).pack(anchor="w")
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, pady=12)
        frame, self.tree = make_table(body, self.COLUMNS)
        frame.pack(side="left", fill="both", expand=True)
        side = tk.Frame(body, bg=CARD, padx=14, pady=10)
        side.pack(side="left", fill="y", padx=(12, 0))
        tk.Label(side, text="Участники", bg=CARD, fg=TEXT, font=(FONT, 11, "bold")).pack(anchor="w")
        self.people = tk.Listbox(side, width=30, height=12, relief="flat", font=(FONT, 10), bg=CARD, fg=TEXT)
        self.people.pack(fill="y", pady=6)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show_people())
        for c in db.get_schedule():
            if c["trainer_id"] == app.user["trainer_id"]:
                self.tree.insert("", "end", iid=str(c["id"]), values=(c["starts_at"], c["title"], c["hall"]))

    def show_people(self):
        self.people.delete(0, "end")
        sel = self.tree.selection()
        if sel:
            for p in db.get_participants(int(sel[0])):
                self.people.insert("end", f'{p["fio"]}, {p["phone"]}')


class StatsView(tk.Frame):
    """Сводка для администратора."""
    COLUMNS = [("title", "Занятие", 260), ("when", "Дата и время", 160), ("booked", "Записано", 100),
               ("cap", "Вместимость", 110)]

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        tk.Label(self, text="Загрузка занятий", bg=BG, fg=TEXT, font=(FONT, 18, "bold")).pack(anchor="w")
        frame, tree = make_table(self, self.COLUMNS)
        frame.pack(fill="both", expand=True, pady=12)
        for i, s in enumerate(db.get_stats()):
            tree.insert("", "end", iid=str(i), values=(s["title"], s["starts_at"], s["booked"], s["capacity"]))


class ClientsView(tk.Frame):
    """Управление клиентами (администратор)."""
    COLUMNS = [("id", "ID", 60), ("fio", "ФИО", 260), ("phone", "Телефон", 180)]

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        tk.Label(self, text="Клиенты", bg=BG, fg=TEXT, font=(FONT, 18, "bold")).pack(anchor="w")
        frame, self.tree = make_table(self, self.COLUMNS)
        frame.pack(fill="both", expand=True, pady=12)
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x")
        FlatButton(bar, "＋  Добавить клиента", self.on_add).pack(side="left")
        FlatButton(bar, "✎  Изменить", self.on_edit, "ghost").pack(side="left", padx=8)
        FlatButton(bar, "✕  Удалить", self.on_delete, "danger").pack(side="left")
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for c in db.get_clients():
            self.tree.insert("", "end", iid=str(c["id"]), values=(c["id"], c["fio"], c["phone"]))

    def selected_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("FitTime", "Выберите клиента в списке")
            return None
        return int(sel[0])

    def save_new(self, fio, phone):
        err = services.validate_client(fio, phone)
        if err:
            return err
        if not services.safe_add_client(fio, phone):
            return "Не удалось сохранить. Попробуйте позже"
        self.refresh()
        return None

    def on_add(self):
        ClientDialog(self, None, self.save_new)

    def on_edit(self):
        client_id = self.selected_id()
        if client_id is None:
            return

        def save(fio, phone):
            err = services.validate_client(fio, phone)
            if err:
                return err
            db.update_client(client_id, fio, phone)
            self.refresh()
            return None
        ClientDialog(self, db.get_client(client_id), save)

    def on_delete(self):
        client_id = self.selected_id()
        if client_id is None:
            return
        if messagebox.askyesno("Удаление", "Удалить клиента?"):
            if not services.delete_client(client_id):
                messagebox.showerror("Удаление", "Нельзя удалить клиента: у него есть записи")
            self.refresh()


# ============================================================================ APP
class LoginFrame(tk.Frame):
    """Экран входа."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=SIDEBAR)
        self.app = app
        card = tk.Frame(self, bg=CARD, padx=36, pady=30)
        card.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(card, text="FitTime", bg=CARD, fg=ACCENT, font=(FONT, 26, "bold")).pack()
        tk.Label(card, text="Запись на занятия в фитнес-центре", bg=CARD, fg=MUTED, font=(FONT, 10)).pack(pady=(0, 18))
        tk.Label(card, text="Логин", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w")
        self.login = tk.Entry(card, width=30, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, font=(FONT, 11))
        self.login.pack(pady=(2, 10))
        tk.Label(card, text="Пароль", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w")
        self.password = tk.Entry(card, width=30, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, font=(FONT, 11), show="•")
        self.password.pack(pady=(2, 16))
        FlatButton(card, "Войти", self.submit).pack(fill="x")
        FlatButton(card, "Регистрация", self.on_register, "ghost").pack(fill="x", pady=(8, 0))
        self.password.bind("<Return>", lambda e: self.submit())
        self.login.focus_set()

    def submit(self):
        self.app.login(self.login.get().strip(), self.password.get())

    def on_register(self):
        def save(login, password, fio, phone):
            ok, msg = services.register_client(login, password, fio, phone)
            if ok:
                messagebox.showinfo("Регистрация", msg)
                return None
            return msg
        RegisterDialog(self, save)


class MainFrame(tk.Frame):
    """Главный экран: боковое меню + рабочая область."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        role = app.user["role"]
        side = tk.Frame(self, bg=SIDEBAR, width=210)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text="FitTime", bg=SIDEBAR, fg="white", font=(FONT, 20, "bold")).pack(pady=(22, 2))
        tk.Label(side, text=f'{app.user["login"]} · {role}', bg=SIDEBAR, fg="#B9BBE6", font=(FONT, 9)).pack(pady=(0, 20))
        self.content = tk.Frame(self, bg=BG, padx=24, pady=20)
        self.content.pack(side="left", fill="both", expand=True)
        self.nav = {}
        items = [("Расписание", ScheduleView)]
        if auth.can(role, "book"):
            items.append(("Мои записи", MyBookingsView))
        if auth.can(role, "my_classes"):
            items.append(("Мои занятия", TrainerView))
        if auth.can(role, "manage_clients"):
            items.append(("Клиенты", ClientsView))
        if auth.can(role, "stats"):
            items.append(("Статистика", StatsView))
        for text, view in items:
            btn = tk.Button(side, text="   " + text, anchor="w", relief="flat", bd=0, bg=SIDEBAR, fg="white",
                            activebackground=SIDEBAR_HOVER, activeforeground="white", cursor="hand2",
                            font=(FONT, 11), padx=12, pady=11, highlightthickness=0, command=lambda v=view, t=text: self.show(t, v))
            btn.pack(fill="x")
            self.nav[text] = btn
        FlatButton(side, "Выйти", app.logout, "ghost").pack(side="bottom", fill="x", padx=16, pady=18)
        self.view = None
        self.show("Расписание", ScheduleView)

    def show(self, text, view_class):
        for name, btn in self.nav.items():
            btn.config(bg=ACCENT if name == text else SIDEBAR)
        if self.view is not None:
            self.view.destroy()
        self.view = view_class(self.content, self.app)
        self.view.pack(fill="both", expand=True)


class FitTimeApp:
    """Приложение: переключает экран входа и главный экран."""

    def __init__(self, root):
        self.root = root
        self.user = None
        self.frame = None
        root.title("FitTime")
        root.geometry("1100x640")
        root.minsize(900, 560)
        root.report_callback_exception = self.on_error
        setup_style(root)
        self.show_login()

    def _switch(self, frame_class):
        if self.frame is not None:
            self.frame.destroy()
        self.frame = frame_class(self.root, self)
        self.frame.pack(fill="both", expand=True)

    def show_login(self):
        self.user = None
        self._switch(LoginFrame)

    def login(self, login, password):
        user = services.check_login(login, password)
        if user is None:
            messagebox.showerror("Вход", "Неверный логин или пароль")
            return False
        self.user = dict(user)
        self._switch(MainFrame)
        return True

    def logout(self):
        self.show_login()

    def on_error(self, exc_type, exc, tb):
        """Глобальный обработчик ошибок (ЛР 20): в лог + понятное сообщение."""
        logging.error("Необработанная ошибка: %s", exc, exc_info=(exc_type, exc, tb))
        messagebox.showerror("Что-то пошло не так",
                             "Произошла ошибка. Попробуйте позже или обратитесь к администратору.")


def main():
    """Запуск приложения (БД создаётся при первом запуске)."""
    if not os.path.exists(db.db_path()):
        db.init_db()
    root = tk.Tk()
    FitTimeApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
