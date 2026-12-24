from dataclasses import dataclass, field
from datetime import date

import numpy as np

from .calendar import SofrCalendar
from .schedule import act360, add_tenor, annual_periods


@dataclass
class OISSwap:
    """Fixed vs compounded SOFR, annual on both legs, ACT/360, paid on the accrual end date.

    notional > 0 receives fixed, notional < 0 pays fixed.
    """

    start: date
    end_unadjusted: date
    fixed_rate: float
    notional: float = 1.0
    name: str = ""
    cal: SofrCalendar = field(default_factory=SofrCalendar, repr=False)

    def __post_init__(self):
        self.periods = annual_periods(self.start, self.end_unadjusted, self.cal)
        self.maturity = self.periods[-1][1]
        self._s = [p[0] for p in self.periods]
        self._e = [p[1] for p in self.periods]
        self._tau = np.array([act360(s, e) for s, e in self.periods])

    @classmethod
    def from_tenor(cls, start, tenor, fixed_rate, notional=1.0, name="", cal=None):
        cal = cal or SofrCalendar()
        return cls(start, add_tenor(start, tenor), fixed_rate, notional, name or tenor, cal)

    def annuity(self, curve):
        return float(np.dot(self._tau, curve.df(self._e)))

    def float_leg(self, curve):
        # daily compounding at curve forwards telescopes to DF(s)/DF(e) - 1 per period
        return float(np.sum(curve.df(self._s) - curve.df(self._e)))

    def par_rate(self, curve):
        return self.float_leg(curve) / self.annuity(curve)

    def pv(self, curve):
        return self.notional * (self.fixed_rate * self.annuity(curve) - self.float_leg(curve))

    def cashflows(self, curve):
        fwd = curve.forward_rate(self._s, self._e)
        dfs = curve.df(self._e)
        rows = []
        for (s, e), tau, f, d in zip(self.periods, self._tau, fwd, dfs):
            fixed = self.notional * self.fixed_rate * tau
            flt = -self.notional * f * tau
            rows.append({"start": s, "end": e, "accrual": tau, "fwd_sofr": f, "df": d,
                         "fixed_cf": fixed, "float_cf": flt, "pv": (fixed + flt) * d})
        return rows
