"""Скриншоты окон FitTime (ЛР 16-20, 27, 29).

Запуск под виртуальным экраном:
    xvfb-run -a -s "-screen 0 1280x760x24" python tools/take_screenshots.py before|after|bug001 <папка>
Приложение создаётся на временной БД, сценарии выполняются кодом (как клики пользователя),
а снимок делает ImageMagick (`import`) с обрезкой по окну приложения.
"""
import os
import subprocess
import sys
import tempfile
import tkinter as tk

ROOT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT_DIR, "src", "backend"), os.path.join(ROOT_DIR, "src", "frontend")]
os.environ["FITTIME_DB"] = os.path.join(tempfile.mkdtemp(), "shots.db")
os.chdir(tempfile.mkdtemp())          # app.log пишем во временную папку

import db  # noqa: E402
import gui  # noqa: E402
import services  # noqa: E402

db.init_db()
OUT = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else "."
os.makedirs(OUT, exist_ok=True)


def pump(root, ms=250):
    """Даёт окну перерисоваться."""
    root.update()
    root.after(ms, root.quit)
    root.mainloop()
    root.update()


def grab(root, name):
    """Снимок окна приложения вместе с рамкой и диалогами."""
    pump(root)
    left, top = root.winfo_rootx() - 2, root.winfo_rooty() - 24
    width, height = root.winfo_width() + 4, root.winfo_height() + 28
    left, top = max(left, 0), max(top, 0)
    subprocess.run(["import", "-window", "root", "-crop", f"{width}x{height}+{left}+{top}", "+repage",
                    os.path.join(OUT, name)], check=True)
    print("saved", name)


def native_dialog(root, button, name=None, then=None):
    """Готовит реакцию на следующее системное окно messagebox: снимок (по желанию) и нажатие кнопки."""
    def poll(attempt=0):
        if not int(root.tk.call("winfo", "exists", ".__tk__messagebox")):
            if attempt < 40:
                root.after(100, poll, attempt + 1)
            return
        root.update()
        if name:
            grab_dialog(root, name)
        root.eval(f".__tk__messagebox.{button} invoke")
        if then:
            then()
    root.after(200, poll)


def grab_dialog(root, name):
    """Снимок системного окна: оно показывается поверх главного окна."""
    root.update()
    left, upper = max(root.winfo_rootx() - 2, 0), max(root.winfo_rooty() - 24, 0)
    width, height = root.winfo_width() + 4, root.winfo_height() + 28
    root.tk.call("raise", ".__tk__messagebox")
    root.update()
    subprocess.run(["sleep", "0.3"], check=True)
    subprocess.run(["import", "-window", "root", "-crop", f"{width}x{height}+{left}+{upper}", "+repage",
                    os.path.join(OUT, name)], check=True)
    print("saved", name)


def start():
    """Новое приложение на чистой БД."""
    db.init_db()
    root = tk.Tk()
    root.geometry("1100x640+60+40")
    app = gui.FitTimeApp(root)
    return root, app


def sign_in(app, login, password):
    """Вход и пауза на отрисовку."""
    app.login(login, password)
    app.root.update()


def menu(app, name):
    """Нажатие пункта бокового меню."""
    app.frame.nav[name].invoke()
    app.root.update()
    return app.frame.view


def last_dialog(widget):
    """Последнее открытое окно-форма."""
    return [w for w in widget.winfo_children() if isinstance(w, tk.Toplevel)][-1]


def fill_dialog(dialog, **values):
    """Заполняет поля формы: имя атрибута -> текст."""
    for attr, text in values.items():
        entry = getattr(dialog, attr)
        entry.delete(0, "end")
        entry.insert(0, text)


def common_shots():
    """ЛР 16-19: вход, расписание, записи, клиенты, роли."""
    root, app = start()
    grab(root, "lab19_login.png")
    native_dialog(root, "ok", "lab19_login_error.png")
    app.login("anna", "wrong")
    sign_in(app, "anna", "anna123")
    grab(root, "lab18_schedule_client.png")
    menu(app, "Мои записи")
    grab(root, "lab18_my.png")
    app.logout()
    sign_in(app, "maria", "maria123")
    view = menu(app, "Мои занятия")
    view.tree.selection_set("1")
    grab(root, "lab18_trainer.png")
    app.logout()
    sign_in(app, "admin", "admin123")
    grab(root, "lab18_admin_schedule.png")
    view = app.frame.view
    view.on_add()
    dialog = last_dialog(view)
    fill_dialog(dialog, title_entry="Кардио", date="2026-12-01", time="10:30", duration="50")
    dialog.trainer.current(0)                    # Мария Волкова занята «Йогой» 10:00-11:00
    dialog.hall.current(1)
    dialog.submit()
    grab(root, "lab20_class_conflict.png")
    dialog.destroy()
    menu(app, "Статистика")
    grab(root, "lab19_admin_stats.png")
    view = menu(app, "Клиенты")
    grab(root, "lab16_list_before.png")
    view.on_add()
    dialog = last_dialog(view)
    fill_dialog(dialog, fio="Сидоров Пётр", phone="+7 900 111-22-33")
    grab(root, "lab16_form.png")
    dialog.submit()
    grab(root, "lab16_list_after.png")
    view.tree.selection_set("2")
    view.on_edit()
    dialog = last_dialog(view)
    grab(root, "lab17_edit_before.png")
    fill_dialog(dialog, phone="+7 900 777-77-77")
    dialog.submit()
    grab(root, "lab17_edit_after.png")
    root.destroy()


def bug_shots():
    """Доказательства ошибок до исправления (ЛР 29, 31)."""
    # BUG-003: ФИО из пробелов принято
    root, app = start()
    sign_in(app, "admin", "admin123")
    view = menu(app, "Клиенты")
    view.on_add()
    dialog = last_dialog(view)
    fill_dialog(dialog, fio="   ", phone="+7 900 555-55-55")
    dialog.submit()
    grab(root, "bug003_blank_fio.png")
    root.destroy()
    # BUG-002: четыре записи в зал на 3 места
    root, app = start()
    for i in range(1, 5):
        client_id = db.add_client(f"Гость {i}", f"+7 900 000-20-0{i}")
        services.book_class(client_id, 4)
    sign_in(app, "admin", "admin123")
    grab(root, "bug002_overbooking.png")
    # BUG-006: окно 900x560, колонка «Свободно» обрезана
    root.geometry("900x560")
    sign_in(app, "anna", "anna123")
    root.geometry("900x560")
    grab(root, "bug006_narrow_window.png")
    root.destroy()
    # BUG-005: отмена записи без подтверждения
    root, app = start()
    sign_in(app, "anna", "anna123")
    view = menu(app, "Мои записи")
    view.tree.selection_set("1")
    native_dialog(root, "ok", "bug005_no_confirmation.png")
    view.on_cancel()
    grab(root, "bug005_after_cancel.png")
    root.destroy()


def after_shots():
    """Поведение после исправлений (ЛР 17, 32)."""
    root, app = start()
    sign_in(app, "admin", "admin123")
    view = menu(app, "Клиенты")
    view.tree.selection_set("1")
    native_dialog(root, "yes", then=lambda: native_dialog(root, "ok", "lab17_delete_error.png"))
    view.on_delete()
    view.on_add()
    dialog = last_dialog(view)
    fill_dialog(dialog, fio="   ", phone="+7 900 555-55-55")
    dialog.submit()
    grab(root, "fixed_blank_fio.png")
    dialog.destroy()
    root.destroy()
    root, app = start()
    for i in range(1, 4):
        services.book_class(db.add_client(f"Гость {i}", f"+7 900 000-20-0{i}"), 4)
    client_id = db.add_client("Гость 4", "+7 900 000-20-04")
    app.user = None
    sign_in(app, "anna", "anna123")
    app.user["client_id"] = client_id
    view = app.frame.view
    view.refresh()
    view.tree.selection_set("4")
    native_dialog(root, "ok", "fixed_capacity.png")
    view.on_book()
    view = menu(app, "Мои записи")
    app.user["client_id"] = 1
    view.refresh()
    view.tree.selection_set("1")
    native_dialog(root, "no", "fixed_confirm_cancel.png")
    view.on_cancel()
    root.destroy()


def bug001_shot():
    """BUG-001 на версии v1.0: общее сообщение об ошибке вместо понятного."""
    root, app = start()
    sign_in(app, "admin", "admin123")
    view = menu(app, "Клиенты")
    view.tree.selection_set("1")
    buttons = [w for w in view.winfo_children()[-1].winfo_children() if "Удалить" in w.cget("text")][0]
    native_dialog(root, "yes", then=lambda: native_dialog(root, "ok", "bug001_generic_error.png"))
    buttons.invoke()
    root.destroy()


if __name__ == "__main__":
    {"before": lambda: (common_shots(), bug_shots()), "after": after_shots, "bug001": bug001_shot}[sys.argv[1]]()
