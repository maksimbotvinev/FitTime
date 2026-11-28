"""Бизнес-логика FitTime: запись на занятия, расписание, вход (ЛР 15-20, 26)."""
import logging
import sqlite3
from datetime import datetime, timedelta

from auth import hash_password, verify_password
import db

FMT = "%Y-%m-%d %H:%M"          # формат даты и времени в БД и в формах
MAX_BOOKINGS_PER_DAY = 3        # правило: не более 3 занятий в день у клиента
logging.basicConfig(filename="app.log", level=logging.ERROR)


# ---------------------------------------------------------------- вспомогательные
def _parse(text):
    """Строка 'ГГГГ-ММ-ДД ЧЧ:ММ' -> datetime."""
    return datetime.strptime(text, FMT)


def _overlap(start1, end1, start2, end2):
    """Пересекаются ли два временных отрезка."""
    return start1 < end2 and start2 < end1


def validate_duration(minutes):
    """Длительность занятия: от 15 до 180 минут."""
    if minutes < 15:
        return False
    if minutes <= 180:
        return True
    return False


# ---------------------------------------------------------------- вход и клиенты
def check_login(login, password):
    """Возвращает пользователя при верной паре логин/пароль, иначе None."""
    user = db.get_user_by_login(login)
    if user is not None and verify_password(password, user["password_hash"]):
        return user
    return None


def validate_client(fio, phone):
    """Текст ошибки или None, если ФИО и телефон заполнены."""
    if not (fio or "").strip() or not (phone or "").strip():
        return "Заполните ФИО и телефон"
    return None


def safe_add_client(fio, phone):
    """Добавляет клиента; при сбое пишет в лог и возвращает False (ЛР 20)."""
    try:
        db.add_client(fio, phone)
        return True
    except sqlite3.Error as err:
        logging.error("Ошибка добавления клиента: %s", err)
        return False


def safe_update_client(client_id, fio, phone):
    """Изменяет клиента; при сбое пишет в лог и возвращает False."""
    try:
        db.update_client(client_id, fio, phone)
        return True
    except sqlite3.Error as err:
        logging.error("Ошибка изменения клиента %s: %s", client_id, err)
        return False


def delete_client(client_id):
    """Удаляет клиента. False, если у клиента есть записи (ограничение внешнего ключа)."""
    try:
        db.delete_client(client_id)
        return True
    except sqlite3.IntegrityError as err:
        logging.error("Удаление клиента %s невозможно: %s", client_id, err)
        return False


def register_client(login, password, fio, phone):
    """Регистрация клиента: создаёт клиента и пользователя с ролью client."""
    error = validate_client(fio, phone)
    if error:
        return False, error
    if not login or len(password) < 6:
        return False, "Логин обязателен, пароль не короче 6 символов"
    if db.get_user_by_login(login) is not None:
        return False, "Такой логин уже занят"
    client_id = db.add_client(fio, phone)
    db.add_user(login, hash_password(password), "client", client_id=client_id)
    return True, "Регистрация выполнена"


# ---------------------------------------------------------------- запись на занятие
def _check_class_open(cls, now):
    """Занятие существует и ещё не началось?"""
    if cls is None:
        return "Занятие не найдено"
    if _parse(cls["starts_at"]) <= now:
        return "Занятие уже началось"
    return None


def _check_client_exists(client_id):
    """Клиент с таким id есть в базе?"""
    if db.get_client(client_id) is None:
        return "Клиент не найден"
    return None


def _check_client_schedule(client_id, cls):
    """Нет дубликата записи, пересечения по времени и превышения лимита в день."""
    start = _parse(cls["starts_at"])
    end = start + timedelta(minutes=cls["duration"])
    same_day = 0
    for booking in db.get_active_bookings_of_client(client_id):
        if booking["class_id"] == cls["id"]:
            return "Вы уже записаны на это занятие"
        b_start = _parse(booking["starts_at"])
        b_end = b_start + timedelta(minutes=booking["duration"])
        if _overlap(b_start, b_end, start, end):
            return "Время пересекается с другой вашей записью"
        if b_start.date() == start.date():
            same_day += 1
    if same_day >= MAX_BOOKINGS_PER_DAY:
        return "Не более 3 занятий в день"
    return None


def _check_free_places(cls):
    """Есть ли свободные места в зале?"""
    if cls["booked"] >= cls["capacity"]:
        return "Свободных мест нет"
    return None


def book_class(client_id, class_id, now=None):
    """Запись клиента на занятие. Возвращает (успех, сообщение).

    Проверки идут по порядку и останавливаются на первой ошибке.
    """
    now = now or datetime.now()
    cls = db.get_class(class_id)
    problem = (_check_class_open(cls, now)
               or _check_client_exists(client_id)
               or _check_client_schedule(client_id, cls)
               or _check_free_places(cls))
    if problem:
        return False, problem
    db.add_booking(client_id, class_id, now.strftime(FMT))
    return True, "Запись подтверждена"


def cancel_booking(booking_id, client_id=None):
    """Отмена записи: статус меняется на «Отменена».

    Если указан client_id, отменить можно только свою запись."""
    booking = db.get_booking(booking_id)
    if booking is None:
        return False, "Запись не найдена"
    if client_id is not None and booking["client_id"] != client_id:
        return False, "Нельзя отменить чужую запись"
    if booking["status"] == "Отменена":
        return False, "Запись уже отменена"
    db.set_booking_status(booking_id, "Отменена")
    return True, "Запись отменена"


# ---------------------------------------------------------------- управление занятиями
def _parse_class_form(form):
    """Разбор формы занятия. Возвращает (поля, None) или (None, текст ошибки)."""
    title = (form.get("title") or "").strip()
    if not title:
        return None, "Введите название занятия"
    try:
        duration = int(form.get("duration", ""))
    except ValueError:
        return None, "Длительность должна быть числом"
    if not validate_duration(duration):
        return None, "Длительность должна быть от 15 до 180 минут"
    try:
        start = _parse(form.get("starts_at", "").replace("T", " "))
    except ValueError:
        return None, "Неверная дата или время"
    return {"title": title, "duration": duration, "start": start,
            "trainer_id": int(form["trainer_id"]), "hall_id": int(form["hall_id"])}, None


def _conflict_with(other, fields, end):
    """Конфликт нового/изменяемого занятия с одним существующим занятием."""
    same_trainer = other["trainer_id"] == fields["trainer_id"]
    same_hall = other["hall_id"] == fields["hall_id"]
    if not (same_trainer or same_hall):
        return None
    o_start = _parse(other["starts_at"])
    o_end = o_start + timedelta(minutes=other["duration"])
    if not _overlap(o_start, o_end, fields["start"], end):
        return None
    return "Тренер занят в это время" if same_trainer else "Зал занят в это время"


def _find_conflict(fields, class_id):
    """Первый конфликт по тренеру или залу среди остальных занятий."""
    end = fields["start"] + timedelta(minutes=fields["duration"])
    for other in db.get_schedule():
        if other["id"] == class_id:      # само изменяемое занятие не считаем
            continue
        error = _conflict_with(other, fields, end)
        if error:
            return error
    return None


def save_class(form, class_id=None):
    """Добавление (class_id=None) или изменение занятия. Возвращает (успех, сообщение)."""
    fields, error = _parse_class_form(form)
    if error is None:
        error = _find_conflict(fields, class_id)
    if error:
        return False, error
    values = (fields["title"], fields["duration"], fields["start"].strftime(FMT),
              fields["trainer_id"], fields["hall_id"])
    if class_id is None:
        db.add_class(*values)
    else:
        db.update_class(class_id, *values)
    return True, "Занятие сохранено"
