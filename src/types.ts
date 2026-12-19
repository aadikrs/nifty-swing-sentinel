export interface CheckItem { key: string; label: string; passed: boolean; detail: string; required: boolean }
export interface Plan { entry: number; stop: number; target: number | null; risk_per_share: number; shares: number; capital: number; risk_amount: number; flag: string | null }
export interface Bar { t: string; o: number; h: number; l: number; c: number; v: number }
export type Badge = "Fresh" | "Stale" | "Incomplete";
export interface Result {
  symbol: string; passed: boolean; setup: "A" | "B" | null; score: string;
  quality: { badge: Badge; notes: string[] };
  rs20?: number | null;
  checks: CheckItem[]; close: number | null; entry: number | null; stop: number | null; target: number | null; plan: Plan | null;
  bars?: Bar[]; ema20?: (number | null)[]; ema50?: (number | null)[];
}
export interface Regime { enabled: boolean; passed: boolean; close: number; ema20: number; ema50: number; detail: string }
export interface Scan {
  generated_at: string; session_date: string; provider: string; demo: boolean; regime: Regime;
  summary: { scanned: number; passed: number; setup_a: number; setup_b: number; skipped_wide_stop: number; stale: number; incomplete: number };
  results: Result[];
}
export interface Settings { pool: number; riskPct: number; targetMultiple: number }
export interface Trade {
  id: string; symbol: string; setup: "A" | "B" | "Other"; entryDate: string; entry: number; shares: number; stop: number; target: number;
  status: "open" | "closed"; exitDate?: string; exit?: number; notes?: string;
}
export interface Group { trades: number; win_rate: number | null; avg_r: number | null; profit_factor: number | null; total_pnl: number }
export interface Stats extends Group { max_drawdown_pct: number }
export interface ExitGroup { trades: number; avg_r: number | null; total_pnl: number }
export interface BtView {
  stats: Stats;
  by_setup: { A: Group; B: Group };
  by_exit: Record<"target" | "stop" | "time" | "ema50", ExitGroup>;
  equity_curve: { date: string; equity: number }[];
}
export interface BtTrade {
  symbol: string; setup: string; entry_date: string; exit_date: string; entry: number; exit: number; shares: number;
  r: number; r_net: number; pnl: number; pnl_net: number; reason: string; rs: number | null;
}
export interface BacktestFile {
  demo?: boolean; disclaimer: string; cost_note: string;
  counts: { skipped_wide_stop?: number; skipped_no_cash?: number; still_open_at_end?: number };
  views: { gross: BtView; net: BtView };
  trades: BtTrade[];
  compare?: { label: string; gross: Stats; net: Stats }[];
  config: {
    max_open_positions: number; max_per_sector: number; time_exit_sessions: number; trend_exit: string; target_multiple: number;
    trigger_mode: string; require_rejection_pattern: boolean; rs_lookback: number; slippage_mode: string; slippage_value: number; pool: number; risk_pct: number;
  };
}
