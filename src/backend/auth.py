"""Авторизация и разграничение ролей (ЛР 19)."""
import hashlib
import hmac
import os

# Что разрешено каждой роли. Проверяется и в интерфейсе (кнопки), и в обработчиках.
PERMISSIONS = {
    "client": {"book", "cancel"},
    "trainer": {"my_classes"},
    "admin": {"manage_clients", "manage_classes", "stats"},
}


def hash_password(password, salt=None):
    """SHA-256 с солью. Формат хранения: 'соль$хеш'."""
    salt = salt or os.urandom(8).hex()
    digest = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return salt + "$" + digest


def verify_password(password, stored):
    """Сравнивает пароль с сохранённым значением «соль$хеш»."""
    return hmac.compare_digest(hash_password(password, stored.split("$", 1)[0]), stored)


def can(role, action):
    """Разрешено ли действие action роли role."""
    return action in PERMISSIONS.get(role, set())
