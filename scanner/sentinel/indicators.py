"""Pure indicator + candle math. No I/O."""
from __future__ import annotations

import pandas as pd


def ema(series: pd.Series, span: int) -> pd.Series:
    """Standard EMA: alpha = 2/(span+1), e0 = x0, e_t = a*x_t + (1-a)*e_{t-1}."""
    return series.ewm(span=span, adjust=False, min_periods=span).mean()


def true_range(df: pd.DataFrame) -> pd.Series:
    prev_close = df["Close"].shift(1)
    parts = pd.concat(
        [df["High"] - df["Low"], (df["High"] - prev_close).abs(), (df["Low"] - prev_close).abs()],
        axis=1,
    )
    return parts.max(axis=1)


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    """Wilder ATR."""
    return true_range(df).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def slope_up(series: pd.Series, pos: int, sessions: int) -> bool:
    """True if series[pos] > series[pos - sessions]."""
    if pos - sessions < 0:
        return False
    a, b = series.iloc[pos], series.iloc[pos - sessions]
    return bool(pd.notna(a) and pd.notna(b) and a > b)


# ---- candle helpers (row = Series with Open/High/Low/Close) ----
def is_bullish(row) -> bool:
    return bool(row["Close"] > row["Open"])


def _parts(row):
    body = abs(row["Close"] - row["Open"])
    rng = row["High"] - row["Low"]
    lower = min(row["Open"], row["Close"]) - row["Low"]
    upper = row["High"] - max(row["Open"], row["Close"])
    return body, rng, lower, upper


def is_hammer(row) -> bool:
    body, rng, lower, upper = _parts(row)
    return bool(rng > 0 and lower >= 2 * max(body, 1e-9) and upper <= 0.35 * rng and row["Close"] >= row["Open"])


def is_lower_wick_rejection(row) -> bool:
    _, rng, lower, _ = _parts(row)
    mid = row["Low"] + rng / 2
    return bool(rng > 0 and lower >= 0.5 * rng and row["Close"] > mid)


def is_bullish_engulfing(prev, row) -> bool:
    return bool(
        prev["Close"] < prev["Open"]
        and row["Close"] > row["Open"]
        and row["Open"] <= prev["Close"]
        and row["Close"] >= prev["Open"]
    )


def candle_pattern(prev, row) -> str | None:
    if is_bullish_engulfing(prev, row):
        return "bullish engulfing"
    if is_hammer(row):
        return "hammer"
    if is_lower_wick_rejection(row):
        return "lower-wick rejection"
    return None


def relative_strength(stock_close: pd.Series, index_close: pd.Series, lookback: int = 20) -> float | None:
    """(1 + stock return) / (1 + index return) over `lookback` sessions ending at the stock's last date.
    >1 means the stock outperformed Nifty. Ratio form stays meaningful when returns are negative."""
    if len(stock_close) <= lookback:
        return None
    idx = index_close.loc[: stock_close.index[-1]]
    if len(idx) <= lookback:
        return None
    ri = idx.iloc[-1] / idx.iloc[-1 - lookback]
    rs = stock_close.iloc[-1] / stock_close.iloc[-1 - lookback]
    return float(rs / ri) if ri > 0 else None
