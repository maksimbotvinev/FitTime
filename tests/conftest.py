"""Общие фикстуры pytest для FitTime (запуск GUI-тестов: xvfb-run -a python -m pytest tests)."""
import json
import os
import sys
import tkinter as tk
from datetime import datetime
from tkinter import messagebox

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src", "backend"))
sys.path.insert(0, os.path.join(HERE, "..", "src", "frontend"))

import db  # noqa: E402
import services  # noqa: E402

NOW = datetime(2026, 11, 28, 12, 0)   # «текущее время» для тестов: все занятия в БД позже
_results = {}


class FakeDatetime(datetime):
    """datetime с замороженным now() — тесты не зависят от реальной даты."""

    @classmethod
    def now(cls, tz=None):
        return NOW


@pytest.fixture(autouse=True)
def frozen_time(monkeypatch):
    monkeypatch.setattr(services, "datetime", FakeDatetime)


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setenv("FITTIME_DB", str(tmp_path / "test.db"))
    db.init_db()
    return db


class Dialogs:
    """Запись всех показанных сообщений (messagebox подменён, окна не блокируют тест)."""

    def __init__(self):
        self.info, self.error, self.warning, self.asked = [], [], [], []
        self.answer = True      # ответ на askyesno


@pytest.fixture
def dialogs(monkeypatch):
    d = Dialogs()
    monkeypatch.setattr(messagebox, "showinfo", lambda title, msg, **kw: d.info.append(msg))
    monkeypatch.setattr(messagebox, "showerror", lambda title, msg, **kw: d.error.append(msg))
    monkeypatch.setattr(messagebox, "showwarning", lambda title, msg, **kw: d.warning.append(msg))
    monkeypatch.setattr(messagebox, "askyesno", lambda title, msg, **kw: d.asked.append(msg) or d.answer)
    return d


@pytest.fixture
def root():
    try:
        window = tk.Tk()
    except tk.TclError:
        pytest.skip("нет дисплея: запустите тесты через xvfb-run -a")
    yield window
    window.destroy()


@pytest.fixture
def app(root, database, dialogs):
    from gui import FitTimeApp
    return FitTimeApp(root)


def login_as(app, user, password):
    """Вход через логику экрана входа."""
    assert app.login(user, password)
    app.root.update()


def open_view(app, name):
    """Нажимает пункт бокового меню и возвращает открытый экран."""
    app.frame.nav[name].invoke()
    app.root.update()
    return app.frame.view


def last_dialog(widget):
    """Последнее открытое окно-диалог (Toplevel) у виджета."""
    return [w for w in widget.winfo_children() if isinstance(w, tk.Toplevel)][-1]


def select(view, iid):
    view.tree.selection_set(str(iid))
    view.update()


def pytest_runtest_logreport(report):
    """Записывает результат каждого теста (для отчётов): FITTIME_RESULTS=файл.json."""
    if report.when == "call" or (report.when == "setup" and (report.failed or report.skipped)):
        if hasattr(report, "wasxfail"):
            outcome = "xfailed" if report.skipped else "xpassed"
        else:
            outcome = "passed" if report.passed else "failed"
        _results[report.nodeid.split("::", 1)[1]] = outcome


def pytest_sessionfinish(session):
    path = os.environ.get("FITTIME_RESULTS")
    if path:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(_results, f, ensure_ascii=False, indent=1)
