from datetime import timedelta
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sofr_curve import INTERPOLATIONS, OISSwap, bootstrap, curve_instruments, spot_date
from sofr_curve.data import load_book, load_quotes, load_treasury
from sofr_curve.pca import curve_pca, pc_exposure, pc_shock
from sofr_curve.risk import bucket_pv01, parallel_risk, scenario_pnl

OUT = Path(__file__).resolve().parent / "output"
HEDGE_TENORS = ["2Y", "10Y", "30Y"]
pd.set_option("display.width", 140)


def section(title):
    print(f"\n{title}\n{'-' * len(title)}")


def main():
    OUT.mkdir(exist_ok=True)
    trade, quotes = load_quotes()
    spot = spot_date(trade)
    curves = {k: bootstrap(trade, quotes, k) for k in INTERPOLATIONS}
    curve = curves["log_linear"]

    section(f"SOFR OIS curve  trade {trade}  spot {spot}")
    swaps = curve_instruments(trade, quotes)
    pillars = pd.DataFrame({
        "tenor": [s.name for s in swaps],
        "maturity": [s.maturity for s in swaps],
        "quote_pct": [s.fixed_rate * 100 for s in swaps],
        "df": [curve.df(s.maturity) for s in swaps],
        "zero_cc_pct": [curve.zero_rate(s.maturity) * 100 for s in swaps],
    })
    print(pillars.to_string(index=False, float_format=lambda x: f"{x:.6f}"))
    for name, c in curves.items():
        err = max(abs(s.par_rate(c) - s.fixed_rate) for s in swaps) * 1e4
        print(f"{name:12s} max repricing error {err:.1e}bp")
    pillars.to_csv(OUT / "curve_pillars.csv", index=False)

    section("Interpolation: overnight forward smoothness")
    mat = {s.name: s.maturity for s in swaps}
    days = [trade + timedelta(days=k) for k in range(0, 365 * 50)]
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    yrs = np.array([(d - trade).days for d in days]) / 365.0
    for name, c in curves.items():
        on = c.forward_rate(days[:-1], days[1:]) * 100
        jump = np.abs(np.diff(on)).max() * 100
        print(f"{name:12s} max day-on-day jump in ON forward {jump:6.2f}bp   30Y zero {c.zero_rate(mat['30Y']) * 100:.4f}%")
        ax[0].plot(yrs[1:], c.zero_rate(days[1:]) * 100, lw=1.2, label=name)
        ax[1].plot(yrs[:-1], on, lw=1.0, label=name)
    ax[0].scatter([(s.maturity - trade).days / 365 for s in swaps], [s.fixed_rate * 100 for s in swaps],
                  s=12, c="k", zorder=3, label="par quotes")
    ax[0].set_title("Zero rate (cont. comp, %)")
    ax[1].set_title("Overnight SOFR forward (%)")
    for a in ax:
        a.set_xlabel("years")
        a.grid(alpha=0.3)
        a.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "curves.png", dpi=130)
    plt.close(fig)

    section("Book")
    book = load_book(trade)
    par = parallel_risk(trade, quotes, book)
    par.insert(1, "par_rate_pct", [t.par_rate(curve) * 100 for t in book])
    par.insert(1, "fixed_pct", [t.fixed_rate * 100 for t in book])
    par.insert(0, "notional_mm", [t.notional / 1e6 for t in book])
    par.loc["TOTAL", ["pv", "pv01", "gamma_1bp"]] = par[["pv", "pv01", "gamma_1bp"]].sum()
    print(par.to_string(float_format=lambda x: f"{x:,.2f}"))

    bucket = bucket_pv01(trade, quotes, book)
    bucket["TOTAL"] = bucket.sum(axis=1)
    print("\nKey-rate PV01 by par quote ($ per +1bp)")
    print(bucket.round(0).loc[(bucket.abs() > 0.5).any(axis=1)].to_string())
    print(f"sum of buckets {bucket['TOTAL'].sum():,.2f}  vs parallel {par.loc['TOTAL', 'pv01']:,.2f}")
    bucket.to_csv(OUT / "bucket_pv01.csv")

    fig, ax = plt.subplots(figsize=(10, 3.8))
    ax.bar(bucket.index, bucket["TOTAL"], color=["#2a6f97" if v >= 0 else "#c44536" for v in bucket["TOTAL"]])
    ax.set_title("Book key-rate PV01 ($ per +1bp in each par quote)")
    ax.grid(axis="y", alpha=0.3)
    plt.xticks(rotation=60)
    fig.tight_layout()
    fig.savefig(OUT / "bucket_pv01.png", dpi=130)
    plt.close(fig)

    odd = [t for t in book if t.name == "REC_JUN33"]
    loc = pd.concat({k: bucket_pv01(trade, quotes, odd, k)["REC_JUN33"] for k in ("log_linear", "cubic_zero")}, axis=1)
    print("\nRisk locality, REC_JUN33 (matures between the 6Y and 7Y pillars)")
    print(loc.round(0).loc[(loc.abs() > 0.5).any(axis=1)].T.to_string())

    section("Curve PCA (UST par yields, daily changes)")
    ust = load_treasury()
    explained, loadings, sd, changes = curve_pca(ust)
    print(f"{len(changes)} daily changes {changes.index[0].date()} to {changes.index[-1].date()}")
    print(pd.DataFrame({"explained": explained, "cum": explained.cumsum(), "daily_sd_bp": sd}).head(3).round(3).to_string())
    print(loadings[["PC1", "PC2", "PC3"]].round(3).T.to_string())

    fig, ax = plt.subplots(figsize=(7, 3.8))
    for pc in ["PC1", "PC2", "PC3"]:
        ax.plot(loadings.index, loadings[pc] * sd[pc], marker="o", label=f"{pc} ({explained[pc]:.1%})")
    ax.axhline(0, c="k", lw=0.6)
    ax.set_xlabel("maturity (years)")
    ax.set_ylabel("1 sd daily move (bp)")
    ax.set_title("UST curve principal components")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "pca.png", dpi=130)
    plt.close(fig)

    shocks = {pc: pc_shock(loadings, sd, pc, quotes) for pc in ["PC1", "PC2", "PC3"]}
    rows = []
    for pc, shock in shocks.items():
        lin = pc_exposure(bucket.drop(columns="TOTAL"), shock).sum()
        full = scenario_pnl(trade, quotes, book, shock).sum()
        rows.append({"scenario": f"{pc} +1sd", "linear_pnl": lin, "full_reval_pnl": full, "diff": full - lin})
    print("\nBook P&L under 1 sd PC moves")
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda x: f"{x:,.0f}"))

    section(f"PC1-3 hedge with {', '.join(HEDGE_TENORS)} par swaps")
    qmap = {q.tenor: q.rate for q in quotes}
    unit = [OISSwap.from_tenor(spot, t, qmap[t], 1.0, f"H_{t}") for t in HEDGE_TENORS]
    hb = bucket_pv01(trade, quotes, unit)
    A = np.array([[pc_exposure(hb[[h.name]], shocks[pc]).iloc[0] for h in unit] for pc in shocks])
    b = np.array([pc_exposure(bucket[["TOTAL"]], shocks[pc]).iloc[0] for pc in shocks])
    n = np.linalg.solve(A, -b)
    hedges = [OISSwap.from_tenor(spot, t, qmap[t], x, f"H_{t}") for t, x in zip(HEDGE_TENORS, n)]
    for h in hedges:
        print(f"{h.name:6s} {'receive' if h.notional > 0 else 'pay':7s} {abs(h.notional) / 1e6:8.2f}mm at {h.fixed_rate * 100:.3f}%")
    rows = []
    for pc, shock in shocks.items():
        before = scenario_pnl(trade, quotes, book, shock).sum()
        after = before + scenario_pnl(trade, quotes, hedges, shock).sum()
        rows.append({"scenario": f"{pc} +1sd", "unhedged": before, "hedged": after})
    hedged_pv01 = par.loc["TOTAL", "pv01"] + parallel_risk(trade, quotes, hedges)["pv01"].sum()
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda x: f"{x:,.0f}"))
    print(f"parallel PV01 {par.loc['TOTAL', 'pv01']:,.0f} -> {hedged_pv01:,.0f}")


if __name__ == "__main__":
    main()
