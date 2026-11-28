"""Бизнес-логика FitTime: запись на занятия, расписание, вход (ЛР 15-20)."""
import logging
import sqlite3
from datetime import datetime, timedelta

import db
from auth import verify_password, hash_password

FMT = "%Y-%m-%d %H:%M"
logging.basicConfig(filename="app.log", level=logging.ERROR)


def validate_duration(minutes):
    """Длительность занятия: от 15 до 180 минут."""
    if minutes < 15:
        return False
    elif minutes <= 180:
        return True
    else:
        return False


def check_login(login, password):
    """Возвращает пользователя при верной паре логин/пароль, иначе None."""
    user = db.get_user_by_login(login)
    if user is not None and verify_password(password, user["password_hash"]):
        return user
    return None


def validate_client(fio, phone):
    if not fio or not phone:
        return "Заполните ФИО и телефон"
    return None


def safe_add_client(fio, phone):
    try:
        db.add_client(fio, phone)
        return True
    except Exception as e:
        logging.error(f"Ошибка добавления клиента: {e}")
        return False


def delete_client(client_id):
    """Удаляет клиента. False, если у клиента есть записи (ограничение внешнего ключа)."""
    try:
        db.delete_client(client_id)
        return True
    except sqlite3.IntegrityError as e:
        logging.error(f"Удаление клиента {client_id} невозможно: {e}")
        return False


def register_client(login, password, fio, phone):
    """Регистрация клиента: создаёт клиента и пользователя с ролью client."""
    err = validate_client(fio, phone)
    if err:
        return False, err
    if not login or len(password) < 6:
        return False, "Логин обязателен, пароль не короче 6 символов"
    if db.get_user_by_login(login) is not None:
        return False, "Такой логин уже занят"
    client_id = db.add_client(fio, phone)
    db.add_user(login, hash_password(password), "client", client_id=client_id)
    return True, "Регистрация выполнена"


def book_class(client_id, class_id, now=None):
    """Запись клиента на занятие. Возвращает (успех, сообщение)."""
    now = now or datetime.now()
    c = db.get_class(class_id)
    if c is None:
        return False, "Занятие не найдено"
    if datetime.strptime(c["starts_at"], FMT) <= now:
        return False, "Занятие уже началось"
    if db.get_client(client_id) is None:
        return False, "Клиент не найден"
    mine = db.get_active_bookings_of_client(client_id)
    same_day = 0
    for b in mine:
        if b["class_id"] == class_id:
            return False, "Вы уже записаны на это занятие"
        s1 = datetime.strptime(b["starts_at"], FMT)
        e1 = s1 + timedelta(minutes=b["duration"])
        s2 = datetime.strptime(c["starts_at"], FMT)
        e2 = s2 + timedelta(minutes=c["duration"])
        if s1 < e2 and s2 < e1:
            return False, "Время пересекается с другой вашей записью"
        if s1.date() == s2.date():
            same_day += 1
    if same_day >= 3:
        return False, "Не более 3 занятий в день"
    if c["booked"] > c["capacity"]:
        return False, "Свободных мест нет"
    db.add_booking(client_id, class_id, now.strftime(FMT))
    return True, "Запись подтверждена"


def cancel_booking(booking_id, client_id=None):
    b = db.get_booking(booking_id)
    if b is None:
        return False, "Запись не найдена"
    if b["status"] == "Отменена":
        return False, "Запись уже отменена"
    db.set_booking_status(booking_id, "Отменена")
    return True, "Запись отменена"


def save_class(data, class_id=None):
    """Добавление (class_id=None) или изменение занятия. Возвращает (успех, сообщение)."""
    title = data.get("title")
    if not title or not title.strip():
        return False, "Введите название занятия"
    try:
        dur = int(data.get("duration", ""))
    except ValueError:
        return False, "Длительность должна быть числом"
    if not validate_duration(dur):
        return False, "Длительность должна быть от 15 до 180 минут"
    try:
        start = datetime.strptime(data.get("starts_at", "").replace("T", " "), FMT)
    except ValueError:
        return False, "Неверная дата или время"
    trainer_id = int(data["trainer_id"])
    hall_id = int(data["hall_id"])
    end = start + timedelta(minutes=dur)
    tmp = db.get_schedule()
    for other in tmp:
        if class_id is not None and other["id"] == class_id:
            continue
        if other["trainer_id"] == trainer_id or other["hall_id"] == hall_id:
            s = datetime.strptime(other["starts_at"], FMT)
            e = s + timedelta(minutes=other["duration"])
            if s < end and start < e:
                if other["trainer_id"] == trainer_id:
                    return False, "Тренер занят в это время"
                else:
                    return False, "Зал занят в это время"
    if class_id is None:
        db.add_class(title.strip(), dur, start.strftime(FMT), trainer_id, hall_id)
    else:
        db.update_class(class_id, title.strip(), dur, start.strftime(FMT), trainer_id, hall_id)
    return True, "Занятие сохранено"
