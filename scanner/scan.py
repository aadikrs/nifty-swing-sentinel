#!/usr/bin/env python
"""Daily EOD scan. Usage: python scanner/scan.py [--no-alert] [--force] [--backtest]"""
from __future__ import annotations
from dataclasses import replace

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sentinel.alerts import format_message, load_state, select_new_alerts, send_telegram  # noqa: E402
from sentinel.backtest import compare_variants, run_backtest  # noqa: E402
from sentinel.config import Config  # noqa: E402
from sentinel.holidays import is_trading_day  # noqa: E402
from sentinel.pipeline import build_payload, compact  # noqa: E402
from sentinel.providers import YFinanceProvider  # noqa: E402
from sentinel.universe import load_universe, sector_of  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "public" / "data"
IST = timezone(timedelta(hours=5, minutes=30))


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-alert", action="store_true")
    ap.add_argument("--force", action="store_true", help="ignore holiday calendar and same-session check")
    ap.add_argument("--backtest", action="store_true")
    ap.add_argument("--compare", action="store_true", help="with --backtest: also compare target 2.0R vs 2.5R and both trigger modes")
    args = ap.parse_args()

    today = datetime.now(IST).date()
    if not args.force and not is_trading_day(today):
        print(f"{today} is not an NSE trading day (calendar). Nothing to do.")
        return 0

    cfg = Config.load(ROOT / "scanner" / "config.json")
    provider = YFinanceProvider(cache_dir=ROOT / ".cache" / "prices", allow_stale_cache=False)
    symbols = load_universe(cfg.include_next50, ROOT / "scanner" / "universe.json")
    provider.prefetch(["^NSEI"] + symbols)

    index_df = provider.get_index()
    session = str(index_df.index[-1].date())
    latest = DATA / "latest_scan.json"
    prev = json.loads(latest.read_text()) if latest.exists() else {}
    if not args.force and prev.get("session_date") == session and not prev.get("demo"):
        print(f"No new session (latest is still {session}); likely an unlisted holiday. Skipping.")
        return 0

    frames, failed = {}, []
    for s in symbols:
        try:
            frames[s] = provider.get_history(s)
        except Exception as e:
            print(f"! {s}: {e}")
            failed.append(s)

    payload = build_payload(frames, index_df, cfg, provider.name, failed)
    write_json(latest, payload)
    snap = compact(payload)
    write_json(DATA / "history" / f"{session}.json", snap)
    idx_path = DATA / "history" / "index.json"
    dates = sorted({session, *(json.loads(idx_path.read_text()) if idx_path.exists() else [])}, reverse=True)[:250]
    write_json(idx_path, dates)
    print(f"Session {session}: {payload['summary']}")

    passing = [r for r in payload["results"] if r["passed"] and r["plan"]]
    state_path = DATA / "alert_state.json"
    to_send, new_state = select_new_alerts(passing, load_state(state_path))
    write_json(state_path, new_state)
    if to_send and not args.no_alert:
        send_telegram(format_message(session, payload["regime"], to_send))
    elif not to_send:
        print("No new signals to alert.")

    if args.backtest:
        sectors = {sym: sector_of(sym) for sym in frames}
        bt_cfg = replace(cfg, min_rs=1.0)
        bt = run_backtest(frames, index_df, cfg, sectors=sectors)
        if args.compare:
            bt["compare"] = compare_variants(frames, index_df, cfg, [
                {"target_multiple": 2.0}, {"target_multiple": 2.5},
                {"trigger_mode": "green_only"}, {"trend_exit": "close_below_ema50"},
            ], sectors=sectors)
        write_json(DATA / "backtest.json", bt)
        print("Backtest written.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
