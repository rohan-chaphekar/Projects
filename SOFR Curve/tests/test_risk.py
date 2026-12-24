import numpy as np
import pytest

from sofr_curve import OISSwap, curve_instruments, spot_date
from sofr_curve.data import load_treasury
from sofr_curve.pca import curve_pca, pc_exposure, pc_shock
from sofr_curve.risk import BP, bucket_pv01, parallel_risk, scenario_pnl


@pytest.fixture(scope="module")
def buckets(market, book):
    trade, quotes = market
    return bucket_pv01(trade, quotes, book)


def test_par_swap_risk_sits_in_its_own_bucket(market, curves):
    trade, quotes = market
    qmap = {q.tenor: q.rate for q in quotes}
    swaps = [OISSwap.from_tenor(spot_date(trade), t, qmap[t], 1e8, t) for t in ("2Y", "10Y", "30Y")]
    b = bucket_pv01(trade, quotes, swaps)
    for s in swaps:
        own = b.loc[s.name, s.name]
        assert own == pytest.approx(-1e8 * s.annuity(curves["log_linear"]) * BP, rel=1e-6)
        assert b[s.name].drop(s.name).abs().max() < 1e-6


def test_buckets_add_up_to_parallel(market, book, buckets):
    trade, quotes = market
    par = parallel_risk(trade, quotes, book)
    np.testing.assert_allclose(buckets.sum().values, par["pv01"].values, rtol=1e-4)


def test_pv01_matches_annuity_for_par_swaps(market, curves):
    trade, quotes = market
    for s in curve_instruments(trade, quotes)[::5]:
        s.notional = 1e8
        par = parallel_risk(trade, quotes, [s])
        assert par["pv01"].iloc[0] == pytest.approx(-1e8 * s.annuity(curves["log_linear"]) * BP, rel=5e-3)


def test_linear_pnl_close_to_full_revaluation(market, book, buckets):
    trade, quotes = market
    _, loadings, sd, _ = curve_pca(load_treasury())
    for pc in ("PC1", "PC2", "PC3"):
        shock = pc_shock(loadings, sd, pc, quotes)
        lin = pc_exposure(buckets, shock).sum()
        full = scenario_pnl(trade, quotes, book, shock).sum()
        assert full == pytest.approx(lin, rel=0.02, abs=500)


def test_pca_is_orthonormal_and_ordered():
    explained, loadings, sd, _ = curve_pca(load_treasury())
    v = loadings.values
    np.testing.assert_allclose(v.T @ v, np.eye(v.shape[1]), atol=1e-12)
    assert explained.is_monotonic_decreasing and explained.sum() == pytest.approx(1.0)
    assert (loadings["PC1"] > 0).all()
