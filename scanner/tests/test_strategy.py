import numpy as np

from sentinel.strategy import check_regime, evaluate_breakout, evaluate_pullback, evaluate_symbol
from conftest import make_frame, pullback_closes, pullback_frame


def test_regime_on(cfg, uptrend_index):
    assert check_regime(uptrend_index, cfg)["passed"]


def test_regime_off_in_downtrend(cfg):
    assert not check_regime(make_frame(np.linspace(160, 100, 150)), cfg)["passed"]


def test_pullback_passes(cfg):
    r = evaluate_pullback(pullback_frame(), cfg)
    failed = [c.key for c in r.checks if c.required and not c.passed]
    assert r.passed, failed
    assert r.entry > r.stop and r.entry == pullback_frame()["High"].iloc[-1] + cfg.tick


def test_pullback_fails_when_trigger_is_red(cfg):
    c = pullback_closes()
    o = list(np.r_[c[0], c[:-1]])
    o[-1] = 180.0
    r = evaluate_pullback(make_frame(c, opens=o), cfg)
    assert not r.passed and "trigger" in [x.key for x in r.checks if not x.passed]


def test_pullback_fails_in_downtrend(cfg):
    r = evaluate_pullback(make_frame(np.linspace(180, 100, 134)), cfg)
    assert not r.passed and not r.checks[0].passed


def test_pullback_fails_without_zone_touch(cfg):
    c = list(np.linspace(100, 180, 134))  # never pulls back
    r = evaluate_pullback(make_frame(c), cfg)
    assert "zone" in [x.key for x in r.checks if not x.passed]


def test_break_trigger_high_mode(cfg):
    cfg.trigger_mode = "break_trigger_high"
    c = pullback_closes() + [178.0]
    o = list(np.r_[c[0], c[:-1]])
    o[-2] = 171.0
    f = make_frame(c, opens=o)
    r = evaluate_pullback(f, cfg)
    assert r.passed, [x.key for x in r.checks if not x.passed]
    assert r.entry == f["Close"].iloc[-1]
    # a follow-through bar that stays below the trigger high must fail
    c2 = pullback_closes() + [172.0]
    r2 = evaluate_pullback(make_frame(c2, opens=o), cfg)
    assert "follow" in [x.key for x in r2.checks if not x.passed]


def _breakout(vol_last=2_000_000, close_last=130.0, base_amp=0.1):
    up = list(np.linspace(60, 120, 120))
    base = [120 + (base_amp if i % 2 else -base_amp) for i in range(12)]
    closes = up + base + [close_last]
    vols = [1_000_000] * (len(closes) - 1) + [vol_last]
    return make_frame(closes, vols=vols, wick=0.2)


def test_breakout_passes(cfg):
    r = evaluate_breakout(_breakout(), cfg)
    assert r.passed, [(c.key, c.detail) for c in r.checks if c.required and not c.passed]
    assert r.stop < r.entry


def test_breakout_needs_volume(cfg):
    r = evaluate_breakout(_breakout(vol_last=1_200_000), cfg)
    assert not r.passed and "volume" in [c.key for c in r.checks if not c.passed]


def test_breakout_needs_close_above_resistance(cfg):
    r = evaluate_breakout(_breakout(close_last=120.0), cfg)
    assert "breakout" in [c.key for c in r.checks if not c.passed]


def test_breakout_rejects_loose_base(cfg):
    r = evaluate_breakout(_breakout(base_amp=6.0), cfg)
    assert "range" in [c.key for c in r.checks if not c.passed]


def test_regime_gate_blocks_and_toggles(cfg):
    off = {"passed": False, "detail": "x"}
    assert not evaluate_symbol(pullback_frame(), off, cfg)["passed"]
    cfg.regime_gate = False
    assert evaluate_symbol(pullback_frame(), off, cfg)["passed"]


def test_legacy_follow_through_alias_matches_break_trigger_high(cfg):
    c = pullback_closes() + [178.0]
    o = list(np.r_[c[0], c[:-1]])
    o[-2] = 171.0
    f = make_frame(c, opens=o)
    cfg.trigger_mode = "follow_through"
    a = evaluate_pullback(f, cfg)
    cfg.trigger_mode = "break_trigger_high"
    b = evaluate_pullback(f, cfg)
    assert a.passed and b.passed and a.entry == b.entry


def test_require_rejection_pattern_toggle(cfg):
    f = pullback_frame()
    cfg.require_rejection_pattern = False
    assert next(c for c in evaluate_pullback(f, cfg).checks if c.key == "pattern").required is False
    cfg.require_rejection_pattern = True
    assert next(c for c in evaluate_pullback(f, cfg).checks if c.key == "pattern").required is True
