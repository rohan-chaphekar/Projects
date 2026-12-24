import calendar as _cal
import re
from datetime import date, timedelta


def parse_tenor(tenor):
    m = re.fullmatch(r"(\d+)([DWMY])", tenor.strip().upper())
    if not m:
        raise ValueError(f"bad tenor {tenor!r}")
    return int(m.group(1)), m.group(2)


def add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year
    m += 1
    return date(y, m, min(d.day, _cal.monthrange(y, m)[1]))


def add_tenor(d, tenor):
    n, unit = parse_tenor(tenor)
    if unit == "D":
        return d + timedelta(days=n)
    if unit == "W":
        return d + timedelta(days=7 * n)
    return add_months(d, n if unit == "M" else 12 * n)


def tenor_years(tenor):
    n, unit = parse_tenor(tenor)
    return n * {"D": 1 / 365, "W": 7 / 365, "M": 1 / 12, "Y": 1.0}[unit]


def annual_periods(start, end_unadjusted, cal):
    """Backward-generated annual accrual periods with a short front stub."""
    dates = {start, cal.adjust(end_unadjusted, "MF")}
    k = 1
    while True:
        d = add_months(end_unadjusted, -12 * k)
        if d <= start:
            break
        dates.add(cal.adjust(d, "MF"))
        k += 1
    dates = sorted(dates)
    return list(zip(dates[:-1], dates[1:]))


def act360(d1, d2):
    return (d2 - d1).days / 360.0
