"""Independent QuantLib build of the same curve, used only for validation."""
import QuantLib as ql

QL_CURVES = {
    "log_linear": ql.PiecewiseLogLinearDiscount,
    "linear_zero": ql.PiecewiseLinearZero,
    "cubic_zero": ql.PiecewiseNaturalCubicZero,
}


def qd(d):
    return ql.Date(d.day, d.month, d.year)


def ql_curve(trade_date, quotes, interp="log_linear"):
    ql.Settings.instance().evaluationDate = qd(trade_date)
    index = ql.Sofr()
    helpers = [
        ql.OISRateHelper(2, ql.Period(q.tenor), ql.QuoteHandle(ql.SimpleQuote(q.rate)), index,
                         paymentLag=0, paymentFrequency=ql.Annual, endOfMonth=False)
        for q in quotes
    ]
    if interp == "cubic_zero":
        boot = ql.IterativeBootstrap(1e-14, -0.2, 0.5, 5)
        curve = QL_CURVES[interp](qd(trade_date), helpers, ql.Actual365Fixed(), boot)
    else:
        curve = QL_CURVES[interp](qd(trade_date), helpers, ql.Actual365Fixed())
    curve.enableExtrapolation()
    return curve, index


def ql_swap(curve, index, start, maturity, fixed_rate, notional):
    handle = ql.YieldTermStructureHandle(curve)
    idx = index.clone(handle)
    swap_type = ql.OvernightIndexedSwap.Receiver if notional > 0 else ql.OvernightIndexedSwap.Payer
    schedule = ql.Schedule(qd(start), qd(maturity), ql.Period(ql.Annual), ql.UnitedStates(ql.UnitedStates.SOFR),
                           ql.ModifiedFollowing, ql.ModifiedFollowing, ql.DateGeneration.Backward, False)
    swap = ql.OvernightIndexedSwap(swap_type, abs(notional), schedule, fixed_rate, ql.Actual360(), idx)
    swap.setPricingEngine(ql.DiscountingSwapEngine(handle))
    return swap
