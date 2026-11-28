"""Воспроизведение BUG-001: удаление клиента, у которого есть записи (ЛР 25)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "backend"))
os.environ["FITTIME_DB"] = os.path.join(tempfile.mkdtemp(), "debug.db")

import db  # noqa: E402

db.init_db()
client_id = 1                      # Анна Смирнова — у неё есть записи
db.delete_client(client_id)        # здесь ожидается ошибка FOREIGN KEY
print("клиент удалён")
