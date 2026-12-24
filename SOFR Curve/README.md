**SOFR Curve**

Aim: Build a USD SOFR OIS discount curve from par swap quotes, price and risk-manage a small swap book on it, and check every number against QuantLib.

Entry point: `run.py` prints the full report and writes charts/tables to `output/`. `pytest` runs the validation suite.

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt      # Windows (source .venv/bin/activate on Linux/macOS)
.venv\Scripts\python run.py
.venv\Scripts\python -m pytest -q
```

## What it does

1. **Curve construction**: bootstraps one discount factor per quote (1W to 50Y, 28 instruments) so every OIS reprices exactly at par. Three interpolation schemes: log-linear discount factors (flat forwards), linear zero rates, and a natural cubic spline on zero rates.
2. **Swap pricing**: fixed vs compounded SOFR, with PV, par rate, annuity and projected cashflows. Daily compounding at curve forwards telescopes to DF(start)/DF(end) per period, so the float leg is exact without looping over fixing days (validated against QuantLib's day-by-day compounding).
3. **Interest rate risk**: parallel PV01, gamma, and key-rate PV01 by bumping each par quote 1bp and rebuilding the curve.
4. **Curve PCA**: level/slope/curvature from three years of daily US Treasury par yield changes, mapped onto the swap tenors to give realistic scenarios.
5. **Hedging**: notionals in 2Y/10Y/30Y par swaps that neutralise the book's PC1-3 exposure, checked by full revaluation.

## Conventions

| | |
|---|---|
| Instruments | USD SOFR OIS, spot T+2, annual fixed vs annual compounded SOFR, ACT/360 both legs |
| Schedule | Backward from maturity, short front stub, Modified Following |
| Calendar | US government securities (SIFMA) closures incl. Good Friday and Juneteenth, the calendar SOFR fixes on |
| Curve time | ACT/365F from trade date, DF(trade date) = 1 |
| Extrapolation | Flat instantaneous forward beyond 50Y |
| Risk sign | PV change for rates +1bp; receiver swaps show negative PV01 |

Simplifications, on purpose: no 2-day payment lag, no end-of-month roll rule, no FOMC meeting-date steps at the front end, and all trades start at spot so no historical fixings are needed. Single curve is correct here: for SOFR OIS the discount curve and the projection curve are the same curve.

## Validation

Every component is checked against an independent QuantLib 1.44 build of the same curve (`tests/ql_reference.py`, which uses `OISRateHelper` and `OvernightIndexedSwap`).

| Check | Result |
|---|---|
| Calendar vs QuantLib `UnitedStates.SOFR`, every day 2024-2080 | identical |
| Pillar dates vs QuantLib helpers | identical |
| Quotes reprice at par | max error 4e-11 bp |
| Discount factors, every calendar day to 50Y (log-linear / linear zero / cubic) | max diff 2e-13 / 1e-12 / 1.5e-13 |
| Book PV vs `OvernightIndexedSwap.NPV()` ($150mm max notional) | within $0.00004 |
| Par rates vs `fairRate()` | within 1e-9 bp |
| Float leg vs QuantLib daily compounding, annuity vs `fixedLegBPS()` | match |
| Par pillar swap risk sits only in its own bucket, PV01 = annuity x 1bp | rel. 1e-6 |
| Sum of key-rate PV01 vs parallel PV01 | $1,305.60 vs $1,305.66 |
| Linear (bucket x shock) vs full-revaluation P&L for PC moves | within 1.3%, gap = gamma |
| Curve sanity: DFs decreasing, overnight forwards positive daily to 50Y | pass |

23 tests, about 6 seconds.

## Results (trade date 2026-12-10)

**Curve**

![curves](output/curves.png)

Interpolation choice shows up in the forward curve, not the zero curve. The 30Y zero rate is the same to within 0.2bp across all three schemes, but the overnight forward is a step function under log-linear (largest jump 59bp at a pillar), saw-toothed under linear zero, and smooth under the spline (largest day-on-day move 0.17bp).

The trade-off shows up in the risk:

| REC_JUN33 key-rate PV01 ($) | 4Y | 5Y | 6Y | 7Y | 8Y | 9Y |
|---|---|---|---|---|---|---|
| log-linear | 30 | 38 | -12,796 | -15,395 | 0 | 0 |
| cubic zero | -874 | 3,507 | -16,655 | -17,185 | 3,724 | -997 |

A swap maturing between the 6Y and 7Y pillars has its risk in exactly those buckets under log-linear. The spline leaks risk into 5Y and 8Y with the opposite sign, so hedges built from it would trade instruments the position doesn't really depend on. That's why the risk runs use log-linear by default.

**Book** ($ per +1bp, total PV -$3.22mm)

| Trade | Notional | Fixed | Par | PV01 |
|---|---|---|---|---|
| Receive 2Y | 150mm | 4.10% | 4.16% | -28,607 |
| Receive 5Y | 100mm | 3.85% | 4.25% | -44,311 |
| Receive Jun-2033 | 50mm | 4.10% | 4.29% | -28,031 |
| Pay 10Y | 75mm | 4.50% | 4.37% | 61,028 |
| Pay 30Y | 25mm | 4.40% | 4.42% | 41,227 |
| **Total** | | | | **1,306** |

![bucket pv01](output/bucket_pv01.png)

The book is almost flat to a parallel move ($1.3k per bp) but carries about $28k to $61k per bp in each of the 2Y, 5Y, 10Y and 30Y buckets. A parallel PV01 alone hides that.

**PCA and hedge**

![pca](output/pca.png)

Over 734 daily changes (Jan 2024 to Dec 2026), level explains 87.6%, slope 9.4% and curvature 1.3% (98.3% together). A 1 sd daily steepener is worth +$226k to the book, against -$72k for a 1 sd level move, so slope is the real exposure.

| 1 sd move | Unhedged | Hedged (pay 210.8mm 2Y, pay 53.8mm 10Y, receive 51.7mm 30Y) |
|---|---|---|
| Level (PC1) | -71,805 | 206 |
| Slope (PC2) | 225,976 | 204 |
| Curvature (PC3) | -43,160 | 10 |

The few hundred dollars left over is convexity, since the hedge is solved on linear exposures and checked by full revaluation.

## Data

- `data/sofr_ois_quotes.csv`: **illustrative** SOFR OIS par rates for 2026-12-10, anchored to the published SOFR fixing (3.91% on 2026-12-09, NY Fed). These are not a dealer or CME close. Replace the file with real quotes and everything reruns.
- `data/ust_*.csv`: daily US Treasury par yield curve rates from treasury.gov. Treasury moves stand in for swap curve moves in the PCA; swap spreads add some basis that this ignores.
- `data/book.csv`: sample swap book. A maturity column accepts a tenor (`5Y`) or a date (`2033-06-15`).

## Layout

```
sofr_curve/
  calendar.py    SIFMA/SOFR business-day calendar, date adjustment
  schedule.py    tenors, backward annual schedules, ACT/360
  curve.py       DiscountCurve: DF, zero, forward; three interpolations
  swap.py        OISSwap: PV, par rate, annuity, cashflows
  bootstrap.py   par-quote bootstrap (sequential + Gauss-Seidel passes for the spline)
  risk.py        parallel / key-rate PV01, gamma, scenario P&L
  pca.py         curve PCA, PC shocks on quote tenors, linear exposures
  data.py        loaders
tests/           QuantLib cross-checks and risk identities
run.py           full report -> output/
```

needs Python 3.10+ with numpy, scipy, pandas, matplotlib; QuantLib and pytest for the tests
