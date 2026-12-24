"""Monday to Friday observance, plus DC Emancipation Day. Include adjacent years."""

from calendar import monthrange
from datetime import date, timedelta

from app.schemas import CALENDAR


def holidays(year: int):
    for month, day, name in [
        (1, 1, "New Year's Day"),
        (4, 16, "DC Emancipation Day"),
        (6, 19, "Juneteenth"),
        (7, 4, "Independence Day"),
        (11, 11, "Veterans Day"),
        (12, 25, "Christmas Day"),
    ]:
        actual = date(year, month, day)
        yield actual, actual + timedelta(days={5: -1, 6: 1}.get(actual.weekday(), 0)), name
    for month, n, weekday, name in [
        (1, 3, 0, "Martin Luther King Jr. Day"),
        (2, 3, 0, "Washington's Birthday"),
        (5, -1, 0, "Memorial Day"),
        (9, 1, 0, "Labor Day"),
        (10, 2, 0, "Columbus Day"),
        (11, 4, 3, "Thanksgiving Day"),
    ]:
        days = [
            date(year, month, d)
            for d in range(1, monthrange(year, month)[1] + 1)
            if date(year, month, d).weekday() == weekday
        ]
        actual = days[n - 1 if n > 0 else n]
        yield actual, actual, name


def generate():
    return [(CALENDAR, a, o, n) for y in range(2021, 2038) for a, o, n in holidays(y)]


def index(rows) -> dict[date, str]:
    return {o: n + (" (observed)" if a != o else "") for _, a, o, n in rows}
