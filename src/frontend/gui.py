"""FitTime: графический интерфейс (Tkinter)."""
import logging
import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))

import auth  # noqa: E402
import db  # noqa: E402
import services  # noqa: E402

# ---- Тема: тёмно-индиго меню, фиолетовые плоские кнопки ----
# Цвета заданы константами, чтобы менять оформление в одном месте.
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
    """Цвета и шрифты таблиц ttk (тема clam)."""
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Fit.Treeview", rowheight=32, font=(FONT, 10), background=CARD,
                    fieldbackground=CARD, foreground=TEXT, borderwidth=0)
    style.configure("Fit.Treeview.Heading", font=(FONT, 10, "bold"), background="#E4E5F4",
                    foreground=TEXT, relief="flat", padding=6)
    style.map("Fit.Treeview", background=[("selected", ACCENT)], foreground=[("selected", "white")])


def make_entry(parent, width=30, secret=False):
    """Поле ввода в стиле приложения (тонкая рамка, акцент при фокусе)."""
    return tk.Entry(parent, width=width, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER,
                    highlightcolor=ACCENT, font=(FONT, 11), show="•" if secret else "")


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
class BaseDialog(tk.Toplevel):
    """Общая основа окон-форм: заголовок, поля, строка ошибки, кнопки.

    Наследник создаёт поля через add_entry / add_combo и реализует collect():
    он возвращает результат on_save(...) - текст ошибки или None (тогда окно закрывается).
    """

    def __init__(self, parent, title, on_save, submit_text="Сохранить"):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=CARD)
        self.resizable(False, False)
        self.on_save = on_save
        self.fields_frame = tk.Frame(self, bg=CARD)
        self.fields_frame.pack(padx=20, pady=(6, 0))
        self.error = tk.Label(self, text="", bg=CARD, fg=DANGER, font=(FONT, 9))
        self.error.pack(anchor="w", padx=20, pady=(8, 0))
        buttons = tk.Frame(self, bg=CARD)
        buttons.pack(fill="x", padx=20, pady=16)
        FlatButton(buttons, submit_text, self.submit).pack(side="left")
        FlatButton(buttons, "Отмена", self.destroy, "ghost").pack(side="left", padx=8)
        self.after(10, self.center_over_parent)

    def center_over_parent(self):
        """Показывает окно по центру главного окна."""
        top = self.master.winfo_toplevel()
        left = top.winfo_rootx() + (top.winfo_width() - self.winfo_width()) // 2
        upper = top.winfo_rooty() + (top.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(left, 0)}+{max(upper, 0)}")

    def _label(self, text):
        tk.Label(self.fields_frame, text=text, bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w", pady=(10, 2))

    def add_entry(self, text, value="", secret=False):
        """Подпись + поле ввода; возвращает Entry."""
        self._label(text)
        entry = make_entry(self.fields_frame, 36, secret)
        entry.insert(0, value)
        entry.pack()
        return entry

    def add_combo(self, text, values):
        """Подпись + выпадающий список; возвращает Combobox."""
        self._label(text)
        combo = ttk.Combobox(self.fields_frame, state="readonly", width=34, font=(FONT, 10), values=values)
        combo.pack()
        combo.current(0)
        return combo

    def collect(self):
        """Переопределяется: вызывает self.on_save(...) со значениями полей."""
        raise NotImplementedError

    def submit(self):
        """Кнопка «Сохранить»: показать ошибку или закрыть окно."""
        err = self.collect()
        if err:
            self.error.config(text=err)
        else:
            self.destroy()


class ClientDialog(BaseDialog):
    """Окно добавления / изменения клиента."""

    def __init__(self, parent, client, on_save):
        super().__init__(parent, "Изменить клиента" if client else "Новый клиент", on_save)
        self.fio = self.add_entry("ФИО", client["fio"] if client else "")
        self.phone = self.add_entry("Телефон", client["phone"] if client else "")

    def collect(self):
        return self.on_save(self.fio.get(), self.phone.get())


class RegisterDialog(BaseDialog):
    """Окно регистрации клиента."""

    def __init__(self, parent, on_save):
        super().__init__(parent, "Регистрация", on_save, "Зарегистрироваться")
        self.fio = self.add_entry("ФИО")
        self.phone = self.add_entry("Телефон")
        self.login = self.add_entry("Логин")
        self.password = self.add_entry("Пароль (от 6 символов)", secret=True)

    def collect(self):
        return self.on_save(self.login.get().strip(), self.password.get(), self.fio.get(), self.phone.get())


class ClassDialog(BaseDialog):
    """Окно добавления / изменения занятия."""

    def __init__(self, parent, cls, on_save):
        super().__init__(parent, "Изменить занятие" if cls else "Новое занятие", on_save)
        self.trainers = db.get_trainers()
        self.halls = db.get_halls()
        starts = cls["starts_at"] if cls else ""
        self.title_entry = self.add_entry("Название", cls["title"] if cls else "")
        self.date = self.add_entry("Дата (ГГГГ-ММ-ДД)", starts[:10])
        self.time = self.add_entry("Время (ЧЧ:ММ)", starts[11:])
        self.duration = self.add_entry("Длительность, мин", str(cls["duration"]) if cls else "60")
        self.trainer = self.add_combo("Тренер", [f'{t["name"]} — {t["specialization"]}' for t in self.trainers])
        self.hall = self.add_combo("Зал", [f'{h["number"]} (мест: {h["capacity"]})' for h in self.halls])
        if cls:
            # выбираем в списках текущие значения занятия
            self.trainer.current([t["id"] for t in self.trainers].index(cls["trainer_id"]))
            self.hall.current([h["id"] for h in self.halls].index(cls["hall_id"]))

    def collect(self):
        form = {"title": self.title_entry.get(), "duration": self.duration.get(),
                "starts_at": self.date.get().strip() + " " + self.time.get().strip(),
                "trainer_id": str(self.trainers[self.trainer.current()]["id"]),
                "hall_id": str(self.halls[self.hall.current()]["id"])}
        return self.on_save(form)


# ========================================================================= VIEWS
def selected_id(tree, what):
    """id выбранной строки таблицы или None (с подсказкой, что нужно выбрать)."""
    sel = tree.selection()
    if not sel:
        messagebox.showwarning("FitTime", f"Выберите {what} в списке")
        return None
    return int(sel[0])


def show_result(title, ok, msg):
    """Показывает результат операции: информация при успехе, ошибка при отказе."""
    if ok:
        messagebox.showinfo(title, msg)
    else:
        messagebox.showerror(title, msg)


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
        buttons = tk.Frame(self, bg=BG)
        buttons.pack(fill="x")
        if auth.can(role, "book"):
            FlatButton(buttons, "✔  Записаться", self.on_book).pack(side="left")
            tk.Label(buttons, text="  Занятия, на которые вы записаны, выделены цветом",
                     bg=BG, fg=MUTED, font=(FONT, 9)).pack(side="left")
        if auth.can(role, "manage_classes"):
            FlatButton(buttons, "＋  Добавить занятие", self.on_add).pack(side="left")
            FlatButton(buttons, "✎  Изменить", self.on_edit, "ghost").pack(side="left", padx=8)
            FlatButton(buttons, "✕  Удалить", self.on_delete, "danger").pack(side="left")
        self.refresh()

    def refresh(self):
        """Перечитывает данные из БД и заполняет таблицу."""
        self.tree.delete(*self.tree.get_children())
        mine = set()
        if self.app.user["client_id"]:
            mine = {booking["class_id"]
                    for booking in db.get_active_bookings_of_client(self.app.user["client_id"])}
        for c in db.get_schedule():
            free = f'{c["capacity"] - c["booked"]} из {c["capacity"]}'
            tag = ("mine",) if c["id"] in mine else ()
            self.tree.insert("", "end", iid=str(c["id"]), tags=tag,
                             values=(c["starts_at"], c["title"], c["trainer"], c["hall"], c["duration"], free))

    def on_book(self):
        """Кнопка «Записаться»."""
        if not self.app.require("book"):
            return
        class_id = selected_id(self.tree, "занятие")
        if class_id is None:
            return
        show_result("Запись", *services.book_class(self.app.user["client_id"], class_id))
        self.refresh()

    def save_new(self, form):
        """Сохраняет новую запись; возвращает текст ошибки или None."""
        ok, msg = services.save_class(form)
        if ok:
            self.refresh()
            return None
        return msg

    def on_add(self):
        """Кнопка «Добавить»."""
        if not self.app.require("manage_classes"):
            return
        ClassDialog(self, None, self.save_new)

    def on_edit(self):
        """Кнопка «Изменить»."""
        if not self.app.require("manage_classes"):
            return
        class_id = selected_id(self.tree, "занятие")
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
        """Кнопка «Удалить» (с подтверждением)."""
        if not self.app.require("manage_classes"):
            return
        class_id = selected_id(self.tree, "занятие")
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
        """Перечитывает данные из БД и заполняет таблицу."""
        self.tree.delete(*self.tree.get_children())
        for row in db.get_orders_by_client(self.app.user["client_id"]):
            self.tree.insert("", "end", iid=str(row["id"]),
                             values=(row["id"], row["title"], row["starts_at"], row["status"]))

    def on_cancel(self):
        """Кнопка «Отменить запись»."""
        if not self.app.require("cancel"):
            return
        booking_id = selected_id(self.tree, "запись")
        if booking_id is None:
            return
        if not messagebox.askyesno("Отмена записи", "Отменить выбранную запись?"):
            return
        show_result("Запись", *services.cancel_booking(booking_id, self.app.user["client_id"]))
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
        """Заполняет список участников выбранного занятия."""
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
        buttons = tk.Frame(self, bg=BG)
        buttons.pack(fill="x")
        FlatButton(buttons, "＋  Добавить клиента", self.on_add).pack(side="left")
        FlatButton(buttons, "✎  Изменить", self.on_edit, "ghost").pack(side="left", padx=8)
        FlatButton(buttons, "✕  Удалить", self.on_delete, "danger").pack(side="left")
        self.refresh()

    def refresh(self):
        """Перечитывает данные из БД и заполняет таблицу."""
        self.tree.delete(*self.tree.get_children())
        for c in db.get_clients():
            self.tree.insert("", "end", iid=str(c["id"]), values=(c["id"], c["fio"], c["phone"]))

    def save_new(self, fio, phone):
        """Сохраняет новую запись; возвращает текст ошибки или None."""
        err = services.validate_client(fio, phone)
        if err:
            return err
        if not services.safe_add_client(fio, phone):
            return "Не удалось сохранить. Попробуйте позже"
        self.refresh()
        return None

    def on_add(self):
        """Кнопка «Добавить»."""
        if not self.app.require("manage_clients"):
            return
        ClientDialog(self, None, self.save_new)

    def on_edit(self):
        """Кнопка «Изменить»."""
        if not self.app.require("manage_clients"):
            return
        client_id = selected_id(self.tree, "клиента")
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
        """Кнопка «Удалить» (с подтверждением)."""
        if not self.app.require("manage_clients"):
            return
        client_id = selected_id(self.tree, "клиента")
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
        tk.Label(card, text="Запись на занятия в фитнес-центре", bg=CARD, fg=MUTED,
                 font=(FONT, 10)).pack(pady=(0, 18))
        tk.Label(card, text="Логин", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w")
        self.login = make_entry(card)
        self.login.pack(pady=(2, 10))
        tk.Label(card, text="Пароль", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w")
        self.password = make_entry(card, secret=True)
        self.password.pack(pady=(2, 16))
        FlatButton(card, "Войти", self.submit).pack(fill="x")
        FlatButton(card, "Регистрация", self.on_register, "ghost").pack(fill="x", pady=(8, 0))
        self.password.bind("<Return>", lambda e: self.submit())
        self.login.focus_set()

    def submit(self):
        """Кнопка «Войти»."""
        self.app.login(self.login.get().strip(), self.password.get())

    def on_register(self):
        """Кнопка «Регистрация»: открывает окно регистрации."""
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
        tk.Label(side, text=f'{app.user["login"]} · {role}', bg=SIDEBAR, fg="#B9BBE6",
                 font=(FONT, 9)).pack(pady=(0, 20))
        self.content = tk.Frame(self, bg=BG, padx=24, pady=20)
        self.content.pack(side="left", fill="both", expand=True)
        self.nav = {}
        # Пункты меню зависят от роли (права описаны в auth.PERMISSIONS)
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
                            font=(FONT, 11), padx=12, pady=11, highlightthickness=0,
                            command=lambda v=view, t=text: self.show(t, v))
            btn.pack(fill="x")
            self.nav[text] = btn
        FlatButton(side, "Выйти", app.logout, "ghost").pack(side="bottom", fill="x", padx=16, pady=18)
        self.view = None
        self.show("Расписание", ScheduleView)

    def show(self, text, view_class):
        """Переключает рабочую область на выбранный экран и подсвечивает пункт меню."""
        for name, btn in self.nav.items():
            btn.config(bg=ACCENT if name == text else SIDEBAR)
        if self.view is not None:
            self.view.destroy()
        self.view = view_class(self.content, self.app)
        self.view.pack(fill="both", expand=True)


# Приложение хранит текущего пользователя (роль определяет меню и доступные кнопки).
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
        """Показывает экран входа."""
        self.user = None
        self._switch(LoginFrame)

    def login(self, login, password):
        """Проверяет логин и пароль, открывает главный экран. Возвращает True при успехе."""
        user = services.check_login(login, password)
        if user is None:
            messagebox.showerror("Вход", "Неверный логин или пароль")
            return False
        self.user = dict(user)
        self._switch(MainFrame)
        return True

    def require(self, action):
        """Проверка права в обработчике (кнопки скрыты, но защита не должна держаться только на этом)."""
        if auth.can(self.user["role"], action):
            return True
        messagebox.showerror("Доступ запрещён", "Это действие недоступно для вашей роли")
        return False

    def logout(self):
        """Выход: возврат на экран входа."""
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
