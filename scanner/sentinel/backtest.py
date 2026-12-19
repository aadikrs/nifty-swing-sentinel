"""Portfolio-aware walk-forward replay on cached data. Educational only — not a guarantee.

Day-by-day loop across ALL symbols so portfolio rules apply:
  * max_open_positions / max_per_sector caps and a cash-only budget (no leverage)
  * same-day candidates ranked by relative strength vs Nifty (strongest leaders first)
  * exits: stop, target (M x R), time_exit_sessions, optional close below 50 EMA
  * two result views: gross, and net of estimated slippage + charges + 20% STCG
"""
from __future__ import annotations

import math
from dataclasses import replace

import pandas as pd

from .config import Config
from .indicators import ema, relative_strength
from .sizing import estimate_costs, size_position
from .strategy import check_regime, evaluate_symbol

EXIT_REASONS = ("target", "stop", "time", "ema50")


def _simulate(df: pd.DataFrame, e50: pd.Series, t: int, setup: str, entry: float, stop: float, cfg: Config) -> dict | None:
    n = len(df)
    if t + 1 >= n:
        return None
    nxt = df.iloc[t + 1]
    if setup == "A" and cfg.trigger_mode == "green_only":  # buy-stop above trigger high, valid next session only
        if nxt["High"] < entry:
            return None
        fill = max(entry, float(nxt["Open"]))
    else:  # confirmation already printed on the signal day: assume next-open fill
        fill = float(nxt["Open"])
    r = fill - stop
    if r <= 0 or (r / fill) < 0.003:  # skip <0.3% degenerate stop distances
        return None
    target = fill + cfg.target_multiple * r
    last_k = t + cfg.time_exit_sessions
    k_end = min(last_k, n - 1)
    exit_px, k_exit = float(df["Close"].iloc[k_end]), k_end
    reason = "time" if last_k <= n - 1 else "open"  # "open" = data ended before any exit
    for k in range(t + 1, k_end + 1):
        bar = df.iloc[k]
        if bar["Low"] <= stop:  # stop first when both touched in one bar (conservative)
            exit_px, reason, k_exit = min(stop, float(bar["Open"])), "stop", k
            break
        if bar["High"] >= target:
            exit_px, reason, k_exit = max(target, float(bar["Open"])), "target", k
            break
        if cfg.trend_exit == "close_below_ema50" and pd.notna(e50.iloc[k]) and bar["Close"] < e50.iloc[k]:
            exit_px, reason, k_exit = float(bar["Close"]), "ema50", k
            break
    return {"entry_date": str(df.index[t + 1].date()), "exit_date": str(df.index[k_exit].date()),
            "entry": round(fill, 2), "exit": round(exit_px, 2), "stop": round(stop, 2), "target": round(target, 2),
            "r": round((exit_px - fill) / r, 3), "reason": reason, "bars_held": k_exit - t}


def slipped(entry: float, exit_px: float, cfg: Config) -> tuple[float, float]:
    """Adverse fills: pay up on entry, receive less on exit."""
    if cfg.slippage_mode == "flat":
        return entry + cfg.slippage_value, exit_px - cfg.slippage_value
    k = cfg.slippage_value / 100
    return entry * (1 + k), exit_px * (1 - k)


def finalize_trade(tr: dict, shares: int, cfg: Config) -> dict:
    """Attach sizing plus gross and net (slippage + charges + STCG) P&L."""
    risk = shares * (tr["entry"] - tr["stop"])
    ein, eout = slipped(tr["entry"], tr["exit"], cfg)
    c = estimate_costs(ein, eout, shares, cfg.brokerage_per_order)
    pnl = shares * (tr["exit"] - tr["entry"])
    return {**tr, "shares": shares, "pnl": round(pnl, 2), "pnl_net": c["net_pnl"],
            "r_net": round(c["net_pnl"] / risk, 3) if risk > 0 else 0.0, "costs": c["costs"], "stcg": c["stcg_tax_20pct"]}


def rank_candidates(cands: list[dict]) -> list[dict]:
    """Strongest relative strength first; ties by symbol for determinism."""
    return sorted(cands, key=lambda c: (-(c["rs"] if c["rs"] is not None else -math.inf), c["symbol"]))


def run_backtest(frames: dict[str, pd.DataFrame], index_df: pd.DataFrame, cfg: Config, sessions: int = 750,
                 sectors: dict[str, str] | None = None) -> dict:
    sectors = sectors or {}
    if len(index_df):
        print(f"[backtest] index bars={len(index_df)} range={index_df.index[0].date()}..{index_df.index[-1].date()}", flush=True)
    sec = lambda s: sectors.get(s, s)  # noqa: E731
    e50s = {s: ema(df["Close"], cfg.ema_slow) for s, df in frames.items()}
    where = {s: {d: i for i, d in enumerate(df.index)} for s, df in frames.items()}
    trades: list[dict] = []
    counts = {"skipped_wide_stop": 0, "skipped_no_cash": 0, "rejected_by_min_rs": 0}

    for d in index_df.index[-sessions:-1]:
        ds = str(d.date())
        open_now = [x for x in trades if x["entry_date"] <= ds and (x["reason"] == "open" or x["exit_date"] > ds)]
        if len(open_now) >= cfg.max_open_positions:
            continue
        sub_idx = index_df.loc[:d]
        regime = check_regime(sub_idx, cfg) if len(sub_idx) > cfg.ema_slow else {"passed": False, "detail": "n/a"}
        if cfg.regime_gate and not regime["passed"]:
            continue

        held = {x["symbol"] for x in open_now}
        cands = []
        for s, df in frames.items():
            i = where[s].get(d)
            if i is None or i < cfg.min_bars or s in held:
                continue
            ev = evaluate_symbol(df.iloc[: i + 1], regime, cfg)
            if not ev["passed"]:
                continue
            rs = relative_strength(df["Close"].iloc[: i + 1], index_df["Close"], cfg.rs_lookback)
            if cfg.min_rs and (rs is None or rs < cfg.min_rs):
                counts["rejected_by_min_rs"] += 1
                continue
            cands.append({"symbol": s, "i": i, "rs": rs, "p": ev["primary"]})

        taken: list[dict] = []
        realized = sum(x["pnl"] for x in trades if x["reason"] != "open" and x["exit_date"] <= ds)
        for c in rank_candidates(cands):
            book = open_now + taken
            if len(book) >= cfg.max_open_positions:
                break
            if sum(1 for x in book if sec(x["symbol"]) == sec(c["symbol"])) >= cfg.max_per_sector:
                continue
            p, df = c["p"], frames[c["symbol"]]
            tr = _simulate(df, e50s[c["symbol"]], c["i"], p.setup, p.entry, p.stop, cfg)
            if not tr:
                continue
            if tr["r"] < -3.0:
                print(f"[outlier] {c['symbol']} {ds} r={tr['r']} entry={tr['entry']} stop={tr['stop']} exit={tr['exit']}", flush=True)
            plan = size_position(cfg.pool, cfg.risk_pct, tr["entry"], tr["stop"], cfg.target_multiple)
            if plan.shares < 1 and plan.flag and "Wide" in plan.flag:
                counts["skipped_wide_stop"] += 1
                continue
            cash = max(0.0, cfg.pool + realized - sum(x["entry"] * x["shares"] for x in book))
            shares = min(plan.shares, math.floor(cash / tr["entry"]))
            if shares < 1:
                counts["skipped_no_cash"] += 1
                continue
            taken.append(finalize_trade({"symbol": c["symbol"], "setup": p.setup, "signal_date": ds, "rs": None if c["rs"] is None else round(c["rs"], 3), **tr}, shares, cfg))
        trades.extend(taken)

    return summarize(trades, cfg, counts)


# ------------------------------------------------------------------ statistics
def _group(ts: list[dict], pk: str, rk: str) -> dict:
    n = len(ts)
    gp = sum(t[pk] for t in ts if t[pk] > 0)
    gl = -sum(t[pk] for t in ts if t[pk] < 0)
    return {
        "trades": n,
        "win_rate": round(sum(t[pk] > 0 for t in ts) / n, 4) if n else None,
        "avg_r": round(sum(t[rk] for t in ts) / n, 3) if n else None,
        "profit_factor": round(gp / gl, 2) if gl > 0 else None,
        "total_pnl": round(sum(t[pk] for t in ts), 2),
    }


def _view(done: list[dict], cfg: Config, net: bool) -> dict:
    pk, rk = ("pnl_net", "r_net") if net else ("pnl", "r")
    eq, peak, mdd, curve = cfg.pool, cfg.pool, 0.0, []
    for t in done:
        eq += t[pk]
        peak = max(peak, eq)
        mdd = max(mdd, (peak - eq) / peak)
        curve.append({"date": t["exit_date"], "equity": round(eq, 2)})
    return {
        "stats": {**_group(done, pk, rk), "max_drawdown_pct": round(mdd, 4)},
        "by_setup": {k: _group([t for t in done if t["setup"] == k], pk, rk) for k in ("A", "B")},
        "by_exit": {r: {k: v for k, v in _group([t for t in done if t["reason"] == r], pk, rk).items() if k in ("trades", "avg_r", "total_pnl")} for r in EXIT_REASONS},
        "equity_curve": [{"date": "start", "equity": cfg.pool}] + curve,
    }


def summarize(trades: list[dict], cfg: Config, counts: dict | None = None) -> dict:
    done = sorted((t for t in trades if t["reason"] != "open"), key=lambda x: (x["exit_date"], x["symbol"]))
    views = {"gross": _view(done, cfg, False), "net": _view(done, cfg, True)}
    slip = f"{cfg.slippage_value}% per side" if cfg.slippage_mode == "pct" else f"₹{cfg.slippage_value} per share per side"
    return {
        "disclaimer": "Historical replay on adjusted free data. Past results do not guarantee future results.",
        "cost_note": f"Net view assumes slippage of {slip}, STT/exchange/stamp/DP charges, brokerage ₹{cfg.brokerage_per_order} per order and 20% STCG on each winning trade (no loss set-off). Estimates only.",
        "counts": {**(counts or {}), "still_open_at_end": len(trades) - len(done)},
        "views": views,
        "stats": views["gross"]["stats"],
        "equity_curve": views["gross"]["equity_curve"],
        "trades": done[-300:],
        "config": cfg.to_dict(),
    }


def compare_variants(frames, index_df, cfg: Config, variants: list[dict], sessions: int = 750, sectors=None) -> list[dict]:
    """Run the replay under config overrides (e.g. target 2.0R vs 2.5R) and return headline stats."""
    out = []
    for ov in variants:
        res = run_backtest(frames, index_df, replace(cfg, **ov), sessions, sectors)
        out.append({"label": ", ".join(f"{k}={v}" for k, v in ov.items()), "overrides": ov,
                    "gross": res["views"]["gross"]["stats"], "net": res["views"]["net"]["stats"]})
    return out
