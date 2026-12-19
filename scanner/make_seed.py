#!/usr/bin/env python
"""Generate clearly-labelled SYNTHETIC demo data so the UI works before the first live scan.
Scenarios are found by searching RNG seeds against the real strategy code."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sentinel.backtest import compare_variants, run_backtest  # noqa: E402
from sentinel.config import Config  # noqa: E402
from sentinel.pipeline import build_payload, compact  # noqa: E402
from sentinel.universe import sector_of  # noqa: E402
from sentinel.strategy import check_regime, evaluate_symbol  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "public" / "data"
END = "2026-12-18"
cfg = Config()


def frame(closes, vol, rng, end=END, gap=0.002):
    c = np.asarray(closes, float)
    o = np.r_[c[0], c[:-1]] * (1 + rng.normal(0, gap, len(c)))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.004, len(c))))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.004, len(c))))
    v = vol * (1 + rng.normal(0, 0.2, len(c))).clip(0.4)
    idx = pd.bdate_range(end=end, periods=len(c))
    return pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c, "Volume": v.astype(int)}, index=idx)


def trend(n, start, drift, vol, rng):
    return start * np.exp(np.cumsum(rng.normal(drift, vol, n)))


def pullback(rng, start, scale=1.0):
    up = trend(200, start, 0.0035, 0.009, rng)
    last = up[-1]
    # dip toward the 20 EMA, green trigger bar, then a close above the trigger high (break_trigger_high mode)
    tail = last * (np.array([0.985, 0.972, 0.962, 0.978, 0.995]) if scale == 1 else np.array([0.96, 0.92, 0.9, 0.94, 0.97]))
    f = frame(np.r_[up, tail], 1_500_000, rng)
    f.iloc[-2, f.columns.get_loc("Open")] = tail[-3] * 0.99
    return f


def breakout(rng, start):
    up = trend(180, start, 0.004, 0.008, rng)
    base = up[-1] * (1 + rng.normal(0, 0.0025, 12))
    brk = base.max() * 1.025
    f = frame(np.r_[up, base, brk], 1_200_000, rng)
    f.iloc[-1, f.columns.get_loc("Volume")] = 2_400_000
    return f


SCENARIOS = [
    ("DEMOPULL1", lambda r: pullback(r, 420), "A"),
    ("DEMOPULL2", lambda r: pullback(r, 1180), "A"),
    ("DEMOBRK1", lambda r: breakout(r, 260), "B"),
    ("DEMOBRK2", lambda r: breakout(r, 640), "B"),
    ("DEMOWIDE", lambda r: pullback(r, 3400, scale=2), "A"),
    ("DEMOFLAT", lambda r: frame(trend(230, 300, 0.0, 0.007, r), 900_000, r), "fail"),
    ("DEMODOWN", lambda r: frame(trend(230, 800, -0.003, 0.01, r), 900_000, r), "fail"),
    ("DEMORALLY", lambda r: frame(trend(230, 150, 0.004, 0.006, r), 2_000_000, r), "fail"),
    ("DEMONEW", lambda r: frame(trend(60, 500, 0.002, 0.01, r), 700_000, r), "fail"),
    ("DEMOSTALE", lambda r: frame(trend(230, 700, 0.002, 0.008, r), 800_000, r, end="2026-12-14"), "fail"),
]


def main():
    ridx = np.random.default_rng(7)
    index = frame(trend(240, 21000, 0.0012, 0.005, ridx), 0, ridx)
    index["Volume"] = 0
    regime = check_regime(index, cfg)
    assert regime["passed"], regime
    frames = {}
    for name, make, want in SCENARIOS:
        for seed in range(4000):
            f = make(np.random.default_rng(seed))
            ev = evaluate_symbol(f, regime, cfg) if len(f) > 120 and f.index[-1] == index.index[-1] else None
            if want in ("A", "B"):
                other = "B" if want == "A" else "A"
                ok = bool(ev) and ev[want].passed and not ev[other].passed
            else:
                ok = not (ev and ev["passed"])
            if ok:
                frames[name] = f
                break
        else:
            print("could not satisfy", name)
    payload = build_payload(frames, index, cfg, "synthetic-seed", demo=True)
    payload["generated_at"] = "2026-12-18T11:15:00+00:00"
    sep = (",", ":")
    (DATA / "latest_scan.json").write_text(json.dumps(payload, separators=sep))
    (DATA / "history").mkdir(parents=True, exist_ok=True)
    (DATA / "history" / f"{END}.json").write_text(json.dumps(compact(payload), separators=sep))
    (DATA / "history" / "index.json").write_text(json.dumps([END]))
    (DATA / "alert_state.json").write_text("{}")
    demo_sectors = {"DEMOPULL1": "Banks", "DEMOPULL2": "Banks", "DEMOBRK1": "IT", "DEMOBRK2": "Auto", "DEMOWIDE": "Metals"}
    sectors = {k: demo_sectors.get(k, sector_of(k)) for k in frames}
    bt = run_backtest(frames, index, cfg, sessions=140, sectors=sectors)
    bt["compare"] = compare_variants(frames, index, cfg, [{"target_multiple": 2.0}, {"target_multiple": 2.5}], sessions=140, sectors=sectors)
    bt["demo"] = True
    (DATA / "backtest.json").write_text(json.dumps(bt, separators=sep))
    print(payload["summary"], bt["stats"])


if __name__ == "__main__":
    main()
