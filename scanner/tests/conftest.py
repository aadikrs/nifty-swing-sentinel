import numpy as np
import pandas as pd
import pytest

from sentinel.config import Config


def make_frame(closes, opens=None, vols=None, end="2026-12-18", wick=0.3):
    closes = np.asarray(closes, dtype=float)
    n = len(closes)
    opens = np.r_[closes[0], closes[:-1]] if opens is None else np.asarray(opens, dtype=float)
    highs = np.maximum(opens, closes) + wick
    lows = np.minimum(opens, closes) - wick
    vols = np.full(n, 1_000_000.0) if vols is None else np.asarray(vols, dtype=float)
    idx = pd.bdate_range(end=end, periods=n)
    return pd.DataFrame({"Open": opens, "High": highs, "Low": lows, "Close": closes, "Volume": vols}, index=idx)


@pytest.fixture
def cfg():
    # tests for the green-only candle path pin the mode; the library default is "break_trigger_high"
    return Config(trigger_mode="green_only")


@pytest.fixture
def uptrend_index():
    return make_frame(np.linspace(100, 160, 150))


def pullback_closes():
    """Steady uptrend, then a 3-bar dip toward the 20 EMA, then a green trigger bar."""
    up = list(np.linspace(100, 180, 130))
    return up + [177.0, 174.0, 172.0, 176.0]


def pullback_frame():
    c = pullback_closes()
    o = list(np.r_[c[0], c[:-1]])
    o[-1] = 171.0  # trigger opens low, closes green
    f = make_frame(c, opens=o)
    return f
