"""Simple walk-forward replay on cached data. Educational only — not a guarantee."""
from __future__ import annotations

import pandas as pd

from .config import Config
from .sizing import size_position
from .strategy import check_regime, evaluate_symbol


def _simulate(df: pd.DataFrame, t: int, setup: str, entry: float, stop: float, cfg: Config, hold_max: int) -> dict | None:
    n = len(df)
    if t + 1 >= n:
        return None
    nxt = df.iloc[t + 1]
    if setup == "A" and cfg.trigger_mode == "green_only":  # buy-stop above trigger high, valid next session only
        if nxt["High"] < entry:
            return None
        fill = max(entry, float(nxt["Open"]))
    else:  # confirmation already printed: assume next-open fill
        fill = float(nxt["Open"])
    r = fill - stop
    if r <= 0:
        return None
    target = fill + cfg.target_multiple * r
    exit_px, reason, k_exit = float(df["Close"].iloc[min(t + hold_max, n - 1)]), "time", min(t + hold_max, n - 1)
    for k in range(t + 1, min(t + hold_max, n - 1) + 1):
        bar = df.iloc[k]
        if bar["Low"] <= stop:  # stop first when both touched in one bar (conservative)
            exit_px, reason, k_exit = min(stop, float(bar["Open"])), "stop", k
            break
        if bar["High"] >= target:
            exit_px, reason, k_exit = max(target, float(bar["Open"])), "target", k
            break
    return {"entry_date": str(df.index[t + 1].date()), "exit_date": str(df.index[k_exit].date()), "entry": round(fill, 2),
            "exit": round(exit_px, 2), "stop": round(stop, 2), "target": round(target, 2),
            "r": round((exit_px - fill) / r, 3), "reason": reason, "bars_held": k_exit - t}


def run_backtest(frames: dict[str, pd.DataFrame], index_df: pd.DataFrame, cfg: Config, sessions: int = 250, hold_max: int = 15) -> dict:
    regime_cache: dict[pd.Timestamp, dict] = {}
    trades: list[dict] = []
    for sym, df in frames.items():
        n, busy_until = len(df), -1
        for t in range(max(cfg.min_bars, n - sessions), n - 1):
            if t <= busy_until:
                continue
            d = df.index[t]
            if d not in regime_cache:
                sub_idx = index_df.loc[:d]
                regime_cache[d] = check_regime(sub_idx, cfg) if len(sub_idx) > cfg.ema_slow else {"passed": False, "detail": "n/a"}
            ev = evaluate_symbol(df.iloc[: t + 1], regime_cache[d], cfg)
            if not ev["passed"]:
                continue
            p = ev["primary"]
            tr = _simulate(df, t, p.setup, p.entry, p.stop, cfg, hold_max)
            if tr:
                trades.append({"symbol": sym, "setup": p.setup, "signal_date": str(d.date()), **tr})
                busy_until = t + tr["bars_held"]
    return summarize(trades, cfg)


def summarize(trades: list[dict], cfg: Config) -> dict:
    trades.sort(key=lambda x: (x["exit_date"], x["symbol"]))
    eq, curve, taken, skipped = cfg.pool, [], [], 0
    for tr in trades:
        plan = size_position(cfg.pool, cfg.risk_pct, tr["entry"], tr["stop"], cfg.target_multiple)
        if plan.shares < 1:
            skipped += 1
            continue
        pnl = plan.shares * (tr["exit"] - tr["entry"])
        eq += pnl
        taken.append({**tr, "shares": plan.shares, "pnl": round(pnl, 2)})
        curve.append({"date": tr["exit_date"], "equity": round(eq, 2)})
    peak, mdd = cfg.pool, 0.0
    for p in curve:
        peak = max(peak, p["equity"])
        mdd = max(mdd, (peak - p["equity"]) / peak)
    wins = [x for x in taken if x["r"] > 0]
    gp, gl = sum(x["pnl"] for x in taken if x["pnl"] > 0), -sum(x["pnl"] for x in taken if x["pnl"] < 0)
    n = len(taken)
    return {
        "disclaimer": "Historical replay on adjusted free data. Ignores slippage, taxes and costs. Past results do not guarantee future results.",
        "stats": {
            "trades": n, "skipped_wide_stop": skipped,
            "win_rate": round(len(wins) / n, 4) if n else None,
            "avg_r": round(sum(x["r"] for x in taken) / n, 3) if n else None,
            "max_drawdown_pct": round(mdd, 4),
            "total_pnl": round(eq - cfg.pool, 2),
            "profit_factor": round(gp / gl, 2) if gl > 0 else None,
        },
        "equity_curve": [{"date": "start", "equity": cfg.pool}] + curve,
        "trades": taken[-200:],
        "config": cfg.to_dict(),
    }
