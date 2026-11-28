"""Слой доступа к данным FitTime (SQLite)."""
import os
import sqlite3

from auth import hash_password

BASE = os.path.dirname(os.path.abspath(__file__))
SQL_DIR = os.path.join(BASE, "..", "db")


def db_path():
    """Путь к файлу БД; для тестов переопределяется переменной FITTIME_DB."""
    return os.environ.get("FITTIME_DB", os.path.join(SQL_DIR, "project.db"))


def get_connection():
    """Подключение к SQLite с включёнными внешними ключами."""
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _run_script(conn, name):
    """Выполняет SQL-файл из папки src/db."""
    with open(os.path.join(SQL_DIR, name), encoding="utf-8") as f:
        conn.executescript(f.read())


def init_db(with_seed=True):
    """Создаёт таблицы (schema.sql) и тестовые данные (seed.sql)."""
    path = db_path()
    # Начинаем с чистой базы: старый файл удаляем
    if os.path.exists(path):
        os.remove(path)
    conn = get_connection()
    _run_script(conn, "schema.sql")
    if with_seed:
        _run_script(conn, "seed.sql")
        # Демо-пользователи: пароли хранятся только в виде хеша
        conn.executemany(
            "INSERT INTO users (login, password_hash, role, client_id, trainer_id) "
            "VALUES (?, ?, ?, ?, ?)",
            [("admin", hash_password("admin123"), "admin", None, None),
             ("anna", hash_password("anna123"), "client", 1, None),
             ("maria", hash_password("maria123"), "trainer", None, 1)])
    conn.commit()
    conn.close()


def query(sql, params=(), one=False):
    """SELECT: возвращает список строк (или одну строку / None)."""
    conn = get_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    if one:
        return rows[0] if rows else None
    return rows


def execute(sql, params=()):
    """INSERT/UPDATE/DELETE: возвращает id вставленной строки."""
    conn = get_connection()
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


# ---- Клиенты (ЛР 15-17) ----
# Функции этого слоя не проверяют бизнес-правила: проверки находятся в services.py.
def get_clients():
    """Все клиенты, по возрастанию id."""
    return query("SELECT id, fio, phone FROM clients ORDER BY id")


def get_client(client_id):
    """Клиент по id или None."""
    return query("SELECT id, fio, phone FROM clients WHERE id = ?", (client_id,), one=True)


def add_client(fio, phone):
    """Добавляет клиента, возвращает его id."""
    return execute("INSERT INTO clients (fio, phone) VALUES (?, ?)", (fio, phone))


def update_client(client_id, fio, phone):
    """Меняет ФИО и телефон клиента."""
    execute("UPDATE clients SET fio = ?, phone = ? WHERE id = ?", (fio, phone, client_id))


def delete_client(client_id):
    """Физически удаляет клиента (упадёт, если есть записи)."""
    execute("DELETE FROM clients WHERE id = ?", (client_id,))


def get_orders_by_client(client_id):
    """Записи конкретного клиента (аналог get_orders_by_client из ЛР 15)."""
    return query(
        "SELECT b.id, c.title, c.starts_at, b.status FROM bookings b "
        "JOIN classes c ON c.id = b.class_id WHERE b.client_id = ? ORDER BY c.starts_at",
        (client_id,))


# ---- Занятия ----
# Общая часть запроса: занятие + тренер + зал + число активных записей.
CLASS_SELECT = (
    "SELECT c.id, c.title, c.duration, c.starts_at, c.trainer_id, c.hall_id, "
    "t.name AS trainer, h.number AS hall, h.capacity, "
    "(SELECT COUNT(*) FROM bookings b WHERE b.class_id = c.id AND b.status = 'Подтверждена') AS booked "
    "FROM classes c JOIN trainers t ON t.id = c.trainer_id JOIN halls h ON h.id = c.hall_id ")


def get_schedule():
    """Расписание: занятия с тренером, залом и числом активных записей."""
    return query(CLASS_SELECT + "ORDER BY c.starts_at")


def get_class(class_id):
    """Занятие по id или None."""
    return query(CLASS_SELECT + "WHERE c.id = ?", (class_id,), one=True)


def get_trainers():
    """Список тренеров."""
    return query("SELECT id, name, specialization FROM trainers ORDER BY id")


def get_halls():
    """Список залов."""
    return query("SELECT id, number, capacity FROM halls ORDER BY id")


def add_class(title, duration, starts_at, trainer_id, hall_id):
    """Добавляет занятие, возвращает id."""
    return execute(
        "INSERT INTO classes (title, duration, starts_at, trainer_id, hall_id) "
        "VALUES (?, ?, ?, ?, ?)", (title, duration, starts_at, trainer_id, hall_id))


def update_class(class_id, title, duration, starts_at, trainer_id, hall_id):
    """Меняет параметры занятия."""
    execute("UPDATE classes SET title=?, duration=?, starts_at=?, trainer_id=?, hall_id=? "
            "WHERE id=?", (title, duration, starts_at, trainer_id, hall_id, class_id))


def delete_class(class_id):
    """Удаляет занятие (записи удаляются каскадно)."""
    execute("DELETE FROM classes WHERE id = ?", (class_id,))


# ---- Записи ----
# Статус записи меняется, а не удаляется: история записей сохраняется.
def get_booking(booking_id):
    """Запись по id или None."""
    return query("SELECT id, client_id, class_id, status FROM bookings WHERE id = ?",
                 (booking_id,), one=True)


def get_active_bookings_of_client(client_id):
    """Подтверждённые записи клиента вместе с временем занятия."""
    return query(
        "SELECT b.id, b.class_id, c.starts_at, c.duration FROM bookings b "
        "JOIN classes c ON c.id = b.class_id "
        "WHERE b.client_id = ? AND b.status = 'Подтверждена'", (client_id,))


def add_booking(client_id, class_id, created_at):
    """Создаёт подтверждённую запись."""
    return execute("INSERT INTO bookings (client_id, class_id, status, created_at) "
                   "VALUES (?, ?, 'Подтверждена', ?)", (client_id, class_id, created_at))


def set_booking_status(booking_id, status):
    """Меняет статус записи (Подтверждена / Отменена)."""
    execute("UPDATE bookings SET status = ? WHERE id = ?", (status, booking_id))


def get_participants(class_id):
    """Участники занятия: ФИО и телефон подтверждённых записей."""
    return query(
        "SELECT cl.fio, cl.phone FROM bookings b JOIN clients cl ON cl.id = b.client_id "
        "WHERE b.class_id = ? AND b.status = 'Подтверждена' ORDER BY b.id", (class_id,))


def get_stats():
    """Сводка для администратора: записано и вместимость по каждому занятию."""
    return query(
        "SELECT c.title, c.starts_at, h.capacity, "
        "SUM(CASE WHEN b.status = 'Подтверждена' THEN 1 ELSE 0 END) AS booked "
        "FROM classes c JOIN halls h ON h.id = c.hall_id "
        "LEFT JOIN bookings b ON b.class_id = c.id GROUP BY c.id ORDER BY c.starts_at")


# ---- Пользователи (ЛР 19) ----
# Роль пользователя (client / admin / trainer) определяет доступ к страницам.
def get_user_by_login(login):
    """Пользователь по логину или None."""
    return query("SELECT id, login, password_hash, role, client_id, trainer_id "
                 "FROM users WHERE login = ?", (login,), one=True)


def add_user(login, password_hash, role, client_id=None, trainer_id=None):
    """Добавляет пользователя с хешем пароля и ролью."""
    return execute("INSERT INTO users (login, password_hash, role, client_id, trainer_id) "
                   "VALUES (?, ?, ?, ?, ?)", (login, password_hash, role, client_id, trainer_id))
