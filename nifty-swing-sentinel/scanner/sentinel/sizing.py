"""Position sizing + cost estimates. Cash only, whole shares."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass


@dataclass
class PositionPlan:
    entry: float
    stop: float
    target: float | None
    risk_per_share: float
    shares: int
    capital: float
    risk_amount: float
    flag: str | None  # e.g. "SKIP — Wide Stop"

    def to_dict(self) -> dict:
        return asdict(self)


def size_position(pool: float, risk_pct: float, entry: float, stop: float, multiple: float = 2.0) -> PositionPlan:
    """R = entry - stop; N = floor(pool*risk_pct / R), capped so N*entry <= pool; T = entry + M*R."""
    r = entry - stop
    if r <= 0 or entry <= 0 or pool <= 0:
        return PositionPlan(entry, stop, None, r, 0, 0.0, 0.0, "SKIP — Invalid Stop")
    n_risk = math.floor(round(pool * risk_pct / r, 9))
    n_cap = math.floor(round(pool / entry, 9))
    n = max(0, min(n_risk, n_cap))
    target = round(entry + multiple * r, 2)
    flag = None
    if n < 1:
        flag = "SKIP — Wide Stop" if n_risk < 1 else "SKIP — Price Exceeds Pool"
    return PositionPlan(entry, stop, target, round(r, 4), n, round(n * entry, 2), round(n * r, 2), flag)


def estimate_costs(entry: float, exit_price: float, shares: int, brokerage_per_order: float = 0.0) -> dict:
    """ROUGH delivery-trade cost estimate (NSE equity). Rates change: verify with your broker."""
    buy, sell = entry * shares, exit_price * shares
    turnover = buy + sell
    stt = 0.001 * turnover
    exch = 0.0000297 * turnover
    sebi = 0.000001 * turnover
    stamp = 0.00015 * buy
    gst = 0.18 * (exch + sebi + 2 * brokerage_per_order)
    dp = 15.34 if shares > 0 else 0.0
    costs = 2 * brokerage_per_order + stt + exch + sebi + stamp + gst + dp
    gross = sell - buy
    taxable = max(0.0, gross - costs)
    stcg = 0.20 * taxable
    return {
        "gross_pnl": round(gross, 2),
        "costs": round(costs, 2),
        "stcg_tax_20pct": round(stcg, 2),
        "net_pnl": round(gross - costs - stcg, 2),
        "is_estimate": True,
    }
