from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from .calendar import SofrCalendar
from .curve import DiscountCurve, year_frac
from .swap import OISSwap

SPOT_LAG = 2


@dataclass(frozen=True)
class OISQuote:
    tenor: str
    rate: float


def spot_date(trade_date, cal=None):
    return (cal or SofrCalendar()).advance(trade_date, SPOT_LAG)


def curve_instruments(trade_date, quotes, cal=None):
    cal = cal or SofrCalendar()
    spot = spot_date(trade_date, cal)
    swaps = [OISSwap.from_tenor(spot, q.tenor, q.rate, 1.0, q.tenor, cal) for q in quotes]
    swaps.sort(key=lambda s: s.maturity)
    mats = [s.maturity for s in swaps]
    if len(set(mats)) != len(mats):
        raise ValueError("two quotes map to the same maturity date")
    return swaps


def bootstrap(trade_date, quotes, interp="log_linear", cal=None, tol=1e-13, max_passes=100):
    """Solve one discount factor per OIS quote so every quote reprices at par.

    Pillars are the swap maturities. Local interpolations are exact after one
    sequential pass; the spline needs a few Gauss-Seidel passes because moving a
    later node changes earlier segments.
    """
    swaps = curve_instruments(trade_date, quotes, cal)
    pillars = [s.maturity for s in swaps]
    log_dfs = np.array([-s.fixed_rate * year_frac(trade_date, s.maturity) for s in swaps])

    def solve_node(i, n_nodes):
        def resid(x):
            trial = log_dfs[:n_nodes].copy()
            trial[i] = x
            c = DiscountCurve(trade_date, pillars[:n_nodes], np.exp(trial), interp)
            return swaps[i].pv(c)

        g = log_dfs[i]
        return brentq(resid, g - 0.5, g + 0.5, xtol=1e-16, maxiter=200)

    for i in range(len(swaps)):
        log_dfs[i] = solve_node(i, i + 1)

    for _ in range(max_passes):
        prev = log_dfs.copy()
        for i in range(len(swaps)):
            log_dfs[i] = solve_node(i, len(swaps))
        if np.max(np.abs(log_dfs - prev)) < tol:
            break
    else:
        raise RuntimeError("bootstrap did not converge")

    return DiscountCurve(trade_date, pillars, np.exp(log_dfs), interp)
