# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for the UK calendar's day kinds: England & Wales bank holidays, working days and clock-change days."""

from datetime import date

import pytest
from solar_challenge.uk_calendar import (
    england_and_wales_bank_holidays,
    is_clock_change_day,
    is_working_day,
)

_GOV_UK_BANK_HOLIDAYS = (
    (
        2021,
        frozenset(
            {
                date(2021, 1, 1),
                date(2021, 4, 2),
                date(2021, 4, 5),
                date(2021, 5, 3),
                date(2021, 5, 31),
                date(2021, 8, 30),
                date(2021, 12, 27),
                date(2021, 12, 28),
            }
        ),
    ),
    (
        2024,
        frozenset(
            {
                date(2024, 1, 1),
                date(2024, 3, 29),
                date(2024, 4, 1),
                date(2024, 5, 6),
                date(2024, 5, 27),
                date(2024, 8, 26),
                date(2024, 12, 25),
                date(2024, 12, 26),
            }
        ),
    ),
    (
        2025,
        frozenset(
            {
                date(2025, 1, 1),
                date(2025, 4, 18),
                date(2025, 4, 21),
                date(2025, 5, 5),
                date(2025, 5, 26),
                date(2025, 8, 25),
                date(2025, 12, 25),
                date(2025, 12, 26),
            }
        ),
    ),
    (
        2026,
        frozenset(
            {
                date(2026, 1, 1),
                date(2026, 4, 3),
                date(2026, 4, 6),
                date(2026, 5, 4),
                date(2026, 5, 25),
                date(2026, 8, 31),
                date(2026, 12, 25),
                date(2026, 12, 28),
            }
        ),
    ),
    (
        2027,
        frozenset(
            {
                date(2027, 1, 1),
                date(2027, 3, 26),
                date(2027, 3, 29),
                date(2027, 5, 3),
                date(2027, 5, 31),
                date(2027, 8, 30),
                date(2027, 12, 27),
                date(2027, 12, 28),
            }
        ),
    ),
)


class TestEnglandAndWalesBankHolidays:
    @pytest.mark.parametrize(("year", "holidays"), _GOV_UK_BANK_HOLIDAYS)
    def test_a_year_s_holidays_are_gov_uk_s_list(self, year: int, holidays: frozenset[date]) -> None:
        assert england_and_wales_bank_holidays(year) == holidays

    @pytest.mark.parametrize("year", (2028, 2033))
    def test_new_year_on_a_saturday_is_kept_on_the_monday_after(self, year: int) -> None:
        holidays = england_and_wales_bank_holidays(year)

        assert date(year, 1, 3) in holidays
        assert date(year, 1, 1) not in holidays

    def test_christmas_on_a_sunday_moves_past_boxing_day_to_the_tuesday(self) -> None:
        holidays = england_and_wales_bank_holidays(2033)

        assert date(2033, 12, 26) in holidays
        assert date(2033, 12, 27) in holidays
        assert date(2033, 12, 25) not in holidays


class TestIsWorkingDay:
    def test_a_weekday_that_is_no_holiday_is_a_working_day(self) -> None:
        assert is_working_day(date(2024, 8, 27))

    @pytest.mark.parametrize(
        "day",
        (
            date(2024, 8, 24),
            date(2024, 8, 25),
            date(2024, 8, 26),
            date(2024, 12, 25),
            date(2024, 1, 1),
        ),
    )
    def test_a_weekend_day_or_a_bank_holiday_is_not_a_working_day(self, day: date) -> None:
        assert not is_working_day(day)


class TestIsClockChangeDay:
    @pytest.mark.parametrize(
        "day",
        (date(2024, 3, 31), date(2024, 10, 27), date(2025, 3, 30), date(2025, 10, 26)),
    )
    def test_the_last_sunday_of_march_or_october_is_a_clock_change_day(self, day: date) -> None:
        assert is_clock_change_day(day)

    @pytest.mark.parametrize(
        "day",
        (date(2024, 3, 24), date(2024, 11, 3), date(2024, 4, 1)),
    )
    def test_any_other_day_is_not_a_clock_change_day(self, day: date) -> None:
        assert not is_clock_change_day(day)
