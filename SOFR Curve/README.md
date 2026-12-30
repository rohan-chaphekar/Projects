**SOFR Curve**

Aim: Build a USD SOFR OIS discount curve from 28 par swap quotes (1W to 50Y), price and risk-manage a small 5-trade swap book on it, and check every number against QuantLib

Entry Point: run.py - prints the full report and writes charts and tables to output/; pytest runs the 23 validation tests
Quick summary on files:
sofr_curve/bootstrap.py: Bootstraps discount factors so every quote reprices at par (log-linear, linear zero, cubic spline)
sofr_curve/swap.py: Swap PV, par rate, annuity and cashflows, fixed vs compounded SOFR
sofr_curve/risk.py: Parallel PV01, gamma and key-rate PV01 by bumping each quote 1bp and rebuilding the curve
sofr_curve/pca.py: Level / slope / curvature from 3 years of daily US Treasury yield changes, plus a 2Y/10Y/30Y hedge
sofr_curve/calendar.py, schedule.py, curve.py: SOFR business-day calendar, swap schedules, curve interpolation
data/: Illustrative SOFR OIS quotes for 2026-12-10, treasury.gov par yields, sample swap book (book.csv)

needs Python 3.10+: pip install -r requirements.txt, then python run.py and python -m pytest -q (QuantLib needed for the tests)
Result: output/curves.png, bucket_pv01.png, pca.png; the curve matches QuantLib to 1e-12 and book PV to within $0.0001. The book is nearly flat to a parallel move ($1.3k per bp) but carries $28k-$61k per bp in the 2Y, 5Y, 10Y and 30Y buckets. Slope is the real exposure (+$226k for a 1 sd steepener), and the PCA hedge cuts every 1 sd move to about $200
