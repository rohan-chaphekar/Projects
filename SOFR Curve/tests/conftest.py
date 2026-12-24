import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sofr_curve import INTERPOLATIONS, bootstrap  # noqa: E402
from sofr_curve.data import load_book, load_quotes  # noqa: E402


@pytest.fixture(scope="session")
def market():
    return load_quotes()


@pytest.fixture(scope="session")
def curves(market):
    trade, quotes = market
    return {k: bootstrap(trade, quotes, k) for k in INTERPOLATIONS}


@pytest.fixture(scope="session")
def book(market):
    return load_book(market[0])
