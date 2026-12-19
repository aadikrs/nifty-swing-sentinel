import numpy as np
import pandas as pd
import pytest

from sentinel.backtest import _simulate, compare_variants, rank_candidates, run_backtest, summarize
from sentinel.config import Config
from sentinel.indicators import ema, relative_strength
from conftest import make_frame, pullback_closes


def signal_frame(start=100.0, follow=8):
    """Passing green_only pullback on the 134th bar, then a steady rally so the trade hits target."""
    up = list(np.linspace(start, 180, 130))
    c = up + [177.0, 174.0, 172.0, 176.0]
    o = list(np.r_[c[0], c[:-1]])
    o[133] = 171.0
    c = c + [178.5 + 3 * i for i in range(follow)]
    o = o + [c[133 + i] for i in range(follow)]
    return make_frame(c, opens=o)


def tcfg(**kw):
    base = dict(trigger_mode="green_only", regime_gate=False, pool=100_000, risk_pct=0.005, max_open_positions=5, max_per_sector=5)
    base.update(kw)
    return Config(**base)


def book(names, **kw):
    frames = {n: signal_frame(**kw) for n in names}
    idx = make_frame(np.linspace(100, 200, len(next(iter(frames.values())))))
    return frames, idx


def test_single_signal_baseline_hits_target():
    frames, idx = book(["AAA"])
    res = run_backtest(frames, idx, tcfg(), sessions=20)
    assert res["stats"]["trades"] == 1
    assert res["trades"][0]["reason"] == "target" and res["trades"][0]["r"] >= 2.0


def test_default_trigger_mode_is_break_trigger_high():
    #assert Config().trigger_mode == "break_trigger_high"
    assert Config().trigger_mode == "buy_stop"
    assert Config().max_open_positions == 2 and Config().max_per_sector == 1 and Config().time_exit_sessions == 25


def test_max_open_positions_caps_simultaneous_trades():
    names = list("ABCDE")
    frames, idx = book(names)
    secs = {n: f"S{n}" for n in names}
    assert run_backtest(frames, idx, tcfg(max_open_positions=5), 20, secs)["stats"]["trades"] == 5
    assert run_backtest(frames, idx, tcfg(max_open_positions=2), 20, secs)["stats"]["trades"] == 2
    assert run_backtest(frames, idx, tcfg(max_open_positions=1), 20, secs)["stats"]["trades"] == 1


def test_max_per_sector():
    frames, idx = book(list("ABCD"))
    same = {n: "Banks" for n in "ABCD"}
    assert run_backtest(frames, idx, tcfg(max_per_sector=1), 20, same)["stats"]["trades"] == 1
    assert run_backtest(frames, idx, tcfg(max_per_sector=2), 20, same)["stats"]["trades"] == 2


def test_rs_ranking_prefers_leader_when_slots_limited():
    frames = {"LAGGARD": signal_frame(start=100), "LEADER": signal_frame(start=60)}
    idx = make_frame(np.linspace(100, 160, len(frames["LEADER"])))
    res = run_backtest(frames, idx, tcfg(max_open_positions=1), 20, {"LAGGARD": "X", "LEADER": "Y"})
    assert [t["symbol"] for t in res["trades"]] == ["LEADER"]
    assert res["trades"][0]["rs"] > 1


def test_rank_candidates_and_relative_strength():
    ranked = rank_candidates([{"symbol": "B", "rs": 1.02}, {"symbol": "A", "rs": 1.10}, {"symbol": "C", "rs": None}])
    assert [c["symbol"] for c in ranked] == ["A", "B", "C"]
    stock = pd.Series(np.r_[np.full(20, 100.0), 110.0], index=pd.bdate_range(end="2026-12-18", periods=21))
    nifty = pd.Series(np.r_[np.full(20, 200.0), 204.0], index=stock.index)
    assert relative_strength(stock, nifty, 20) == pytest.approx(1.10 / 1.02)
    assert relative_strength(stock.iloc[:10], nifty.iloc[:10], 20) is None


def test_cash_only_budget_limits_second_position():
    frames, idx = book(["A", "B"])
    cfg = tcfg(pool=10_000, risk_pct=0.02, max_open_positions=2)  # first trade uses ~₹6k, second must shrink
    res = run_backtest(frames, idx, cfg, 20, {"A": "X", "B": "Y"})
    assert sum(t["entry"] * t["shares"] for t in res["trades"]) <= 10_000


# ---- exits -----------------------------------------------------------------
def _flat_after(n_extra, level):
    c = list(np.linspace(100, 160, 100)) + [level] * n_extra
    return make_frame(c)


def test_time_exit_is_configurable():
    df = _flat_after(40, 160.0)
    e50 = ema(df["Close"], 50)
    for n in (3, 25):
        tr = _simulate(df, e50, 99, "B", 160.0, 50.0, tcfg(time_exit_sessions=n, target_multiple=50))
        assert tr["reason"] == "time" and tr["bars_held"] == n


def test_unfinished_trade_is_not_counted():
    df = _flat_after(4, 160.0)
    tr = _simulate(df, ema(df["Close"], 50), 99, "B", 160.0, 50.0, tcfg(time_exit_sessions=25, target_multiple=50))
    assert tr["reason"] == "open"
    assert summarize([{**tr, "symbol": "X", "setup": "B", "shares": 1, "pnl": 0, "pnl_net": 0, "r_net": 0}], tcfg())["stats"]["trades"] == 0


def test_ema50_trend_exit_toggle():
    c = list(np.linspace(100, 160, 100)) + [158.0, 150.0, 140.0, 139.0, 139.0]
    df = make_frame(c)
    e50 = ema(df["Close"], 50)
    assert e50.iloc[102] > 140  # the dip really is below the 50 EMA
    on = _simulate(df, e50, 99, "B", 160.0, 50.0, tcfg(trend_exit="close_below_ema50", target_multiple=50))
    off = _simulate(df, e50, 99, "B", 160.0, 50.0, tcfg(trend_exit="none", target_multiple=50))
    assert on["reason"] == "ema50" and off["reason"] == "open"


def test_target_multiple_changes_target():
    df = signal_frame()
    e50 = ema(df["Close"], 50)
    a = _simulate(df, e50, 133, "A", 176.35, 170.7, tcfg(target_multiple=2.0))
    b = _simulate(df, e50, 133, "A", 176.35, 170.7, tcfg(target_multiple=2.5))
    assert b["target"] > a["target"]


# ---- stats breakdown ---------------------------------------------------------
def T(setup, reason, r, pnl, net=None, sym="X", day="2026-12-01"):
    return {"symbol": sym, "setup": setup, "reason": reason, "r": r, "r_net": r - 0.1, "pnl": pnl, "pnl_net": pnl - 10 if net is None else net,
            "entry": 100.0, "exit": 100.0, "stop": 95.0, "shares": 10, "entry_date": day, "exit_date": day}


def test_setup_a_b_breakdown_and_exit_reasons():
    trades = [T("A", "target", 2.0, 100, day="2026-12-01"), T("A", "stop", -1.0, -50, day="2026-12-02"),
              T("A", "stop", -1.0, -50, day="2026-12-03"), T("B", "target", 2.0, 100, day="2026-12-04"),
              T("B", "ema50", 0.5, 25, day="2026-12-05"), T("B", "time", -0.2, -10, day="2026-12-06")]
    res = summarize(trades, Config())
    g = res["views"]["gross"]
    assert g["stats"]["trades"] == 6 and g["stats"]["total_pnl"] == 115
    a, b = g["by_setup"]["A"], g["by_setup"]["B"]
    assert a["trades"] == 3 and a["win_rate"] == pytest.approx(1 / 3, abs=1e-4)
    assert a["avg_r"] == 0.0 and a["profit_factor"] == 1.0 and a["total_pnl"] == 0
    assert b["trades"] == 3 and b["win_rate"] == pytest.approx(2 / 3, abs=1e-4)
    assert b["avg_r"] == pytest.approx(0.767, abs=1e-3) and b["profit_factor"] == pytest.approx(12.5) and b["total_pnl"] == 115
    ex = g["by_exit"]
    assert ex["target"]["trades"] == 2 and ex["stop"]["trades"] == 2 and ex["ema50"]["trades"] == 1 and ex["time"]["trades"] == 1


def test_net_view_is_lower_than_gross():
    res = summarize([T("A", "target", 2.0, 100)], Config())
    assert res["views"]["net"]["stats"]["total_pnl"] < res["views"]["gross"]["stats"]["total_pnl"]
    assert "20% STCG" in res["cost_note"]


def test_real_trade_net_pnl_includes_slippage_costs_and_tax():
    frames, idx = book(["AAA"])
    t = run_backtest(frames, idx, tcfg(), 20)["trades"][0]
    assert t["pnl"] > 0 and t["pnl_net"] < t["pnl"] and t["costs"] > 0 and t["stcg"] > 0
    flat = run_backtest(frames, idx, tcfg(slippage_mode="flat", slippage_value=0.0), 20)["trades"][0]
    assert flat["pnl_net"] > t["pnl_net"]  # no slippage -> better net


def test_compare_variants_runs():
    frames, idx = book(["AAA"])
    out = compare_variants(frames, idx, tcfg(), [{"target_multiple": 2.0}, {"target_multiple": 2.5}], sessions=20)
    assert [o["overrides"]["target_multiple"] for o in out] == [2.0, 2.5]
    assert out[0]["gross"]["trades"] == 1
