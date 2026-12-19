"""Deterministic strategy checks. Every rule is an explicit, explainable Check."""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from .config import Config
from .indicators import candle_pattern, ema, is_bullish, slope_up, true_range


@dataclass
class Check:
    key: str
    label: str
    passed: bool
    detail: str = ""
    required: bool = True

    def to_dict(self) -> dict:
        return {"key": self.key, "label": self.label, "passed": bool(self.passed), "detail": self.detail, "required": self.required}


@dataclass
class SetupResult:
    setup: str  # "A" | "B"
    checks: list[Check]
    entry: float | None = None
    stop: float | None = None
    extra: dict = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks if c.required)

    @property
    def score(self) -> tuple[int, int]:
        req = [c for c in self.checks if c.required]
        return sum(c.passed for c in req), len(req)

    def to_dict(self) -> dict:
        p, t = self.score
        return {
            "setup": self.setup,
            "passed": self.passed,
            "score": f"{p}/{t}",
            "checks": [c.to_dict() for c in self.checks],
            "entry": None if self.entry is None else round(float(self.entry), 2),
            "stop": None if self.stop is None else round(float(self.stop), 2),
            "extra": self.extra,
        }


def _f(x) -> str:
    return f"{float(x):.2f}"


# ---------------------------------------------------------------- regime
def check_regime(index_df: pd.DataFrame, cfg: Config) -> dict:
    c = index_df["Close"]
    e20, e50 = ema(c, cfg.ema_fast), ema(c, cfg.ema_slow)
    close, a, b = float(c.iloc[-1]), float(e20.iloc[-1]), float(e50.iloc[-1])
    ok = bool(close > b and a > b)
    return {
        "enabled": cfg.regime_gate,
        "passed": ok,
        "close": round(close, 2),
        "ema20": round(a, 2),
        "ema50": round(b, 2),
        "detail": f"Nifty close {_f(close)} {'>' if close > b else '<='} 50 EMA {_f(b)}; 20 EMA {_f(a)} {'>' if a > b else '<='} 50 EMA",
    }


# ---------------------------------------------------------------- Setup A
def evaluate_pullback(df: pd.DataFrame, cfg: Config) -> SetupResult:
    n = len(df)
    follow = cfg.trigger_mode in ("break_trigger_high", "follow_through")
    pos = n - 2 if follow else n - 1
    need = cfg.ema_slow + cfg.slope_sessions + cfg.pullback_sessions + cfg.swing_lookback
    if n < need + 1:
        return SetupResult("A", [Check("data", "Enough history", False, f"{n} bars, need {need + 1}")])

    e20, e50 = ema(df["Close"], cfg.ema_fast), ema(df["Close"], cfg.ema_slow)
    checks: list[Check] = []

    trend = bool(e20.iloc[pos] > e50.iloc[pos])
    checks.append(Check("trend", "20 EMA above 50 EMA", trend, f"{_f(e20.iloc[pos])} vs {_f(e50.iloc[pos])}"))

    s20, s50 = slope_up(e20, pos, cfg.slope_sessions), slope_up(e50, pos, cfg.slope_sessions)
    checks.append(Check("slope", f"Both EMAs rising over {cfg.slope_sessions} sessions", s20 and s50,
                        f"20 EMA {'up' if s20 else 'not up'}, 50 EMA {'up' if s50 else 'not up'}"))

    w0 = pos - cfg.pullback_sessions + 1
    touch = [j for j in range(w0, pos + 1) if df["Low"].iloc[j] <= e20.iloc[j] and df["Close"].iloc[j] >= e50.iloc[j]]
    checks.append(Check("zone", f"Pulled into 20–50 EMA zone (last {cfg.pullback_sessions} sessions)", bool(touch),
                        "touched on " + ", ".join(str(df.index[j].date()) for j in touch) if touch else "no low at/below 20 EMA with close ≥ 50 EMA"))

    win = df.iloc[w0 : pos + 1]
    swing_low = float(win["Low"].min())
    prior = df["Low"].iloc[w0 - cfg.swing_lookback : w0]
    prior_low = float(prior.min())
    intact = bool(win["Close"].min() >= prior_low)
    checks.append(Check("structure", "No close below prior structural swing low", intact,
                        f"lowest close {_f(win['Close'].min())} vs prior swing low {_f(prior_low)}"))

    trig = df.iloc[pos]
    green = is_bullish(trig)
    checks.append(Check("trigger", "Trigger candle closes green (close > open)", green, f"O {_f(trig['Open'])} C {_f(trig['Close'])}"))

    pattern = candle_pattern(df.iloc[pos - 1], trig) if green else None
    checks.append(Check("pattern", "Rejection pattern (hammer / engulfing / lower wick)", pattern is not None,
                        pattern or "none detected", required=cfg.require_rejection_pattern))

    if follow:
        broke = bool(df["Close"].iloc[-1] > trig["High"])
        checks.append(Check("follow", "Next day closes above trigger high", broke,
                            f"close {_f(df['Close'].iloc[-1])} vs trigger high {_f(trig['High'])}"))
        entry = float(df["Close"].iloc[-1])
    else:
        entry = float(trig["High"]) + cfg.tick  # buy-stop just above trigger high

    stop = swing_low
    checks.append(Check("risk", "Stop-loss sits below entry", entry > stop, f"entry {_f(entry)}, stop {_f(stop)}"))
    return SetupResult("A", checks, entry, stop, {"pattern": pattern, "trigger_date": str(df.index[pos].date())})


# ---------------------------------------------------------------- Setup B
def evaluate_breakout(df: pd.DataFrame, cfg: Config) -> SetupResult:
    n = len(df)
    need = cfg.base_len + 15 + 1
    if n < max(need, cfg.vol_avg_len + 1, cfg.ema_slow + 1):
        return SetupResult("B", [Check("data", "Enough history", False, f"{n} bars")])
    last = df.iloc[-1]
    base = df.iloc[-1 - cfg.base_len : -1]
    resistance, base_low = float(base["High"].max()), float(base["Low"].min())
    rng_pct = (resistance - base_low) / resistance
    tr = true_range(df)
    short = float(tr.iloc[-1 - 5 : -1].mean())
    long_ = float(tr.iloc[-1 - cfg.base_len - 15 : -1 - cfg.base_len].mean())
    ratio = short / long_ if long_ > 0 else 9.9
    avg_vol = float(df["Volume"].iloc[-1 - cfg.vol_avg_len : -1].mean())
    vol_x = float(last["Volume"]) / avg_vol if avg_vol > 0 else 0.0
    e50 = ema(df["Close"], cfg.ema_slow)

    checks = [
        Check("range", f"Base range ≤ {cfg.max_base_range_pct:.0%} over {cfg.base_len} sessions", rng_pct <= cfg.max_base_range_pct, f"{rng_pct:.1%}"),
        Check("contraction", "Volatility contraction (recent TR vs prior TR)", ratio <= cfg.contraction_ratio, f"ratio {ratio:.2f} (≤ {cfg.contraction_ratio})"),
        Check("breakout", "Close above base resistance", bool(last["Close"] > resistance), f"close {_f(last['Close'])} vs {_f(resistance)}"),
        Check("volume", f"Volume ≥ {cfg.breakout_vol_mult}× {cfg.vol_avg_len}-day average", vol_x >= cfg.breakout_vol_mult, f"{vol_x:.2f}×"),
        Check("above50", "Close above 50 EMA", bool(last["Close"] > e50.iloc[-1]), _f(e50.iloc[-1]), required=False),
    ]
    entry, stop = float(last["Close"]), base_low
    checks.append(Check("risk", "Stop-loss sits below entry", entry > stop, f"entry {_f(entry)}, stop {_f(stop)}"))
    return SetupResult("B", checks, entry, stop, {"resistance": round(resistance, 2), "volume_x": round(vol_x, 2)})


# ---------------------------------------------------------------- combined
def evaluate_symbol(df: pd.DataFrame, regime: dict, cfg: Config) -> dict:
    """Return {'A': SetupResult, 'B': SetupResult, 'primary': SetupResult, 'passed': bool}.
    The regime gate is prepended to every checklist so 'why not' is always visible."""
    gate = Check("regime", "Market regime ON (Nifty > 50 EMA, 20 EMA > 50 EMA)", regime["passed"], regime["detail"], required=cfg.regime_gate)
    out = {}
    for key, fn in (("A", evaluate_pullback), ("B", evaluate_breakout)):
        r = fn(df, cfg)
        r.checks.insert(0, gate)
        out[key] = r
    passing = [out[k] for k in ("A", "B") if out[k].passed]
    if passing:
        out["primary"] = passing[0]
    else:
        out["primary"] = max((out["A"], out["B"]), key=lambda r: r.score[0] / max(r.score[1], 1))
    out["passed"] = bool(passing)
    return out
