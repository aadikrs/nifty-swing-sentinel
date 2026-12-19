import numpy as np
import pandas as pd

from sentinel.indicators import atr, candle_pattern, ema, is_bullish, is_hammer, slope_up, true_range
from conftest import make_frame


def test_ema_matches_manual_recursion():
    x = [10, 11, 12, 11, 13, 14, 13, 15, 16, 15]
    span = 3
    a = 2 / (span + 1)
    manual = [x[0]]
    for v in x[1:]:
        manual.append(a * v + (1 - a) * manual[-1])
    got = ema(pd.Series(x, dtype=float), span)
    assert np.allclose(got.iloc[span - 1 :], manual[span - 1 :])


def test_ema_of_constant_is_constant():
    assert np.allclose(ema(pd.Series([5.0] * 60), 20).dropna(), 5.0)


def test_ema_warmup_is_nan():
    assert ema(pd.Series(range(30), dtype=float), 20).iloc[:19].isna().all()


def test_slope_up():
    s = pd.Series(range(20), dtype=float)
    assert slope_up(s, 19, 5)
    assert not slope_up(s[::-1].reset_index(drop=True), 19, 5)
    assert not slope_up(s, 3, 5)


def test_true_range_and_atr():
    df = make_frame([10, 12, 11, 13, 12, 14, 13, 15, 14, 16, 15, 17, 16, 18, 17, 19])
    tr = true_range(df)
    assert (tr.iloc[1:].values >= (df["High"] - df["Low"]).iloc[1:].values - 1e-9).all()
    assert atr(df, 5).iloc[-1] > 0


def test_candles():
    hammer = pd.Series({"Open": 100.0, "High": 101.0, "Low": 94.0, "Close": 100.8})
    assert is_bullish(hammer) and is_hammer(hammer)
    prev = pd.Series({"Open": 102.0, "High": 102.5, "Low": 99.0, "Close": 100.0})
    engulf = pd.Series({"Open": 99.5, "High": 103.5, "Low": 99.0, "Close": 103.0})
    assert candle_pattern(prev, engulf) == "bullish engulfing"
