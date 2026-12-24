import pytest

from sofr_curve import OISSwap, spot_date

ql = pytest.importorskip("QuantLib")
from tests.ql_reference import ql_curve, ql_swap, qd  # noqa: E402


def test_schedules_match_quantlib(market, book):
    trade, quotes = market
    for t in book:
        ref = ql_swap(ql_curve(trade, quotes)[0], ql.Sofr(), t.start, t.end_unadjusted, t.fixed_rate, t.notional)
        assert [qd(d) for d in sorted({p for pair in t.periods for p in pair})] == list(ref.fixedSchedule().dates())


@pytest.mark.parametrize("interp", ["log_linear", "cubic_zero"])
def test_book_matches_quantlib(market, curves, book, interp):
    trade, quotes = market
    ref_curve, index = ql_curve(trade, quotes, interp)
    for t in book:
        ref = ql_swap(ref_curve, index, t.start, t.end_unadjusted, t.fixed_rate, t.notional)
        assert t.pv(curves[interp]) == pytest.approx(ref.NPV(), abs=1e-4), t.name
        assert t.par_rate(curves[interp]) == pytest.approx(ref.fairRate(), abs=1e-12), t.name


def test_float_leg_equals_daily_compounding(market, curves):
    """QuantLib compounds every SOFR fixing day by day; our telescoped DF ratio must agree."""
    trade, quotes = market
    ref_curve, index = ql_curve(trade, quotes)
    spot = spot_date(trade)
    t = OISSwap.from_tenor(spot, "7Y", 0.0, 1e8)
    ref = ql_swap(ref_curve, index, t.start, t.end_unadjusted, 0.0, 1e8)
    assert t.float_leg(curves["log_linear"]) * 1e8 == pytest.approx(abs(ref.overnightLegNPV()), abs=1e-4)


def test_annuity_is_fixed_leg_bps(market, curves):
    trade, quotes = market
    ref_curve, index = ql_curve(trade, quotes)
    t = OISSwap.from_tenor(spot_date(trade), "10Y", 0.04, 1e8)
    ref = ql_swap(ref_curve, index, t.start, t.end_unadjusted, 0.04, 1e8)
    assert t.annuity(curves["log_linear"]) * 1e8 * 1e-4 == pytest.approx(abs(ref.fixedLegBPS()), abs=1e-6)
