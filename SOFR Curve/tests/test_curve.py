from datetime import timedelta

import numpy as np
import pytest

from sofr_curve import INTERPOLATIONS, curve_instruments

ql = pytest.importorskip("QuantLib")
from tests.ql_reference import ql_curve, qd  # noqa: E402


@pytest.mark.parametrize("interp", INTERPOLATIONS)
def test_quotes_reprice_at_par(market, curves, interp):
    trade, quotes = market
    for s in curve_instruments(trade, quotes):
        assert abs(s.par_rate(curves[interp]) - s.fixed_rate) < 1e-12, s.name
        assert abs(s.pv(curves[interp])) < 1e-12


@pytest.mark.parametrize("interp", INTERPOLATIONS)
def test_curve_is_arbitrage_free(market, curves, interp):
    trade, _ = market
    days = [trade + timedelta(days=k) for k in range(365 * 50)]
    c = curves[interp]
    assert c.df(trade) == pytest.approx(1.0, abs=1e-15)
    assert np.all(np.diff(c.df(days)) < 0)
    assert np.all(c.forward_rate(days[:-1], days[1:]) > 0)


@pytest.mark.parametrize("interp", INTERPOLATIONS)
def test_matches_quantlib_daily_to_50y(market, curves, interp):
    trade, quotes = market
    ref, _ = ql_curve(trade, quotes, interp)
    assert [qd(d) for d in curves[interp].dates] == list(ref.dates())[1:]
    days = [trade + timedelta(days=k) for k in range(1, 365 * 50 + 10)]
    ours = curves[interp].df(days)
    theirs = np.array([ref.discount(qd(d)) for d in days])
    assert np.max(np.abs(ours - theirs)) < 1e-11


def test_extrapolation_is_flat_forward(market, curves):
    trade, _ = market
    c = curves["log_linear"]
    last = c.dates[-1]
    f1 = c.forward_rate(last + timedelta(days=100), last + timedelta(days=101))
    f2 = c.forward_rate(last + timedelta(days=900), last + timedelta(days=901))
    assert f1 == pytest.approx(f2, abs=1e-12)
