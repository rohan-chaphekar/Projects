from datetime import date, timedelta

import pytest

from sofr_curve.calendar import SofrCalendar, sofr_holidays

ql = pytest.importorskip("QuantLib")


def test_2026_closures():
    expected = {date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3),
                date(2026, 5, 25), date(2026, 6, 19), date(2026, 7, 3), date(2026, 9, 7),
                date(2026, 10, 12), date(2026, 11, 11), date(2026, 11, 26), date(2026, 12, 25)}
    assert sofr_holidays(2026) == expected


def test_matches_quantlib_sofr_calendar():
    cal, ref = SofrCalendar(), ql.UnitedStates(ql.UnitedStates.SOFR)
    d = date(2024, 1, 1)
    while d < date(2080, 1, 1):
        assert cal.is_business_day(d) == ref.isBusinessDay(ql.Date(d.day, d.month, d.year)), d
        d += timedelta(days=1)


def test_modified_following_stays_in_month():
    cal = SofrCalendar()
    assert cal.adjust(date(2027, 1, 31), "MF") == date(2027, 1, 29)
    assert cal.adjust(date(2026, 11, 26), "MF") == date(2026, 11, 27)
    assert cal.advance(date(2026, 12, 10), 2) == date(2026, 12, 14)
