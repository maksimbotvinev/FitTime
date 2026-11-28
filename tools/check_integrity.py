"""Проверка целостности файлов проекта по эталонным SHA-256 (ЛР 23).

Запуск из корня проекта:  python tools/check_integrity.py
Эталон хранится в docs/hashes.json; пересоздать эталон: python tools/check_integrity.py --update
"""
import hashlib
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FILES = ["src/backend/db.py", "src/db/schema.sql", "README.md"]
REFERENCE = os.path.join(ROOT, "docs", "hashes.json")


def file_hash(path):
    """SHA-256 файла."""
    digest = hashlib.sha256()
    with open(os.path.join(ROOT, path), "rb") as fh:
        digest.update(fh.read())
    return digest.hexdigest()


def main():
    """Сверяет текущие хеши с эталоном и печатает OK / ИЗМЕНЁН."""
    current = {p: file_hash(p) for p in FILES}
    if "--update" in sys.argv:
        with open(REFERENCE, "w", encoding="utf-8") as fh:
            json.dump(current, fh, indent=1)
        print("эталон обновлён")
        return 0
    with open(REFERENCE, encoding="utf-8") as fh:
        reference = json.load(fh)
    changed = 0
    for path in FILES:
        ok = reference.get(path) == current[path]
        changed += not ok
        print(("OK       " if ok else "ИЗМЕНЁН  ") + path)
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
