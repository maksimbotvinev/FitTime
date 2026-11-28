"""ЛР 28: методики «чёрный ящик» (классы эквивалентности, границы) и «белый ящик» (ветви)."""
import pytest

import db
import services
from conftest import NOW


# ---- Чёрный ящик: длительность занятия 15..180 мин (классы: <15, 15-180, >180) ----
@pytest.mark.parametrize("minutes, expected", [
    pytest.param(14, False, id="TC1"),    # граница снизу, неверно
    pytest.param(15, True, id="TC2"),     # нижняя граница диапазона
    pytest.param(60, True, id="TC3"),     # середина диапазона
    pytest.param(180, True, id="TC4"),    # верхняя граница диапазона
    pytest.param(181, False, id="TC5"),   # граница сверху, неверно
    pytest.param(0, False, id="TC6"),     # крайнее значение
    pytest.param(-5, False, id="TC7"),    # отрицательное значение
])
def test_bb_duration(minutes, expected):
    assert services.validate_duration(minutes) is expected


# ---- Чёрный ящик: пароль при регистрации (класс «короче 6» / «6 и больше») ----
@pytest.mark.parametrize("password, expected", [
    pytest.param("12345", False, id="TC8"),    # 5 символов — отказ
    pytest.param("123456", True, id="TC9"),    # 6 символов — граница, успех
])
def test_bb_password_length(database, password, expected):
    ok, _ = services.register_client("newuser", password, "Новый Клиент", "+7 900 111-11-11")
    assert ok is expected


# ---- Чёрный ящик: граница вместимости зала (Зал 2: 3 места) ----
def test_bb_capacity_boundary(database):
    """TC10: когда занято ровно 3 из 3 мест, четвёртая запись должна быть отклонена."""
    ids = [db.add_client(f"Клиент {i}", "+7 900 000-10-0%d" % i) for i in range(4)]
    for client_id in ids[:3]:
        assert services.book_class(client_id, 4, now=NOW)[0] is True
    ok, msg = services.book_class(ids[3], 4, now=NOW)
    assert ok is False and msg == "Свободных мест нет"


# ---- Белый ящик: ветви validate_duration ----
@pytest.mark.parametrize("minutes, expected", [
    pytest.param(10, False, id="WB1"),     # if minutes < 15
    pytest.param(60, True, id="WB2"),      # if minutes <= 180
    pytest.param(200, False, id="WB3"),    # return False (остальное)
])
def test_wb_validate_duration(minutes, expected):
    assert services.validate_duration(minutes) is expected


# ---- Белый ящик: ветви _check_free_places (booked vs capacity) ----
@pytest.mark.parametrize("booked, capacity, expected", [
    pytest.param(1, 3, None, id="WB4"),                        # ветвь «мест хватает»
    pytest.param(5, 3, "Свободных мест нет", id="WB5"),        # ветвь «мест нет»
])
def test_wb_free_places(booked, capacity, expected):
    assert services._check_free_places({"booked": booked, "capacity": capacity}) == expected  # pylint: disable=protected-access
