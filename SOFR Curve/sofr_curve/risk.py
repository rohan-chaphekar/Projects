from dataclasses import replace

import numpy as np
import pandas as pd

from .bootstrap import bootstrap

BP = 1e-4


def book_pv(trades, curve):
    return np.array([t.pv(curve) for t in trades])


def shifted(quotes, shocks_bp):
    return [replace(q, rate=q.rate + shocks_bp.get(q.tenor, 0.0) * BP) for q in quotes]


def bucket_pv01(trade_date, quotes, trades, interp="log_linear"):
    """PV change per trade for a +1bp move in each par quote (central difference), rest of the curve rebuilt."""
    out = {}
    for q in quotes:
        up = book_pv(trades, bootstrap(trade_date, shifted(quotes, {q.tenor: 1.0}), interp))
        dn = book_pv(trades, bootstrap(trade_date, shifted(quotes, {q.tenor: -1.0}), interp))
        out[q.tenor] = (up - dn) / 2.0
    return pd.DataFrame(out, index=[t.name for t in trades]).T


def parallel_risk(trade_date, quotes, trades, interp="log_linear"):
    base = book_pv(trades, bootstrap(trade_date, quotes, interp))
    all_up = {q.tenor: 1.0 for q in quotes}
    all_dn = {q.tenor: -1.0 for q in quotes}
    up = book_pv(trades, bootstrap(trade_date, shifted(quotes, all_up), interp))
    dn = book_pv(trades, bootstrap(trade_date, shifted(quotes, all_dn), interp))
    return pd.DataFrame({"pv": base, "pv01": (up - dn) / 2.0, "gamma_1bp": up + dn - 2.0 * base},
                        index=[t.name for t in trades])


def scenario_pnl(trade_date, quotes, trades, shocks_bp, interp="log_linear"):
    base = book_pv(trades, bootstrap(trade_date, quotes, interp))
    moved = book_pv(trades, bootstrap(trade_date, shifted(quotes, shocks_bp), interp))
    return pd.Series(moved - base, index=[t.name for t in trades])
