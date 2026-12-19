"""Pluggable market-data layer. Strategy code only sees DataFrames with
columns Open/High/Low/Close/Volume and a tz-naive DatetimeIndex."""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np
import pandas as pd

COLS = ["Open", "High", "Low", "Close", "Volume"]
INDEX_SYMBOL = "^NSEI"


class MarketDataProvider(ABC):
    name = "abstract"

    @abstractmethod
    def get_history(self, symbol: str, sessions: int = 300) -> pd.DataFrame:
        """Adjusted daily OHLCV, oldest first. Raise on failure."""

    def prefetch(self, symbols: list[str]) -> None:  # optional batch hook
        return None

    def get_index(self, sessions: int = 300) -> pd.DataFrame:
        return self.get_history(INDEX_SYMBOL, sessions)


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[COLS].copy()
    idx = pd.to_datetime(df.index)
    df.index = idx.tz_localize(None) if idx.tz is not None else idx
    df.index = df.index.normalize()
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df.dropna(subset=["Open", "High", "Low", "Close"])


class YFinanceProvider(MarketDataProvider):
    name = "yfinance"

    def __init__(self, cache_dir: str | Path = ".cache/prices", ttl_hours: float = 6, retries: int = 3, allow_stale_cache: bool = False):
        self.dir = Path(cache_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.ttl, self.retries, self.allow_stale = ttl_hours * 3600, retries, allow_stale_cache
        self._mem: dict[str, pd.DataFrame] = {}

    @staticmethod
    def ticker(symbol: str) -> str:
        return symbol if symbol.startswith("^") or symbol.endswith(".NS") else f"{symbol}.NS"

    def _path(self, symbol: str) -> Path:
        return self.dir / (symbol.replace("^", "_").replace("&", "_and_") + ".csv")

    def _read_cache(self, symbol: str) -> pd.DataFrame | None:
        p = self._path(symbol)
        if not p.exists():
            return None
        if not self.allow_stale and time.time() - p.stat().st_mtime > self.ttl:
            return None
        return pd.read_csv(p, index_col=0, parse_dates=True)

    def prefetch(self, symbols: list[str]) -> None:
        import yfinance as yf

        todo = [s for s in symbols if self._read_cache(s) is None]
        for i in range(0, len(todo), 25):  # small batches are kinder to the free API
            chunk = todo[i : i + 25]
            for attempt in range(self.retries):
                try:
                    raw = yf.download([self.ticker(s) for s in chunk], period="2y", interval="1d", group_by="ticker",
                                      auto_adjust=True, threads=True, progress=False)
                    for s in chunk:
                        t = self.ticker(s)
                        sub = raw[t] if len(chunk) > 1 else raw
                        sub = normalize(sub).dropna(how="all")
                        if len(sub):
                            sub.to_csv(self._path(s))
                    break
                except Exception:
                    time.sleep(2 ** attempt)

    def get_history(self, symbol: str, sessions: int = 300) -> pd.DataFrame:
        if symbol in self._mem:
            return self._mem[symbol].tail(sessions)
        df = self._read_cache(symbol)
        if df is None:
            import yfinance as yf

            last_err: Exception | None = None
            for attempt in range(self.retries):
                try:
                    raw = yf.Ticker(self.ticker(symbol)).history(period="2y", interval="1d", auto_adjust=True)
                    df = normalize(raw)
                    if len(df):
                        df.to_csv(self._path(symbol))
                        break
                except Exception as e:  # network / rate limit
                    last_err = e
                time.sleep(2 ** attempt)
            if df is None or df.empty:
                raise RuntimeError(f"No data for {symbol}: {last_err}")
        self._mem[symbol] = df
        return df.tail(sessions)


class SeedProvider(MarketDataProvider):
    """In-memory frames — used for fixtures and tests."""
    name = "seed"

    def __init__(self, frames: dict[str, pd.DataFrame]):
        self.frames = frames

    def get_history(self, symbol: str, sessions: int = 300) -> pd.DataFrame:
        return self.frames[symbol].tail(sessions)


class BhavcopyProvider(MarketDataProvider):
    """STUB: implement by downloading NSE EOD bhavcopy CSVs, appending per symbol, and returning
    COLS-indexed frames. Keep strategy code untouched."""
    name = "nse-bhavcopy"

    def get_history(self, symbol: str, sessions: int = 300) -> pd.DataFrame:
        raise NotImplementedError("Implement NSE bhavcopy ingestion here.")


class KiteProvider(MarketDataProvider):
    """STUB: Zerodha Kite Connect historical API (paid). Map symbol -> instrument_token, call
    kite.historical_data(token, from, to, 'day'), then normalize()."""
    name = "kite"

    def get_history(self, symbol: str, sessions: int = 300) -> pd.DataFrame:
        raise NotImplementedError("Implement Kite Connect historical_data here.")


def assess_quality(df: pd.DataFrame, session_date: pd.Timestamp, min_bars: int) -> tuple[str, list[str]]:
    """Return ('Fresh'|'Stale'|'Incomplete', notes)."""
    notes: list[str] = []
    if len(df) < min_bars:
        return "Incomplete", [f"only {len(df)} bars (< {min_bars})"]
    if df[["Open", "High", "Low", "Close"]].isna().any().any():
        return "Incomplete", ["missing OHLC values"]
    jump = df["Close"].pct_change().abs().tail(250).max()
    if jump > 0.30:
        return "Incomplete", [f"{jump:.0%} one-day move: possible unadjusted split/bonus"]
    if (df["Volume"].tail(60) == 0).mean() > 0.2:
        return "Incomplete", ["many zero-volume days"]
    if df.index[-1] < session_date:
        return "Stale", [f"last bar {df.index[-1].date()} < session {session_date.date()}"]
    return "Fresh", notes
