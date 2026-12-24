from datetime import date
from pathlib import Path

import pandas as pd

from .bootstrap import OISQuote

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_quotes(path=DATA_DIR / "sofr_ois_quotes.csv"):
    df = pd.read_csv(path)
    dates = df["trade_date"].unique()
    if len(dates) != 1:
        raise ValueError("quote file should hold a single trade date")
    trade = date.fromisoformat(dates[0])
    return trade, [OISQuote(t, r / 100.0) for t, r in zip(df["tenor"], df["rate_pct"])]


def load_treasury(paths=None):
    paths = paths or sorted(DATA_DIR.glob("ust_*.csv"))
    cols = {"1 Yr": 1, "2 Yr": 2, "3 Yr": 3, "5 Yr": 5, "7 Yr": 7, "10 Yr": 10, "20 Yr": 20, "30 Yr": 30}
    frames = [pd.read_csv(p, usecols=["Date", *cols]) for p in paths]
    df = pd.concat(frames)
    df["Date"] = pd.to_datetime(df["Date"], format="%m/%d/%Y")
    return df.set_index("Date").sort_index().rename(columns=cols).dropna()


def load_book(trade_date, path=DATA_DIR / "book.csv"):
    from .bootstrap import spot_date
    from .schedule import parse_tenor
    from .swap import OISSwap

    spot = spot_date(trade_date)
    trades = []
    for r in pd.read_csv(path).itertuples():
        sign = 1.0 if r.side == "receive" else -1.0
        notional = sign * r.notional_mm * 1e6
        try:
            parse_tenor(r.maturity)
            t = OISSwap.from_tenor(spot, r.maturity, r.fixed_rate_pct / 100, notional, r.name)
        except ValueError:
            t = OISSwap(spot, date.fromisoformat(r.maturity), r.fixed_rate_pct / 100, notional, r.name)
        trades.append(t)
    return trades
