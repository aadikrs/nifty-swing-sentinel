"""Scanner configuration. Override any field in scanner/config.json (optional)."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class Config:
    # --- capital & risk (cash only, no leverage) ---
    pool: float = 10_000.0
    risk_pct: float = 0.02
    target_multiple: float = 2.0  # 2.0R - 2.5R

    # --- regime gate ---
    regime_gate: bool = True

    # --- Setup A: 20/50 EMA pullback ---
    ema_fast: int = 20
    ema_slow: int = 50
    slope_sessions: int = 5
    pullback_sessions: int = 3          # zone touch within the last 1-3 sessions
    swing_lookback: int = 15            # bars before the pullback used as structural swing low
    # "green_only": enter on a buy-stop above a green trigger candle's high.
    # "break_trigger_high": the NEXT session must close above the trigger high first (entry = that close).
    # ("follow_through" is accepted as a legacy alias.)
    trigger_mode: str = "break_trigger_high"
    #trigger_mode: str = "buy_stop"  # "buy_stop" = enter on a buy-stop above the trigger candle's high
    require_rejection_pattern: bool = False
    tick: float = 0.05                  # NSE tick size for entry buffers

    # --- exits (used by the replay) ---
    time_exit_sessions: int = 25
    trend_exit: str = "none"            # "none" | "close_below_ema50"

    # --- replay portfolio constraints ---
    max_open_positions: int = 2
    max_per_sector: int = 1
    rs_lookback: int = 20               # relative strength vs Nifty: (1+stock ret)/(1+Nifty ret)
    min_rs: float = 0.0                 # 0 = rank only; e.g. 1.0 = must outperform Nifty

    # --- replay cost model (net view) ---
    slippage_mode: str = "pct"          # "pct" (percent per side) | "flat" (rupees per share per side)
    slippage_value: float = 0.10
    brokerage_per_order: float = 0.0    # delivery brokerage; many brokers charge 0

    # --- Setup B: tight consolidation breakout ---
    base_len: int = 10
    max_base_range_pct: float = 0.08    # base high-low range <= 8% of resistance
    contraction_ratio: float = 0.85     # avg TR (last 5 of base) / avg TR (prior 15) <= 0.85
    breakout_vol_mult: float = 1.5
    vol_avg_len: int = 20

    # --- data ---
    min_bars: int = 120
    include_next50: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def load(cls, path: str | Path | None) -> "Config":
        cfg = cls()
        if path and Path(path).exists():
            for k, v in json.loads(Path(path).read_text()).items():
                if hasattr(cfg, k):
                    setattr(cfg, k, v)
        return cfg
