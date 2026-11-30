# SPDX-License-Identifier: AGPL-3.0-or-later
"""The UK calendar's day kinds that a settlement baseline tells apart."""

from datetime import date, timedelta
from functools import cache

_MONDAY = 0
_SATURDAY = 5
_SUNDAY = 6
_CLOCK_CHANGE_MONTHS = (3, 10)


@cache
def england_and_wales_bank_holidays(year: int) -> frozenset[date]:
    """The statutory England & Wales bank holidays of *year*, each moved to its substitute day where one applies."""
    easter = _easter_sunday(year)
    return frozenset(
        {
            _next_monday_if_at_a_weekend(date(year, 1, 1)),
            easter - timedelta(days=2),
            easter + timedelta(days=1),
            _first_monday(year, 5),
            _last_weekday_of_month(year, 5, _MONDAY),
            _last_weekday_of_month(year, 8, _MONDAY),
            *_christmas_and_boxing_day(year),
        }
    )


def is_working_day(day: date) -> bool:
    """Whether *day* is Monday to Friday and no England & Wales bank holiday."""
    return day.weekday() < _SATURDAY and day not in england_and_wales_bank_holidays(day.year)


def is_clock_change_day(day: date) -> bool:
    """Whether *day* is a UK clock change, the last Sunday of March or of October."""
    return day.month in _CLOCK_CHANGE_MONTHS and day == _last_weekday_of_month(day.year, day.month, _SUNDAY)


def _easter_sunday(year: int) -> date:
    """Easter Sunday of *year*, by the anonymous Gregorian (Meeus/Jones/Butcher) computus."""
    golden = year % 19
    century, year_of_century = divmod(year, 100)
    leap_centuries, century_remainder = divmod(century, 4)
    moon_correction = (century - (century + 8) // 25 + 1) // 3
    epact = (19 * golden + century - leap_centuries - moon_correction + 15) % 30
    leap_years, year_remainder = divmod(year_of_century, 4)
    weekday_offset = (32 + 2 * century_remainder + 2 * leap_years - epact - year_remainder) % 7
    correction = (golden + 11 * epact + 22 * weekday_offset) // 451
    month, day_before = divmod(epact + weekday_offset - 7 * correction + 114, 31)
    return date(year, month, day_before + 1)


def _next_monday_if_at_a_weekend(day: date) -> date:
    return day + timedelta(days=(_MONDAY - day.weekday()) % 7) if day.weekday() >= _SATURDAY else day


def _first_monday(year: int, month: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(_MONDAY - first.weekday()) % 7)


def _last_weekday_of_month(year: int, month: int, weekday: int) -> date:
    next_month_first = date(year + month // 12, month % 12 + 1, 1)
    last = next_month_first - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _christmas_and_boxing_day(year: int) -> frozenset[date]:
    """Christmas and Boxing Day, a weekend one moved to the next weekday that is not already one of the two."""
    christmas, boxing_day = date(year, 12, 25), date(year, 12, 26)
    kept = {day for day in (christmas, boxing_day) if day.weekday() < _SATURDAY}
    for day in (christmas, boxing_day):
        if day.weekday() >= _SATURDAY:
            substitute = day + timedelta(days=1)
            while substitute.weekday() >= _SATURDAY or substitute in kept:
                substitute += timedelta(days=1)
            kept.add(substitute)
    return frozenset(kept)
