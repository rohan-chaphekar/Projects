from datetime import date

import numpy as np
from scipy.interpolate import CubicSpline

INTERPOLATIONS = ("log_linear", "linear_zero", "cubic_zero")


def year_frac(ref, d):
    if isinstance(d, date):
        return (d - ref).days / 365.0
    return np.array([(x - ref).days for x in d]) / 365.0


class DiscountCurve:
    """Discount curve on pillar dates. Times are ACT/365F from the reference date.

    log_linear  : linear in log DF, i.e. piecewise flat forwards
    linear_zero : linear in continuously compounded zero rates
    cubic_zero  : natural cubic spline in zero rates
    Beyond the last pillar the instantaneous forward is held flat.
    """

    def __init__(self, ref_date, dates, dfs, interp="log_linear"):
        if interp not in INTERPOLATIONS:
            raise ValueError(f"interp must be one of {INTERPOLATIONS}")
        self.ref_date = ref_date
        self.dates = list(dates)
        self.dfs = np.asarray(dfs, dtype=float)
        self.interp = interp
        self.t = year_frac(ref_date, self.dates)
        if np.any(np.diff(self.t) <= 0) or self.t[0] <= 0:
            raise ValueError("pillar dates must be increasing and after the reference date")

        x = np.concatenate(([0.0], self.t))
        if interp == "log_linear":
            self._x, self._y = x, np.concatenate(([0.0], np.log(self.dfs)))
        else:
            z = -np.log(self.dfs) / self.t
            self._x, self._y = x, np.concatenate(([z[0]], z))
            if interp == "cubic_zero" and len(x) > 2:
                self._spline = CubicSpline(x, self._y, bc_type="natural")
            else:
                self._spline = None

        t_max = self._x[-1]
        self._log_df_max = np.log(self.dfs[-1])
        self._fwd_max = -self._dlogdf(np.array([t_max]))[0]

    def _zero(self, t):
        if self._spline is not None:
            return self._spline(t)
        return np.interp(t, self._x, self._y)

    def _dlogdf(self, t):
        if self.interp == "log_linear":
            i = np.clip(np.searchsorted(self._x, t, side="left"), 1, len(self._x) - 1)
            return (self._y[i] - self._y[i - 1]) / (self._x[i] - self._x[i - 1])
        if self._spline is not None:
            dz = self._spline(t, 1)
        else:
            i = np.clip(np.searchsorted(self._x, t, side="left"), 1, len(self._x) - 1)
            dz = (self._y[i] - self._y[i - 1]) / (self._x[i] - self._x[i - 1])
        return -(self._zero(t) + t * dz)

    def _log_df(self, t):
        t = np.asarray(t, dtype=float)
        inside = t <= self._x[-1]
        out = np.empty_like(t)
        ti = t[inside]
        if self.interp == "log_linear":
            out[inside] = np.interp(ti, self._x, self._y)
        else:
            out[inside] = -self._zero(ti) * ti
        out[~inside] = self._log_df_max - self._fwd_max * (t[~inside] - self._x[-1])
        return out

    def df(self, d):
        t = year_frac(self.ref_date, d)
        res = np.exp(self._log_df(np.atleast_1d(t)))
        return float(res[0]) if isinstance(d, date) else res

    def zero_rate(self, d):
        t = np.atleast_1d(year_frac(self.ref_date, d))
        z = -self._log_df(t) / t
        return float(z[0]) if isinstance(d, date) else z

    def forward_rate(self, d1, d2):
        """Simple ACT/360 forward between two dates (equals the compounded SOFR rate for the period)."""
        tau = (np.array([(b - a).days for a, b in zip(np.atleast_1d(d1), np.atleast_1d(d2))]) / 360.0)
        f = (self.df(list(np.atleast_1d(d1))) / self.df(list(np.atleast_1d(d2))) - 1.0) / tau
        return float(f[0]) if isinstance(d1, date) else f
