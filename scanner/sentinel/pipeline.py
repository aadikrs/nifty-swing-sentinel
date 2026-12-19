"""Turns price frames into the JSON payload the frontend reads."""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from .config import Config
from .indicators import ema, relative_strength
from .providers import assess_quality
from .sizing import size_position
from .strategy import Check, check_regime, evaluate_symbol

BARS_IN_PAYLOAD = 120


def _series(s: pd.Series) -> list:
    return [None if pd.isna(x) else round(float(x), 2) for x in s]


def chart_block(df: pd.DataFrame, cfg: Config) -> dict:
    e20, e50 = ema(df["Close"], cfg.ema_fast), ema(df["Close"], cfg.ema_slow)
    t = df.tail(BARS_IN_PAYLOAD)
    return {
        "bars": [
            {"t": i.strftime("%Y-%m-%d"), "o": round(float(r.Open), 2), "h": round(float(r.High), 2),
             "l": round(float(r.Low), 2), "c": round(float(r.Close), 2), "v": int(r.Volume)}
            for i, r in t.iterrows()
        ],
        "ema20": _series(e20.tail(BARS_IN_PAYLOAD)),
        "ema50": _series(e50.tail(BARS_IN_PAYLOAD)),
    }


def scan_symbol(symbol: str, df: pd.DataFrame, regime: dict, session: pd.Timestamp, cfg: Config, index_df: pd.DataFrame | None = None) -> dict:
    badge, notes = assess_quality(df, session, cfg.min_bars)
    base = {"symbol": symbol, "quality": {"badge": badge, "notes": notes}}
    if badge == "Incomplete":
        gate = Check("data", "Data complete", False, "; ".join(notes)).to_dict()
        return {**base, "passed": False, "setup": None, "score": "0/1", "checks": [gate], "close": None,
                "entry": None, "stop": None, "target": None, "plan": None}
    ev = evaluate_symbol(df, regime, cfg)
    prim = ev["primary"].to_dict()
    checks = prim["checks"]
    passed = ev["passed"]
    if badge == "Stale":  # a stale bar can never be a live signal
        checks = checks + [Check("fresh", "Data is from the latest session", False, "; ".join(notes)).to_dict()]
        passed = False
    plan = None
    if prim["entry"] is not None and prim["stop"] is not None:
        plan = size_position(cfg.pool, cfg.risk_pct, prim["entry"], prim["stop"], cfg.target_multiple).to_dict()
    n_ok = sum(c["passed"] for c in checks if c["required"])
    n_req = sum(1 for c in checks if c["required"])
    out = {
        **base,
        "passed": passed,
        "setup": prim["setup"],
        "setups_passed": [k for k in ("A", "B") if ev[k].passed and badge == "Fresh"],
        "score": f"{n_ok}/{n_req}",
        "checks": checks,
        "close": round(float(df["Close"].iloc[-1]), 2),
        "entry": prim["entry"],
        "stop": prim["stop"],
        "target": plan["target"] if plan else None,
        "plan": plan,
        "extra": prim["extra"],
        "rs20": None,
    }
    if index_df is not None:
        rs = relative_strength(df["Close"], index_df["Close"], cfg.rs_lookback)
        out["rs20"] = None if rs is None else round(rs, 3)
    out.update(chart_block(df, cfg))
    return out


def build_payload(frames: dict[str, pd.DataFrame], index_df: pd.DataFrame, cfg: Config, provider: str,
                  failed: list[str] | None = None, demo: bool = False) -> dict:
    session = index_df.index[-1]
    regime = check_regime(index_df, cfg)
    results = [scan_symbol(s, df, regime, session, cfg, index_df) for s, df in frames.items()]
    for s in failed or []:
        results.append({"symbol": s, "passed": False, "setup": None, "score": "0/1",
                        "quality": {"badge": "Incomplete", "notes": ["download failed"]},
                        "checks": [Check("data", "Data complete", False, "download failed").to_dict()],
                        "close": None, "entry": None, "stop": None, "target": None, "plan": None})
    # passing rows first, strongest relative-strength leaders on top; then near-misses by checklist score
    results.sort(key=lambda r: (not r["passed"], -(r.get("rs20") or 0) if r["passed"] else -(int(r["score"].split("/")[0]) / max(int(r["score"].split("/")[1]), 1)), r["symbol"]))
    passing = [r for r in results if r["passed"]]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "session_date": str(session.date()),
        "provider": provider,
        "demo": demo,
        "regime": regime,
        "config": cfg.to_dict(),
        "summary": {
            "scanned": len(results),
            "passed": len(passing),
            "setup_a": sum(r["setup"] == "A" for r in passing),
            "setup_b": sum(r["setup"] == "B" for r in passing),
            "skipped_wide_stop": sum(bool(r["plan"] and r["plan"]["flag"]) for r in passing),
            "stale": sum(r["quality"]["badge"] == "Stale" for r in results),
            "incomplete": sum(r["quality"]["badge"] == "Incomplete" for r in results),
        },
        "results": results,
    }


def compact(payload: dict) -> dict:
    """History snapshot: no bars, only passing rows."""
    keep = ("symbol", "setup", "score", "entry", "stop", "target", "plan", "rs20")
    return {
        "session_date": payload["session_date"],
        "regime": payload["regime"],
        "summary": payload["summary"],
        "demo": payload.get("demo", False),
        "passed": [{k: r.get(k) for k in keep} for r in payload["results"] if r["passed"]],
    }
