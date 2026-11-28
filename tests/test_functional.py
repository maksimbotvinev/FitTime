"""ЛР 29: функциональные, интеграционные, UX и экранные тесты FitTime (Tkinter)."""
import pytest

import db
import services
from conftest import NOW, last_dialog, login_as, open_view, select
from gui import ClientDialog, ScheduleView


def add_client_via_dialog(view, fio, phone):
    """Открывает окно «Новый клиент», заполняет поля и нажимает «Сохранить»."""
    view.on_add()
    dialog = last_dialog(view)
    dialog.fio.insert(0, fio)
    dialog.phone.insert(0, phone)
    dialog.submit()
    return dialog


# ---------------- Функциональные ----------------
def test_ft01_login_ok(app):
    assert app.login("anna", "anna123") is True


def test_ft02_login_empty_password(app, dialogs):
    assert app.login("anna", "") is False and dialogs.error


def test_ft03_add_client_ok(app):
    login_as(app, "admin", "admin123")
    view = open_view(app, "Клиенты")
    add_client_via_dialog(view, "Сидоров Пётр", "+7 900 111-22-33")
    assert any(c["fio"] == "Сидоров Пётр" for c in db.get_clients())


def test_ft04_add_client_blank_fio(app):
    """Негативный: ФИО из одних пробелов должно отклоняться."""
    login_as(app, "admin", "admin123")
    view = open_view(app, "Клиенты")
    dialog = add_client_via_dialog(view, "   ", "+7 900 111-22-33")
    assert len(db.get_clients()) == 3 and dialog.error.cget("text") == "Заполните ФИО и телефон"


def test_ft05_book_ok(app, dialogs):
    login_as(app, "anna", "anna123")
    view = app.frame.view
    select(view, 2)
    view.on_book()
    assert any(b["class_id"] == 2 for b in db.get_active_bookings_of_client(1))


def test_ft06_book_twice(database):
    ok, msg = services.book_class(1, 1, now=NOW)       # Анна уже записана на занятие 1
    assert (ok, msg) == (False, "Вы уже записаны на это занятие")


def test_ft07_book_overlapping_time(database):
    # занятие в 10:30 того же дня пересекается с «Йогой» (10:00-11:00), на которую Анна записана
    services.save_class({"title": "Кросс", "duration": "30", "starts_at": "2026-12-01 10:30",
                         "trainer_id": "2", "hall_id": "2"})
    ok, msg = services.book_class(1, 5, now=NOW)
    assert (ok, msg) == (False, "Время пересекается с другой вашей записью")


def test_ft08_cancel_own_booking(app, dialogs):
    login_as(app, "anna", "anna123")
    view = open_view(app, "Мои записи")
    select(view, 1)
    view.on_cancel()
    assert db.get_booking(1)["status"] == "Отменена"


def test_ft09_cancel_foreign_booking(database):
    """Негативный: клиент 1 (Анна) не должен отменять запись 2, принадлежащую Ивану."""
    ok, _ = services.cancel_booking(2, client_id=1)
    assert ok is False and db.get_booking(2)["status"] == "Подтверждена"


def test_ft10_class_trainer_conflict(database):
    # тренер 1 занят «Йогой» 10:00-11:00 в зале 1 — ставим его на 10:30 в зал 2
    form = {"title": "Кардио", "duration": "50", "starts_at": "2026-12-01 10:30",
            "trainer_id": "1", "hall_id": "2"}
    assert services.save_class(form) == (False, "Тренер занят в это время")


def test_ft11_class_duration_too_long(database):
    form = {"title": "Кардио", "duration": "181", "starts_at": "2026-12-05 08:00",
            "trainer_id": "2", "hall_id": "1"}
    assert services.save_class(form)[0] is False


def test_ft12_trainer_sees_participants(app):
    login_as(app, "maria", "maria123")
    view = open_view(app, "Мои занятия")
    select(view, 1)
    assert list(view.people.get(0, "end")) == ["Анна Смирнова, +7 900 000-00-01",
                                               "Иван Петров, +7 900 000-00-02"]


def test_ft13_client_menu_hides_admin_items(app):
    login_as(app, "anna", "anna123")
    assert "Клиенты" not in app.frame.nav and "Статистика" not in app.frame.nav


def test_ft14_client_cannot_delete_class(app, dialogs):
    """Негативный: даже если вызвать обработчик напрямую, клиент не удалит занятие."""
    login_as(app, "anna", "anna123")
    view = app.frame.view
    assert isinstance(view, ScheduleView)
    select(view, 4)
    view.on_delete()
    assert db.get_class(4) is not None


def test_ft15_delete_client_with_bookings(app, dialogs):
    login_as(app, "admin", "admin123")
    view = open_view(app, "Клиенты")
    select(view, 1)
    view.on_delete()
    assert db.get_client(1) is not None
    assert dialogs.error == ["Нельзя удалить клиента: у него есть записи"]


# ---------------- Интеграционные ----------------
def test_it01_dialog_to_db(app):
    login_as(app, "admin", "admin123")
    view = open_view(app, "Клиенты")
    add_client_via_dialog(view, "Орлов Олег", "+7 900 555-00-00")
    assert any(c["fio"] == "Орлов Олег" for c in db.get_clients())
    assert len(view.tree.get_children()) == 4          # таблица обновилась


def test_it02_booking_reduces_free_places(app, dialogs):
    login_as(app, "anna", "anna123")
    view = app.frame.view
    assert view.tree.set("2", "free") == "12 из 12"
    select(view, 2)
    view.on_book()
    assert view.tree.set("2", "free") == "11 из 12"


def test_it03_cancel_restores_place(app, dialogs):
    login_as(app, "anna", "anna123")
    view = open_view(app, "Мои записи")
    select(view, 1)
    view.on_cancel()
    assert db.get_class(1)["booked"] == 1


def test_it04_admin_role_opens_stats(app):
    login_as(app, "admin", "admin123")
    view = open_view(app, "Статистика")
    assert len(view.winfo_children()) >= 2 and "Статистика" in app.frame.nav


def test_it05_class_delete_cascades_bookings(app, dialogs):
    login_as(app, "admin", "admin123")
    view = app.frame.view
    select(view, 1)
    view.on_delete()
    assert db.get_booking(1) is None and db.get_booking(2) is None


# ---------------- UX (проверяемая часть) ----------------
def test_ux01_cancel_asks_confirmation(app, dialogs):
    """Отмена записи необратима для клиента: нужно подтверждение, «Нет» ничего не меняет."""
    login_as(app, "anna", "anna123")
    view = open_view(app, "Мои записи")
    select(view, 1)
    dialogs.answer = False
    view.on_cancel()
    assert dialogs.asked and db.get_booking(1)["status"] == "Подтверждена"


# ---------------- Разные размеры экрана ----------------
BUG006 = pytest.mark.xfail(reason="BUG-006 открыта: колонки таблицы обрезаются в узком окне", strict=False)


@pytest.mark.parametrize("width, height", [
    pytest.param(1366, 768, id="CB1"),                   # ноутбук
    pytest.param(1100, 640, id="CB2"),                   # размер окна по умолчанию
    pytest.param(1024, 600, id="CB3", marks=BUG006),     # маленький экран / нетбук
    pytest.param(900, 560, id="CB4", marks=BUG006),      # минимальный размер окна
])
def test_cb_schedule_columns_visible(app, width, height):
    """Все колонки расписания помещаются в видимую область таблицы."""
    login_as(app, "anna", "anna123")
    app.root.geometry(f"{width}x{height}")
    app.root.update()
    tree = app.frame.view.tree
    total = sum(tree.column(c, "width") for c in tree["columns"])
    assert total <= tree.winfo_width()
