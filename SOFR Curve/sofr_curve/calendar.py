from datetime import date, timedelta
from functools import lru_cache

MON, TUE, WED, THU, FRI, SAT, SUN = range(7)


def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l) // 433
    month = (h + l - 7 * m + 90) // 25
    day = (h + l - 7 * m + 33 * month + 19) % 32
    return date(y, month, day)


def nth_weekday(y, m, weekday, n):
    first = date(y, m, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def last_weekday(y, m, weekday):
    last = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def observed(d, saturday_to_friday=True):
    if d.weekday() == SUN:
        return d + timedelta(days=1)
    if d.weekday() == SAT and saturday_to_friday:
        return d - timedelta(days=1)
    return d


@lru_cache(maxsize=None)
def sofr_holidays(y):
    """US government securities market (SIFMA) closures, the calendar SOFR fixes on."""
    h = {
        observed(date(y, 1, 1), saturday_to_friday=False),
        nth_weekday(y, 1, MON, 3),
        nth_weekday(y, 2, MON, 3),
        easter(y) - timedelta(days=2),
        last_weekday(y, 5, MON),
        observed(date(y, 7, 4)),
        nth_weekday(y, 9, MON, 1),
        nth_weekday(y, 10, MON, 2),
        observed(date(y, 11, 11), saturday_to_friday=False),
        nth_weekday(y, 11, THU, 4),
        observed(date(y, 12, 25)),
    }
    if y >= 2022:
        h.add(observed(date(y, 6, 19)))
    return frozenset(d for d in h if d.weekday() < SAT)


class SofrCalendar:
    def is_business_day(self, d):
        return d.weekday() < SAT and d not in sofr_holidays(d.year)

    def adjust(self, d, convention="MF"):
        if convention == "U" or self.is_business_day(d):
            return d
        step = -1 if convention == "P" else 1
        out = d
        while not self.is_business_day(out):
            out += timedelta(days=step)
        if convention == "MF" and out.month != d.month:
            return self.adjust(d, "P")
        return out

    def advance(self, d, n):
        step = 1 if n >= 0 else -1
        out = d
        for _ in range(abs(n)):
            out += timedelta(days=step)
            while not self.is_business_day(out):
                out += timedelta(days=step)
        return out

    def business_days_between(self, d1, d2):
        n, d = 0, d1
        while d < d2:
            d += timedelta(days=1)
            n += self.is_business_day(d)
        return n
