"""Базовые регрессионные тесты основных сценариев (ЛР 13-14, 20, 26)."""
import db
import services
from conftest import NOW, last_dialog, login_as, open_view, select


def test_login_admin_ok(app):
    assert app.login("admin", "admin123") is True and app.user["role"] == "admin"


def test_login_wrong_password(app, dialogs):
    assert app.login("admin", "wrong") is False
    assert dialogs.error == ["Неверный логин или пароль"]


def test_schedule_lists_all_classes(app):
    login_as(app, "anna", "anna123")
    assert len(app.frame.view.tree.get_children()) == 4


def test_client_menu_has_no_admin_items(app):
    login_as(app, "anna", "anna123")
    assert set(app.frame.nav) == {"Расписание", "Мои записи"}


def test_add_and_list_client(app):
    login_as(app, "admin", "admin123")
    view = open_view(app, "Клиенты")
    assert view.save_new("Сидоров Пётр", "+7 900 111-22-33") is None
    assert len(view.tree.get_children()) == 4


def test_edit_client_via_dialog(app):
    login_as(app, "admin", "admin123")
    view = open_view(app, "Клиенты")
    select(view, 1)
    view.on_edit()
    dialog = last_dialog(view)
    dialog.phone.delete(0, "end")
    dialog.phone.insert(0, "+7 900 999-99-99")
    dialog.submit()
    assert db.get_client(1)["phone"] == "+7 900 999-99-99"


def test_book_class_ok(database):
    ok, msg = services.book_class(3, 2, now=NOW)
    assert ok and msg == "Запись подтверждена"


def test_book_through_gui(app, dialogs):
    login_as(app, "anna", "anna123")
    view = app.frame.view
    select(view, 2)
    view.on_book()
    assert dialogs.info == ["Запись подтверждена"]


def test_cancel_booking(database):
    assert services.cancel_booking(1) == (True, "Запись отменена")


def test_add_class_ok(database):
    form = {"title": "Кардио", "duration": "50", "starts_at": "2026-12-05 08:00",
            "trainer_id": "2", "hall_id": "1"}
    assert services.save_class(form)[0] is True
